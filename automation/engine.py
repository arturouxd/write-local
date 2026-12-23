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
from fetch_routes import inspect_route, load_routes
from evidence_loop import (city_comparisons, cultural_assessment, cycle_counts,
    gate_observations, load_records, priority_queue, speaker_tracing,
    weekly_delta, weekly_snapshot)
import pipeline_health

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
    accepted_all = []
    log.append({"target": "priority_queue",
                "result": f"selected_{len(queue['selected'])}_of_{queue['pool']}"})
    # Transcript pipeline: only public caption_url fetched; access gaps logged.
    # Queue-selected expressions first; candidates pass the gate before staging.
    seen = seen_keys(state.get('observations', []))
    transcript_targets = (json.loads(Path(a.transcript_targets).read_text())
                          if Path(a.transcript_targets).exists() else [])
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
        try: text = fetch(t["caption_url"])
        except Exception as e:
            log.append({"target": t["id"],
                        "result": "transcript_blocked:" + type(e).__name__}); continue
        obs, reason = inspect_transcript(t, text, seen)
        for o in obs: o["run_id"] = run_id
        accepted, rejected = gate_observations(obs, state["observations"])
        state["observations"].extend(accepted); accepted_all += accepted
        for k, v in rejected.items(): gate_rejected[k] = gate_rejected.get(k, 0) + v
        log.append({"target": t["id"], "result": reason})
    # Direct-fetch routes inspect the queue-selected expressions (v98);
    # every staged candidate passes independence+lineage gate first.
    exprs = queue["selected"]
    seen = seen_keys(state.get('observations', []))
    for route in load_routes():
        try:
            obs, reason = inspect_route(route, exprs, seen)
        except Exception as e:
            log.append({"target": route.get("id", "?"),
                        "result": "route_error:" + type(e).__name__}); continue
        for o in obs: o["run_id"] = run_id
        accepted, rejected = gate_observations(obs, state["observations"])
        state["observations"].extend(accepted); accepted_all += accepted
        for k, v in rejected.items(): gate_rejected[k] = gate_rejected.get(k, 0) + v
        log.append({"target": route["id"], "result": reason})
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
