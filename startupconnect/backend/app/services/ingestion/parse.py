"""Document parsing: HTML, PDF (PyMuPDF), RSS/Atom, JSON, plain text."""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

PDF_MAGIC = b"%PDF-"


@dataclass
class ParsedDoc:
    text: str
    title: str | None = None
    links: list[dict] = field(default_factory=list)
    pages: list[str] = field(default_factory=list)
    mime: str = "text/plain"
    items: list[dict] = field(default_factory=list)  # RSS/API entries


def sniff_mime(content: bytes, declared: str | None = None, filename: str | None = None) -> str:
    if content.startswith(PDF_MAGIC):
        return "application/pdf"
    head = content[:2000].lstrip().lower()
    if head.startswith(b"<?xml") and (b"<rss" in head or b"<feed" in head):
        return "application/rss+xml"
    if head.startswith((b"<!doctype html", b"<html")) or b"<body" in head:
        return "text/html"
    if head.startswith((b"{", b"[")):
        try:
            json.loads(content.decode("utf-8"))
            return "application/json"
        except (ValueError, UnicodeDecodeError):
            pass
    if declared in ("text/html", "application/pdf", "application/json", "text/plain"):
        return declared
    if filename and filename.lower().endswith((".md", ".txt")):
        return "text/plain"
    return "text/plain"


def parse_html(content: bytes, base_url: str | None = None) -> ParsedDoc:
    soup = BeautifulSoup(content, "html.parser")
    for t in soup(["script", "style", "noscript", "nav", "footer", "header", "form", "iframe"]):
        t.decompose()
    title = (soup.find("h1") or soup.title)
    title_txt = title.get_text(" ", strip=True) if title else None
    links = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if base_url and href.startswith("/"):
            from urllib.parse import urljoin

            href = urljoin(base_url, href)
        links.append({"text": a.get_text(" ", strip=True)[:200], "href": href[:1000]})
    lines = []
    for el in soup.find_all(["h1", "h2", "h3", "h4", "p", "li", "td", "th"]):
        txt = el.get_text(" ", strip=True)
        if not txt:
            continue
        if el.name in ("h1", "h2", "h3", "h4"):
            lines.append(f"## {txt}")
        elif el.name == "li":
            lines.append(f"- {txt}")
        else:
            lines.append(txt)
    apply_links = [ln for ln in links if re.search(r"\bapply\b|application", ln["text"], re.I)]
    if apply_links:
        lines.append("## Links")
        lines += [f"- {ln['text']}: {ln['href']}" for ln in apply_links[:10]]
    text = "\n".join(lines) or soup.get_text("\n", strip=True)
    return ParsedDoc(text=text, title=title_txt, links=links, mime="text/html")


def parse_pdf(content: bytes) -> ParsedDoc:
    import pymupdf

    doc = pymupdf.open(stream=content, filetype="pdf")
    pages = [p.get_text() for p in doc]
    title = (doc.metadata or {}).get("title") or None
    text = "\n".join(pages)
    if not title:
        first = next((ln.strip() for ln in text.splitlines() if len(ln.strip()) > 5), None)
        title = first
    return ParsedDoc(text=text, title=title, pages=pages, mime="application/pdf")


def parse_rss(content: bytes) -> ParsedDoc:
    root = ET.fromstring(content)
    items = []
    for it in root.iter():
        tag = it.tag.split("}")[-1]
        if tag in ("item", "entry"):
            d = {}
            for ch in it:
                ct = ch.tag.split("}")[-1]
                if ct == "link":
                    d["link"] = ch.attrib.get("href") or (ch.text or "").strip()
                elif ct in ("title", "description", "summary", "pubDate", "updated"):
                    d[ct] = re.sub(r"<[^>]+>", " ", ch.text or "").strip()
            items.append(d)
    text = "\n".join(f"## {i.get('title', '')}\n{i.get('description') or i.get('summary') or ''}" for i in items)
    return ParsedDoc(text=text, title="RSS feed", items=items, mime="application/rss+xml")


def parse_any(content: bytes, declared: str | None = None, url: str | None = None,
              filename: str | None = None) -> ParsedDoc:
    mime = sniff_mime(content, declared, filename)
    if mime == "application/pdf":
        return parse_pdf(content)
    if mime == "text/html":
        return parse_html(content, url)
    if mime == "application/rss+xml":
        return parse_rss(content)
    if mime == "application/json":
        data = json.loads(content.decode("utf-8"))
        items = data if isinstance(data, list) else data.get("items") or data.get("schemes") or [data]
        text = "\n\n".join("\n".join(f"{k}: {v}" for k, v in i.items()) for i in items if isinstance(i, dict))
        return ParsedDoc(text=text, title=None, items=[i for i in items if isinstance(i, dict)],
                         mime="application/json")
    text = content.decode("utf-8", errors="replace")
    first = next((ln.lstrip("# ").strip() for ln in text.splitlines() if ln.strip()), None)
    return ParsedDoc(text=text, title=first, mime="text/plain")
