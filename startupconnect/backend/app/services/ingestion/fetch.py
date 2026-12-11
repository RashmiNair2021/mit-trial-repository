"""Polite, permission-respecting fetching of official sources.

* robots.txt is checked before every fetch (cached per host);
  unreachable robots.txt => treated as *disallowed* (conservative).
* a minimum delay per host is enforced;
* authentication, CAPTCHAs and paywalls are never bypassed: 401/403/429
  responses or CAPTCHA markers stop the run and the source is flagged for
  manual upload instead.
"""
from __future__ import annotations

import threading
import time
import urllib.robotparser
from dataclasses import dataclass
from urllib.parse import urlparse

import requests

from app.core.config import get_settings

MAX_BYTES = 25 * 1024 * 1024


class FetchBlocked(Exception):
    def __init__(self, status: str, message: str, http_status: int | None = None):
        super().__init__(message)
        self.status, self.http_status = status, http_status


@dataclass
class FetchResult:
    url: str
    final_url: str
    http_status: int
    content: bytes
    content_type: str


_robots: dict[str, tuple[float, urllib.robotparser.RobotFileParser | None]] = {}
_last_hit: dict[str, float] = {}
_lock = threading.Lock()


def _robots_for(url: str) -> urllib.robotparser.RobotFileParser | None:
    s = get_settings()
    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    cached = _robots.get(base)
    if cached and time.time() - cached[0] < 86400:
        return cached[1]
    rp = urllib.robotparser.RobotFileParser()
    try:
        r = requests.get(f"{base}/robots.txt", headers={"User-Agent": s.crawler_user_agent},
                         timeout=s.crawler_timeout_seconds)
        if r.status_code == 404:
            rp.parse([])  # no robots.txt => allowed
        elif r.status_code in (401, 403):
            rp.parse(["User-agent: *", "Disallow: /"])
        elif r.ok:
            rp.parse(r.text.splitlines())
        else:
            rp = None
    except requests.RequestException:
        rp = None
    _robots[base] = (time.time(), rp)
    return rp


def robots_allowed(url: str) -> bool:
    rp = _robots_for(url)
    if rp is None:
        return False
    return rp.can_fetch(get_settings().crawler_user_agent, url)


def polite_get(url: str) -> FetchResult:
    s = get_settings()
    p = urlparse(url)
    if p.scheme not in ("http", "https"):
        raise FetchBlocked("invalid_url", "Only http(s) URLs can be collected automatically")
    if not robots_allowed(url):
        raise FetchBlocked("blocked_robots", "robots.txt disallows automated access (or could not be read). "
                                             "Use manual upload for this source.")
    with _lock:
        wait = s.crawler_min_delay_seconds - (time.time() - _last_hit.get(p.netloc, 0))
        if wait > 0:
            time.sleep(wait)
        _last_hit[p.netloc] = time.time()
    try:
        r = requests.get(url, headers={"User-Agent": s.crawler_user_agent, "Accept-Language": "en"},
                         timeout=s.crawler_timeout_seconds, stream=True, allow_redirects=True)
    except requests.RequestException as e:
        raise FetchBlocked("unavailable", f"Source unavailable: {e}") from e
    if r.status_code in (401, 403):
        raise FetchBlocked("access_restricted", "The source requires authentication or refused access; "
                                                "it is not bypassed. Use manual upload.", r.status_code)
    if r.status_code == 429:
        raise FetchBlocked("rate_limited", "The source asked us to slow down (HTTP 429).", 429)
    if r.status_code >= 400:
        raise FetchBlocked("error", f"HTTP {r.status_code}", r.status_code)
    buf = b""
    for chunk in r.iter_content(65536):
        buf += chunk
        if len(buf) > MAX_BYTES:
            raise FetchBlocked("too_large", "Document exceeds the size limit")
    ctype = r.headers.get("Content-Type", "").split(";")[0].strip().lower()
    head = buf[:20000].lower()
    if b"captcha" in head and (b"g-recaptcha" in head or b"hcaptcha" in head or b"captcha-form" in head):
        raise FetchBlocked("captcha_detected", "A CAPTCHA protects this page; it is not bypassed. Use manual upload.")
    return FetchResult(url=url, final_url=r.url, http_status=r.status_code, content=buf, content_type=ctype)
