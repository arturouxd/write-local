#!/usr/bin/env python3
"""Write Local independent automation engine. Stdlib only, no AI, no secrets.

Repo-owned: runs anywhere Python 3.10+ runs (GitHub Actions, Render cron,
any server, a laptop). Staged only: never writes canonical data, never
promotes claims. State is one JSON file; every write is idempotent by
content hash, blocked jobs retry after a date, replay adds no duplicates.

Principle (Arturo, 2026-12-21): Write Local must possess the ability to
operate, learn and evolve independently of the individuals, AI assistants
and development platforms that created it.
"""
import argparse, hashlib, html, json, os, re, sys, urllib.request, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from activity import record
from policy import blind_reserved, classify_context, contains_expression, family_key, norm, seen_keys, vet
from transcript import inspect_transcript
from discovery import plan as discovery_plan
from discovery_search import search_discovery
from seen_ledger import ledger_update, schedule_guard, yield_record
from route_yield import allocate as route_allocate, update_scores, zero_yield_alarm
from providers import gap_model, metrics as discovery_metrics, registry as provider_registry, source_expansion, unknown_phrases
from adapters import health as adapter_health
from source_channels import channel_metrics, connection_map
from discovery_expansion import (asr_status, local_feed_candidates,
    plain_channel_metrics, podcast_radio_candidates, reviewer_intake,
    scan_feed_transcript_tags, source_graph_crawl, unknown_phrase_mining)
from fetch_routes import inspect_route, load_routes
from evidence_loop import (city_comparisons, cultural_assessment, cycle_counts,
    gate_observations, load_records, priority_queue, speaker_tracing,
    weekly_delta, weekly_snapshot)
import pipeline_health
import research_feedback as feedback
import source_watch
import youtube_pilot
import owner_submissions
import speech_context
import listening
import conversation_learning as cl

HERE = Path(__file__).resolve().parent
UA = "WriteLocal-Research/1.0 (+https://github.com/arturouxd/write-local)"

def now():
    return datetime.now(timezone.utc).isoformat()

def load(p, default):
    try: return json.loads(Path(p).read_text())
    except FileNotFoundError: return default
    except Exception: return default

def load_state(p):
    """State is never silently reset: a truncated/corrupt state file must
    not overwrite the last good state. Missing file = fresh state;
    corrupt file = raise, leaving the file untouched for recovery."""
    p = Path(p)
    if not p.exists(): return {"schema_version":1,"jobs": {}, "observations": [], "runs": []}
    data = json.loads(p.read_text())  # raises on truncated/corrupt JSON
    validate_state(data)
    return data

STATE_SCHEMA_VERSION=1
def validate_state(data):
    if not isinstance(data,dict) or not data: raise ValueError("state file malformed: refusing to overwrite")
    if data.get("schema_version") not in (None,STATE_SCHEMA_VERSION): raise ValueError("state schema version unsupported")
    if not isinstance(data.get("jobs"),dict) or not isinstance(data.get("observations"),list) or not isinstance(data.get("runs"),list): raise ValueError("state partial: mandatory jobs/observations/runs missing")
    if any(not isinstance(x,dict) for x in data["observations"]+data["runs"]): raise ValueError("state records malformed")
    data["schema_version"]=STATE_SCHEMA_VERSION
    return data

def save(p, data):
    """Atomic save: write temp in same dir, fsync, validate round-trip,
    keep .bak of previous good state, then replace."""
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    validate_state(data)
    text = json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True)
    json.loads(text)  # validate before touching disk state
    tmp = p.with_suffix(p.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
    os.chmod(tmp, 0o600)
    if p.exists():
        try:
            json.loads(p.read_text())
            bak = p.with_suffix(p.suffix + ".bak")
            bak.write_bytes(p.read_bytes()); os.chmod(bak, 0o600)
        except Exception:
            pass  # previous state already corrupt; do not block recovery save
    tmp.replace(p)

def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(2_000_000).decode("utf-8", "ignore")

def text_blocks(page):
    page = re.sub(r"(?is)<(script|style|nav|footer)[^>]*>.*?</\1>", " ", page)
    blocks = re.split(r"(?i)</(p|li|h[1-6]|div|article|section)>", page)
    out = []
    for b in blocks:
        t = html.unescape(re.sub(r"<[^>]+>", " ", b))
        t = " ".join(t.split())
        if 20 <= len(t) <= 2000: out.append(t)
    return out

def run_cycle(targets, state, fetch_fn=fetch, max_targets=4):
    run_id = uuid.uuid4().hex[:8]
    seen = seen_keys(state.get("observations", []))
    pending, log = [], []
    for t in targets:
        job = state.setdefault("jobs", {}).get(t["id"], {})
        if job.get("status") == "done": continue
        if job.get("retry_after") and job["retry_after"] > now(): continue
        pending.append(t)
    for t in pending[:max_targets]:
        cand = dict(t)
        ok, reason = vet(cand, seen)
        fam = family_key(t.get("creator_family", ""), t.get("url", ""))
        if not ok:
            log.append({"target": t["id"], "result": reason}); continue
        try:
            page = fetch_fn(t["url"])
        except Exception as e:  # blocked: retry in 24h, never crash cycle
            state["jobs"][t["id"]] = {"status": "blocked", "error": type(e).__name__,
                "retry_after": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()}
            log.append({"target": t["id"], "result": "blocked_retry_24h"}); continue
        hits = 0; natural_hits = 0; candidates = []
        for i, block in enumerate(text_blocks(page)):
            if not contains_expression(block, t["expression"]): continue
            ctx = classify_context(block, t["expression"])
            oid = hashlib.sha256(f"{t['id']}|{i}|{norm(block)[:200]}".encode()).hexdigest()[:16]
            candidates.append({
                "id": oid, "run_id": run_id, "expression": t["expression"],
                "city": t["city"], "country": t.get("country"), "family": fam,
                "creator_family": t.get("creator_family"), "url": t["url"],
                "locator": f"block:{i}", "context": ctx,
                "status": "context_needed", "production_use": False,
                "rights": "aggregate-only", "split": "research",
                "rights_decision": t.get("rights_decision"),
                "observed_at": now(),
                "excerpt_hash": hashlib.sha256(norm(block).encode()).hexdigest()[:16]})
        accepted, rejected = gate_observations(candidates, state["observations"])
        state["observations"].extend(accepted)
        state.setdefault("_gate_rejected", []).append(dict(rejected))
        hits = len(accepted)
        natural_hits = sum(1 for o in accepted
                           if o["context"] == "possible_natural_use_needs_review")
        state["jobs"][t["id"]] = {"status": "done", "hits": hits, "at": now()}
        if natural_hits: seen.add((norm(t["expression"]), norm(t["city"]), fam))
        log.append({"target": t["id"], "result": f"done_hits_{hits}"})
    state.setdefault("runs", []).append({"run_id": run_id, "at": now(), "log": log,
        "promotions": 0, "production_use": False})
    return run_id, log

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", default=str(HERE / "targets.json"))
    ap.add_argument("--state", default=str(HERE / "state" / "state.json"))
    ap.add_argument("--max-targets", type=int, default=4)
    ap.add_argument("--transcript-targets", default=str(HERE / "transcript-targets.json"))
    a = ap.parse_args()
    targets = json.loads(Path(a.targets).read_text()) if Path(a.targets).exists() else []
    state = load_state(a.state)
    # v102 schedule hardening: two cron entries raise the chance a slot
    # fires (GitHub drops hourly slots); duplicate scheduled runs inside
    # the min interval skip, and a >2h gap is recorded as an alarm.
    guard = schedule_guard(state, os.getenv("GITHUB_EVENT_NAME"))
    state.setdefault("evidence_loop", {})["schedule_guard"] = guard
    if guard["skip"]:
        state.setdefault("runs", []).append(
            {"run_id": uuid.uuid4().hex[:8], "at": now(),
             "log": [{"target": "schedule_guard",
                      "result": "skipped_duplicate_scheduled_run"}],
             "promotions": 0, "production_use": False,
             "scheduled": True,
             "workflow_run_id": os.getenv("GITHUB_RUN_ID")})
        save(a.state, state)
        print(json.dumps({"skipped": True, "schedule_guard": guard,
                          "promotions": 0, "production_use": False},
                         ensure_ascii=False))
        return
    before = len(state["observations"])
    records = load_records()
    # v98: research priority queue chooses this cycle's inspected targets.
    loop = state.setdefault("evidence_loop", {})
    queue = priority_queue(records, state["observations"],
                           cursor=loop.get("queue_cursor", 0), limit=24)
    loop["queue_cursor"] = queue["next_cursor"]
    loop["selected_targets"] = queue["selected"]
    loop["next_targets"] = queue["next_selected"]
    selected_keys = {(norm(i["expression"]), norm(i["city"]))
                     for i in queue["selected"]}
    run_id, log = run_cycle(targets, state, max_targets=a.max_targets)
    gate_rejected = {}
    for part in state.pop("_gate_rejected", []):
        for k, v in part.items(): gate_rejected[k] = gate_rejected.get(k, 0) + v
    accepted_all = list(state["observations"][before:])
    log.append({"target": "priority_queue",
                "result": f"selected_{len(queue['selected'])}_of_{queue['pool']}"})
    # Transcript pipeline: only public caption_url fetched; access gaps logged.
    # Queue-selected expressions first; candidates pass the gate before staging.
    seen = seen_keys(state.get('observations', []))
    transcript_targets = (json.loads(Path(a.transcript_targets).read_text())
                          if Path(a.transcript_targets).exists() else [])
    # Re-evaluate saved observations before searching so revoked permissions
    # and changed conflict decisions cannot steer even one extra cycle.
    prior_targets = transcript_targets + listening.conversation_targets(
        records, state["observations"][:before])
    prior, _ = feedback.assess(state["observations"][:before], prior_targets, records, run_id)
    listening_report, listening_goals = {"status":"offline"}, {}
    comparisons_active = {}
    comparison_report = {"status": "offline", "matched_documents": 0, "occurrences": 0, "production_use": False}
    conversation_targets = []
    if os.getenv("WRITE_LOCAL_DISABLE_DISCOVERY") != "1":
        listening_before = len(state["observations"])
        listening_report, listening_goals = listening.cycle(
            state, records, run_id, read=listening.download)
        conversation_targets = listening_report.pop("conversation_targets", [])
        # Conversation observations are saved research evidence: count
        # them in this cycle and let assess() judge them below.
        accepted_all += state["observations"][listening_before:]
        for uid, status in sorted(
                listening_report.get("conversation_status", {}).items()):
            log.append({"target": uid, "result": "conversation_" + status})
        comparisons_active, comparison_report = speech_context.refresh(state, run_id)
    loop["listening"] = listening_report
    loop["speech_context"] = comparison_report
    transcript_targets.sort(key=lambda t: (norm(t.get("expression")),
                                           norm(t.get("city"))) not in selected_keys)
    for t in transcript_targets:
        _ok, _why = vet(dict(t, url=t.get("caption_url") or t.get("url", "")), set())
        if not _ok:
            gap = "" if t.get("caption_url") else ":transcript_access_gap"
            log.append({"target": t["id"], "result": "restricted:" + _why + gap}); continue
        if not t.get("caption_url"):
            log.append({"target": t["id"], "result": "transcript_access_gap:"
                        + str(t.get("access", "no_caption_url"))}); continue
        if not feedback.authorize(t):
            log.append({"target": t["id"], "result": "restricted:transcript_permission_required"})
            continue
        try: text = fetch(t["caption_url"])
        except Exception as e:
            log.append({"target": t["id"],
                        "result": "transcript_blocked:" + type(e).__name__}); continue
        obs, reason = inspect_transcript(t, text, seen)
        feedback.annotate(t, obs)
        for o in obs: o["run_id"] = run_id
        accepted, rejected = gate_observations(obs, state["observations"])
        state["observations"].extend(accepted); accepted_all += accepted
        for k, v in rejected.items(): gate_rejected[k] = gate_rejected.get(k, 0) + v
        log.append({"target": t["id"], "result": reason})
    # Direct-fetch routes inspect the queue-selected expressions (v98);
    # every staged candidate passes independence+lineage gate first.
    exprs = queue["selected"]
    seen = seen_keys(state.get('observations', []))
    route_yield = {}
    feed_titles = []
    for route in sorted(load_routes(), key=lambda r: not vet(r, set())[0]):
        route_stats = {}
        try:
            obs, reason = inspect_route(route, exprs, seen,
                                        stats=route_stats)
        except Exception as e:
            log.append({"target": route.get("id", "?"),
                        "result": "route_error:" + type(e).__name__}); continue
        for o in obs: o["run_id"] = run_id
        accepted, rejected = gate_observations(obs, state["observations"])
        state["observations"].extend(accepted); accepted_all += accepted
        for k, v in rejected.items(): gate_rejected[k] = gate_rejected.get(k, 0) + v
        log.append({"target": route["id"], "result": reason})
        feed_titles += route_stats.get("titles", [])
        if route_stats.get("item_ids") is not None:
            route_yield[route["id"]] = ledger_update(
                state, route["id"], route_stats["item_ids"])
    # v102 executed discovery: GDELT DOC + Common Crawl index search the
    # queue-selected Cuenca/Mendoza expressions for real. Metadata only,
    # gate before staging, failures recorded in stats, never fatal.
    seen = seen_keys(state.get('observations', []))
    cursor = loop.get("discovery_cursor", 0)
    try:
        if os.getenv("WRITE_LOCAL_DISABLE_DISCOVERY") == "1":
            raise RuntimeError("discovery_disabled_by_env")
        route_health = state.setdefault("route_health", {})
        allocation = route_allocate(state, cycle=cursor)
        # Curiosity: queued findings from prior cycles execute now, even if
        # expression was not queue-selected this cycle.
        queued = [q for q in state.get("research_queue", []) if q.get("status") == "queued"]
        if queued:
            # Follow-ups dispatch only in a later cycle, at most four
            # tasks, inside the same provider allocation the main
            # discovery pass then shares (searched counts decrement it).
            def _search(city, expression, action):
                obs_q, stats_q = search_discovery(
                    [dict(city=city, expression=expression, research_goal=action)],
                    seen_keys(state.get("observations", [])),
                    cursor=cursor, route_health=route_health,
                    allocation=allocation, routes=load_routes())
                acc_q, _rej = gate_observations(obs_q, state["observations"])
                state["observations"].extend(acc_q)
                attempted = responses = results = 0
                for st in stats_q:
                    searched = int(st.get("searched", 0) or 0)
                    attempted += searched
                    if searched and not st.get("errors"):
                        responses += searched
                    results += int(st.get("found", 0) or 0)
                    route = st.get("route")
                    if route in allocation and isinstance(
                            allocation[route], int):
                        allocation[route] = max(
                            0, allocation[route] - searched)
                if attempted and not responses:
                    # Every provider attempt failed: stay queued with
                    # cooldown instead of counting as executed.
                    raise OSError("provider_failure_no_successful_response")
                return dict(attempted=attempted, responses=responses,
                            results=results)
            quota = sum(v for v in allocation.values()
                        if isinstance(v, int))
            cl.curiosity_execute(state, run_id, _search, quota=quota)
        guided = source_watch.steer_unresolved(feedback.steer(exprs, prior), state)
        guided = listening.steer(guided, listening_goals)
        guided = speech_context.steer(guided, comparisons_active)
        # Use existing discovery slots when no feed is delivering episodes.
        if not listening_report.get("new_episodes"):
            guided = listening.prioritize_open(guided)
        disc_obs, disc_stats = search_discovery(
            guided, seen,
            cursor=cursor, route_health=route_health,
            allocation=allocation, routes=load_routes())
    except Exception as e:
        disc_obs, disc_stats = [], [{"route": "discovery_search",
            "searched": 0, "found": 0, "matched": 0, "staged": 0,
            "rejected": {}, "errors": {"crash_" + type(e).__name__: 1},
            "item_ids": [], "queries": []}]
    loop["discovery_cursor"] = cursor + 1
    for o in disc_obs: o["run_id"] = run_id
    families_before = {o.get("family") for o in state["observations"]}
    accepted, rejected = gate_observations(disc_obs, state["observations"])
    state["observations"].extend(accepted); accepted_all += accepted
    for k, v in rejected.items(): gate_rejected[k] = gate_rejected.get(k, 0) + v
    try:
        loop["source_watch"] = source_watch.update(state, disc_stats, run_id)
    except Exception as exc:
        # Secondary queue failure must not discard the main discovery cycle.
        loop["source_watch"] = {"error":type(exc).__name__, "production_use":False}
        log.append({"target":"source_watch","result":"source_watch_error:"+type(exc).__name__})
    finally:
        for stat in disc_stats:
            stat.pop("_links", None)
    discovery_yield = {}
    for st in disc_stats:
        discovery_yield[st["route"]] = ledger_update(
            state, st["route"], st.get("item_ids", []))
        log.append({"target": st["route"],
                    "result": (f"discovery_searched_{st['searched']}"
                               f"_found_{st['found']}_matched_{st['matched']}"
                               f"_staged_{st['staged']}"
                               f"_errors_{sum(st['errors'].values())}")})
    # v106 discovery expansion: podcast/radio + local feeds staged,
    # cleared-feed transcript tags scanned, curiosity mining, graph
    # crawl, reviewer intake, ASR status, plain channel metrics.
    routes_all = load_routes()
    pod_cands = podcast_radio_candidates()
    local_cands = local_feed_candidates(routes=routes_all)
    seen = seen_keys(state.get('observations', []))
    try:
        if os.getenv("WRITE_LOCAL_DISABLE_DISCOVERY") == "1":
            raise RuntimeError("discovery_disabled_by_env")
        pod_obs, pod_stats, pod_graph = scan_feed_transcript_tags(
            routes_all, exprs, seen)
    except Exception as e:
        pod_obs, pod_graph = [], {"edges": [], "guests": {}}
        pod_stats = {"route": "podcast_radio_transcript_tags", "searched": 0,
                     "found": 0, "matched": 0, "staged": 0, "rejected": {},
                     "errors": {"crash_" + type(e).__name__: 1},
                     "item_ids": [], "queries": [], "titles": []}
    for o in pod_obs: o["run_id"] = run_id
    pod_accepted, pod_rejected = gate_observations(pod_obs, state["observations"])
    state["observations"].extend(pod_accepted); accepted_all += pod_accepted
    for k, v in pod_rejected.items(): gate_rejected[k] = gate_rejected.get(k, 0) + v
    disc_stats = disc_stats + [pod_stats]
    titles = [t for st in disc_stats for t in st.get("titles", [])] + feed_titles
    intake_file = HERE / "reviewer-intake.json"
    submissions = list(state.get("reviewer_submissions", []))
    if intake_file.exists():
        try: submissions += json.loads(intake_file.read_text()) or []
        except Exception: pass
    # v114 marked whole domains inspected on title hits. Retain that
    # legacy list for audit, but never suppress sources on its authority.
    inspected = state.get("directly_inspected_domains", [])
    expansion = {
        "podcast_radio": {k: v for k, v in pod_cands.items() if k != "candidates"},
        "podcast_radio_candidates": pod_cands["candidates"][:60],
        "local_feeds": {k: v for k, v in local_cands.items() if k != "candidates"},
        "local_feed_candidates": local_cands["candidates"][:60],
        "transcript_tag_scan": {k: v for k, v in pod_stats.items()
                                if k not in ("item_ids", "titles")},
        "guests": pod_graph.get("guests", {}),
        "unknown_phrase_leads": unknown_phrase_mining(
            titles, [r["expression"] for r in records]),
        "source_graph": source_graph_crawl(
            pod_cands, local_cands, feed_edges=pod_graph.get("edges", []),
            inspected=inspected),
        "reviewer_intake": reviewer_intake(
            submissions, [r["expression"] for r in records]),
        "asr": asr_status(),
        "plain_channel_metrics": plain_channel_metrics(disc_stats, adapter_health()),
    }
    loop["discovery_expansion"] = expansion
    log.append({"target": "discovery_expansion",
                "result": (f"podcast_candidates_{pod_cands['candidate_count']}"
                           f"_local_candidates_{local_cands['candidate_count']}"
                           f"_transcript_tags_{pod_stats.get('transcript_tags_found', 0)}"
                           f"_unknown_leads_{len(expansion['unknown_phrase_leads'])}"
                           f"_reviewer_queued_{expansion['reviewer_intake']['queued']}")})
    loop["discovery_engine"] = {
        "providers": provider_registry(state.get("route_health", {}),
                                       state.get("route_scores", {})),
        "gap_model": gap_model(records, state["observations"], exprs),
        "unknown_leads": unknown_phrases(titles, [r["expression"] for r in records]),
        "source_expansion": source_expansion(state["observations"], load_routes(),
            inspected=inspected),
        "metrics": discovery_metrics(disc_stats, len(accepted) + len(pod_accepted),
            families_before, accepted + pod_accepted),
        "adapter_health": adapter_health(),
        "registry_connection": {k: v for k, v in connection_map().items() if k != "rows"},
        "channel_metrics": channel_metrics(disc_stats, adapter_health())}
    from collections import Counter
    by_route = Counter(o.get("route") for o in accepted + pod_accepted)
    for st in disc_stats:
        st["accepted"] = by_route[st["route"]]
    rejected.update(pod_rejected)
    loop["discovery"] = {"at": now(), "stats": [{k: v for k, v in st.items()
                                    if k not in ("item_ids", "titles")}
                                   for st in disc_stats],
                         "yield": discovery_yield,
                         "accepted": len(accepted) + len(pod_accepted),
                         "rejected_by_reason": dict(rejected)}
    loop["route_yield"] = route_yield
    # v103 yield learning: score routes, allocate next cycle, alarm zero.
    update_scores(state, disc_stats, at=now())
    loop["route_scores"] = state.get("route_scores", {})
    loop["route_allocation_next"] = route_allocate(state, cycle=cursor + 1)
    loop["route_health"] = state.get("route_health", {})
    # YouTube pilot: conversation discovery + CC/trainability rights
    # screening into persistent registry. Metadata only, never eligible
    # for learning until delivery/commercial rights clarified.
    try:
        if os.getenv("WRITE_LOCAL_DISABLE_DISCOVERY") == "1":
            raise RuntimeError("discovery_disabled_by_env")
        state.setdefault("youtube_ops", {})["_now"] = now()
        loop["youtube_pilot"] = youtube_pilot.run_pilot(state, cursor=cursor)
        # YT08: connect local ASR (listening.transcribe) to owner audio;
        # honest waiting_asr when no local model is configured.
        def _owner_asr(path):
            if not Path(os.environ.get("ASR_MODEL_PATH", "")).is_file():
                raise FileNotFoundError("asr_model_not_configured")
            cues = listening.transcribe(Path(path).read_bytes())
            return "\n".join(t for _, t in cues)
        _entries, _private = owner_submissions.load_manifest()
        loop["owner_submissions"] = owner_submissions.ingest(
            state, _entries, now()[:10], transcribe_fn=_owner_asr,
            private=_private)
        loop["youtube_dashboard"] = youtube_pilot.dashboard(state)
    except Exception as e:
        loop["youtube_pilot"] = {"route": "youtube_pilot", "searched": 0,
            "errors": {"crash_" + type(e).__name__: 1}, "cost": 0}
    counts_yt = loop["youtube_pilot"]
    log.append({"target": "youtube_pilot",
                "result": (f"youtube_searched_{counts_yt.get('searched',0)}"
                           f"_new_{counts_yt.get('new_candidates',0)}"
                           f"_pending_delivery_{counts_yt.get('pending_delivery',0)}"
                           f"_eligible_0")})
    loop["zero_yield"] = zero_yield_alarm(state)
    # Connected audit skills run on real canonical+staged data each cycle.
    comparisons = city_comparisons(records, state["observations"])
    tracing = speaker_tracing(state["observations"])
    cultural = cultural_assessment(state["observations"])
    snapshots = loop.setdefault("weekly_snapshots", [])
    snapshots.append(weekly_snapshot(records, state["observations"], comparisons))
    loop["weekly_snapshots"] = snapshots[-60:]
    delta = weekly_delta(loop["weekly_snapshots"])
    counts = cycle_counts(log, accepted_all, gate_rejected, before,
                          len(state["observations"]))
    learning, backlog = feedback.assess(
        state["observations"], transcript_targets + conversation_targets, records, run_id)
    loop["learning"] = learning
    loop["assessment_trace"] = cl.record_assessment(
        state, learning, run_id, state["observations"])
    cl.curiosity_enqueue(state, cl.findings_from([], learning.get("decisions", [])), run_id)
    loop["conversation_dashboard"] = cl.dashboard_counters(state, records)
    counts["conversation_dashboard"] = loop["conversation_dashboard"]
    counts["listening"] = listening_report
    counts["speech_context"] = comparison_report
    counts["source_watch"] = loop["source_watch"]
    counts["context_queries"] = sum(len(st.get("probes", [])) for st in disc_stats)
    counts["direct_inspections_total"] = learning["direct_inspections"]
    counts["research_candidates_total"] = learning["research_candidates"]
    counts["linked_leads_total"] = learning["linked_leads"]
    counts["authorized_targets"] = learning["authorized_targets"]
    counts["conversation_sources"] = listening_report.get("conversation_sources", 0)
    counts["conversation_enabled"] = listening_report.get("conversation_enabled", 0)
    counts["conversation_items"] = listening_report.get("conversation_items", 0)
    counts["conversation_observations"] = listening_report.get(
        "conversation_observations", 0)
    loop["review_backlog"] = backlog
    counts["pending_direct_review"] = backlog["needs_direct_review"]
    counts["passed_precheck"] = backlog["passed_precheck"]
    counts["discovery_searched"] = sum(st["searched"] for st in disc_stats)
    counts["discovery_found"] = sum(st["found"] for st in disc_stats)
    counts["discovery_matched"] = sum(st["matched"] for st in disc_stats)
    counts["discovery_staged"] = sum(st["staged"] for st in disc_stats)
    counts["discovery_accepted"] = loop["discovery"]["accepted"]
    dm = loop["discovery_engine"]["metrics"]
    counts["discovery_new_sources"] = dm["new_independent_sources"]
    counts["discovery_failures"] = dm["provider_failures"]
    counts["discovery_recoveries"] = dm["automatic_recoveries"]
    counts["discovery_cost_per_useful"] = dm["cost_per_useful_discovery"]
    counts["expansion_podcast_candidates"] = pod_cands["candidate_count"]
    counts["expansion_local_candidates"] = local_cands["candidate_count"]
    counts["expansion_transcript_tags"] = pod_stats.get("transcript_tags_found", 0)
    counts["expansion_unknown_leads"] = len(expansion["unknown_phrase_leads"])
    counts["expansion_reviewer_queued"] = expansion["reviewer_intake"]["queued"]
    counts["expansion_graph_nodes"] = expansion["source_graph"]["node_count"]
    counts["route_unique"] = sum(v["unique"] for v in route_yield.values())
    counts["route_new"] = sum(v["new"] for v in route_yield.values())
    counts["route_repeat"] = sum(v["repeat"] for v in route_yield.values())
    counts["schedule_gap_hours"] = guard["gap_hours"]
    counts["schedule_gap_alarm"] = guard["gap_alarm"]
    yld = yield_record(state, now(), counts["new_observations"],
                       counts["candidates"], counts["discovery_staged"])
    counts["yield_alarm"] = yld["alarm"] or loop["zero_yield"]["alarm"]
    loop["yield"] = yld
    loop.update({"city_comparisons": comparisons, "speaker_tracing": tracing,
                 "cultural_assessment": cultural, "weekly_delta": delta,
                 "last_cycle_counts": counts, "last_run_id": run_id})
    if state.get("runs"):
        state["runs"][-1]["log"] = log
        state["runs"][-1]["evidence_loop"] = {
            "selected": [f"{i['city']}/{i['expression']}" for i in queue["selected"]],
            "counts": counts, "weekly_delta_status": delta["status"],
            "speaker_tracing": tracing, "cultural_assessed": cultural["assessed"],
            "matched_expressions": comparisons["matched_expressions"]}
    # v100 whole-pipeline health gate: earliest RED blocks downstream
    # progress counting; snapshot history persists in automation-state.
    health = pipeline_health.evaluate(
        pipeline_health.snapshot(state=state))
    history = state.setdefault("pipeline_health_history", [])
    history.append(pipeline_health.history_entry(health))
    state["pipeline_health_history"] = history[-200:]
    loop["pipeline_health"] = {
        "level": health["level"], "earliest_red": health["earliest_red"],
        "canary_ok": health["canary_ok"],
        "stages": {s["name"]: s["status"] for s in health["snapshot"]["stages"]},
        "registered": health["snapshot"]["registered"],
        "staged": health["snapshot"]["staged"],
        "accepted_this_week": health["snapshot"]["accepted_this_week"]}
    record(state["runs"][-1], before, len(state["observations"]),
           counts=counts, delta=delta, health=health)
    save(a.state, state)
    print(json.dumps({"run_id": run_id, "log": log, "counts": counts,
                      "weekly_delta": delta, "promotions": 0,
                      "production_use": False}, ensure_ascii=False))

if __name__ == "__main__":
    main()
