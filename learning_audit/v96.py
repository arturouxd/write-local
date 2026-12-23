"""v96 checklist batch: threshold test, benchmark freeze, predictions.

Offline mechanisms only (tasks 18, 19, 22). Competing 3/5-strand rules
are compared only on protected blind data with predeclared criteria;
benchmark grading rules freeze by hash before grading; predictions
freeze before future evidence arrives. City is the smallest proof
scope; production_use is always False.
"""
import hashlib
import json
from datetime import date, timedelta


def _valid_date(value):
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _hash(payload):
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# ------------------------------------------- task 18: threshold rules
def _rule_claims(case, rule):
    if case.get("conflict") is True or case.get("rights_cleared") is not True:
        return False
    if int(case.get("strands") or 0) < int(rule.get("min_strands") or 0):
        return False
    if int(case.get("source_types") or 0) < int(rule.get("min_types") or 0):
        return False
    if rule.get("require_dated_natural") and \
            case.get("dated_natural") is not True:
        return False
    return True


def compare_threshold_rules(cases, rules, criteria):
    """Compare threshold rules only on protected, predeclared terms.

    Every case must be blind_holdout with a known expected outcome;
    criteria (minimum cases, maximum false-claim rate) must be fixed
    before results. Thin or unprotected data is not evaluable, ties
    produce no winner, and no rule auto-activates.
    """
    crit = criteria if isinstance(criteria, dict) else {}
    min_cases = crit.get("min_cases")
    max_false = crit.get("max_false_claim_rate")
    usable = [c for c in (cases or []) if isinstance(c, dict)
              and c.get("split") == "blind_holdout"
              and c.get("expected") in ("claim", "abstain")]
    if not isinstance(min_cases, int) or min_cases <= 0 \
            or not isinstance(max_false, (int, float)) \
            or not (0 <= max_false <= 1):
        return {"status": "criteria_not_predeclared", "winner": None,
                "denominator": len(usable), "production_use": False}
    if len(usable) < min_cases or len(usable) != len(cases or []):
        return {"status": "not_evaluable_thin_or_unprotected",
                "winner": None, "denominator": len(usable),
                "production_use": False}
    results = {}
    for rule in rules or []:
        if not isinstance(rule, dict) or not rule.get("name"):
            continue
        false_claims = missed = correct = 0
        for case in usable:
            predicted = "claim" if _rule_claims(case, rule) else "abstain"
            if predicted == case["expected"]:
                correct += 1
            elif predicted == "claim":
                false_claims += 1
            else:
                missed += 1
        results[rule["name"]] = {
            "correct": correct, "false_claims": false_claims,
            "missed_claims": missed,
            "false_claim_rate": round(false_claims / len(usable), 4),
            "within_criteria": false_claims / len(usable) <= max_false}
    eligible = {n: r for n, r in results.items() if r["within_criteria"]}
    winner = None
    if eligible:
        best = max(r["correct"] for r in eligible.values())
        leaders = [n for n, r in eligible.items() if r["correct"] == best]
        winner = leaders[0] if len(leaders) == 1 else None
    return {"status": "compared_still_provisional", "winner": winner,
            "denominator": len(usable), "rules": results,
            "auto_activate": False, "production_use": False}


# ------------------------------------------- task 19: benchmark freeze
_REQUIRED_CITIES = (("EC", "Cuenca"), ("AR", "Mendoza"))


def freeze_benchmark_manifest(spec):
    """Freeze grading rules, slices and pass criteria by hash.

    Ready to grade only when both pilot cities meet their distinct
    pure-holdout family quota, no holdout family appears in training,
    and slices/criteria are declared. Freezing never grades, passes
    or authorizes a claim.
    """
    s = spec if isinstance(spec, dict) else {}
    cities = s.get("cities") if isinstance(s.get("cities"), dict) else {}
    problems, quotas = [], {}
    train = set(s.get("train_families") or [])
    for country, city in _REQUIRED_CITIES:
        key = country + "/" + city
        cell = cities.get(key) if isinstance(cities.get(key), dict) else {}
        families = [f for f in (cell.get("holdout_families") or []) if f]
        minimum = cell.get("min_families")
        distinct = sorted(set(families))
        quotas[key] = {"distinct_holdout_families": len(distinct),
                       "min_families": minimum}
        if not isinstance(minimum, int) or minimum <= 0:
            problems.append(key + ":quota_undeclared")
        elif len(distinct) < minimum:
            problems.append(key + ":quota_unmet")
        if len(distinct) != len(families):
            problems.append(key + ":duplicate_families")
        if train.intersection(distinct):
            problems.append(key + ":train_overlap")
    for field in ("slices", "grading_rules", "pass_criteria"):
        if not s.get(field):
            problems.append(field + "_undeclared")
    manifest = {"cities": quotas, "slices": s.get("slices"),
                "grading_rules": s.get("grading_rules"),
                "pass_criteria": s.get("pass_criteria")}
    return {"status": "frozen_ready_to_grade" if not problems
            else "frozen_not_ready",
            "problems": problems, "manifest_hash": _hash(manifest),
            "graded": False, "passed": False, "production_use": False}


# ------------------------------------------- task 22: frozen predictions
def freeze_prediction(record):
    """Freeze one prediction with 30/60/90-day revisit dates."""
    r = record if isinstance(record, dict) else {}
    frozen_on = _valid_date(r.get("frozen_on"))
    complete = bool(r.get("sense_id") and r.get("country")
                    and r.get("city")
                    and r.get("prediction") in ("claim", "abstain")
                    and frozen_on)
    if not complete:
        return {"status": "incomplete_prediction", "production_use": False}
    payload = {k: r.get(k) for k in
               ("sense_id", "country", "city", "prediction", "frozen_on",
                "rule_version")}
    return {"status": "frozen", "prediction_hash": _hash(payload),
            "revisit_on": {str(days): (frozen_on + timedelta(days=days))
                           .isoformat() for days in (30, 60, 90)},
            "production_use": False}


def verify_prediction(record, prediction_hash):
    """A changed prediction never matches its frozen hash."""
    frozen = freeze_prediction(record)
    return frozen.get("status") == "frozen" and \
        frozen.get("prediction_hash") == prediction_hash


def prediction_revisit(record, today, evidence):
    """Judge a due prediction only with fresh unseen evidence.

    Evidence must match sense/country/city, use families unseen at
    freeze time, be dated after freezing, rights-cleared and explicit
    natural use. Otherwise the revisit stays open, never scored.
    """
    r = record if isinstance(record, dict) else {}
    frozen_on, today_d = _valid_date(r.get("frozen_on")), _valid_date(today)
    if not frozen_on or not today_d:
        return {"status": "invalid_dates", "production_use": False}
    elapsed = (today_d - frozen_on).days
    due = [d for d in (30, 60, 90) if elapsed >= d]
    if not due:
        return {"status": "not_due", "elapsed_days": elapsed,
                "production_use": False}
    seen = set(r.get("seen_families") or [])
    fresh = []
    for item in evidence or []:
        if not isinstance(item, dict):
            continue
        observed = _valid_date(item.get("date"))
        if item.get("sense_id") == r.get("sense_id") \
                and item.get("country") == r.get("country") \
                and item.get("city") == r.get("city") \
                and item.get("family") and item["family"] not in seen \
                and observed and observed > frozen_on \
                and item.get("rights_cleared") is True \
                and item.get("natural_use") is True:
            fresh.append(item["family"])
    distinct = sorted(set(fresh))
    return {"status": "judgeable" if distinct else "due_unjudgeable",
            "due_windows": due, "fresh_families": distinct,
            "production_use": False}
