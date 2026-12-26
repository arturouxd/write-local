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
import gzip, hashlib, io, json, re, time, unicodedata, urllib.request, urllib.robotparser
import xml.etree.ElementTree as ET
from pathlib import Path
from policy import classify_context, contains_expression, country_id, family_key, norm, vet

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
    if body[:2] == b"\x1f\x8b":
        try: body = gzip.decompress(body)
        except Exception: pass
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

def _salvage(xml_text):
    t = re.sub(r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)", "&amp;", xml_text)
    return t.replace("&nbsp;", " ")

def parse_feed_status(xml_text):
    """(items, error_or_None): malformed reported, bare-& salvaged, HTML rejected."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        try:
            root = ET.fromstring(_salvage(xml_text))
            items = parse_feed(_salvage(xml_text))
            return items, ("malformed_feed_salvaged_" + str(len(items))) if items else "malformed_feed:" + str(e)[:80]
        except ET.ParseError:
            return [], "malformed_feed:" + str(e)[:80]
    if root.tag.rsplit("}", 1)[-1] not in ("rss", "feed", "RDF"):
        return [], "not_a_feed:" + root.tag.rsplit("}", 1)[-1]
    return parse_feed(xml_text), None

def parse_feed(xml_text):
    """RSS/Atom/podcast/YouTube channel feed -> items dicts."""
    items = []
    try: root = ET.fromstring(xml_text)
    except ET.ParseError: return items
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag not in ("item", "entry"): continue
        link = _text(el, "link", "guid", "id")
        hrefs = [(c.get("rel"), c.get("href")) for c in el.iter()
                 if c.tag.rsplit("}", 1)[-1] == "link" and c.get("href")]
        alt = [h for rel, h in hrefs if rel in (None, "alternate")]
        if alt: link = alt[0]
        elif not link.startswith("http") and hrefs: link = hrefs[0][1]
        items.append({
            "title": _text(el, "title"), "link": link,
            "date": _text(el, "pubDate", "published", "updated", "date"),
            "summary": _text(el, "description", "summary", "content", "encoded")[:2000],
            "author": _text(el, "author", "creator", "name"),
        })
    return items

def parse_sitemap_status(xml_text):
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        try:
            root = ET.fromstring(_salvage(xml_text)); xml_text = _salvage(xml_text)
        except ET.ParseError:
            return [], "malformed_sitemap:" + str(e)[:80]
    if root.tag.rsplit("}", 1)[-1] not in ("urlset", "sitemapindex"):
        return [], "not_a_sitemap:" + root.tag.rsplit("}", 1)[-1]
    return parse_sitemap(xml_text), None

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

def inspect_route(route, expressions, seen, fetch_fn=None, max_items=60, stats=None):
    """One route -> (staged_observations, result_reason).
    Gates before content: rights/blind/family via vet, then robots."""
    # expressions may be plan items (dicts with city/country/neighborhood)
    # or plain strings. Geography is never lost: an item only matches a
    # route for its own city (plain strings keep legacy route-city scope).
    items_in = [e if isinstance(e, dict) else {"expression": e, "city": route["city"]}
                for e in (expressions or [])]
    _fold = lambda v: "".join(c for c in unicodedata.normalize("NFD", norm(v or ""))
                              if unicodedata.category(c) != "Mn")
    scoped = [i for i in items_in if _fold(i.get("city")) == _fold(route["city"])
              and (not i.get("country") or not route.get("country")
                   or country_id(i.get("country")) == country_id(route.get("country")))]
    cand = {"expression": scoped[0]["expression"] if scoped else "", "city": route["city"],
            "creator_family": route["creator_family"], "url": route["url"],
            "rights": route.get("rights"), "rights_status": route.get("rights_status"),
            "rights_decision": route.get("rights_decision"),
            "holdout": route.get("holdout"), "split": route.get("split")}
    fam = family_key(route["creator_family"], route["url"])
    # blind/rights gate is expression-independent: check with a probe key
    ok, reason = vet(cand, set())
    if not ok: return [], reason
    if items_in and not scoped:
        # Geography mismatch is flagged, never staged under the route city.
        return [], f"no_scoped_targets_geography_mismatch_{len(items_in)}" 
    allowed, rreason = robots_allows(route["url"], fetch_fn=fetch_fn)
    if not allowed: return [], "robots_disallow:" + rreason
    try:
        body = _fetch(route["url"], fetch_fn=fetch_fn)
    except Exception as e:
        return [], "fetch_blocked:" + type(e).__name__
    staged = []; staged_keys = set()  # local dedupe; mention never blocks genuine
    if route["kind"] in ("rss", "podcast_feed", "youtube_channel_feed"):
        items, ferr = parse_feed_status(body)
        if ferr and not ferr.startswith("malformed_feed_salvaged"): return [], ferr
        total_items = len(items); items = items[:max_items]
        if stats is not None:
            stats["item_ids"] = [hashlib.sha256(
                f"{route['id']}|{it['link'] or it['title']}".encode()
            ).hexdigest()[:16] for it in items]
            stats["scanned"] = len(items)
            stats["titles"] = [it["title"] for it in items if it.get("title")][:60]
        for it in items:
            blob = norm(it["title"] + " " + it["summary"])
            for _item in scoped:
                expr = _item["expression"]
                if not contains_expression(blob, expr): continue
                key = (norm(expr), norm(route["city"]), fam)
                if key in seen: continue
                ctx = classify_context(it["title"] + " " + it["summary"], expr)
                if (key, ctx) in staged_keys: continue
                oid = hashlib.sha256(f"{route['id']}|{it['link']}|{norm(expr)}".encode()).hexdigest()[:16]
                staged.append({
                    "id": oid, "expression": expr, "city": route["city"],
                    "family": fam, "url": it["link"] or route["url"],
                    "locator": "feed_item:" + (it["link"] or it["title"][:80]),
                    "date": it["date"], "creator": it["author"] or route["creator_family"],
                    "place": route["city"], "country": _item.get("country"),
                    "neighborhood": None, "target_neighborhood": _item.get("neighborhood"), "required_scope": "city", "neighborhood_required": False, "neighborhood_claim": "insufficient_coverage_no_claim", "route": route["kind"],
                    "context": ctx, "status": "staged_candidate",
                    "qualifying_for_tier": False, "production_use": False,
                    "rights": "aggregate-only",
                    "rights_decision": route.get("rights_decision"),
                    "commercial_use": (route.get("rights_decision") or {}).get("commercial_use", False),
                    "excerpt_hash": hashlib.sha256(blob.encode()).hexdigest()[:16]})
                staged_keys.add((key, ctx))
                if ctx == "possible_natural_use_needs_review": seen.add(key)
        return staged, f"feed_items_{total_items}_scanned_{len(items)}_staged_{len(staged)}" + (("_capped" if total_items > len(items) else "") + (("_" + ferr) if ferr else ""))
    if route["kind"] == "sitemap":
        urls, serr = parse_sitemap_status(body)
        if serr: return [], serr
        _is_sub = lambda u: re.search(r"\.xml(\.gz)?(\?.*)?$", u, re.I) is not None
        pages, visited, sub_errors = [], set(), []
        queue = [(u, d, 0) for u, d in urls]
        sub_total = sub_scanned = 0
        while queue and sub_total < 100:  # budget: max 100 sub-sitemap docs
            u, lastmod_u, depth = queue.pop(0)
            if u in visited: continue
            visited.add(u)
            if not _is_sub(u):
                pages.append((u, lastmod_u)); continue
            if depth >= 3: continue
            sub_total += 1
            allowed, _ = robots_allows(u, fetch_fn=fetch_fn)
            if not allowed: sub_errors.append("robots"); continue
            try:
                sub_urls, sub_err = parse_sitemap_status(_fetch(u, fetch_fn=fetch_fn))
                if sub_err: sub_errors.append(sub_err.split(":")[0]); continue
                sub_scanned += 1
                queue += [(x, d, depth + 1) for x, d in sub_urls]
            except Exception as e:
                sub_errors.append(type(e).__name__)
        sub = [1] * sub_total
        scanned = 0
        if stats is not None:
            stats["item_ids"] = [hashlib.sha256(
                f"{route['id']}|{u}".encode()).hexdigest()[:16]
                for u, _d in pages]
            stats["scanned"] = len(pages)
        for url, lastmod in pages:  # scan all, stage cap only
            scanned += 1
            slug = norm(url.replace("-", " ").replace("_", " ").replace("/", " "))
            for _item in scoped:
                expr = _item["expression"]
                if not contains_expression(slug, expr): continue
                key = (norm(expr), norm(route["city"]), fam)
                if key in seen or (key, "mention_or_list") in staged_keys: continue
                oid = hashlib.sha256(f"{route['id']}|{url}|{norm(expr)}".encode()).hexdigest()[:16]
                staged.append({
                    "id": oid, "expression": expr, "city": route["city"],
                    "family": fam, "url": url, "locator": "sitemap_url",
                    "date": lastmod, "creator": route["creator_family"],
                    "place": route["city"], "country": _item.get("country"),
                    "neighborhood": None, "target_neighborhood": _item.get("neighborhood"), "required_scope": "city", "neighborhood_required": False, "neighborhood_claim": "insufficient_coverage_no_claim", "route": "sitemap",
                    "context": "mention_or_list", "status": "staged_candidate",
                    "qualifying_for_tier": False, "production_use": False,
                    "rights": "aggregate-only",
                    "rights_decision": route.get("rights_decision"),
                    "commercial_use": (route.get("rights_decision") or {}).get("commercial_use", False),
                    "excerpt_hash": hashlib.sha256(slug.encode()).hexdigest()[:16]})
                staged_keys.add((key, "mention_or_list"))  # slug=mention, never blocks genuine
        return staged, f"sitemap_urls_{len(pages)}_scanned_{scanned}_sub_{sub_scanned}/{sub_total}_queued_unscanned_{len(queue)}_staged_{len(staged)}" + (("_errors_" + ",".join(sorted(set(sub_errors)))) if sub_errors else "")
    return [], "unknown_route_kind"

def load_routes():
    return json.loads((HERE / "routes.json").read_text())
