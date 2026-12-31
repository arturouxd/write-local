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
GDELT_MAX_QUERIES = 2
GDELT_SPACING_S = 12.0
GDELT_MAXRECORDS = 25
CC_MAX_QUERIES = 3
CC_SPACING_S = 8.0
CC_LIMIT = 10
CC_MAX_FAILURES = 1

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
        # Adapter stats use plain dicts, discovery stats use Counters.
        # Plain-dict increment raised KeyError on first rejection
        # (v108 crash_KeyError) and killed later adapters incl. Exa.
        key = reason.split(":")[0]
        stats["rejected"][key] = stats["rejected"].get(key, 0) + 1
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
def gdelt_queries(selected, max_queries=GDELT_MAX_QUERIES):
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
    return queries[:max_queries]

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

def search_gdelt(selected, seen, fetch_fn=None, sleep_fn=time.sleep, max_queries=GDELT_MAX_QUERIES):
    fetch_fn = fetch_fn or _fetch
    stats = _new_stats("gdelt_doc")
    staged = []
    queries = gdelt_queries(selected, max_queries=max_queries)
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
def cc_pairs(selected, cursor=0, max_queries=CC_MAX_QUERIES):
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
        if len(picked) >= max_queries:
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
                        sleep_fn=time.sleep, max_queries=CC_MAX_QUERIES):
    fetch_fn = fetch_fn or _fetch
    stats = _new_stats("common_crawl_index")
    staged = []
    pairs = cc_pairs(selected, cursor=cursor, max_queries=max_queries)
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


# ------------------------------------------------- v103 pacing / cooldown
THROTTLE_CODES = {429, 503, 504}
COOLDOWN_BASE_HOURS = 2.0
COOLDOWN_CAP_HOURS = 24.0

def _parse_dt(v):
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None

def route_cooled(route_health, route, now=None):
    now = now or datetime.now(timezone.utc)
    until = _parse_dt((route_health or {}).get(route, {}).get("cooldown_until"))
    return bool(until and until > now)

def record_route_health(route_health, stats, now=None):
    """Persist throttle backoff across runs: 2h doubling to 24h cap on
    429/503/504, reset on a clean searched cycle. Yield kept for scoring."""
    from datetime import timedelta
    now = now or datetime.now(timezone.utc)
    h = route_health.setdefault(stats["route"], {})
    h["last_at"] = now.isoformat()
    h["last_searched"] = stats.get("searched", 0)
    h["last_found"] = stats.get("found", 0)
    h["last_staged"] = stats.get("staged", 0)
    throttled = any(k.startswith("http_") and int(k[5:]) in THROTTLE_CODES
                    for k in (stats.get("errors") or {}))
    if throttled:
        h["throttle_streak"] = int(h.get("throttle_streak", 0)) + 1
        hours = min(COOLDOWN_CAP_HOURS,
                    COOLDOWN_BASE_HOURS * (2 ** (h["throttle_streak"] - 1)))
        h["cooldown_until"] = (now + timedelta(hours=hours)).isoformat()
        h["cooldown_hours"] = hours
    elif stats.get("searched", 0) > 0:
        h["throttle_streak"] = 0
        h["cooldown_until"] = None
        h["cooldown_hours"] = 0
    return h

# ------------------------------------------------------ municipal CKAN
# Permitted everyday free routes: municipal open-data CKAN APIs.
# Cuenca: GAD open-data guide says reuse without restrictions, cite GAD.
# Mendoza: per-dataset licence checked in API result; only open licences
# stage. Metadata only, exact expression in title/notes/tags.
CKAN_PORTALS = {
    "Cuenca": {"api": "https://cuencaendatos.cuenca.gob.ec/api/3/action/package_search",
               "family": "GAD Municipal del canton Cuenca",
               "domain": "cuencaendatos.cuenca.gob.ec", "country": "Ecuador",
               "licence_ok": None},  # portal-level reuse guide
    "Mendoza": {"api": "https://datos.ciudaddemendoza.gov.ar/api/3/action/package_search",
                "family": "Municipalidad de la Ciudad de Mendoza",
                "domain": "datos.ciudaddemendoza.gov.ar", "country": "Argentina",
                "licence_ok": {"cc-by", "cc-by-4.0", "cc-by-sa", "cc-by-sa-4.0", "cc0", "odc-by"}},
}
CKAN_MAX_QUERIES = 4
CKAN_SPACING_S = 3.0

def _ckan_rights(city):
    ref = ("https://transparencia.cuenca.gob.ec/" if city == "Cuenca"
           else "https://datos.ciudaddemendoza.gov.ar/")
    return _rights_decision(ref, f"Municipal open-data CKAN metadata, {city}; "
                            "aggregate metadata only, cite municipality, "
                            "per-dataset licence checked where applicable.")

def search_ckan(selected, seen, max_queries=CKAN_MAX_QUERIES,
                fetch_fn=None, sleep_fn=time.sleep):
    fetch_fn = fetch_fn or _fetch
    stats = _new_stats("municipal_ckan")
    staged = []
    rows = [i for i in selected or [] if i.get("city") in CKAN_PORTALS]
    # alternate cities, exact expression only
    rows.sort(key=lambda i: (i["city"], i["expression"]))
    picked, per_city = [], Counter()
    for r in rows:
        if per_city[r["city"]] >= max(1, max_queries // 2):
            continue
        picked.append(r); per_city[r["city"]] += 1
        if len(picked) >= max_queries:
            break
    for qi, row in enumerate(picked):
        if qi:
            sleep_fn(CKAN_SPACING_S)
        portal = CKAN_PORTALS[row["city"]]
        if blind_reserved(family_key("", "https://" + portal["domain"] + "/")):
            stats["rejected"]["blind_reserved"] += 1
            continue
        stats["searched"] += 1
        stats["queries"].append(f"{row['city']}:{row['expression']}")
        url = portal["api"] + "?" + urllib.parse.urlencode(
            {"q": f'"{row["expression"]}"', "rows": 5})
        try:
            data = json.loads(fetch_fn(url) or "{}")
            results = ((data.get("result") or {}).get("results") or [])
        except urllib.error.HTTPError as e:
            stats["errors"][f"http_{e.code}"] += 1
            continue
        except Exception as e:
            stats["errors"][type(e).__name__] += 1
            continue
        stats["found"] += len(results)
        for pkg in results:
            title = str(pkg.get("title") or "")
            notes = str(pkg.get("notes") or "")
            tags = " ".join(str(t.get("display_name") or t.get("name") or "")
                            for t in pkg.get("tags") or [])
            variants = [row["expression"], row["expression"] + "s"]
            if row["expression"].endswith("o"):
                variants.append(row["expression"][:-1] + "a")
            if not any(contains_expression(t, v) for t in (title, tags, notes)
                       for v in variants):
                stats["rejected"]["no_exact_match"] += 1
                continue
            lic = str(pkg.get("license_id") or "").lower()
            if portal["licence_ok"] is not None and lic not in portal["licence_ok"]:
                stats["rejected"]["licence_not_open:" + (lic or "unknown")] += 1
                continue
            stats["matched"] += 1
            pkg_url = f"https://{portal['domain']}/dataset/{pkg.get('name')}"
            date = str(pkg.get("metadata_modified") or "")[:10] or None
            cand = _candidate("municipal_ckan", row["expression"], row["city"],
                              row.get("country") or portal["country"], pkg_url,
                              portal["domain"], date,
                              "ckan_package_search:title_notes_tags",
                              "mention_or_list", _ckan_rights(row["city"]),
                              {"licence_id": lic or "portal_reuse_guide"})
            stats["item_ids"].append(cand["id"])
            if _vet_candidate(cand, seen, stats):
                staged.append(cand); stats["staged"] += 1
    return staged, _finish(stats)

# ------------------------------------------- podcast transcript-tag route
def scan_transcript_tags(routes, selected, seen, fetch_fn=None):
    """Public RSS podcast:transcript tags, only for rights-cleared routes
    in routes.json (kind=podcast_rss). No cleared route = honest gap count,
    zero requests to uncleared feeds. Transcript URL metadata staged only;
    transcript text itself is inspected by transcript pipeline, not copied."""
    fetch_fn = fetch_fn or _fetch
    stats = _new_stats("podcast_transcript_tags")
    staged = []
    cleared = [r for r in routes or [] if r.get("kind") == "podcast_rss"
               and (r.get("rights_decision") or {}).get("status") == "cleared_for_inspection"]
    if not cleared:
        stats["errors"]["no_cleared_podcast_rss_route"] = 1
        return staged, _finish(stats)
    exprs = {(i["expression"], i["city"]) for i in selected or []}
    for route in cleared[:2]:
        stats["searched"] += 1
        try:
            body = fetch_fn(route["url"])
        except Exception as e:
            stats["errors"][type(e).__name__] += 1
            continue
        tags = re.findall(r'<podcast:transcript[^>]+url="([^"]+)"', body or "")
        stats["found"] += len(tags)
        for expr, city in sorted(exprs):
            if city != route.get("city"):
                continue
            if not contains_expression(body, expr):
                continue
            for turl in tags[:1]:
                if not turl.startswith("https://"):
                    stats["rejected"]["url_not_https"] += 1
                    continue
                stats["matched"] += 1
                cand = _candidate("podcast_transcript_tags", expr, city,
                                  route.get("country"), turl,
                                  route.get("creator_family"), None,
                                  "podcast_transcript_tag", "mention_or_list",
                                  route["rights_decision"],
                                  {"caption_url": turl})
                stats["item_ids"].append(cand["id"])
                if _vet_candidate(cand, seen, stats):
                    staged.append(cand); stats["staged"] += 1
    return staged, _finish(stats)

# ------------------------------------------- v104 free providers
def _provider_rights(ref, basis):
    return _rights_decision(ref, basis)
OPENALEX_RIGHTS=_provider_rights("https://openalex.org/","OpenAlex CC0 metadata; works remain owners'; metadata only.")
IA_RIGHTS=_provider_rights("https://archive.org/advancedsearch.php","Internet Archive advancedsearch metadata only; no item download; items remain owners'.")
WIKT_RIGHTS=_provider_rights("https://es.wiktionary.org/","Wikimedia API CC BY-SA; title/metadata only, supporting mention only.")
APPLE_RIGHTS=_provider_rights("https://podcasts.apple.com/","Apple Podcasts search metadata; feed URLs staged, rights gate before fetch.")
CROSSREF_RIGHTS=_provider_rights("https://api.crossref.org/","Crossref metadata API; works remain owners'; metadata only.")
WIKI_RIGHTS=_provider_rights("https://es.wikipedia.org/","Wikimedia API CC BY-SA; title/metadata only, supporting mention only.")
ADAPTER_RIGHTS=_provider_rights("https://github.com/arturouxd/write-local","Credential adapter metadata only; platform terms; aggregate research.")
def _pick(selected, max_queries):
    if max_queries is None or int(max_queries) <= 0:
        return []
    # Preserve queue rotation order; alphabetical re-sort repeated the
    # same minima every cycle (B09).
    rows=[i for i in selected or [] if i.get("city") in ("Cuenca","Mendoza")]
    picked=[]; per=Counter()
    for r in rows:
        if per[r["city"]]>=max(1,(max_queries+1)//2): continue
        picked.append(r); per[r["city"]]+=1
        if len(picked)>=max_queries: break
    return picked
def _generic(route, selected, seen, max_queries, fetch_fn, sleep_fn, spacing, build):
    fetch_fn=fetch_fn or _fetch; stats=_new_stats(route); staged=[]; stats["titles"]=[]
    for qi,row in enumerate(_pick(selected,max_queries)):
        if qi: sleep_fn(spacing)
        url,query=build(row); stats["searched"]+=1; stats["queries"].append(query)
        try: data=json.loads(fetch_fn(url) or "{}")
        except urllib.error.HTTPError as e:
            stats["errors"][f"http_{e.code}"]+=1
            if e.code in THROTTLE_CODES: break
            continue
        except Exception as e:
            stats["errors"][type(e).__name__]+=1; continue
        items=[]
        if route=="openalex_works":
            for w in data.get("results") or []:
                loc=((w.get("primary_location") or {}).get("landing_page_url") or w.get("doi") or w.get("id") or "")
                items.append((str(w.get("title") or w.get("display_name") or ""),str(loc),str(w.get("publication_year") or "")[:4] or None,"openalex.org"))
        elif route=="internet_archive_search":
            for d in ((data.get("response") or {}).get("docs") or []):
                ident=str(d.get("identifier") or "")
                items.append((str(d.get("title") or ""),f"https://archive.org/details/{ident}" if ident else "",str(d.get("date") or "")[:10] or None,"archive.org"))
        elif route=="apple_podcasts_search":
            for d in data.get("results") or []:
                items.append((str(d.get("collectionName") or d.get("trackName") or ""),str(d.get("feedUrl") or d.get("collectionViewUrl") or ""),str(d.get("releaseDate") or "")[:10] or None,"podcasts.apple.com"))
        elif route=="crossref_works":
            for d in ((data.get("message") or {}).get("items") or []):
                t=(d.get("title") or [""])[0]
                items.append((str(t),str(d.get("URL") or ""),str(((d.get("issued") or {}).get("date-parts") or [[None]])[0][0] or "") or None,"api.crossref.org"))
        else:
            for d in ((data.get("query") or {}).get("search") or []):
                title=str(d.get("title") or "")
                host="es.wikipedia.org" if route=="wikipedia_api" else "es.wiktionary.org"
                items.append((title,f"https://{host}/wiki/"+urllib.parse.quote(title.replace(" ","_")),None,host))
        stats["found"]+=len(items)
        for title,url,date,domain in items:
            stats["titles"].append(title)
            if not url.startswith("https://"):
                stats["rejected"]["url_not_https"]+=1; continue
            if not contains_expression(title,row["expression"]):
                stats["rejected"]["no_title_match"]+=1; continue
            # City proof: title/query scope is lead only unless city in title
            # for IA/OpenAlex; Wiktionary is supporting dictionary mention.
            if route not in ("wiktionary_api","wikipedia_api","apple_podcasts_search") and not contains_expression(title,row["city"]):
                stats["rejected"]["city_not_in_title_lead_only"]+=1; continue
            stats["matched"]+=1
            rights={"openalex_works":OPENALEX_RIGHTS,"internet_archive_search":IA_RIGHTS,"wiktionary_api":WIKT_RIGHTS,"apple_podcasts_search":APPLE_RIGHTS,"crossref_works":CROSSREF_RIGHTS,"wikipedia_api":WIKI_RIGHTS}[route]
            cand=_candidate(route,row["expression"],row["city"],row.get("country"),url,domain,date,f"{route}:title_metadata","mention_or_list",rights,{"supporting_only":route in ("wiktionary_api","wikipedia_api")})
            stats["item_ids"].append(cand["id"])
            if _vet_candidate(cand,seen,stats): staged.append(cand); stats["staged"]+=1
    return staged,_finish(stats)
def search_openalex(selected,seen,max_queries=2,fetch_fn=None,sleep_fn=time.sleep):
    return _generic("openalex_works",selected,seen,max_queries,fetch_fn,sleep_fn,3.0,
      lambda r:("https://api.openalex.org/works?"+urllib.parse.urlencode({"search":f"{r['expression']} {r['city']}","per-page":5,"select":"id,title,publication_year,doi,primary_location"}),f"{r['city']}:{r['expression']}"))
def search_internet_archive(selected,seen,max_queries=2,fetch_fn=None,sleep_fn=time.sleep):
    return _generic("internet_archive_search",selected,seen,max_queries,fetch_fn,sleep_fn,3.0,
      lambda r:("https://archive.org/advancedsearch.php?"+urllib.parse.urlencode({"q":f'title:("{r["expression"]}") AND "{r["city"]}"',"fl[]":["identifier","title","date"],"rows":5,"output":"json"},doseq=True),f"{r['city']}:{r['expression']}"))
def search_wiktionary(selected,seen,max_queries=2,fetch_fn=None,sleep_fn=time.sleep):
    return _generic("wiktionary_api",selected,seen,max_queries,fetch_fn,sleep_fn,2.0,
      lambda r:("https://es.wiktionary.org/w/api.php?"+urllib.parse.urlencode({"action":"query","list":"search","srsearch":f'intitle:"{r["expression"]}"',"format":"json","srlimit":5}),f"{r['city']}:{r['expression']}"))


def search_apple_podcasts(selected,seen,max_queries=2,fetch_fn=None,sleep_fn=time.sleep):
    return _generic("apple_podcasts_search",selected,seen,max_queries,fetch_fn,sleep_fn,2.0,
      lambda r:("https://itunes.apple.com/search?"+urllib.parse.urlencode({"term":f"{r['expression']} {r['city']}","media":"podcast","limit":5,"country":"EC" if r["city"]=="Cuenca" else "AR"}),f"{r['city']}:{r['expression']}"))
def search_crossref(selected,seen,max_queries=2,fetch_fn=None,sleep_fn=time.sleep):
    return _generic("crossref_works",selected,seen,max_queries,fetch_fn,sleep_fn,2.0,
      lambda r:("https://api.crossref.org/works?"+urllib.parse.urlencode({"query.title":f"{r['expression']} {r['city']}","rows":5,"select":"title,URL,issued"}),f"{r['city']}:{r['expression']}"))
def search_wikipedia(selected,seen,max_queries=2,fetch_fn=None,sleep_fn=time.sleep):
    return _generic("wikipedia_api",selected,seen,max_queries,fetch_fn,sleep_fn,2.0,
      lambda r:("https://es.wikipedia.org/w/api.php?"+urllib.parse.urlencode({"action":"query","list":"search","srsearch":f'intitle:"{r["expression"]}"',"format":"json","srlimit":5}),f"{r['city']}:{r['expression']}"))

def _adapter_candidate(route,row,title,url):
    if not contains_expression(title,row["expression"]):
        return None
    domain=url.split("/")[2] if "://" in url else route
    return _candidate(route,row["expression"],row["city"],row.get("country"),url,domain,None,f"{route}:title_metadata","mention_or_list",ADAPTER_RIGHTS)
def _adapter_fetch(url,headers,data):
    req=urllib.request.Request(url,data=data,headers={"User-Agent":UA,**(headers or {})})
    with urllib.request.urlopen(req,timeout=30) as r:
        return r.read(1_000_000).decode("utf-8","ignore")

def search_discovery(selected, seen, cursor=0, fetch_fn=None,
                     sleep_fn=time.sleep, route_health=None, allocation=None,
                     routes=None, now=None):
    """Free routes only, paced: cooled routes skipped, allocation from
    yield learning caps queries per route, one failure never blocks rest."""
    route_health = route_health if route_health is not None else {}
    allocation = allocation or {}
    staged, all_stats = [], []
    plan = [
        ("gdelt_doc", lambda: search_gdelt(selected, seen, fetch_fn=fetch_fn, sleep_fn=sleep_fn, max_queries=int(allocation.get("gdelt_doc", GDELT_MAX_QUERIES)))),
        ("common_crawl_index", lambda: search_common_crawl(selected, seen, cursor=cursor, fetch_fn=fetch_fn, sleep_fn=sleep_fn, max_queries=int(allocation.get("common_crawl_index", CC_MAX_QUERIES)))),
        ("municipal_ckan", lambda: search_ckan(selected, seen, max_queries=int(allocation.get("municipal_ckan", CKAN_MAX_QUERIES)), fetch_fn=fetch_fn, sleep_fn=sleep_fn)),
        ("podcast_transcript_tags", lambda: scan_transcript_tags(routes or [], selected, seen, fetch_fn=fetch_fn)),
        ("openalex_works", lambda: search_openalex(selected, seen, max_queries=int(allocation.get("openalex_works", 2)), fetch_fn=fetch_fn, sleep_fn=sleep_fn)),
        ("internet_archive_search", lambda: search_internet_archive(selected, seen, max_queries=int(allocation.get("internet_archive_search", 2)), fetch_fn=fetch_fn, sleep_fn=sleep_fn)),
        ("wiktionary_api", lambda: search_wiktionary(selected, seen, max_queries=int(allocation.get("wiktionary_api", 2)), fetch_fn=fetch_fn, sleep_fn=sleep_fn)),
        ("apple_podcasts_search", lambda: search_apple_podcasts(selected, seen, max_queries=int(allocation.get("apple_podcasts_search", 2)), fetch_fn=fetch_fn, sleep_fn=sleep_fn)),
        ("crossref_works", lambda: search_crossref(selected, seen, max_queries=int(allocation.get("crossref_works", 2)), fetch_fn=fetch_fn, sleep_fn=sleep_fn)),
        ("wikipedia_api", lambda: search_wikipedia(selected, seen, max_queries=int(allocation.get("wikipedia_api", 2)), fetch_fn=fetch_fn, sleep_fn=sleep_fn)),
    ]
    # Adaptive order: best yield first; a failure/cooldown switches to the
    # next provider in the same cycle instead of stalling discovery.
    order = allocation.get("_order") or []
    if order:
        rank = {r: i for i, r in enumerate(order)}
        plan.sort(key=lambda x: rank.get(x[0], 99))
    # rotate primary search route by cursor: GDELT one cycle, CC next,
    # so neither free API is hammered every run.
    if cursor % 2:
        plan[0], plan[1] = plan[1], plan[0]
    for route, fn in plan:
        if route_cooled(route_health, route, now=now):
            stats = _finish(_new_stats(route))
            stats["errors"]["cooldown_skip"] = 1
            all_stats.append(stats)
            continue
        if route in allocation and int(allocation.get(route, 1)) <= 0:
            stats = _finish(_new_stats(route))
            stats["errors"]["allocation_zero_exploration_next"] = 1
            all_stats.append(stats)
            continue
        try:
            rows, stats = fn()
        except Exception as e:
            rows, stats = [], _finish(_new_stats(route))
            stats["errors"]["route_crash_" + type(e).__name__] = 1
        record_route_health(route_health, stats, now=now)
        staged += rows
        all_stats.append(stats)
    # v105: every credential/permission channel adapter runs each cycle;
    # missing credential = blocked stats, zero requests, honest reason.
    try:
        from adapters import search_all_adapters
        a_rows, a_stats = search_all_adapters(
            selected, seen,
            fetch_fn=None if fetch_fn is None else (lambda u,h,d: fetch_fn(u)),
            candidate_fn=_adapter_candidate, vet_fn=_vet_candidate,
            quota_state=route_health)
        staged += a_rows; all_stats += a_stats
    except Exception as e:
        st=_finish(_new_stats("credential_adapters")); st["errors"]["crash_"+type(e).__name__]=1
        all_stats.append(st)
    return staged, all_stats
