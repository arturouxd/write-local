#!/usr/bin/env python3
"""Whole-pipeline health gate (Arturo big-picture rule, 2026-12-23).

If work is at step N, steps 1..N-1 must be working, connected, running,
flowing and making sense. Downstream progress is NOT counted while any
earlier stage is RED. Tests passing is not movement: movement is a new
source/observation accepted, integrated, and changing a tier/dashboard
number with zero duplicates (the canary).

Reads canonical data + automation state + integration ledger. Never writes
canonical data. Exit: 0 GREEN, 1 YELLOW, 2 RED.
"""
import argparse, json, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
THRESHOLDS = {
    "headline_frozen_yellow_days": 3, "headline_frozen_red_days": 7,
    "conversion_red_pct": 1.0, "conversion_yellow_pct": 5.0,
    "cleared_routes_red_pct": 25.0, "cleared_routes_yellow_pct": 50.0,
    "benchmark_pure_holdout_needed": 20, "canary_window_days": 7,
}

def parse_dt(v):
    if not v: return None
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        try: return datetime.strptime(str(v)[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError: return None

def age_days(now, v):
    d = parse_dt(v)
    return None if d is None else max(0.0, (now - d).total_seconds() / 86400)

def pct(out, inp):
    return None if not inp else round(100.0 * out / inp, 2)

def load_json(path, default=None):
    try: return json.loads(Path(path).read_text())
    except Exception: return default

def stage(name, inp, out, last, reason, evidence):
    return {"name": name, "input": inp, "output": out,
            "conversion_pct": pct(out, inp), "last_movement": last,
            "stuck_reason": reason, "evidence": evidence}

def canary_from_ledger(ledger, now):
    """7-day end-to-end canary from accepted integration batches only."""
    c = {"window_days": 7, "new_source_accepted": 0, "observation_integrated": 0,
         "tier_or_dashboard_delta": 0, "duplicates": 0, "batches": 0}
    for b in (ledger or {}).get("batches", []):
        days = age_days(now, b.get("date"))
        if days is None or days > 7: continue
        c["batches"] += 1
        c["new_source_accepted"] += int(b.get("new_sources_accepted", 0))
        c["observation_integrated"] += int(b.get("observations_integrated", 0))
        c["tier_or_dashboard_delta"] += int(b.get("tier_or_dashboard_delta", 0))
        c["duplicates"] += int(b.get("duplicates", 0))
    c["ok"] = (c["new_source_accepted"] >= 1 and c["observation_integrated"] >= 1
               and c["tier_or_dashboard_delta"] >= 1 and c["duplicates"] == 0)
    return c

def accepted_this_week(ledger, now):
    total = 0
    for b in (ledger or {}).get("batches", []):
        days = age_days(now, b.get("date"))
        if days is not None and days <= 7:
            total += int(b.get("new_sources_accepted", 0)) + int(b.get("observations_integrated", 0))
    return total

def snapshot(repo=REPO, now=None, state=None):
    now = now or datetime.now(timezone.utc)
    repo = Path(repo)
    sources = load_json(repo / "data/sources-registry.json", {}).get("sources", [])
    queue = load_json(repo / "data/candidate-queue.json", {}).get("candidates", [])
    conf = load_json(repo / "data/confidence.json", {})
    tiers = conf.get("tier_counts", {})
    routes = load_json(repo / "automation/routes.json", [])
    targets = load_json(repo / "automation/transcript-targets.json", [])
    bench = load_json(repo / "data/benchmark-pack.json", {})
    ledger = load_json(repo / "data/integration-ledger.json", {"batches": []})
    checked = sum(1 for s in sources if s.get("evidence_state") == "checked")
    pending = len(sources) - checked
    transcript_basis = sum(1 for s in sources if s.get("inspection_basis") == "transcript")
    cleared = [r for r in routes if r.get("rights_status") == "cleared"]
    cleared_families = len({r.get("creator_family") for r in cleared if r.get("creator_family")})
    mendoza_cleared = sum(1 for r in cleared if r.get("city") == "Mendoza")
    caption_urls = sum(1 for t in targets if t.get("caption_url"))
    pure = (bench.get("holdout_audit") or {}).get("pure_holdout", 0)
    corroborated = tiers.get("source-corroborated", 0) + tiers.get("strongly-corroborated", 0)
    loop = (state or {}).get("evidence_loop", {}) if isinstance(state, dict) else {}
    counts = loop.get("last_cycle_counts", {}) if isinstance(loop, dict) else {}
    disc = loop.get("discovery", {}) if isinstance(loop, dict) else {}
    disc_searched = sum(st.get("searched", 0) for st in disc.get("stats", []))
    disc_found = sum(st.get("found", 0) for st in disc.get("stats", []))
    disc_staged = sum(st.get("staged", 0) for st in disc.get("stats", []))
    staged = len((state or {}).get("observations", [])) if isinstance(state, dict) else 0
    # B06: last_movement from actual execution timestamps only; unknown
    # stays None, never a hardcoded date.
    _runs = (state or {}).get("runs", []) if isinstance(state, dict) else []
    run_at = (_runs[-1].get("at") if _runs and isinstance(_runs[-1], dict) else None)
    weekly_at = (loop.get("weekly_delta") or {}).get("to")
    canary = canary_from_ledger(ledger, now)
    integrated = canary["observation_integrated"] + canary["new_source_accepted"]
    last_batch = max((b.get("date") for b in ledger.get("batches", []) if b.get("date")),
                     default=None)
    stages = [
        stage("1 Discover", max(disc_found, int(disc.get("accepted", 0)), 1),
              int(disc.get("accepted", 0)), disc.get("at"),
              f"Queries {disc_searched}, results {disc_found}, pre-gate {disc_staged}, "
              f"new leads {disc.get('accepted', 0)}. Planned searches never count.",
              "automation/discovery_search.py; evidence_loop gate"),
        stage("2 Rights/access", len(routes), len(cleared), run_at,
              f"{len(cleared)}/{len(routes)} routes cleared, {cleared_families} families, Mendoza cleared {mendoza_cleared}. Uncleared = zero requests.",
              "automation/routes.json"),
        stage("3 Fetch", len(cleared), int(counts.get("candidates", 0)),
              run_at, f"Last cycle candidates {counts.get('candidates', 0)}, scanned {counts.get('scanned', 'unread')}, blocked {counts.get('blocked', 'unread')}.",
              "automation-state evidence_loop counts"),
        stage("4 Inspect/transcript", checked, transcript_basis, run_at,
              f"{checked} checked, transcript-basis {transcript_basis}, pending {pending}, captions {caption_urls}/{len(targets)}.",
              "data/sources-registry.json; automation/transcript-targets.json"),
        stage("5 Extract phrase/context", len(queue), corroborated, run_at,
              "Records exist; cultural/speaker proof thin. Extraction is not corroboration.",
              "data/candidate-queue.json"),
        stage("6 Independence/family/blind", staged, int(counts.get("accepted", 0)),
              run_at, "Gate blocks duplicates/blind/rights/AI; accepted must be >0 to flow.",
              "automation/evidence_loop.py gate"),
        stage("7 Stage", staged, staged, run_at,
              f"{staged} staged observations in automation state; staging is not integration.",
              "automation-state observations"),
        stage("8 Integrate registry/queue", staged + pending, integrated, last_batch,
              "Accepted batches only move registry/queue. No accepted batch = headline frozen.",
              "data/integration-ledger.json"),
        stage("9 Cross-reference/tiers", len(queue), corroborated, run_at,
              f"Tiers {tiers}; usable {conf.get('usable_in_production', 0)}.",
              "data/confidence.json"),
        stage("10 Benchmark", THRESHOLDS["benchmark_pure_holdout_needed"], pure, None,
              f"Pure holdout {pure}/20 (10 Cuenca + 10 Mendoza). Gate not passed, usable 0.",
              "data/benchmark-pack.json"),
        stage("11 Product/API/reviewer", 40, 0, run_at,
              "Product/doors live; reviewer-validated 0.",
              "grade exam 40; dashboard validation"),
        stage("12 Weekly delta", 7, 1 if (loop.get("weekly_delta") or {}).get("status") in ("ok", "weekly_delta") else 0,
              weekly_at, f"Weekly delta status {(loop.get('weekly_delta') or {}).get('status', 'unread')}.",
              "evidence_loop weekly snapshot/delta"),
    ]
    history = []
    if isinstance(state, dict):
        history = state.get("pipeline_health_history", []) or []
    return {"generated_at": now.isoformat(),
            "headline": {"sources": len(sources), "records": len(queue)},
            "tiers": tiers, "usable": conf.get("usable_in_production", 0),
            "checked": checked, "pending": pending,
            "transcript_basis": transcript_basis, "routes": len(routes),
            "cleared_routes": len(cleared), "cleared_families": cleared_families,
            "mendoza_cleared": mendoza_cleared, "caption_urls": caption_urls,
            "transcript_targets": len(targets), "staged": staged,
            "registered": len(sources),
            "accepted_this_week": accepted_this_week(ledger, now),
            "pure_holdout": pure, "live_state_readable": bool(loop),
            "discovery": {"searched": disc_searched, "found": disc_found,
                          "staged": disc_staged, "accepted": int(disc.get("accepted", 0))},
            "yield_alarm": bool((loop.get("yield") or {}).get("alarm")),
            "schedule_gap_hours": (loop.get("schedule_guard") or {}).get("gap_hours"),
            "schedule_gap_alarm": bool((loop.get("schedule_guard") or {}).get("gap_alarm")),
            "history": history, "stages": stages, "canary": canary}

def evaluate(snap, now=None):
    now = now or parse_dt(snap.get("generated_at")) or datetime.now(timezone.utc)
    alarms = []
    def alarm(level, where, msg): alarms.append({"level": level, "where": where, "message": msg})
    hist = [h for h in snap.get("history", []) if parse_dt(h.get("date") or h.get("generated_at"))]
    if hist:
        same = [h for h in hist if h.get("sources") == snap["headline"]["sources"]
                and h.get("records") == snap["headline"]["records"]]
        if same:
            days = age_days(now, min(h.get("date") or h.get("generated_at") for h in same))
            if days is not None and days >= THRESHOLDS["headline_frozen_red_days"]:
                alarm("RED", "Headline", f"Headline frozen {days:.0f} days: {snap['headline']}")
            elif days is not None and days >= THRESHOLDS["headline_frozen_yellow_days"]:
                alarm("YELLOW", "Headline", f"Headline unchanged {days:.0f} days: {snap['headline']}")
    else:
        alarm("YELLOW", "Headline", "No pipeline-health history yet: frozen-headline age unproven. Snapshot saved each cycle from v100.")
    for s in snap["stages"]:
        conv = s.get("conversion_pct")
        if not s["input"]:
            alarm("YELLOW", s["name"], "No input this cycle: cannot prove flow.")
        elif s["input"] and s["output"] == 0:
            alarm("RED", s["name"], f"Zero flow: {s['input']} -> 0. {s['stuck_reason']}")
        elif conv is not None and conv < THRESHOLDS["conversion_red_pct"]:
            alarm("RED", s["name"], f"Conversion {conv}% (<1%): {s['input']} -> {s['output']}")
        elif conv is not None and conv < THRESHOLDS["conversion_yellow_pct"]:
            alarm("YELLOW", s["name"], f"Conversion {conv}% (<5%): {s['input']} -> {s['output']}")
        days = age_days(now, s.get("last_movement"))
        if days is None:
            alarm("YELLOW", s["name"], "Last movement unknown.")
        elif days >= 2 and s["output"] == 0:
            alarm("RED", s["name"], f"No output, last movement {days:.0f} days ago.")
        elif days >= 1:
            alarm("YELLOW", s["name"], f"Last movement {days:.0f} days ago.")
        s["age_days"] = None if days is None else round(days, 1)
        s["status"] = ("RED" if any(a["where"] == s["name"] and a["level"] == "RED" for a in alarms)
                       else "YELLOW" if any(a["where"] == s["name"] for a in alarms) else "GREEN")
    if snap.get("caption_urls", 0) == 0:
        alarm("RED", "Captions", f"Caption URLs 0/{snap.get('transcript_targets', 0)}: audiovisual starved.")
    route_pct = pct(snap.get("cleared_routes", 0), snap.get("routes", 0)) or 0
    if route_pct < THRESHOLDS["cleared_routes_red_pct"]:
        alarm("RED", "Rights", f"Cleared routes {snap.get('cleared_routes')}/{snap.get('routes')} ({route_pct}%), families {snap.get('cleared_families')}, Mendoza {snap.get('mendoza_cleared')}.")
    elif route_pct < THRESHOLDS["cleared_routes_yellow_pct"]:
        alarm("YELLOW", "Rights", f"Cleared routes only {route_pct}%.")
    if snap.get("staged", 0) and snap["stages"][7]["output"] == 0:
        alarm("RED", "Staged aging", f"{snap['staged']} staged + {snap.get('pending', 0)} pending, integration output 0.")
    if snap.get("pure_holdout", 0) < THRESHOLDS["benchmark_pure_holdout_needed"]:
        alarm("RED", "Benchmark", f"Pure holdout {snap.get('pure_holdout')}/20: usable stays 0.")
    if not snap.get("live_state_readable"):
        alarm("YELLOW", "Live proof", "automation-state exact values unread in this check.")
    if snap.get("yield_alarm"):
        alarm("RED", "1 Discover", "Yield alarm: zero new staged observations across 3 consecutive cycles.")
    if snap.get("schedule_gap_alarm"):
        alarm("RED", "Schedule", f"Schedule gap {snap.get('schedule_gap_hours')}h > 2h: GitHub dropped/delayed slots.")
    if not snap.get("canary", {}).get("ok"):
        alarm("RED", "Canary", "End-to-end canary FAIL (7d): need >=1 new source accepted + >=1 observation integrated + >=1 tier/dashboard delta + 0 duplicates.")
    mapping = {"Rights": "2 Rights/access", "Captions": "4 Inspect/transcript",
               "Benchmark": "10 Benchmark", "Staged aging": "7 Stage"}
    for s in snap["stages"]:
        extra = [a for a in alarms if mapping.get(a["where"]) == s["name"]]
        if any(a["level"] == "RED" for a in extra): s["status"] = "RED"
        elif extra and s["status"] == "GREEN": s["status"] = "YELLOW"
    # Upstream dependency gate: downstream progress not counted if earlier RED.
    earliest_red = None
    for s in snap["stages"]:
        s["counted_progress"] = earliest_red is None
        s["blocked_by_upstream"] = earliest_red
        if s["status"] == "RED" and earliest_red is None:
            earliest_red = s["name"]
    level = "RED" if any(a["level"] == "RED" for a in alarms) else "YELLOW" if alarms else "GREEN"
    return {"level": level, "alarms": alarms, "canary_ok": bool(snap.get("canary", {}).get("ok")),
            "earliest_red": earliest_red, "thresholds": THRESHOLDS, "snapshot": snap}

def history_entry(result):
    snap = result["snapshot"]
    return {"date": snap["generated_at"], "sources": snap["headline"]["sources"],
            "records": snap["headline"]["records"], "level": result["level"],
            "earliest_red": result["earliest_red"], "canary_ok": result["canary_ok"],
            "stages": {s["name"]: s["status"] for s in snap["stages"]},
            "registered": snap["registered"], "staged": snap["staged"],
            "accepted_this_week": snap["accepted_this_week"]}

def render_text(result):
    snap = result["snapshot"]
    lines = [f"PIPELINE HEALTH: {result['level']} headline sources={snap['headline']['sources']} records={snap['headline']['records']} usable={snap['usable']}",
             f"Earliest RED: {result['earliest_red']} (downstream progress not counted past it)",
             f"Canary 7d: {'PASS' if result['canary_ok'] else 'FAIL'} {snap['canary']}",
             f"Registered {snap['registered']} / staged {snap['staged']} / accepted-this-week {snap['accepted_this_week']}"]
    for s in snap["stages"]:
        counted = "counted" if s["counted_progress"] else f"NOT counted (blocked by {s['blocked_by_upstream']})"
        lines.append(f"[{s['status']}] {s['name']}: {s['input']} -> {s['output']} ({s['conversion_pct']}%) {counted} | {s['stuck_reason']}")
    lines.append("ALARMS:")
    lines += [f"- {a['level']} {a['where']}: {a['message']}" for a in result["alarms"]] or ["- none"]
    return "\n".join(lines)

def render_markdown(result):
    snap = result["snapshot"]
    lines = [f"### Pipeline health: {result['level']}",
             f"Headline sources {snap['headline']['sources']} / records {snap['headline']['records']} / usable {snap['usable']}. "
             f"Earliest RED: **{result['earliest_red']}** — downstream progress not counted past it. "
             f"Canary 7d: **{'PASS' if result['canary_ok'] else 'FAIL'}**. "
             f"Registered {snap['registered']} / staged {snap['staged']} / accepted-this-week {snap['accepted_this_week']}.",
             "", "| Stage | Status | In → Out | Counted? |", "|---|---|---|---|"]
    for s in snap["stages"]:
        lines.append(f"| {s['name']} | {s['status']} | {s['input']} → {s['output']} | "
                     f"{'yes' if s['counted_progress'] else 'no, blocked by ' + str(s['blocked_by_upstream'])} |")
    return "\n".join(lines)

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--state", help="automation-state/state.json if readable")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args(argv)
    state = load_json(a.state) if a.state else None
    result = evaluate(snapshot(a.repo, state=state))
    print(json.dumps(result, indent=2) if a.json else
          render_markdown(result) if a.markdown else render_text(result))
    return {"GREEN": 0, "YELLOW": 1, "RED": 2}[result["level"]]

if __name__ == "__main__":
    sys.exit(main())
