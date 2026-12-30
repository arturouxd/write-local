#!/usr/bin/env python3
"""v98 evidence-loop connector: connects the checklist skills to the real
6-hour cycle. Staged only: production_use False, zero promotions, canonical
data untouched, usable 0 until benchmark.

Connected here, every cycle:
- research priority queue chooses the expressions routes actually inspect
- independence + speaker-lineage gate before any staged observation is
  accepted (blind / rights / duplicate / syndication / lineage rejected)
- city comparisons (Cuenca vs Mendoza) on canonical + staged data
- speaker tracing on real staged metadata (honest 0 when none)
- cultural-context assessment on real staged observations (unknown honest)
- weekly delta snapshot stored in automation state
City is the smallest required proof scope; neighborhood optional bonus.
"""
import hashlib, json, re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from policy import blind_reserved, family_key, norm, rights_decision_ok

ROOT = Path(__file__).resolve().parent.parent
PILOT_CITIES = ("Cuenca", "Mendoza")
TIER_RANK = {"candidate": 0, "conflicting": 1, "source-corroborated": 2,
             "insufficient": 3, "strongly-corroborated": 4}


def load_records():
    try:
        return json.loads((ROOT / "data" / "confidence.json").read_text())["records"]
    except Exception:
        return []


# ------------------------------------------------------- priority queue
def priority_queue(records, staged, cursor=0, limit=24):
    """Queue chooses next targets: pilot cities first, near-threshold tiers
    first, fewest qualifying strands first, expressions already staged many
    times deprioritised. Rotates by cursor so cycles advance; the selected
    slice is what routes inspect this cycle (not just query plans)."""
    staged_counts = Counter((norm(o.get("expression")), norm(o.get("city")))
                            for o in staged or [])
    pool = [r for r in records or []
            if (r.get("place") or {}).get("city") in PILOT_CITIES
            and not r.get("holdout")
            and str(r.get("split") or "research") == "research"]
    def key(r):
        city = r["place"]["city"]
        return (PILOT_CITIES.index(city),
                TIER_RANK.get(r.get("tier"), 5),
                r.get("qualifying_strands", 0),
                staged_counts[(norm(r.get("expression")), norm(city))],
                norm(r.get("expression")))
    pool.sort(key=key)
    if not pool:
        return {"selected": [], "next_selected": [], "cursor": 0,
                "next_cursor": 0, "pool": 0}
    # Balanced per pilot city every cycle (half Cuenca, half Mendoza),
    # rotating within each city so both cities are inspected each run.
    per_city = max(1, limit // len(PILOT_CITIES))
    selected_rows, next_rows = [], []
    for city in PILOT_CITIES:
        rows = [r for r in pool if r["place"]["city"] == city]
        if not rows: continue
        start = cursor % len(rows)
        ordered = rows[start:] + rows[:start]
        selected_rows += ordered[:per_city]
        next_rows += ordered[per_city:per_city * 2]
    def item(r):
        return {"expression": r["expression"], "city": r["place"]["city"],
                "country": r["place"].get("country"), "tier": r.get("tier"),
                "qualifying_strands": r.get("qualifying_strands", 0),
                "required_scope": "city", "neighborhood_required": False,
                "neighborhood": r["place"].get("neighborhood"),
                "qualifying_for_tier": False, "production_use": False}
    return {"selected": [item(r) for r in selected_rows],
            "next_selected": [item(r) for r in next_rows], "cursor": cursor,
            "next_cursor": cursor + per_city, "pool": len(pool)}


# ------------------------------------------- independence + lineage gate
def gate_observations(candidates, existing):
    """Accept staged observations only through the gate. Returns
    (accepted, rejected_counter). Rejection reasons are counted, never
    silently dropped. Nothing accepted here is qualifying or production."""
    accepted, rejected = [], Counter()
    seen_ids = {o.get("id") for o in existing or []}
    natural_keys = {(norm(o.get("expression")), norm(o.get("city")), o.get("family"))
                    for o in existing or []
                    if o.get("context") == "possible_natural_use_needs_review"}
    excerpt_keys = {}
    lineage_keys = {}
    for o in existing or []:
        if o.get("excerpt_hash"):
            excerpt_keys[(norm(o.get("expression")), norm(o.get("city")),
                          o["excerpt_hash"])] = o.get("family")
        for field in ("origin_id", "script_id", "duplicate_group"):
            if o.get(field):
                lineage_keys[(field, o[field], norm(o.get("expression")),
                              norm(o.get("city")))] = o.get("id")
    for cand in candidates or []:
        o = dict(cand)
        fam = o.get("family") or family_key(o.get("creator_family", ""),
                                            o.get("url", ""))
        o["family"] = fam
        o["production_use"] = False
        o["qualifying_for_tier"] = False
        reason = None
        if o.get("ai_output") is True or o.get("origin_type") in (
                "ai_output", "ai-generated", "synthetic_speech"):
            reason = "ai_output_not_evidence"
        elif o.get("holdout") or str(o.get("split") or "research") != "research":
            reason = "holdout_or_not_research"
        elif blind_reserved(fam):
            reason = "blind_family_reserved"
        else:
            ok, why = rights_decision_ok(o)
            if not ok:
                reason = why
        if reason is None and o.get("id") in seen_ids:
            reason = "duplicate_id"
        key = (norm(o.get("expression")), norm(o.get("city")), fam)
        if reason is None and o.get("context") == "possible_natural_use_needs_review" \
                and key in natural_keys:
            reason = "family_duplicate"
        ekey = (norm(o.get("expression")), norm(o.get("city")),
                o.get("excerpt_hash"))
        if reason is None and o.get("excerpt_hash") and ekey in excerpt_keys \
                and excerpt_keys[ekey] != fam:
            reason = "syndication_duplicate"
        if reason is None:
            for field in ("origin_id", "script_id", "duplicate_group"):
                if o.get(field) and (field, o[field], norm(o.get("expression")),
                                     norm(o.get("city"))) in lineage_keys:
                    reason = "lineage_duplicate_" + field
                    break
        if reason:
            rejected[reason] += 1
            continue
        o["independence_gate"] = "accepted_staged"
        o["lineage"] = {f: o.get(f) for f in
                        ("speaker_id", "origin_id", "script_id",
                         "duplicate_group", "creator", "platform")
                        if o.get(f)}
        accepted.append(o)
        seen_ids.add(o.get("id"))
        if o.get("context") == "possible_natural_use_needs_review":
            natural_keys.add(key)
        if o.get("excerpt_hash"):
            excerpt_keys.setdefault(ekey, fam)
        for field in ("origin_id", "script_id", "duplicate_group"):
            if o.get(field):
                lineage_keys.setdefault(
                    (field, o[field], norm(o.get("expression")),
                     norm(o.get("city"))), o.get("id"))
    return accepted, rejected


# ------------------------------------------------------- city comparison
def city_comparisons(records, staged):
    """Cuenca vs Mendoza on real canonical + staged data, every cycle.
    Descriptive only: no locality claim without matched exposure."""
    by_city = {}
    for city in PILOT_CITIES:
        rows = [r for r in records or []
                if (r.get("place") or {}).get("city") == city]
        obs = [o for o in staged or [] if norm(o.get("city")) == norm(city)]
        by_city[city] = {
            "records": len(rows),
            "tiers": dict(Counter(r.get("tier") for r in rows)),
            "qualifying_strands_total": sum(r.get("qualifying_strands", 0)
                                            for r in rows),
            "staged_observations": len(obs),
            "staged_contexts": dict(Counter(o.get("context") for o in obs)),
            "staged_families": len({o.get("family") for o in obs if o.get("family")}),
        }
    exprs = {}
    for r in records or []:
        city = (r.get("place") or {}).get("city")
        if city in PILOT_CITIES:
            exprs.setdefault(norm(r.get("expression")), {})[city] = {
                "tier": r.get("tier"),
                "qualifying_strands": r.get("qualifying_strands", 0)}
    matched = {e: v for e, v in sorted(exprs.items()) if len(v) == 2}
    return {"cities": by_city, "matched_expressions": len(matched),
            "matched_sample": dict(list(matched.items())[:20]),
            "status": "descriptive_only_no_locality_claim",
            "production_use": False}


# ------------------------------------------------------- speaker tracing
def speaker_tracing(staged):
    """Trace original speakers on real staged metadata. Honest zeros when
    staged observations carry no speaker/origin identity (current feeds)."""
    rows = staged or []
    def vals(field):
        return {o[field] for o in rows if o.get(field)}
    clusters = defaultdict(list)
    for o in rows:
        for field in ("speaker_id", "origin_id", "script_id", "duplicate_group"):
            if o.get(field):
                clusters[(field, o[field])].append(o.get("id"))
    traceable = sum(1 for o in rows
                    if o.get("speaker_id") and o.get("origin_id")
                    and o.get("origin_checked") is True)
    return {"staged_observations": len(rows),
            "speakers": len(vals("speaker_id")),
            "original_utterances": len(vals("origin_id")),
            "scripts": len(vals("script_id")),
            "duplicate_groups": len(vals("duplicate_group")),
            "creators": len(vals("creator")),
            "families": len({o.get("family") for o in rows if o.get("family")}),
            "platforms": len(vals("platform")),
            "missing_identity": sum(1 for o in rows
                                    if not o.get("speaker_id")
                                    or not o.get("origin_id")),
            "traceable_observations": traceable,
            "shared_clusters": sum(1 for v in clusters.values() if len(v) > 1),
            "independence": "unverified", "production_use": False}


# ---------------------------------------------------- cultural assessment
_DIMENSIONS = ("speaker", "audience", "relationship", "tone", "humor",
               "intent", "reception", "risk")
_FIELD = {"speaker": ("speaker_id", "creator"), "audience": ("audience",),
          "relationship": ("relationship",), "tone": ("register", "tone"),
          "humor": ("humor",), "intent": ("purpose", "intent"),
          "reception": ("reception",), "risk": ("risk",)}


def cultural_assessment(staged):
    """Each dimension known only with value + locator in the staged record.
    Appropriateness stays unknown without audience+relationship+reception
    evidence. No calibration is claimed."""
    known_counts, unknown_counts = Counter(), Counter()
    appropriateness = Counter()
    for o in staged or []:
        known = {}
        for dim in _DIMENSIONS:
            value = next((o[f] for f in _FIELD[dim]
                          if o.get(f) and str(o[f]).casefold() not in
                          ("unknown", "none", "null", "n/a", "not_recorded")), None)
            if dim == "reception" and isinstance(o.get("reception"), dict):
                rec = o["reception"]
                # Pilot v0.1: only wording-directed or welcomed response in
                # context counts; declined favor / unknown never evidences.
                value = rec.get("response_type") if rec.get("response_type") in (
                    "welcomed", "objection_to_wording") else None
            if dim == "risk" and o.get("context") == "counter_evidence":
                value = value or "counter_evidence_flagged"
            if value and o.get("locator"):
                known[dim] = value
                known_counts[dim] += 1
            else:
                unknown_counts[dim] += 1
        if str(known.get("risk", "")).casefold() in (
                "high", "flagged", "offensive", "risky",
                "counter_evidence_flagged"):
            appropriateness["unresolved_risk_flagged"] += 1
        elif known.get("reception") == "objection_to_wording":
            appropriateness["objection_recorded_for_this_recipient"] += 1
        elif all(d in known for d in ("audience", "relationship", "reception")):
            appropriateness["evidenced_for_this_context_only"] += 1
        else:
            appropriateness["unknown"] += 1
    return {"assessed": len(staged or []),
            "known_dimensions": dict(known_counts),
            "unknown_dimensions": dict(unknown_counts),
            "appropriateness": dict(appropriateness),
            "calibration": "none_claimed", "production_use": False}


# --------------------------------------------------------- weekly delta
def weekly_snapshot(records, staged, comparisons, at=None):
    at = at or datetime.now(timezone.utc).isoformat()
    snap = {"at": at,
            "staged_observations": len(staged or []),
            "staged_by_city": dict(Counter(norm(o.get("city"))
                                           for o in staged or [])),
            "staged_contexts": dict(Counter(o.get("context")
                                            for o in staged or [])),
            "tiers": dict(Counter(r.get("tier") for r in records or [])),
            "matched_expressions": comparisons.get("matched_expressions", 0),
            "production_use": False}
    snap["sha256"] = hashlib.sha256(
        json.dumps(snap, sort_keys=True).encode()).hexdigest()[:16]
    return snap


def weekly_delta(snapshots):
    """Delta vs the snapshot closest to >=7 days before the latest; if the
    stored history is shorter, say so honestly instead of faking a week."""
    if not snapshots:
        return {"status": "no_snapshots"}
    latest = snapshots[-1]
    if len(snapshots) == 1:
        return {"status": "insufficient_history_first_snapshot",
                "latest": latest["at"]}
    def parse(s):
        try:
            return datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            return None
    t_latest = parse(latest["at"])
    base, period = None, None
    for snap in snapshots[:-1]:
        t = parse(snap["at"])
        if t and t_latest:
            days = (t_latest - t).total_seconds() / 86400
            if days >= 7 and (period is None or days < period):
                base, period = snap, days
    if base is None:
        base = snapshots[0]
        t = parse(base["at"])
        period = ((t_latest - t).total_seconds() / 86400
                  if t and t_latest else None)
        status = "insufficient_period_under_7_days"
    else:
        status = "weekly_delta"
    def diff(field):
        keys = set(base.get(field, {})) | set(latest.get(field, {}))
        return {k: latest.get(field, {}).get(k, 0) - base.get(field, {}).get(k, 0)
                for k in sorted(keys)}
    return {"status": status, "period_days": round(period, 2) if period else None,
            "from": base["at"], "to": latest["at"],
            "staged_observations_delta":
                latest["staged_observations"] - base["staged_observations"],
            "staged_by_city_delta": diff("staged_by_city"),
            "tiers_delta": diff("tiers"),
            "accuracy_change": None,
            "explanation": "Evidence change is not an accuracy score."}


# ---------------------------------------------------------- cycle counts
def cycle_counts(log, accepted, rejected, before, after):
    scanned = blocked = access_gaps = 0
    for row in log or []:
        result = str(row.get("result", ""))
        m = re.search(r"_scanned_(\d+)", result)
        if m:
            scanned += int(m.group(1))
        if result.startswith(("rights_", "restricted:", "robots_disallow",
                              "holdout", "blind_family")):
            blocked += 1
        if "transcript_access_gap" in result:
            access_gaps += 1
    return {"scanned": scanned, "blocked": blocked,
            "audiovisual_access_gaps": access_gaps,
            "candidates": len(accepted) + sum(rejected.values()),
            "accepted": len(accepted),
            "rejected": sum(rejected.values()),
            "rejected_by_reason": dict(rejected),
            "new_observations": after - before,
            "staged_total": after, "promotions": 0,
            "production_use": False}
