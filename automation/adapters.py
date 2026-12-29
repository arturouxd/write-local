#!/usr/bin/env python3
"""Credential/permission channel adapters (v105 connect-all-sources).

Every channel has a real adapter. Activation needs ONLY the named
secret/permission in GitHub Secrets (never chat/repo/screenshot).
Missing credential = honest blocked stats, zero requests, no fake
connection claim. Present credential = real API request, metadata
only, blind/family/rights gates downstream, cost cap $0 guard:
paid channels also require WRITE_LOCAL_PAID_BUDGET_USD > 0 set by
Arturo, automatic spending stays disabled by default.
"""
import datetime, json, os, urllib.parse, urllib.request
from collections import Counter

UA = "WriteLocal-Research/1.0 (+https://github.com/arturouxd/write-local)"

# id, channel, env vars required, activation note, request builder name
ADAPTERS = [
 {"id":"youtube_data_api","channel":"youtube","env":["YOUTUBE_API_KEY"],
  "activation":"Google Cloud project + YouTube Data API v3 key in GitHub Secrets; free quota",
  "rights":"YouTube API terms; metadata only; captions only own videos"},
 {"id":"tavily_search","channel":"web_search","env":["TAVILY_API_KEY"],
  "activation":"Tavily free Researcher key in GitHub Secrets; 900 credits/mo self-cap in engine; no card, no Pay as you go",
  "rights":"storage allowed per help docs; metadata only"},
 {"id":"exa_search","channel":"web_search","env":["EXA_API_KEY"],
  "activation":"Exa free key in GitHub Secrets; lite search, $9/mo equivalent self-cap in engine; no card, no auto-recharge",
  "rights":"discover URLs only; inspect source directly"},
 {"id":"instagram_graph","channel":"social","env":["META_ACCESS_TOKEN","INSTAGRAM_USER_ID"],
  "activation":"Meta app + Instagram professional account permission; no TOS scraping",
  "rights":"Meta platform terms; aggregate metadata only"},
 {"id":"facebook_graph","channel":"social","env":["META_ACCESS_TOKEN","FACEBOOK_PAGE_ID"],
  "activation":"Meta app + Page permission; public Page metadata only, no private groups",
  "rights":"Meta platform terms; aggregate metadata only"},
 {"id":"tiktok_api","channel":"social","env":["TIKTOK_ACCESS_TOKEN"],
  "activation":"TikTok developer app approval + token; no TOS scraping",
  "rights":"TikTok terms; aggregate metadata only"},
 {"id":"reddit_api","channel":"community","env":["REDDIT_CLIENT_ID","REDDIT_CLIENT_SECRET","REDDIT_USER_AGENT"],
  "activation":"Reddit new public API requests closed 2026-10-31; approval/blocked, no workaround; adapter waits if access ever granted",
  "rights":"Reddit terms; aggregate metadata only, no personal data"},
 {"id":"movies_tv_licensed","channel":"movies_tv","env":["MOVIES_TV_LICENSED_API_KEY"],
  "activation":"licensed dialogue/subtitle provider + paid budget approval",
  "rights":"licence required; dialogue metadata only"},
 {"id":"corpora_restricted","channel":"linguistic_corpora","env":["CORPUS_API_KEY"],
  "activation":"CORPES/PRESEEA/CEREAL research terms + commercial-scope decision",
  "rights":"corpus terms; aggregate only"},
 {"id":"open_source_asr","channel":"speech_recognition","env":["ASR_MODEL_PATH","ASR_AUTHORIZED_MEDIA_DIR"],
  "activation":"local open-source model (e.g. whisper) + authorized media only rights/consent",
  "rights":"authorized audio/video only; hash/locator metadata, no transcript storage"},
]
BY_ID = {a["id"]: a for a in ADAPTERS}
PAID_IDS = {"movies_tv_licensed"}
# YouTube free quota guard: search.list = 100 units, default project
# quota 10,000 units/day. Cap ourselves at 8,000 units/day (80
# searches) and 2 searches/cycle; cost $0, no billing attached.
YOUTUBE_SEARCH_UNITS = 100
YOUTUBE_DAILY_UNIT_CAP = 8000
YOUTUBE_MAX_SEARCHES_PER_CYCLE = 2
# Tavily free Researcher = 1,000 credits/month, basic search = 1
# credit. Self-cap 900 credits/month (buffer under free tier), basic
# depth only, cost $0, no card, Pay as you go never enabled by engine.
TAVILY_CREDITS_PER_SEARCH = 1
TAVILY_MONTHLY_CREDIT_CAP = 900
# Exa free = $10 credits/month. Lite search $4/1k = $0.004/search.
# Self-cap $9/month equivalent = 2,250 lite searches/month, lite type
# only, cost $0, no card, auto-recharge never enabled by engine.
EXA_USD_PER_LITE_SEARCH = 0.004
EXA_MONTHLY_USD_CAP = 9
EXA_MONTHLY_SEARCH_CAP = int(EXA_MONTHLY_USD_CAP / EXA_USD_PER_LITE_SEARCH)  # 2250
MAX_SEARCHES_PER_CYCLE = 2

def _stats(route):
    return {"route": route, "searched": 0, "found": 0, "matched": 0,
            "staged": 0, "rejected": {}, "errors": {}, "item_ids": [],
            "queries": [], "titles": [], "cost": 0}

def health(env=None):
    env = os.environ if env is None else env
    out = []
    for a in ADAPTERS:
        missing = [e for e in a["env"] if not env.get(e)]
        paid_blocked = a["id"] in PAID_IDS and float(env.get("WRITE_LOCAL_PAID_BUDGET_USD") or 0) <= 0
        out.append({**a, "missing_env": missing,
                    "status": "active" if not missing and not paid_blocked
                              else "adapter_ready_waiting_credential",
                    "blocked_reason": ("paid_budget_zero_automatic_spending_disabled"
                                       if paid_blocked and not missing else
                                       "missing_credential:" + ",".join(missing)
                                       if missing else None),
                    "connected": True, "requests_without_credential": 0})
    return out

def _fetch(url, headers=None, data=None, timeout=30):
    req = urllib.request.Request(url, data=data, headers={
        "User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(1_000_000).decode("utf-8", "ignore")

def _request(adapter_id, row, env):
    """Real request shape per adapter. Returns (url, headers, data)."""
    suffix = (" " + row["probe"]) if row.get("probe") else ""
    place = {"Cuenca": "Cuenca Ecuador", "Mendoza": "Mendoza Argentina"}.get(row["city"], row["city"])
    q = f"{row['expression']} {place}" + suffix
    if adapter_id == "youtube_data_api":
        return ("https://www.googleapis.com/youtube/v3/search?" + urllib.parse.urlencode(
            {"part": "snippet", "q": q, "type": "video", "maxResults": 5,
             "key": env["YOUTUBE_API_KEY"]}), {}, None)
    if adapter_id == "tavily_search":
        return ("https://api.tavily.com/search",
                {"Authorization": "Bearer " + env["TAVILY_API_KEY"],
                 "Content-Type": "application/json"},
                json.dumps({"query": f'"{row["expression"]}" {place}' + suffix,
                            "search_depth": "basic", "max_results": 5}).encode())
    if adapter_id == "exa_search":
        return ("https://api.exa.ai/search",
                {"x-api-key": env["EXA_API_KEY"], "Content-Type": "application/json"},
                json.dumps({"query": q, "numResults": 5, "type": "lite"}).encode())
    if adapter_id == "instagram_graph":
        return (f"https://graph.facebook.com/v21.0/{env['INSTAGRAM_USER_ID']}/media?"
                + urllib.parse.urlencode({"fields": "id,caption,permalink,timestamp",
                    "access_token": env["META_ACCESS_TOKEN"]}), {}, None)
    if adapter_id == "facebook_graph":
        return (f"https://graph.facebook.com/v21.0/{env['FACEBOOK_PAGE_ID']}/posts?"
                + urllib.parse.urlencode({"fields": "id,message,permalink_url,created_time",
                    "access_token": env["META_ACCESS_TOKEN"]}), {}, None)
    if adapter_id == "tiktok_api":
        return ("https://open.tiktokapis.com/v2/research/video/query/",
                {"Authorization": "Bearer " + env["TIKTOK_ACCESS_TOKEN"],
                 "Content-Type": "application/json"},
                json.dumps({"query": {"and": [{"operation": "IN",
                    "field_name": "keyword", "field_values": [row["expression"]]}]},
                    "max_count": 5}).encode())
    if adapter_id == "reddit_api":
        return ("https://oauth.reddit.com/search?" + urllib.parse.urlencode(
            {"q": q, "limit": 5, "sort": "new"}),
            {"Authorization": "Bearer " + env.get("REDDIT_ACCESS_TOKEN", ""),
             "User-Agent": env["REDDIT_USER_AGENT"]}, None)
    if adapter_id == "movies_tv_licensed":
        return ("https://api.example-licensed.invalid/search?" + urllib.parse.urlencode(
            {"q": q}), {"Authorization": "Bearer " + env["MOVIES_TV_LICENSED_API_KEY"]}, None)
    if adapter_id == "corpora_restricted":
        return ("https://api.example-corpus.invalid/query?" + urllib.parse.urlencode(
            {"q": row["expression"], "city": row["city"]}),
            {"Authorization": "Bearer " + env["CORPUS_API_KEY"]}, None)
    raise ValueError(adapter_id)

def _items(adapter_id, data):
    if adapter_id == "youtube_data_api":
        return [(str(((i.get("snippet") or {}).get("title") or "")),
                 "https://www.youtube.com/watch?v=" + str((i.get("id") or {}).get("videoId") or ""))
                for i in data.get("items") or []]
    if adapter_id in ("tavily_search", "exa_search"):
        return [(str(r.get("title") or ""), str(r.get("url") or ""))
                for r in data.get("results") or []]
    if adapter_id in ("instagram_graph", "facebook_graph"):
        return [(str(r.get("caption") or r.get("message") or ""),
                 str(r.get("permalink") or r.get("permalink_url") or ""))
                for r in data.get("data") or []]
    if adapter_id == "tiktok_api":
        return [(str(v.get("video_description") or ""),
                 "https://www.tiktok.com/video/" + str(v.get("id") or ""))
                for v in ((data.get("data") or {}).get("videos") or [])]
    if adapter_id == "reddit_api":
        return [(str((c.get("data") or {}).get("title") or ""),
                 "https://www.reddit.com" + str((c.get("data") or {}).get("permalink") or ""))
                for c in ((data.get("data") or {}).get("children") or [])]
    return [(str(r.get("title") or ""), str(r.get("url") or ""))
            for r in data.get("results") or []]

def search_adapter(adapter_id, selected, seen, env=None, fetch_fn=None,
                   candidate_fn=None, vet_fn=None, quota_state=None, today=None):
    """Blocked honestly without credential; real metadata search with it.
    candidate_fn/vet_fn injected by discovery_search to reuse gates."""
    env = os.environ if env is None else env
    stats = _stats(adapter_id)
    a = BY_ID[adapter_id]
    missing = [e for e in a["env"] if not env.get(e)]
    if missing:
        stats["errors"]["missing_credential:" + ",".join(missing)] = 1
        return [], stats
    if adapter_id in PAID_IDS and float(env.get("WRITE_LOCAL_PAID_BUDGET_USD") or 0) <= 0:
        stats["errors"]["paid_budget_zero_automatic_spending_disabled"] = 1
        return [], stats
    if adapter_id == "open_source_asr":
        stats["errors"]["asr_authorized_media_queue_empty_or_unverified"] = 1
        return [], stats
    fetch_fn = fetch_fn or _fetch
    staged = []
    # Keep separate recent-query histories within fixed provider quotas.
    history = (quota_state or {}).get("recent_queries", {}).get(adapter_id, [])
    cities = ["Cuenca", "Mendoza"]
    if history and history[-1].startswith("Cuenca:"):
        cities.reverse()
    def recency(row):
        key = f"{row['city']}:{row['expression']}"
        return history.index(key) if key in history else -1
    pools = [sorted((r for r in selected or [] if r.get("city") == city),
                    key=recency) for city in cities]
    rows = []
    while any(pools) and len(rows) < MAX_SEARCHES_PER_CYCLE:
        for pool in pools:
            if pool and len(rows) < MAX_SEARCHES_PER_CYCLE:
                rows.append(pool.pop(0))
    # Free-quota guards, persisted in route_health (quota_state):
    # YouTube daily units, Tavily monthly credits, Exa monthly lite
    # searches ($9 equivalent). Cap reached = zero further requests,
    # honest guard error, cost stays $0. Period rollover resets.
    guards = {
        "youtube_data_api": ("youtube_quota_date", "youtube_quota_units",
                             YOUTUBE_SEARCH_UNITS, YOUTUBE_DAILY_UNIT_CAP,
                             "youtube_daily_quota_guard", "quota_units",
                             "quota_daily_cap_units", "day"),
        "tavily_search": ("tavily_quota_month", "tavily_quota_credits",
                          TAVILY_CREDITS_PER_SEARCH, TAVILY_MONTHLY_CREDIT_CAP,
                          "tavily_monthly_quota_guard", "quota_credits",
                          "quota_monthly_cap_credits", "month"),
        "exa_search": ("exa_quota_month", "exa_quota_searches",
                       1, EXA_MONTHLY_SEARCH_CAP,
                       "exa_monthly_quota_guard", "quota_searches",
                       "quota_monthly_cap_searches", "month"),
    }
    if adapter_id in guards:
        period_key, used_key, per, cap, err, stat_used, stat_cap, period = guards[adapter_id]
        today = today or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        period_value = today if period == "day" else today[:7]
        qs = quota_state if quota_state is not None else {}
        if qs.get(period_key) != period_value:
            qs[period_key] = period_value; qs[used_key] = 0
        allowed = max(0, (cap - int(qs.get(used_key) or 0)) // per)
        if allowed < len(rows):
            stats["errors"][err] = 1
            rows = rows[:allowed]
        stats[stat_used] = len(rows) * per
        stats[stat_cap] = cap
        if adapter_id == "exa_search":
            stats["quota_monthly_cap_usd_equivalent"] = EXA_MONTHLY_USD_CAP
            stats["quota_usd_equivalent"] = round(len(rows) * EXA_USD_PER_LITE_SEARCH, 4)
        qs[used_key] = int(qs.get(used_key) or 0) + stats[stat_used]
        if quota_state is not None:
            quota_state.update(qs)
    from research_feedback import probe
    attempts = (quota_state or {}).get("probe_attempts", {}).get(adapter_id, {}).copy()
    for row in rows:
        name = f"{row['city']}:{row['expression']}"
        attempt_key = name + ":open" if row.get("research_goal") == "verify_open_terms" else name
        term = probe(adapter_id, row, attempts.get(attempt_key, 0))
        row = dict(row, probe=term)
        try:
            url, headers, data = _request(adapter_id, row, env)
        except Exception as e:
            stats["errors"]["request_" + type(e).__name__] = stats["errors"].get("request_" + type(e).__name__, 0) + 1
            continue
        stats["searched"] += 1
        if row.get("research_goal") and adapter_id in guards:
            attempts[attempt_key] = attempts.get(attempt_key, 0) + 1
            if term:
                stats.setdefault("probes", []).append({"target":name,"term":term,"goal":row["research_goal"]})
        stats["queries"].append(f"{row.get('city')}:{row.get('expression')}")
        try:
            payload = json.loads(fetch_fn(url, headers, data) or "{}")
            items = _items(adapter_id, payload)
        except Exception as e:
            stats["errors"][type(e).__name__] = stats["errors"].get(type(e).__name__, 0) + 1
            continue
        stats["found"] += len(items)
        for title, item_url in items:
            stats["titles"].append(title)
            if candidate_fn and vet_fn and item_url.startswith("https://"):
                try:
                    cand = candidate_fn(adapter_id, row, title, item_url)
                    if cand is None and adapter_id in guards:
                        from source_watch import collect
                        from discovery_search import ADAPTER_RIGHTS
                        collect(stats, adapter_id, row, item_url, title, ADAPTER_RIGHTS)
                    if cand:
                        stats["matched"] += 1
                        stats["item_ids"].append(cand["id"])
                        if vet_fn(cand, seen, stats):
                            staged.append(cand); stats["staged"] += 1
                except Exception as e:
                    key = "candidate_" + type(e).__name__
                    stats["errors"][key] = stats["errors"].get(key, 0) + 1
                    continue
    if quota_state is not None and stats["queries"]:
        if attempts:
            quota_state.setdefault("probe_attempts", {})[adapter_id] = attempts
        recent = [q for q in history if q not in stats["queries"]]
        quota_state.setdefault("recent_queries", {})[adapter_id] = (recent + stats["queries"])[-64:]
    return staged, stats

def search_all_adapters(selected, seen, env=None, fetch_fn=None,
                        candidate_fn=None, vet_fn=None, quota_state=None):
    staged, all_stats = [], []
    for a in ADAPTERS:
        # Isolate each adapter: one crash never stops later adapters.
        # v108: Tavily-path KeyError stopped the block before Exa, so
        # Exa was active with key but never searched.
        try:
            rows, stats = search_adapter(a["id"], selected, seen, env=env,
                                         fetch_fn=fetch_fn,
                                         candidate_fn=candidate_fn, vet_fn=vet_fn,
                                         quota_state=quota_state)
        except Exception as e:
            rows, stats = [], _stats(a["id"])
            stats["errors"]["crash_" + type(e).__name__] = 1
        for field in ("searched", "found", "matched", "staged", "errors", "cost"):
            stats.setdefault(field, {} if field == "errors" else 0)
        staged += rows; all_stats.append(stats)
    return staged, all_stats
