#!/usr/bin/env python3
"""YouTube conversation pilot (2026-12-31, Minga plan).

Discovery by location/context/conversation type across public YouTube,
screened per video for (a) Creative Commons licence via videos.list
status.license and (b) third-party AI-training permission via the
official videoTrainability.get endpoint (no key/auth/quota:
developers.google.com/youtube/data/video-trainability).

Hard boundaries: metadata only. No download of audio/video/subtitles,
no captions, no comments retention. Trainability "All" or a CC licence
does NOT by itself authorize content delivery or a commercial
linguistic database, so every record stays learning_eligible=False
until YouTube/creator clarification + Arturo approval. Rights registry
persists in engine state; permission can be withdrawn, so records are
rechecked after 7 days (YouTube notes changes may take up to 7 days to
appear) and a downgrade flips status immediately.
"""
import datetime, json, os, urllib.parse, urllib.request

UA = "WriteLocal-Research/1.0 (+https://github.com/arturouxd/write-local)"
TRAINABILITY_URL = "https://youtube.googleapis.com/youtube/v3/videoTrainability"
SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
# Existing self-caps (adapters.py): 8,000 units/day, cost $0.
SEARCH_UNITS, VIDEOS_UNITS, DAILY_CAP = 100, 1, 8000
MAX_SEARCHES_PER_CYCLE = 10         # mission F: 10 per six-hour cycle
MIN_SEARCH_INTERVAL_HOURS = 6       # hourly scheduler, search batch 6-hourly
PILOT_DAILY_UNIT_SUBCAP = 4000      # 40 searches/day max, leaves shared cap
MAX_RESULTS = 10
RECHECK_DAYS = 7
MAX_RECHECKS_PER_CYCLE = 20

QUERIES = {
    "Cuenca": ["entrevistas callejeras Cuenca Ecuador",
               "podcast Cuenca Ecuador conversación",
               "conversaciones mercado Cuenca Ecuador",
               "streaming local Cuenca Ecuador entrevista",
               "entrevista Cuenca Ecuador calle"],
    "Mendoza": ["entrevistas callejeras Mendoza Argentina",
                "podcast Mendoza Argentina conversación",
                "conversaciones Mendoza Argentina mercado",
                "streaming local Mendoza entrevista",
                "entrevista Mendoza Argentina calle"],
}

def _fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(1_000_000).decode("utf-8", "ignore")

def classify(permitted, license_):
    """Rights status from trainability + licence. Never eligible yet."""
    permitted = [str(p) for p in (permitted or [])]
    if "All" in permitted:
        return "TRAINABLE_ALL_PENDING_DELIVERY"
    if license_ == "creativeCommon":
        return "CC_PENDING_DELIVERY"
    if permitted and permitted != ["None"]:
        return "NAMED_COMPANIES_ONLY"
    if permitted == ["None"]:
        return "NONE"
    return "UNKNOWN"

def check_trainability(video_id, fetch_fn=None):
    """Official endpoint; no key, no quota. Returns permitted list."""
    url = TRAINABILITY_URL + "?" + urllib.parse.urlencode({"id": video_id})
    data = json.loads((fetch_fn or _fetch)(url) or "{}")
    return [str(p) for p in data.get("permitted") or []]

def _quota_ok(state, units, today):
    q = state.setdefault("youtube_quota", {})
    if q.get("date") != today:
        q.update(date=today, units=0, pilot_units=0)
    if q["units"] + units > DAILY_CAP: return False
    if q.get("pilot_units",0) + units > PILOT_DAILY_UNIT_SUBCAP: return False
    q["units"] += units; q["pilot_units"] = q.get("pilot_units",0)+units
    return True

PERMISSION_5 = {"UNKNOWN":"unknown","NONE":"not_permitted",
 "NAMED_COMPANIES_ONLY":"limited_permission",
 "TRAINABLE_ALL_PENDING_DELIVERY":"eligible_for_further_authorization",
 "CC_PENDING_DELIVERY":"eligible_for_further_authorization"}
# fully_authorized only via owner submission / YouTube written approval;
# never set from trainability/CC alone.

def dashboard(state):
    reg = state.get("youtube_rights_registry", {})
    by = {}
    for r in reg.values(): by[r.get("rights_status","UNKNOWN")] = by.get(r.get("rights_status","UNKNOWN"),0)+1
    yt = state.get("youtube_ops", {})
    return {"integration_status": yt.get("status","awaiting_first_live_run"),
      "last_successful_execution": yt.get("last_success_at"),
      "next_search_batch_after": yt.get("next_search_after"),
      "candidates_discovered": len(reg),
      "channels_discovered": len({r.get("channel_id") for r in reg.values() if r.get("channel_id")}),
      "by_rights_status": by,
      "pending_delivery": by.get("TRAINABLE_ALL_PENDING_DELIVERY",0)+by.get("CC_PENDING_DELIVERY",0),
      "authorized_content_received": yt.get("authorized_received",0),
      "content_processed": yt.get("processed",0),
      "observations_qualified": yt.get("qualified",0),
      "learning_eligible": 0,
      "errors": yt.get("last_errors",{}),
      "blocker": "delivery_and_commercial_use_unclarified"}

def run_pilot(state, cursor=0, env=None, fetch_fn=None, today=None):
    """One scheduler cycle. Mutates state registry; returns stats.

    Without YOUTUBE_API_KEY: zero search requests (trainability-only
    rechecks of known videos still run, they need no key)."""
    env = os.environ if env is None else env
    fetch_fn = fetch_fn or _fetch
    today = today or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    registry = state.setdefault("youtube_rights_registry", {})
    stats = {"route": "youtube_pilot", "searched": 0, "found": 0,
             "new_candidates": 0, "trainability_checked": 0,
             "cc": 0, "trainable_all": 0, "named_only": 0, "none": 0,
             "rechecked": 0, "downgraded": 0, "quota_units": 0,
             "learning_eligible": 0, "errors": {}, "queries": [],
             "cost": 0}
    def err(name):
        stats["errors"][name] = stats["errors"].get(name, 0) + 1
    # Recheck stale known videos first (withdrawal protection).
    stale = [v for v, r in registry.items()
             if (r.get("checked_on") or "") <= _days_ago(today, RECHECK_DAYS)]
    for vid in stale[:MAX_RECHECKS_PER_CYCLE]:
        try:
            permitted = check_trainability(vid, fetch_fn)
        except Exception as e:
            err("trainability_" + type(e).__name__); continue
        rec = registry[vid]
        old = rec.get("rights_status")
        rec.update(permitted=permitted, checked_on=today,
                   rights_status=classify(permitted, rec.get("license")))
        stats["rechecked"] += 1; stats["trainability_checked"] += 1
        if old in ("TRAINABLE_ALL_PENDING_DELIVERY", "CC_PENDING_DELIVERY") \
                and rec["rights_status"] not in (old,):
            stats["downgraded"] += 1
    ops = state.setdefault("youtube_ops", {})
    now_iso = ops.get("_now") or (today + "T00:00:00+00:00")
    if ops.get("next_search_after") and now_iso < ops["next_search_after"] and not env.get("_force"):
        stats["skipped_reason"] = "six_hour_batch_gate"
        stats["registry_total"] = len(registry); return stats
    if not env.get("YOUTUBE_API_KEY"):
        err("missing_credential:YOUTUBE_API_KEY")
        ops.update(status="blocked_missing_key", last_errors=stats["errors"])
        return stats
    key = env["YOUTUBE_API_KEY"]
    plan = [(c, QUERIES[c][(cursor+i) % len(QUERIES[c])])
            for i in range(len(QUERIES["Cuenca"])) for c in QUERIES]
    for city, q in plan:
        if stats["searched"] >= MAX_SEARCHES_PER_CYCLE:
            break
        if not _quota_ok(state, SEARCH_UNITS, today):
            err("youtube_daily_quota_guard"); break
        stats["queries"].append(f"{city}:{q}"); stats["searched"] += 1
        stats["quota_units"] += SEARCH_UNITS
        url = SEARCH_URL + "?" + urllib.parse.urlencode(
            {"part": "snippet", "q": q, "type": "video",
             "maxResults": MAX_RESULTS, "key": key,
             "relevanceLanguage": "es",
             "regionCode": "EC" if city == "Cuenca" else "AR"})
        try:
            items = json.loads(fetch_fn(url) or "{}").get("items") or []
        except Exception as e:
            err("search_" + type(e).__name__); continue
        found = []
        for i in items:
            vid = str(((i.get("id") or {}).get("videoId") or ""))
            sn = i.get("snippet") or {}
            if vid:
                found.append((vid, sn))
        stats["found"] += len(found)
        new = [(v, s) for v, s in found if v not in registry]
        licenses = {}
        if new and _quota_ok(state, VIDEOS_UNITS, today):
            stats["quota_units"] += VIDEOS_UNITS
            vurl = VIDEOS_URL + "?" + urllib.parse.urlencode(
                {"part": "status,contentDetails",
                 "id": ",".join(v for v, _ in new), "key": key})
            try:
                for i in json.loads(fetch_fn(vurl) or "{}").get("items") or []:
                    licenses[str(i.get("id"))] = {
                        "license": (i.get("status") or {}).get("license"),
                        "privacy": (i.get("status") or {}).get("privacyStatus"),
                        "duration": (i.get("contentDetails") or {}).get("duration")}
            except Exception as e:
                err("videos_" + type(e).__name__)
        for vid, sn in new:
            meta = licenses.get(vid, {})
            try:
                permitted = check_trainability(vid, fetch_fn)
                stats["trainability_checked"] += 1
            except Exception as e:
                permitted = []; err("trainability_" + type(e).__name__)
            status = classify(permitted, meta.get("license"))
            registry[vid] = {
                "video_id": vid, "city_query": city, "query": q,
                "title": str(sn.get("title") or "")[:200],
                "channel_id": sn.get("channelId"),
                "channel_title": sn.get("channelTitle"),
                "published_at": sn.get("publishedAt"),
                "url": "https://www.youtube.com/watch?v=" + vid,
                "license": meta.get("license"), "privacy": meta.get("privacy"),
                "duration": meta.get("duration"), "permitted": permitted,
                "rights_status": status, "checked_on": today,
                "first_seen": today,
                # Delivery + commercial-database rights unclarified.
                "learning_eligible": False,
                "blocked_reason": "delivery_and_commercial_use_unclarified"}
            stats["new_candidates"] += 1
            if status == "CC_PENDING_DELIVERY": stats["cc"] += 1
            elif status == "TRAINABLE_ALL_PENDING_DELIVERY": stats["trainable_all"] += 1
            elif status == "NAMED_COMPANIES_ONLY": stats["named_only"] += 1
            elif status == "NONE": stats["none"] += 1
    _now = datetime.datetime.fromisoformat(now_iso)
    ops.update(status="discovery_screening_live", last_success_at=now_iso,
      next_search_after=(_now+datetime.timedelta(hours=MIN_SEARCH_INTERVAL_HOURS)).isoformat(),
      last_errors=stats["errors"])
    stats["registry_total"] = len(registry)
    stats["pending_delivery"] = sum(
        1 for r in registry.values()
        if r.get("rights_status") in ("TRAINABLE_ALL_PENDING_DELIVERY",
                                      "CC_PENDING_DELIVERY"))
    return stats

def _days_ago(today, days):
    d = datetime.date.fromisoformat(today) - datetime.timedelta(days=days)
    return d.isoformat()
