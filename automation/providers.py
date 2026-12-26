#!/usr/bin/env python3
"""Discovery provider connection standard (v104).

One registry/interface for unlimited future providers. Free channels run
now; paid/key/partnership channels are declared disabled slots with the
exact unblock reason, so missing access never stalls the system.
Objective: most new independent dated city evidence per cycle, not links.
Metadata only; blind/family/rights/context gates apply downstream.
"""
import re, unicodedata
from collections import Counter

# auth: none | free-key | paid | partnership
# status: active | disabled
PROVIDERS = [
 {"id":"gdelt_doc","channel":"web_search","auth":"none","status":"active",
  "rights":"GDELT terms, citation, metadata only","rate":"2 queries/cycle, 12s spacing, cooldown on 429",
  "query_types":["known_expression","contrast_city"],"cost_per_query":0},
 {"id":"common_crawl_index","channel":"web_search","auth":"none","status":"active",
  "rights":"Common Crawl terms, index metadata only","rate":"3 queries/cycle, 8s spacing, stop on 5xx",
  "query_types":["known_expression"],"cost_per_query":0},
 {"id":"municipal_ckan","channel":"local_business_ads_open_data","auth":"none","status":"active",
  "rights":"Municipal open data, per-dataset licence checked Mendoza","rate":"4 queries/cycle, 3s spacing",
  "query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"cleared_rss_sitemap","channel":"local_newspapers_university","auth":"none","status":"active",
  "rights":"routes.json rights gate; uncleared = zero requests","rate":"route rate limits in fetch_routes",
  "query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"podcast_transcript_tags","channel":"podcasts_radio","auth":"none","status":"active",
  "rights":"cleared podcast RSS only; transcript URL metadata only","rate":"2 feeds/cycle",
  "query_types":["known_expression"],"cost_per_query":0},
 {"id":"openalex_works","channel":"linguistic_corpora_university","auth":"none","status":"active",
  "rights":"OpenAlex CC0 metadata; works stay owners'","rate":"2 queries/cycle, 3s spacing, cooldown on 429",
  "query_types":["known_expression","unknown_curiosity","contrast_city"],"cost_per_query":0},
 {"id":"internet_archive_search","channel":"movies_tv_books_audio_metadata","auth":"none","status":"active",
  "rights":"IA advancedsearch metadata only; items stay owners', no download","rate":"2 queries/cycle, 3s spacing",
  "query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"wiktionary_api","channel":"linguistic_corpora","auth":"none","status":"active",
  "rights":"Wikimedia API, CC BY-SA titles/metadata only, supporting only","rate":"2 queries/cycle, 2s spacing",
  "query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"apple_podcasts_search","channel":"podcasts_radio","auth":"none","status":"active",
  "rights":"Apple Podcasts search metadata; feed gate before fetch","rate":"2 queries/cycle",
  "query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"crossref_works","channel":"institutional_repositories","auth":"none","status":"active",
  "rights":"Crossref metadata; works owners'","rate":"2 queries/cycle",
  "query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"wikipedia_api","channel":"linguistic_corpora","auth":"none","status":"active",
  "rights":"Wikimedia CC BY-SA metadata supporting only","rate":"2 queries/cycle",
  "query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"podcast_radio_expansion","channel":"podcasts_radio","auth":"none","status":"active",
  "rights":"registered radio/podcast feed candidates staged; cleared-feed transcript tags metadata only",
  "rate":"3 cleared feeds/cycle","query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"local_feeds_staged","channel":"local_business_municipal_school_sports","auth":"none","status":"active",
  "rights":"permitted-feed candidates staged; robots/rights gate before fetch","rate":"candidate staging each cycle",
  "query_types":["unknown_curiosity"],"cost_per_query":0},
 {"id":"reviewer_intake","channel":"community_reviewers","auth":"none","status":"active",
  "rights":"reviewer links/new words, consent-gated attribution, privacy stripped","rate":"queue each cycle",
  "query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"registry_339_sources","channel":"all_registered","auth":"none","status":"active",
  "rights":"per-source robots/rights/blind/family gate; social/corpus credential adapters",
  "rate":"classified each cycle; staged feed candidates","query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 # Credential adapters (v105): real code, activation = secret/permission only.
 {"id":"tavily_search","channel":"web_search","auth":"free-key","status":"adapter_ready_waiting_credential",
  "disabled_reason":"adapter ready; enable with TAVILY_API_KEY secret + 900/mo cap",
  "rights":"storage allowed per help docs","rate":"12/run planned","query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"exa_search","channel":"web_search","auth":"free-key","status":"adapter_ready_waiting_credential",
  "disabled_reason":"adapter ready; EXA_API_KEY","rights":"discover URLs only, inspect source",
  "rate":"planned","query_types":["known_expression"],"cost_per_query":0},
 {"id":"youtube_data_api","channel":"youtube","auth":"free-key","status":"adapter_ready_waiting_credential",
  "disabled_reason":"adapter ready; YOUTUBE_API_KEY; captions only own videos",
  "rights":"YouTube API terms","rate":"100 searches/day quota","query_types":["known_expression"],"cost_per_query":0},
 {"id":"instagram_graph","channel":"social","auth":"partnership","status":"adapter_ready_waiting_credential",
  "disabled_reason":"adapter ready; META_ACCESS_TOKEN+INSTAGRAM_USER_ID","rights":"Meta terms","rate":"quota","query_types":["unknown_curiosity"],"cost_per_query":0},
 {"id":"facebook_graph","channel":"social","auth":"partnership","status":"adapter_ready_waiting_credential",
  "disabled_reason":"adapter ready; META_ACCESS_TOKEN+FACEBOOK_PAGE_ID","rights":"Meta terms","rate":"quota","query_types":["unknown_curiosity"],"cost_per_query":0},
 {"id":"tiktok_api","channel":"social","auth":"partnership","status":"adapter_ready_waiting_credential",
  "disabled_reason":"adapter ready; TIKTOK_ACCESS_TOKEN","rights":"TikTok terms","rate":"quota","query_types":["unknown_curiosity"],"cost_per_query":0},
 {"id":"reddit_api","channel":"community","auth":"free-key","status":"adapter_ready_waiting_credential",
  "disabled_reason":"adapter ready; REDDIT_CLIENT_ID/SECRET/USER_AGENT",
  "rights":"Reddit terms","rate":"n/a","query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"movies_tv_licensed","channel":"movies_tv","auth":"paid","status":"adapter_ready_waiting_credential",
  "disabled_reason":"adapter ready; MOVIES_TV_LICENSED_API_KEY + paid budget approval; IA metadata free proxy",
  "rights":"licence required","rate":"n/a","query_types":["known_expression"],"cost_per_query":None},
 {"id":"open_corpora","channel":"linguistic_corpora","auth":"none","status":"active",
  "rights":"open licence per corpus, aggregate metadata","rate":"bounded queries",
  "query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"institutional_repositories","channel":"university_municipal","auth":"none","status":"active",
  "rights":"repository metadata/open licence checked","rate":"bounded queries",
  "query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"permitted_public_websites","channel":"local_business_ads","auth":"none","status":"active",
  "rights":"robots/TOS + rights gate; metadata only","rate":"route limits",
  "query_types":["known_expression","unknown_curiosity"],"cost_per_query":0},
 {"id":"open_source_asr","channel":"speech_recognition","auth":"none","status":"adapter_ready_waiting_credential",
  "disabled_reason":"adapter ready; ASR_MODEL_PATH+ASR_AUTHORIZED_MEDIA_DIR, authorized media only",
  "rights":"authorized media only","rate":"local compute","query_types":["known_expression"],"cost_per_query":0},
 {"id":"corpora_restricted","channel":"linguistic_corpora","auth":"partnership","status":"adapter_ready_waiting_credential",
  "disabled_reason":"adapter ready; CORPUS_API_KEY + research terms/commercial scope",
  "rights":"corpus terms","rate":"n/a","query_types":["known_expression"],"cost_per_query":None},
]
ACTIVE_IDS = [p["id"] for p in PROVIDERS if p["status"] == "active"]
DISABLED = {p["id"]: p["disabled_reason"] for p in PROVIDERS if p["status"] != "active"}

def registry(health=None, scores=None):
    health, scores = health or {}, scores or {}
    out = []
    for p in PROVIDERS:
        row = dict(p)
        row["health"] = health.get(p["id"], {})
        row["yield"] = scores.get(p["id"], {})
        out.append(row)
    return out

def gap_model(records, observations, selected):
    """What is missing / contradicted / unknown, in plain counts."""
    tiers = Counter(r.get("tier") for r in records or [])
    cities = Counter((r.get("place") or {}).get("city") for r in records or [])
    conflicts = [r["expression"] for r in records or [] if r.get("tier") == "conflicting"]
    staged_families = {(o.get("expression"), o.get("city"), o.get("family"))
                       for o in observations or []}
    return {
        "selected": [{"expression": i["expression"], "city": i["city"],
                      "tier": i.get("tier")} for i in selected or []],
        "missing_dated_natural": len(selected or []),
        "tiers": dict(tiers), "pilot_records": {"Cuenca": cities.get("Cuenca", 0),
                                                "Mendoza": cities.get("Mendoza", 0)},
        "contradictions": conflicts,
        "staged_family_slots": len(staged_families),
        "contrast_cities": {"Cuenca": "Quito/Guayaquil", "Mendoza": "Buenos Aires/Córdoba"},
        "unknown_curiosity": "mine titles/metadata for unseen phrases each cycle",
    }

_STOP = set("de la el los las un una unos unas en y o a del al con por para que es se su sus como más mas "
            "cuenca mendoza ecuador argentina the of and in to for with on".split())
def unknown_phrases(titles, known, limit=20):
    """Curiosity mining: frequent title words never in known expressions.
    Candidates only, never claimed; staged as leads for next queue review."""
    known_words = set()
    for e in known or []:
        known_words.update(re.findall(r"[a-záéíóúñü]+", str(e).casefold()))
    counts = Counter()
    for t in titles or []:
        for w in re.findall(r"[a-záéíóúñü]{4,}", str(t).casefold()):
            if w not in _STOP and w not in known_words:
                counts[w] += 1
    return [{"phrase": w, "title_hits": n, "status": "unknown_lead_not_claimed"}
            for w, n in counts.most_common(limit) if n >= 2]

def metrics(all_stats, accepted, seen_before_families, staged_rows):
    searched = sum(s.get("searched", 0) for s in all_stats or [])
    found = sum(s.get("found", 0) for s in all_stats or [])
    staged = sum(s.get("staged", 0) for s in all_stats or [])
    failures = sum(sum((s.get("errors") or {}).values()) for s in all_stats or [])
    new_families = {(o.get("family")) for o in staged_rows or []} - set(seen_before_families or [])
    useful = int(accepted or 0)
    return {
        "searches_executed": searched, "material_found": found,
        "staged_candidates": staged, "passed_to_digestion": useful,
        "new_independent_sources": len(new_families),
        "previously_unseen_material": staged,
        "provider_failures": failures,
        "automatic_recoveries": sum(1 for s in all_stats or []
                                    if s.get("searched", 0) > 0 and not s.get("errors")),
        "cost_total": 0, "cost_per_useful_discovery": 0 if useful else None,
        "cost_note": "free providers only; null = no useful discovery yet, not zero value",
        "active_providers": ACTIVE_IDS, "disabled_providers": DISABLED,
    }


SPENDING = {"free_sources_budget": 0, "paid_subscriptions_budget": 0,
            "automatic_spending": False,
            "rule": "performance data may recommend later spend; engine never spends"}
def source_expansion(observations, routes, inspected=None, limit=20):
    """Self-expanding source graph: existing sources -> promising new
    source candidates, staged only (never canonical without gate/release).
    Example: radio station -> podcast feed/interviews/guests/local media.
    Relevance/accessibility scored from metadata; inspected remembered."""
    inspected = set(inspected or [])
    edges, candidates = [], {}
    channel_next = {"living-radio-podcast": ["podcast_rss", "interviews", "guests", "local_media"],
                    "newspaper": ["rss", "sitemap", "local_business_ads"],
                    "university-repository": ["institutional_repository", "oral_archive"],
                    "living-video": ["youtube_channel_rss", "interviews"]}
    def add(domain, via, kind, city):
        if not domain or domain in inspected:
            return
        row = candidates.setdefault(domain, {"domain": domain, "via": via,
            "candidate_kinds": [], "city": city, "status": "staged_source_candidate",
            "canonical": False, "relevance": 0, "accessibility": "unknown_metadata_only"})
        if kind not in row["candidate_kinds"]:
            row["candidate_kinds"].append(kind)
        row["relevance"] += 1
        edges.append({"from": via, "to": domain, "kind": kind})
    for o in observations or []:
        url = str(o.get("url") or "")
        domain = re.sub(r"^www\.", "", url.split("/")[2]) if "://" in url else ""
        add(domain, o.get("route") or o.get("family") or "staged", "same_family_more", o.get("city"))
    for r in routes or []:
        url = str(r.get("url") or "")
        domain = re.sub(r"^www\.", "", url.split("/")[2]) if "://" in url else ""
        for kind in channel_next.get(r.get("type") or r.get("kind"), ["rss", "sitemap"]):
            add(domain, r.get("id") or r.get("creator_family") or "route", kind, r.get("city"))
    ranked = sorted(candidates.values(), key=lambda x: -x["relevance"])[:limit]
    return {"candidates": ranked, "edges": edges[:100],
            "inspected_remembered": sorted(inspected)[-100:],
            "spending": SPENDING,
            "strategy": "poor yield -> allocation shifts; channel failure -> cooldown + switch; expansion staged only"}
