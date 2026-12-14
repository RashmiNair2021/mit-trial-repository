"""Polite web scraping of funding sources listed in config/sources.yaml.

Source types:
  * html_listing   - a "calls for proposals" page. Links on it are collected and
                     each linked page (HTML or PDF) is fetched and read.
  * rss            - an RSS/Atom feed of announcements.
  * grants_gov     - the public grants.gov search API (US federal grants).
  * local_json     - a JSON file of opportunities you curate yourself.

Every fetch checks robots.txt, waits between requests to the same host and is
cached on disk, so re-running the same search is fast and repeatable.
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import time
import urllib.robotparser
from datetime import date, datetime
from pathlib import Path
from typing import Iterable
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .extract import enrich, parse_date
from .keywords import relevance
from .models import Opportunity

log = logging.getLogger(__name__)

USER_AGENT = "FundingFinder/0.1 (personal eligibility checker; respects robots.txt)"
FUNDING_LINK_WORDS = ("call", "proposal", "grant", "fund", "scheme", "fellowship", "scholarship", "award",
                      "programme", "program", "challenge", "rfp", "eoi", "invitation", "seed", "prize")


class Fetcher:
    def __init__(self, cache_dir: Path, cache_hours: float = 24, delay: float = 1.5, timeout: float = 20,
                 offline: bool = False):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_seconds = cache_hours * 3600
        self.delay = delay
        self.timeout = timeout
        self.offline = offline
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self._last_hit: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    # -- politeness
    def allowed(self, url: str) -> bool:
        parts = urlparse(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                r = self.session.get(base + "/robots.txt", timeout=self.timeout)
                if r.status_code >= 400:
                    self._robots[base] = None  # no robots.txt: everything allowed
                else:
                    rp.parse(r.text.splitlines())
                    self._robots[base] = rp
            except requests.RequestException:
                self._robots[base] = None
        rp = self._robots[base]
        return True if rp is None else rp.can_fetch(USER_AGENT, url)

    def _wait(self, url: str) -> None:
        host = urlparse(url).netloc
        last = self._last_hit.get(host)
        if last is not None:
            gap = time.monotonic() - last
            if gap < self.delay:
                time.sleep(self.delay - gap)
        self._last_hit[host] = time.monotonic()

    # -- cache
    def _cache_path(self, key: str) -> Path:
        return self.cache_dir / hashlib.sha256(key.encode()).hexdigest()

    def _cached(self, key: str) -> tuple[bytes, str] | None:
        p = self._cache_path(key)
        meta = p.with_suffix(".json")
        if p.exists() and meta.exists():
            info = json.loads(meta.read_text())
            if self.offline or time.time() - info["t"] < self.cache_seconds:
                return p.read_bytes(), info["ctype"]
        return None

    def _store(self, key: str, body: bytes, ctype: str) -> None:
        p = self._cache_path(key)
        p.write_bytes(body)
        p.with_suffix(".json").write_text(json.dumps({"t": time.time(), "ctype": ctype, "key": key}))

    # -- requests
    def get(self, url: str) -> tuple[bytes, str] | None:
        hit = self._cached("GET " + url)
        if hit:
            return hit
        if self.offline:
            return None
        if not self.allowed(url):
            log.info("robots.txt disallows %s", url)
            return None
        self._wait(url)
        try:
            r = self.session.get(url, timeout=self.timeout)
            r.raise_for_status()
        except requests.RequestException as e:
            log.warning("fetch failed %s: %s", url, e)
            return None
        ctype = r.headers.get("Content-Type", "")
        self._store("GET " + url, r.content, ctype)
        return r.content, ctype

    def post_json(self, url: str, payload: dict) -> dict | None:
        key = "POST " + url + " " + json.dumps(payload, sort_keys=True)
        hit = self._cached(key)
        if hit:
            return json.loads(hit[0])
        if self.offline:
            return None
        self._wait(url)
        try:
            r = self.session.post(url, json=payload, timeout=self.timeout)
            r.raise_for_status()
        except requests.RequestException as e:
            log.warning("API call failed %s: %s", url, e)
            return None
        self._store(key, r.content, "application/json")
        return r.json()


# ---------------------------------------------------------------- content → text

def html_to_text(body: bytes) -> tuple[str, str]:
    """(title, visible text) of an HTML page."""
    soup = BeautifulSoup(body, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header", "form"]):
        tag.decompose()
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        title = h1.get_text(" ", strip=True)
    return title, soup.get_text("\n", strip=True)


def pdf_to_text(body: bytes, max_pages: int = 30) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        log.info("pypdf not installed; skipping PDF text")
        return ""
    try:
        reader = PdfReader(io.BytesIO(body))
        return "\n".join((p.extract_text() or "") for p in reader.pages[:max_pages])
    except Exception as e:  # malformed PDFs are common on government sites
        log.warning("could not read PDF: %s", e)
        return ""


def body_to_text(body: bytes, ctype: str, url: str) -> tuple[str, str]:
    if "pdf" in ctype.lower() or url.lower().endswith(".pdf"):
        return "", pdf_to_text(body)
    return html_to_text(body)


# ---------------------------------------------------------------- sources

def _listing_links(body: bytes, base_url: str, link_selector: str | None, same_site: bool) -> list[tuple[str, str]]:
    soup = BeautifulSoup(body, "html.parser")
    anchors = soup.select(link_selector) if link_selector else soup.find_all("a")
    base_host = urlparse(base_url).netloc
    links, seen = [], set()
    for a in anchors:
        href = a.get("href")
        if not href or href.startswith(("#", "mailto:", "javascript:", "tel:")):
            continue
        url = urljoin(base_url, href)
        if same_site and urlparse(url).netloc != base_host:
            continue
        text = a.get_text(" ", strip=True) or a.get("title", "")
        if url in seen or not text:
            continue
        seen.add(url)
        links.append((text, url))
    return links


def scrape_html_listing(src: dict, keywords: list[str], fetcher: Fetcher) -> list[Opportunity]:
    got = fetcher.get(src["url"])
    if not got:
        return []
    links = _listing_links(got[0], src["url"], src.get("link_selector"), src.get("same_site", True))
    if not src.get("link_selector"):
        links = [(t, u) for t, u in links if any(w in t.lower() for w in FUNDING_LINK_WORDS)
                 or u.lower().endswith(".pdf")]
    # Prefer links whose anchor text already mentions a keyword.
    links.sort(key=lambda tu: -len(relevance(tu[0], keywords)))
    opps = []
    for anchor, url in links[: int(src.get("max_items", 25))]:
        page = fetcher.get(url)
        if not page:
            continue
        title, text = body_to_text(page[0], page[1], url)
        opps.append(Opportunity(title=anchor if len(anchor) > 8 else (title or anchor), url=url,
                                source=src["name"], summary=title if title != anchor else "", text=text))
    return opps


def scrape_rss(src: dict, keywords: list[str], fetcher: Fetcher) -> list[Opportunity]:
    got = fetcher.get(src["url"])
    if not got:
        return []
    soup = BeautifulSoup(got[0], "xml") if _has_lxml() else BeautifulSoup(got[0], "html.parser")
    opps = []
    for item in (soup.find_all("item") or soup.find_all("entry"))[: int(src.get("max_items", 50))]:
        title = item.find("title").get_text(strip=True) if item.find("title") else ""
        link_tag = item.find("link")
        link = (link_tag.get("href") or link_tag.get_text(strip=True)) if link_tag else ""
        desc_tag = item.find("description") or item.find("summary") or item.find("content")
        desc = BeautifulSoup(desc_tag.get_text(), "html.parser").get_text(" ", strip=True) if desc_tag else ""
        text = desc
        if src.get("fetch_items") and link:
            page = fetcher.get(link)
            if page:
                text = body_to_text(page[0], page[1], link)[1]
        opps.append(Opportunity(title=title, url=link, source=src["name"], summary=desc[:500], text=text))
    return opps


def _has_lxml() -> bool:
    try:
        import lxml  # noqa: F401
        return True
    except ImportError:
        return False


GRANTS_GOV_SEARCH = "https://api.grants.gov/v1/api/search2"
GRANTS_GOV_FETCH = "https://api.grants.gov/v1/api/fetchOpportunity"


def scrape_grants_gov(src: dict, keywords: list[str], fetcher: Fetcher) -> list[Opportunity]:
    payload = {"keyword": " ".join(keywords[:6]), "oppStatuses": "forecasted|posted",
               "rows": int(src.get("max_items", 25))}
    data = fetcher.post_json(GRANTS_GOV_SEARCH, payload)
    hits = ((data or {}).get("data") or {}).get("oppHits") or []
    opps = []
    for h in hits:
        opp = Opportunity(
            title=h.get("title", ""),
            url=f"https://www.grants.gov/search-results-detail/{h.get('id')}",
            source=src["name"],
            summary=f"{h.get('agency', '')} {h.get('number', '')}".strip(),
            countries={"usa"},
        )
        if h.get("closeDate"):
            try:
                opp.deadline = datetime.strptime(h["closeDate"], "%m/%d/%Y").date()
            except ValueError:
                opp.deadline = parse_date(h["closeDate"], dayfirst=False)
        if src.get("fetch_details", True) and h.get("id"):
            detail = fetcher.post_json(GRANTS_GOV_FETCH, {"opportunityId": int(h["id"])})
            syn = (((detail or {}).get("data") or {}).get("synopsis")) or {}
            opp.text = "\n".join(str(syn.get(k) or "") for k in
                                 ("synopsisDesc", "applicantEligibilityDesc", "fundingDescLinkDesc"))
            opp.text += "\nEligible applicants: " + "; ".join(
                t.get("description", "") for t in syn.get("applicantTypes") or [] if isinstance(t, dict))
            if syn.get("awardCeiling"):
                try:
                    opp.amount_max, opp.currency = float(str(syn["awardCeiling"]).replace(",", "")), "USD"
                except ValueError:
                    pass
        opps.append(opp)
    return opps


def scrape_local_json(src: dict, keywords: list[str], fetcher: Fetcher, base_dir: Path | None = None) -> list[Opportunity]:
    path = Path(src["path"])
    if not path.is_absolute() and base_dir:
        path = base_dir / path
    items = json.loads(path.read_text(encoding="utf-8"))
    opps = []
    for it in items:
        opp = Opportunity(title=it["title"], url=it.get("url", ""), source=src["name"],
                          summary=it.get("summary", ""), text=it.get("text", ""))
        if it.get("deadline"):
            opp.deadline = date.fromisoformat(it["deadline"])
        opps.append(opp)
    return opps


SCRAPERS = {
    "html_listing": scrape_html_listing,
    "rss": scrape_rss,
    "grants_gov": scrape_grants_gov,
}


def collect(sources: Iterable[dict], keywords: list[str], fetcher: Fetcher, base_dir: Path | None = None,
            only: set[str] | None = None) -> list[Opportunity]:
    """Run every enabled source; return enriched opportunities, deduplicated by URL."""
    found: list[Opportunity] = []
    for src in sources:
        if src.get("enabled", True) is False or (only and src["name"] not in only):
            continue
        kind = src["type"]
        log.info("searching %s (%s)", src["name"], kind)
        try:
            if kind == "local_json":
                opps = scrape_local_json(src, keywords, fetcher, base_dir)
            elif kind in SCRAPERS:
                opps = SCRAPERS[kind](src, keywords, fetcher)
            else:
                log.warning("unknown source type %s for %s", kind, src["name"])
                continue
        except Exception as e:  # one broken site must not stop the whole search
            log.warning("source %s failed: %s", src["name"], e)
            continue
        for o in opps:
            enrich(o, dayfirst=src.get("dayfirst", True), default_countries=src.get("default_countries"))
            o.matched_keywords = relevance(f"{o.title}\n{o.summary}\n{o.text}", keywords)
            o.relevance = len(o.matched_keywords)
        found.extend(opps)
    seen, unique = set(), []
    for o in found:
        key = o.url or o.title
        if key not in seen:
            seen.add(key)
            unique.append(o)
    return unique
