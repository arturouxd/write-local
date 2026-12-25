#!/usr/bin/env python3
"""Seen-item ledger, yield alarm and schedule guard (v102).

- Seen ledger: per-route item hashes persisted in automation state, so
  rescanning the same 87 feed items reports unique/new/repeat honestly
  instead of inflating scan counts (763 scans, zero additions, Dec 25).
- Yield alarm: zero new staged observations across N consecutive cycles
  is an alarm, not a quiet success.
- Schedule guard: GitHub drops/delays hourly slots (7h17 gap observed).
  Two cron entries raise the chance a slot fires; a min-interval guard
  skips duplicate scheduled runs, and a >2h gap raises a health alarm.
"""
import hashlib
from datetime import datetime, timezone

LEDGER_CAP_PER_ROUTE = 5000
YIELD_ALARM_CYCLES = 3
MIN_SCHEDULE_INTERVAL_MIN = 25
SCHEDULE_GAP_ALARM_HOURS = 2.0

def item_hash(route, identity):
    return hashlib.sha256(f"{route}|{identity}".encode()).hexdigest()[:16]

def ledger_update(state, route, item_ids, at=None):
    """Record item hashes for one route; return unique/new/repeat counts.
    Replay of the same items is all repeat, zero new (duplicates 0)."""
    at = at or datetime.now(timezone.utc).isoformat()
    ledger = state.setdefault("seen_items", {})
    seen = ledger.setdefault(route, {})
    unique_ids = list(dict.fromkeys(item_ids or []))
    new = [i for i in unique_ids if i not in seen]
    for i in new:
        seen[i] = at
    if len(seen) > LEDGER_CAP_PER_ROUTE:
        for old in sorted(seen, key=lambda k: seen[k])[:len(seen) - LEDGER_CAP_PER_ROUTE]:
            del seen[old]
    return {"route": route, "unique": len(unique_ids), "new": len(new),
            "repeat": len(unique_ids) - len(new),
            "ledger_total": len(seen)}

def yield_record(state, at, staged_new, candidates, discovery_staged):
    """Append one cycle to yield history; alarm on N zero-yield cycles."""
    history = state.setdefault("yield_history", [])
    history.append({"at": at, "staged_new": int(staged_new),
                    "candidates": int(candidates),
                    "discovery_staged": int(discovery_staged)})
    state["yield_history"] = history[-100:]
    recent = state["yield_history"][-YIELD_ALARM_CYCLES:]
    alarm = (len(recent) == YIELD_ALARM_CYCLES
             and all(r["staged_new"] == 0 for r in recent))
    return {"alarm": alarm, "cycles": len(state["yield_history"]),
            "recent_staged_new": [r["staged_new"] for r in recent],
            "alarm_cycles": YIELD_ALARM_CYCLES}

def _parse(v):
    if not v:
        return None
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None

def schedule_guard(state, event_name, now=None):
    """Decide whether this run proceeds. Only scheduled runs are
    min-interval guarded; push/manual always run. A gap >2h since the
    previous recorded run is reported as an alarm either way."""
    now = now or datetime.now(timezone.utc)
    runs = [r for r in state.get("runs", []) if _parse(r.get("at"))]
    last = max((_parse(r["at"]) for r in runs), default=None)
    gap_hours = None if last is None else round(
        (now - last).total_seconds() / 3600, 2)
    skip = bool(event_name == "schedule" and gap_hours is not None
                and gap_hours * 60 < MIN_SCHEDULE_INTERVAL_MIN)
    return {"skip": skip, "event": event_name, "gap_hours": gap_hours,
            "gap_alarm": bool(gap_hours is not None
                              and gap_hours > SCHEDULE_GAP_ALARM_HOURS),
            "min_interval_min": MIN_SCHEDULE_INTERVAL_MIN,
            "gap_alarm_hours": SCHEDULE_GAP_ALARM_HOURS,
            "reason": ("duplicate_scheduled_run_within_min_interval"
                       if skip else "proceed")}
