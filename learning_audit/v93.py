"""v93 checklist batch: language change, autonomy record, strategy guard.

Offline mechanisms only (tasks 16, 29, 25). Nothing here promotes a
claim: language-change output is candidate signals on matched sampling
strata, the rolling record distinguishes simulation from real elapsed
operation, and the strategy guard never activates a change by itself.
City stays the smallest proof scope; production_use is always False.
"""
import hashlib
import json
from collections import defaultdict
from datetime import date, datetime, timezone

from v90 import wilson_interval

STRATUM_FIELDS = ("medium", "register", "audience")


# ------------------------------------------------------- task 16: change
def _valid_sample(s):
    if not isinstance(s, dict):
        return False
    if not all(s.get(k) for k in ("sense_id", "city", "country") + STRATUM_FIELDS):
        return False
    if s.get("period") not in ("before", "after"):
        return False
    exposure, hits = s.get("exposure"), s.get("hits")
    if type(exposure) is not int or type(hits) is not int:
        return False
    if exposure <= 0 or not 0 <= hits <= exposure:
        return False
    families = s.get("families") or []
    if not isinstance(families, (list, tuple)):
        return False
    if hits == 0 and families:
        return False
    if len({str(f).casefold() for f in families}) > hits:
        return False
    return True


def _label_families(samples, field):
    """label -> set of families, only labels backed by >=2 families."""
    by_label = defaultdict(set)
    for s in samples:
        for label, families in (s.get(field) or {}).items():
            by_label[str(label)].update(str(f).casefold() for f in families)
    return {label: fams for label, fams in by_label.items() if len(fams) >= 2}


def language_change_audit(samples, min_exposure=100, min_families=3):
    """Emerging/declining/shift candidates, source-mix shift excluded.

    Only strata (medium/register/audience) sampled in BOTH periods are
    compared. If most exposure sits in unmatched strata, the honest
    answer is inconclusive_source_mix, never a language-change claim.
    """
    if min_exposure < 1 or min_families < 1:
        raise ValueError("minimums must be positive")
    groups = defaultdict(list)
    invalid = 0
    for s in samples or []:
        if _valid_sample(s):
            groups[(s["sense_id"], s["country"], s["city"])].append(s)
        else:
            invalid += 1
    rows = []
    for (sense_id, country, city), group in sorted(groups.items()):
        by_period = {p: [s for s in group if s["period"] == p]
                     for p in ("before", "after")}
        strata = {p: {tuple(s[k] for k in STRATUM_FIELDS) for s in rows_}
                  for p, rows_ in by_period.items()}
        matched = strata["before"] & strata["after"]
        row = {"sense_id": sense_id, "place": f"{country}/{city}",
               "matched_strata": len(matched), "signals": [],
               "production_use": False}
        totals, matched_totals = {}, {}
        for p in ("before", "after"):
            totals[p] = sum(s["exposure"] for s in by_period[p])
            matched_totals[p] = sum(
                s["exposure"] for s in by_period[p]
                if tuple(s[k] for k in STRATUM_FIELDS) in matched)
        row["exposure"] = totals
        row["matched_exposure"] = matched_totals
        if not matched or any(
                totals[p] == 0 or matched_totals[p] / totals[p] < 0.5
                for p in ("before", "after")):
            row["status"] = "inconclusive_source_mix"
            rows.append(row)
            continue
        if any(matched_totals[p] < min_exposure for p in ("before", "after")):
            row["status"] = "insufficient_matched_exposure"
            rows.append(row)
            continue
        stats = {}
        for p in ("before", "after"):
            kept = [s for s in by_period[p]
                    if tuple(s[k] for k in STRATUM_FIELDS) in matched]
            hits = sum(s["hits"] for s in kept)
            families = {str(f).casefold() for s in kept
                        for f in (s.get("families") or [])}
            stats[p] = {"hits": hits, "exposure": matched_totals[p],
                        "families": len(families),
                        "rate": hits / matched_totals[p],
                        "wilson95": wilson_interval(hits, matched_totals[p]),
                        "kept": kept}
        row["before"] = {k: stats["before"][k] for k in
                         ("hits", "exposure", "families", "rate", "wilson95")}
        row["after"] = {k: stats["after"][k] for k in
                        ("hits", "exposure", "families", "rate", "wilson95")}
        b, a = stats["before"], stats["after"]
        if b["hits"] == 0 and a["families"] >= min_families \
                and a["wilson95"]["low"] > b["wilson95"]["high"]:
            row["signals"].append("emerging_candidate")
        elif a["hits"] == 0 and b["families"] >= min_families \
                and b["wilson95"]["low"] > a["wilson95"]["high"]:
            row["signals"].append("declining_candidate")
        elif a["families"] >= min_families \
                and a["wilson95"]["low"] > b["wilson95"]["high"]:
            row["signals"].append("rising_candidate")
        elif b["families"] >= min_families \
                and b["wilson95"]["low"] > a["wilson95"]["high"]:
            row["signals"].append("falling_candidate")
        for field, name in (("meanings", "meaning_shift_candidate"),
                            ("sensitivity", "sensitivity_shift_candidate")):
            before_labels = _label_families(b["kept"], field)
            after_labels = _label_families(a["kept"], field)
            gained = sorted(set(after_labels) - set(before_labels))
            lost = sorted(set(before_labels) - set(after_labels))
            if gained or lost:
                row["signals"].append(name)
                row.setdefault("label_changes", {})[field] = {
                    "gained": gained, "lost": lost}
        row["status"] = ("candidate_signals" if row["signals"]
                         else "no_detected_change_matched_strata")
        rows.append(row)
    # Migration is only a candidate pairing across cities, never a claim.
    by_sense = defaultdict(list)
    for row in rows:
        by_sense[row["sense_id"]].append(row)
    migrations = []
    for sense_id, sense_rows in sorted(by_sense.items()):
        up = [r["place"] for r in sense_rows if any(
            s in r["signals"] for s in ("emerging_candidate",
                                        "rising_candidate"))]
        down = [r["place"] for r in sense_rows if any(
            s in r["signals"] for s in ("declining_candidate",
                                        "falling_candidate"))]
        if up and down:
            migrations.append({"sense_id": sense_id, "rising_in": up,
                               "falling_in": down,
                               "status": "migration_candidate_only"})
    return {"rows": rows, "migrations": migrations, "invalid_samples": invalid,
            "claim_level": "candidate_only_never_promoted",
            "production_use": False}


# ------------------------------------------------- task 29: autonomy record
def _canonical_hash(value):
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def autonomy_demonstration(before, after, ledger, mode):
    """Auditable before/after record; simulation never counts as real.

    Record from the first dated scheduled success. A separate task
    verifies unattended recovery. Workflow success must come from the
    completed scheduler ledger, never from an engine run alone.
    """
    if mode not in ("simulated", "real"):
        raise ValueError("mode must be simulated or real")
    def _date(x):
        try:
            return date.fromisoformat(str((x or {}).get("as_of")))
        except ValueError:
            return None
    start, end = _date(before), _date(after)
    runs = []
    for r in ledger or []:
        if not isinstance(r, dict) or r.get("scheduled") is not True or r.get("success") is not True or not r.get("run_id"):
            continue
        try:
            at = datetime.fromisoformat(str(r.get("at")).replace("Z", "+00:00"))
        except ValueError:
            continue
        if at.tzinfo and start and end and start <= at.astimezone(timezone.utc).date() <= end:
            runs.append(r)
    distinct_runs = len({str(r["run_id"]) for r in runs})
    elapsed = (end - start).days if start and end else None
    missing = []
    if elapsed is None:
        missing.append("dated before/after snapshots")
    if not distinct_runs:
        missing.append("dated scheduled success within snapshot dates")
    for label, snap in (("before", before), ("after", after)):
        snap = snap or {}
        for field in ("decisions", "discoveries", "errors", "gaps"):
            if not isinstance(snap.get(field), list):
                missing.append(f"{label}.{field}")
        if not isinstance(snap.get("cost_usd"), (int, float)):
            missing.append(f"{label}.cost_usd")
    diff = {}
    if not missing:
        for field in ("decisions", "discoveries", "errors", "gaps"):
            diff[field] = {"before": len(before[field]),
                           "after": len(after[field]),
                           "new": sorted(set(map(str, after[field]))
                                         - set(map(str, before[field])))}
        diff["cost_usd"] = {"before": before["cost_usd"],
                            "after": after["cost_usd"],
                            "delta": after["cost_usd"] - before["cost_usd"]}
    if mode == "simulated":
        status = "simulation_only_not_real_operation"
    elif missing:
        status = "incomplete_record"
    else:
        status = "auditable_record_ready_claim_still_gated"
    return {"mode": mode, "elapsed_days": elapsed,
            "distinct_scheduled_successful_runs": distinct_runs,
            "missing": sorted(set(missing)), "diff": diff,
            "before_sha256": _canonical_hash(before),
            "after_sha256": _canonical_hash(after),
            "ledger_sha256": _canonical_hash(ledger),
            "status": status, "production_use": False}


# ---------------------------------------------- task 25: strategy trial guard
def strategy_trial_guard(control, trial, quality_margin=0.0,
                         coverage_margin=0.0, min_eligible=30):
    """Equal-cost strategy comparison with predeclared rollback margins.

    Suggests only. Activation stays a human/release decision, and a
    quality, coverage or false-claim loss beyond the margin reverts.
    """
    if quality_margin < 0 or coverage_margin < 0 or min_eligible < 1:
        raise ValueError("margins must be >= 0 and min_eligible positive")
    fields = ("budget", "eligible", "correct", "false_claims", "coverage")
    for r in (control, trial):
        if not isinstance(r, dict) or not r.get("cohort") \
                or r.get("independent_grade") is not True \
                or any(type(r.get(k)) not in (int, float) or r[k] < 0
                       for k in fields) \
                or not r["eligible"] or not r["budget"] \
                or any(r[k] > r["eligible"] for k in fields[2:]):
            return {"status": "insufficient", "activate": False,
                    "production_use": False}
    if control["cohort"] != trial["cohort"] \
            or control["budget"] != trial["budget"] \
            or control["eligible"] != trial["eligible"]:
        return {"status": "unmatched_cost_or_cohort", "activate": False,
                "production_use": False}
    if control["eligible"] < min_eligible:
        return {"status": "inconclusive_thin_sample", "activate": False,
                "production_use": False}
    def rates(r):
        return {"quality": r["correct"] / r["eligible"],
                "coverage": r["coverage"] / r["eligible"],
                "false_claim_rate": r["false_claims"] / r["eligible"]}
    c, t = rates(control), rates(trial)
    rollback = (t["quality"] < c["quality"] - quality_margin
                or t["coverage"] < c["coverage"] - coverage_margin
                or t["false_claim_rate"] > c["false_claim_rate"]
                + quality_margin)
    if rollback:
        status = "rollback_keep_current"
    elif t["quality"] > c["quality"] + quality_margin \
            or t["coverage"] > c["coverage"] + coverage_margin:
        status = "candidate_for_review"
    else:
        status = "keep_current_no_gain"
    return {"status": status, "control": c, "trial": t,
            "margins": {"quality": quality_margin,
                        "coverage": coverage_margin},
            "activate": False, "production_use": False}
