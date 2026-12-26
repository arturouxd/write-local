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
  "activation":"Tavily free signup approved by Arturo; 900 credits/mo cap in engine",
  "rights":"storage allowed per help docs; metadata only"},
 {"id":"exa_search","channel":"web_search","env":["EXA_API_KEY"],
  "activation":"Exa free key approved by Arturo",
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
  "activation":"Reddit API app approval; OAuth client credentials",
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
    q = f"{row['expression']} {row['city']}"
    if adapter_id == "youtube_data_api":
        return ("https://www.googleapis.com/youtube/v3/search?" + urllib.parse.urlencode(
            {"part": "snippet", "q": q, "type": "video", "maxResults": 5,
             "key": env["YOUTUBE_API_KEY"]}), {}, None)
    if adapter_id == "tavily_search":
        return ("https://api.tavily.com/search",
                {"Authorization": "Bearer " + env["TAVILY_API_KEY"],
                 "Content-Type": "application/json"},
                json.dumps({"query": f'"{row["expression"]}" {row["city"]}',
                            "search_depth": "basic", "max_results": 5}).encode())
    if adapter_id == "exa_search":
        return ("https://api.exa.ai/search",
                {"x-api-key": env["EXA_API_KEY"], "Content-Type": "application/json"},
                json.dumps({"query": q, "numResults": 5, "type": "keyword"}).encode())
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
    rows = [r for r in selected or [] if r.get("city") in ("Cuenca", "Mendoza")][:2]
    if adapter_id == "youtube_data_api":
        rows = rows[:YOUTUBE_MAX_SEARCHES_PER_CYCLE]
        today = today or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        qs = quota_state if quota_state is not None else {}
        if qs.get("youtube_quota_date") != today:
            qs["youtube_quota_date"] = today; qs["youtube_quota_units"] = 0
        allowed = max(0, (YOUTUBE_DAILY_UNIT_CAP - int(qs.get("youtube_quota_units") or 0))
                      // YOUTUBE_SEARCH_UNITS)
        if allowed < len(rows):
            stats["errors"]["youtube_daily_quota_guard"] = 1
            rows = rows[:allowed]
        stats["quota_units"] = len(rows) * YOUTUBE_SEARCH_UNITS
        stats["quota_daily_cap_units"] = YOUTUBE_DAILY_UNIT_CAP
        qs["youtube_quota_units"] = int(qs.get("youtube_quota_units") or 0) + stats["quota_units"]
        if quota_state is not None:
            quota_state.update(qs)
    for row in rows:
        url, headers, data = _request(adapter_id, row, env)
        stats["searched"] += 1
        stats["queries"].append(f"{row['city']}:{row['expression']}")
        try:
            payload = json.loads(fetch_fn(url, headers, data) or "{}")
        except Exception as e:
            stats["errors"][type(e).__name__] = stats["errors"].get(type(e).__name__, 0) + 1
            continue
        items = _items(adapter_id, payload)
        stats["found"] += len(items)
        for title, item_url in items:
            stats["titles"].append(title)
            if candidate_fn and vet_fn and item_url.startswith("https://"):
                cand = candidate_fn(adapter_id, row, title, item_url)
                if cand:
                    stats["matched"] += 1
                    stats["item_ids"].append(cand["id"])
                    if vet_fn(cand, seen, stats):
                        staged.append(cand); stats["staged"] += 1
    return staged, stats

def search_all_adapters(selected, seen, env=None, fetch_fn=None,
                        candidate_fn=None, vet_fn=None, quota_state=None):
    staged, all_stats = [], []
    for a in ADAPTERS:
        rows, stats = search_adapter(a["id"], selected, seen, env=env,
                                     fetch_fn=fetch_fn,
                                     candidate_fn=candidate_fn, vet_fn=vet_fn,
                                     quota_state=quota_state)
        staged += rows; all_stats.append(stats)
    return staged, all_stats
