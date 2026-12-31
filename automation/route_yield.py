#!/usr/bin/env python3
"""Route yield learning (v103): score free routes by accepted discovery leads,
spend next cycle query budget on best routes, keep exploration floor,
alarm on zero yield. Deterministic, persisted in automation state."""
ROUTES = ["gdelt_doc", "common_crawl_index", "municipal_ckan",
          "podcast_transcript_tags", "openalex_works",
          "internet_archive_search", "wiktionary_api",
          "apple_podcasts_search", "crossref_works", "wikipedia_api"]
BASE_BUDGET = {"gdelt_doc": 2, "common_crawl_index": 3,
               "municipal_ckan": 4, "podcast_transcript_tags": 2,
               "openalex_works": 2, "internet_archive_search": 2,
               "wiktionary_api": 2, "apple_podcasts_search": 2,
               "crossref_works": 2, "wikipedia_api": 2}
ZERO_ALARM_CYCLES = 3
# These providers have separate hard quota guards. Track without reallocating.
FIXED = ("youtube_data_api", "tavily_search", "exa_search")

def score_route(stats):
    searched = max(1, int(stats.get("searched", 0)))
    errors = sum(v for k, v in (stats.get("errors") or {}).items()
                 if k not in ("cooldown_skip", "no_cleared_podcast_rss_route"))
    # Accepted leads measure discovery only. Old callers lack gate counts.
    raw = int(stats.get("accepted", stats.get("staged", 0))) * 3.0 - errors * 2.0
    return round(raw / searched, 4)

def update_scores(state, all_stats, at=None):
    scores = state.setdefault("route_scores", {})
    for st in all_stats or []:
        route = st.get("route")
        if route not in ROUTES and route not in FIXED:
            continue
        if not st.get("searched") and not st.get("staged"):
            continue
        entry = scores.setdefault(route, {"cycles": 0, "searched": 0,
            "found": 0, "matched": 0, "staged": 0, "rejected": 0,
            "errors": 0, "score": 0.0, "zero_streak": 0})
        entry["cycles"] += 1
        for k in ("searched", "found", "matched", "staged"):
            entry[k] += int(st.get(k, 0))
        entry["rejected"] += sum((st.get("rejected") or {}).values())
        entry["errors"] += sum((st.get("errors") or {}).values())
        entry["last_score"] = score_route(st)
        # exponential moving average: recent yield weighs more
        entry["score"] = round(0.6 * entry["score"] + 0.4 * entry["last_score"], 4) \
            if entry["cycles"] > 1 else entry["last_score"]
        accepted = int(st.get("accepted", st.get("staged", 0)))
        entry["accepted"] = entry.get("accepted", 0) + accepted
        entry["zero_streak"] = entry["zero_streak"] + 1 if not accepted else 0
        entry["last_at"] = at
    return scores

def allocate(state, cycle=0):
    """Next-cycle query caps: best scored route +1, worst -1 (floor 1
    exploration for search routes), cooled routes handled separately."""
    scores = state.get("route_scores", {})
    alloc = dict(BASE_BUDGET)
    ranked = sorted(ROUTES, key=lambda r: scores.get(r, {}).get("score", 0.0),
                    reverse=True)
    if scores.get(ranked[0], {}).get("score", 0) > 0:
        best, worst = ranked[0], ranked[-1]
        alloc[best] = alloc[best] + 1
        if worst != best:
            alloc[worst] = max(1, alloc[worst] - 1)
    # B09: a route with >=10 cycles and zero accepted leads stops
    # repeating every cycle; one exploration probe every 10th cycle.
    for r in ROUTES:
        e = scores.get(r, {})
        if e.get("cycles", 0) >= 10 and e.get("accepted", 0) == 0:
            alloc[r] = 1 if cycle % 10 == 0 else 0
    alloc["_order"] = ranked
    state["route_allocation"] = alloc
    state["route_ranking"] = ranked
    return alloc

def zero_yield_alarm(state):
    scores = state.get("route_scores", {})
    active = [r for r in ROUTES + list(FIXED) if scores.get(r, {}).get("cycles", 0) >= ZERO_ALARM_CYCLES]
    alarm = bool(active) and all(scores[r]["zero_streak"] >= ZERO_ALARM_CYCLES
                                 for r in active)
    return {"alarm": alarm, "routes_checked": active,
            "zero_streaks": {r: scores.get(r, {}).get("zero_streak", 0)
                             for r in ROUTES + list(FIXED)}}
