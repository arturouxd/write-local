#!/usr/bin/env python3
"""Executed discovery search (v102): GDELT DOC + Common Crawl index.

Step 1 fix: the 15,067 query plans were never executed. Each cycle now
actually searches for the queue-selected Cuenca/Mendoza expressions
(24/cycle) through two no-key, no-signup public APIs:

- GDELT DOC 2.0 ArtList (rolling ~3 months, 1 request / 5 s per GDELT;
  we space 6 s, cap 4 queries/cycle, stop the route on HTTP 429).
  Terms: unlimited use with citation to the GDELT Project
  (https://www.gdeltproject.org/). Article metadata only; the articles
  themselves stay their publishers' copyright and are never fetched.
- Common Crawl CDX index (URL-pattern captures on known local domains;
  heavily rate-limited per CC FAQ: sleep between calls, proper UA,
  stop on repeated 5xx). Terms: https://commoncrawl.org/terms-of-use
  Index metadata only; page content is never fetched or stored.

Staged candidates are metadata only (no copied text/titles), aggregate
research use, production_use False, qualifying_for_tier False. Every
candidate passes policy.vet (blind family reserve checked before the
family is queried/staged, rights aggregate-only, https) and then the
evidence-loop independence gate in the engine. Failures are recorded
in stats, never fatal to the cycle.
"""
import hashlib, json, re, time, unicodedata, urllib.error, urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone

from policy import blind_reserved, classify_context, contains_expression, \
    family_key, norm, vet

UA = "WriteLocal-Research/1.0 (+https://github.com/arturouxd/write-local)"
GDELT_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
CC_COLLINFO = "https://index.commoncrawl.org/collinfo.json"
GDELT_MAX_QUERIES = 4
GDELT_SPACING_S = 6.0
GDELT_MAXRECORDS = 25
CC_MAX_QUERIES = 8
CC_SPACING_S = 2.0
CC_LIMIT = 10
CC_MAX_FAILURES = 2

# Known local-press domains per pilot city for CC URL-slug discovery.
# Blind-reserved families are skipped before any query is sent.
CC_DOMAINS = {
    "Cuenca": ["elmercurio.com.ec", "cuencanos.com", "eltiempo.com.ec",
               "cronica.com.ec"],
    "Mendoza": ["losandes.com.ar", "mdzol.com", "diariouno.com.ar",
                "elnueve.com", "mendozapost.com"],
}

def _rights_decision(ref, basis):
    return {"status": "cleared_for_inspection",
            "aggregate_research_use": True, "rights_ref": ref,
            "licence": "API metadata terms (see rights_ref)",
            "consent_basis": basis, "checked_on": "2026-12-25",
            "checked_by": "Takeshi", "expires_on": "2027-06-25",
            "revoked": False,
            "restrictions": ["attribution_required",
                             "aggregate_metadata_only",
                             "no_text_or_transcript_storage",
                             "production_use_false_until_commercial_scope_decision"],
            "commercial_use": False, "production_use": False}

GDELT_RIGHTS = _rights_decision(
    "https://www.gdeltproject.org/",
    "GDELT terms: datasets available for unlimited use without fee; "
    "citation + link to gdeltproject.org required. Metadata only; "
    "linked articles remain publishers' copyright, never fetched.")
CC_RIGHTS = _rights_decision(
    "https://commoncrawl.org/terms-of-use",
    "Common Crawl Terms of Use (2024-03-07): limited licence to access "
    "the service; index metadata only, crawled page content remains "
    "owners' copyright and is never fetched or stored.")

def _fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(1_000_000).decode("utf-8", "ignore")

def _slug(expr):
    folded = "".join(c for c in unicodedata.normalize("NFD", norm(expr))
                     if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", folded).strip("-")

def _item_id(route, url, expr):
    return hashlib.sha256(f"{route}|{url}|{norm(expr)}".encode()).hexdigest()[:16]

def _candidate(route, expr, city, country, url, domain, date, locator,
               context, rights_decision, extra=None):
    fam = family_key("", url)
    cand = {
        "id": _item_id(route, url, expr), "expression": expr, "city": city,
        "country": country, "family": fam, "creator_family": domain,
        "url": url, "locator": locator, "date": date, "place": city,
        "neighborhood": None, "required_scope": "city",
        "neighborhood_required": False,
        "neighborhood_claim": "insufficient_coverage_no_claim",
        "route": route, "context": context, "status": "staged_candidate",
        "qualifying_for_tier": False, "production_use": False,
        "rights": "aggregate-only", "split": "research",
        "rights_decision": rights_decision, "commercial_use": False,
        "excerpt_hash": hashlib.sha256(
            f"{route}|{url}|{norm(expr)}".encode()).hexdigest()[:16],
        "discovery_source": route,
    }
    if extra:
        cand.update(extra)
    return cand

def _vet_candidate(cand, seen, stats):
    probe = {"expression": cand["expression"], "city": cand["city"],
              "creator_family": cand["creator_family"], "url": cand["url"],
              "rights": "aggregate-only", "split": "research",
              "rights_decision": cand["rights_decision"]}
    ok, reason = vet(probe, seen)
    if not ok:
        stats["rejected"][reason.split(":")[0]] += 1
        return False
    return True

def _new_stats(route):
    return {"route": route, "searched": 0, "found": 0, "matched": 0,
            "staged": 0, "rejected": Counter(), "errors": Counter(),
            "item_ids": [], "queries": []}

def _finish(stats):
    stats["rejected"] = dict(stats["rejected"])
    stats["errors"] = dict(stats["errors"])
    return stats

# ---------------------------------------------------------------- GDELT
def gdelt_queries(selected):
    """2 chunked OR queries per pilot city (12 expressions -> 2x6)."""
    queries = []
    for city in ("Cuenca", "Mendoza"):
        rows = [i for i in selected or [] if i.get("city") == city]
        for start in range(0, len(rows), 6):
            chunk = rows[start:start + 6]
            if not chunk:
                continue
            exprs = " OR ".join(f'"{i["expression"]}"' for i in chunk)
            queries.append({"city": city, "country": chunk[0].get("country"),
                            "expressions": [i["expression"] for i in chunk],
                            "query": f"({exprs}) {city}"})
    return queries[:GDELT_MAX_QUERIES]

def gdelt_url(query):
    params = {"query": query, "mode": "ArtList",
              "maxrecords": GDELT_MAXRECORDS, "format": "json",
              "sort": "DateDesc"}
    return GDELT_URL + "?" + urllib.parse.urlencode(params)

def _gdelt_date(seendate):
    try:
        return datetime.strptime(str(seendate), "%Y%m%dT%H%M%SZ").date().isoformat()
    except Exception:
        return None

def search_gdelt(selected, seen, fetch_fn=None, sleep_fn=time.sleep):
    fetch_fn = fetch_fn or _fetch
    stats = _new_stats("gdelt_doc")
    staged = []
    queries = gdelt_queries(selected)
    for qi, q in enumerate(queries):
        if qi:
            sleep_fn(GDELT_SPACING_S)
        stats["searched"] += 1
        stats["queries"].append(q["query"])
        try:
            body = fetch_fn(gdelt_url(q["query"]))
            articles = json.loads(body or "{}").get("articles", []) or []
        except urllib.error.HTTPError as e:
            stats["errors"][f"http_{e.code}"] += 1
            if e.code == 429:  # respect the throttle: stop route this cycle
                break
            continue
        except Exception as e:
            stats["errors"][type(e).__name__] += 1
            continue
        stats["found"] += len(articles)
        for art in articles:
            url = str(art.get("url") or "")
            title = str(art.get("title") or "")
            domain = str(art.get("domain") or "")
            if not url.startswith("https://"):
                stats["rejected"]["url_not_https"] += 1
                continue
            slug_text = url.replace("-", " ").replace("_", " ").replace("/", " ")
            matched = [e for e in q["expressions"]
                       if contains_expression(title, e)
                       or contains_expression(slug_text, e)]
            if not matched:
                # Full-text hit without title/slug proof: counted, not staged.
                stats["rejected"]["no_title_or_slug_match"] += 1
                continue
            for expr in matched:
                stats["matched"] += 1
                ctx = classify_context(title, expr)
                if ctx == "no_match":
                    ctx = "mention_or_list"
                cand = _candidate(
                    "gdelt_doc", expr, q["city"], q["country"], url, domain,
                    _gdelt_date(art.get("seendate")),
                    "gdelt_artlist:title_or_slug", ctx, GDELT_RIGHTS,
                    {"language": art.get("language"),
                     "source_country": art.get("sourcecountry")})
                stats["item_ids"].append(cand["id"])
                if _vet_candidate(cand, seen, stats):
                    staged.append(cand)
                    stats["staged"] += 1
    return staged, _finish(stats)

# ----------------------------------------------------------- Common Crawl
def cc_pairs(selected, cursor=0):
    """Rotating (domain, expression) pairs, blind families excluded
    before any query is sent (untouched means untouched)."""
    pairs = []
    for city, domains in CC_DOMAINS.items():
        rows = [i for i in selected or [] if i.get("city") == city]
        for domain in domains:
            if blind_reserved(family_key("", "https://" + domain + "/")):
                continue
            for row in rows:
                pairs.append({"city": city, "country": row.get("country"),
                              "domain": domain,
                              "expression": row["expression"]})
    if not pairs:
        return []
    start = cursor % len(pairs)
    ordered = pairs[start:] + pairs[:start]
    # Spread across domains/cities instead of hammering one domain.
    picked, used_domains = [], Counter()
    for pair in ordered:
        if used_domains[pair["domain"]] >= 2:
            continue
        picked.append(pair)
        used_domains[pair["domain"]] += 1
        if len(picked) >= CC_MAX_QUERIES:
            break
    return picked

def cc_index_url(api, domain, expr):
    # Wildcards must stay unencoded for the CDX server.
    slug = _slug(expr)
    return (f"{api}?url={domain}/*{slug}*&output=json&limit={CC_LIMIT}"
            f"&fl=url,timestamp,status,mime")

def _cc_date(timestamp):
    try:
        return datetime.strptime(str(timestamp)[:14],
                                 "%Y%m%d%H%M%S").date().isoformat()
    except Exception:
        return None

def search_common_crawl(selected, seen, cursor=0, fetch_fn=None,
                        sleep_fn=time.sleep):
    fetch_fn = fetch_fn or _fetch
    stats = _new_stats("common_crawl_index")
    staged = []
    pairs = cc_pairs(selected, cursor=cursor)
    if not pairs:
        stats["errors"]["no_pairs"] += 1
        return staged, _finish(stats)
    try:
        collections = json.loads(fetch_fn(CC_COLLINFO) or "[]")
        api = collections[0]["cdx-api"]
        stats["collection"] = collections[0].get("id")
    except Exception as e:
        stats["errors"]["collinfo_" + type(e).__name__] += 1
        return staged, _finish(stats)
    failures = 0
    for qi, pair in enumerate(pairs):
        if qi:
            sleep_fn(CC_SPACING_S)
        stats["searched"] += 1
        stats["queries"].append(f"{pair['domain']}/*{_slug(pair['expression'])}*")
        try:
            body = fetch_fn(cc_index_url(api, pair["domain"],
                                         pair["expression"]))
        except urllib.error.HTTPError as e:
            stats["errors"][f"http_{e.code}"] += 1
            failures += 1
            if failures >= CC_MAX_FAILURES:
                break
            continue
        except Exception as e:
            stats["errors"][type(e).__name__] += 1
            failures += 1
            if failures >= CC_MAX_FAILURES:
                break
            continue
        captures = []
        for line in (body or "").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                captures.append(json.loads(line))
            except Exception:
                stats["errors"]["bad_jsonl"] += 1
        stats["found"] += len(captures)
        for cap in captures:
            url = str(cap.get("url") or "")
            if str(cap.get("status")) not in ("200", ""):
                stats["rejected"]["capture_status_not_200"] += 1
                continue
            if not url.startswith("https://"):
                stats["rejected"]["url_not_https"] += 1
                continue
            slug_text = url.replace("-", " ").replace("_", " ").replace("/", " ")
            if not contains_expression(slug_text, pair["expression"]):
                stats["rejected"]["no_slug_match"] += 1
                continue
            stats["matched"] += 1
            cand = _candidate(
                "common_crawl_index", pair["expression"], pair["city"],
                pair["country"], url, pair["domain"],
                _cc_date(cap.get("timestamp")),
                "common_crawl_index:url_slug", "mention_or_list", CC_RIGHTS,
                {"capture_timestamp": cap.get("timestamp"),
                 "collection": stats.get("collection")})
            stats["item_ids"].append(cand["id"])
            if _vet_candidate(cand, seen, stats):
                staged.append(cand)
                stats["staged"] += 1
    return staged, _finish(stats)

def search_discovery(selected, seen, cursor=0, fetch_fn=None,
                     sleep_fn=time.sleep):
    """Both routes; one route failing never blocks the other."""
    staged, all_stats = [], []
    for fn, kwargs in ((search_gdelt, {}),
                       (search_common_crawl, {"cursor": cursor})):
        try:
            rows, stats = fn(selected, seen, fetch_fn=fetch_fn,
                             sleep_fn=sleep_fn, **kwargs)
        except Exception as e:  # recorded, not fatal
            rows, stats = [], _finish(_new_stats(fn.__name__))
            stats["errors"]["route_crash_" + type(e).__name__] = 1
        staged += rows
        all_stats.append(stats)
    return staged, all_stats
