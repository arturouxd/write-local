#!/usr/bin/env python3
"""Direct-fetching access routes (v84). Staged only, no search API.

Fetches known local sites' public RSS/Atom feeds, sitemaps, podcast feeds,
YouTube channel feeds and public corpora pages. Robots.txt is checked
before every fetch, requests are rate-limited per host and identified by
User-Agent, blind/family/rights gates (policy.vet) run before any content
is inspected. Matches are staged candidates only: production_use False,
qualifying_for_tier False until direct-inspection integration batch.
No lyrics/scripts/transcripts copied; hash + locator + metadata only.
"""
import hashlib, json, re, time, urllib.request, urllib.robotparser
import xml.etree.ElementTree as ET
from pathlib import Path
from policy import classify_context, family_key, norm, vet

HERE = Path(__file__).resolve().parent
UA = "WriteLocal-Research/1.0 (+https://github.com/arturouxd/write-local)"
MAX_BYTES = 2_000_000
HOST_DELAY_S = 2.0
_last_fetch = {}

def _fetch(url, timeout=25, fetch_fn=None):
    if fetch_fn: return fetch_fn(url)
    host = url.split("/")[2]
    wait = HOST_DELAY_S - (time.time() - _last_fetch.get(host, 0))
    if wait > 0: time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read(MAX_BYTES)
    _last_fetch[host] = time.time()
    return body.decode("utf-8", "ignore")

def robots_allows(url, fetch_fn=None):
    """True only if robots.txt allows UA (or is absent/unreadable=allow per RFC
    for 404; network errors fail closed to staged-skip)."""
    parts = url.split("/")
    robots_url = "/".join(parts[:3]) + "/robots.txt"
    try:
        text = _fetch(robots_url, fetch_fn=fetch_fn)
    except Exception as e:
        if getattr(e, "code", None) == 404: return True, "robots_absent"
        return False, "robots_unreachable:" + type(e).__name__
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(text.splitlines())
    return rp.can_fetch(UA, url), "robots_checked"

def _text(el, *names):
    for n in names:
        for child in el.iter():
            if child.tag.rsplit("}", 1)[-1] == n and child.text:
                return child.text.strip()
    return ""

def parse_feed(xml_text):
    """RSS/Atom/podcast/YouTube channel feed -> items dicts."""
    items = []
    try: root = ET.fromstring(xml_text)
    except ET.ParseError: return items
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag not in ("item", "entry"): continue
        link = _text(el, "link", "guid", "id")
        if not link.startswith("http"):
            for child in el.iter():
                if child.tag.rsplit("}", 1)[-1] == "link" and child.get("href"):
                    link = child.get("href"); break
        items.append({
            "title": _text(el, "title"), "link": link,
            "date": _text(el, "pubDate", "published", "updated", "date"),
            "summary": _text(el, "description", "summary", "content")[:2000],
            "author": _text(el, "author", "creator", "name"),
        })
    return items

def parse_sitemap(xml_text):
    """Sitemap or sitemap index -> [(loc, lastmod)]."""
    out = []
    try: root = ET.fromstring(xml_text)
    except ET.ParseError: return out
    for el in root.iter():
        if el.tag.rsplit("}", 1)[-1] in ("url", "sitemap"):
            loc = _text(el, "loc")
            if loc: out.append((loc, _text(el, "lastmod")))
    return out

def inspect_route(route, expressions, seen, fetch_fn=None, max_items=60):
    """One route -> (staged_observations, result_reason).
    Gates before content: rights/blind/family via vet, then robots."""
    cand = {"expression": expressions[0] if expressions else "", "city": route["city"],
            "creator_family": route["creator_family"], "url": route["url"],
            "rights": "aggregate-only", "split": "research"}
    fam = family_key(route["creator_family"], route["url"])
    # blind/rights gate is expression-independent: check with a probe key
    ok, reason = vet(cand, set())
    if not ok: return [], reason
    allowed, rreason = robots_allows(route["url"], fetch_fn=fetch_fn)
    if not allowed: return [], "robots_disallow:" + rreason
    try:
        body = _fetch(route["url"], fetch_fn=fetch_fn)
    except Exception as e:
        return [], "fetch_blocked:" + type(e).__name__
    staged = []
    if route["kind"] in ("rss", "podcast_feed", "youtube_channel_feed"):
        items = parse_feed(body)[:max_items]
        for it in items:
            blob = norm(it["title"] + " " + it["summary"])
            for expr in expressions:
                if norm(expr) not in blob: continue
                key = (norm(expr), norm(route["city"]), fam)
                if key in seen: continue
                ctx = classify_context(it["title"] + " " + it["summary"], expr)
                oid = hashlib.sha256(f"{route['id']}|{it['link']}|{norm(expr)}".encode()).hexdigest()[:16]
                staged.append({
                    "id": oid, "expression": expr, "city": route["city"],
                    "family": fam, "url": it["link"] or route["url"],
                    "locator": "feed_item:" + (it["link"] or it["title"][:80]),
                    "date": it["date"], "creator": it["author"] or route["creator_family"],
                    "place": route["city"], "route": route["kind"],
                    "context": ctx, "status": "staged_candidate",
                    "qualifying_for_tier": False, "production_use": False,
                    "rights": "aggregate-only",
                    "excerpt_hash": hashlib.sha256(blob.encode()).hexdigest()[:16]})
                seen.add(key)
        return staged, f"feed_items_{len(items)}_staged_{len(staged)}"
    if route["kind"] == "sitemap":
        urls = parse_sitemap(body)
        sub = [u for u, _ in urls if u.endswith(".xml")][:3]
        pages = [(u, d) for u, d in urls if not u.endswith(".xml")]
        for s in sub:  # one index level, robots-checked, rate-limited
            allowed, _ = robots_allows(s, fetch_fn=fetch_fn)
            if not allowed: continue
            try: pages += parse_sitemap(_fetch(s, fetch_fn=fetch_fn))
            except Exception: pass
        for url, lastmod in pages[:max_items * 10]:
            slug = norm(url.replace("-", " ").replace("_", " ").replace("/", " "))
            for expr in expressions:
                if norm(expr) not in slug: continue
                key = (norm(expr), norm(route["city"]), fam)
                if key in seen: continue
                oid = hashlib.sha256(f"{route['id']}|{url}|{norm(expr)}".encode()).hexdigest()[:16]
                staged.append({
                    "id": oid, "expression": expr, "city": route["city"],
                    "family": fam, "url": url, "locator": "sitemap_url",
                    "date": lastmod, "creator": route["creator_family"],
                    "place": route["city"], "route": "sitemap",
                    "context": "mention_or_list", "status": "staged_candidate",
                    "qualifying_for_tier": False, "production_use": False,
                    "rights": "aggregate-only",
                    "excerpt_hash": hashlib.sha256(slug.encode()).hexdigest()[:16]})
                seen.add(key)
        return staged, f"sitemap_urls_{len(pages)}_staged_{len(staged)}"
    return [], "unknown_route_kind"

def load_routes():
    return json.loads((HERE / "routes.json").read_text())
