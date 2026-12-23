"""v95 checklist batch: real use, independent claim, error scoring.

Offline mechanisms only (tasks 14, 17, 20). Explanation is never real
use; each claim dimension stands alone; errors and abstentions are
scored separately with fixed denominators. City is the smallest proof
scope; production_use is always False.
"""
from datetime import date

_MODES = {"spontaneous", "quotation", "teaching", "fiction",
          "advertising", "name", "lyrics", "ai_output",
          "counterevidence", "explanation"}


def _valid_date(value):
    try:
        date.fromisoformat(str(value))
        return True
    except (TypeError, ValueError):
        return False


# ------------------------------------------- task 14: real use vs explain
def classify_use_mode(record):
    """Separate real use from explanation and performance.

    Only spontaneous, explicit natural use with city/family/locator/date
    qualifies as real-use evidence. Quotation, teaching, fiction,
    advertising, names, lyrics and explanation are supporting-only.
    AI output is blocked. Counterevidence is preserved as opposing,
    never silently dropped or counted as support.
    """
    r = record if isinstance(record, dict) else {}
    mode = str(r.get("mode") or "").casefold()
    if mode == "ai_output" or r.get("ai_generated") is True:
        return {"mode": "ai_output", "status": "blocked_ai_output",
                "qualifying": False, "production_use": False}
    if mode not in _MODES:
        return {"mode": mode or "unknown", "status": "unknown_mode",
                "qualifying": False, "production_use": False}
    complete = bool(r.get("country") and r.get("city")
                    and r.get("family") and r.get("locator")
                    and _valid_date(r.get("date")))
    if mode == "counterevidence":
        status = "opposing_evidence" if complete else "incomplete"
        return {"mode": mode, "status": status, "qualifying": False,
                "production_use": False}
    if not complete:
        status = "incomplete"
    elif mode == "spontaneous" and r.get("natural_use") is True:
        status = "real_use"
    elif mode == "spontaneous":
        status = "supporting_only_unconfirmed_natural"
    else:
        status = "supporting_only_" + mode
    return {"mode": mode, "status": status,
            "qualifying": status == "real_use",
            "production_use": False}


# ------------------------------------------- task 17: independent claim
_DIMENSIONS = ("meaning", "naturalness", "frequency", "currency",
               "scope", "appropriateness", "independence",
               "contradiction")


def assess_claim_dimensions(record):
    """Assess each claim dimension independently; no blended score.

    A dimension is evidenced only with value + locator, contradicted
    when opposing locator evidence exists, otherwise unknown. Any
    unknown or contradicted dimension keeps the claim abstaining —
    strong meaning evidence never covers missing appropriateness.
    """
    r = record if isinstance(record, dict) else {}
    dims = r.get("dimensions") if isinstance(r.get("dimensions"), dict) else {}
    assessed, unknown, contradicted = {}, [], []
    for dim in _DIMENSIONS:
        cell = dims.get(dim)
        if isinstance(cell, dict) and cell.get("opposing_locator"):
            assessed[dim] = "contradicted"
            contradicted.append(dim)
        elif isinstance(cell, dict) and cell.get("value") and cell.get("locator"):
            assessed[dim] = "evidenced"
        else:
            assessed[dim] = "unknown"
            unknown.append(dim)
    if contradicted:
        decision = "abstain_contradicted"
    elif unknown:
        decision = "abstain_insufficient_dimensions"
    else:
        decision = "all_dimensions_evidenced_still_gated"
    return {"dimensions": assessed, "unknown": unknown,
            "contradicted": contradicted, "decision": decision,
            "production_use": False}


# ------------------------------------------- task 20: errors/abstentions
_ERROR_KINDS = ("extraction", "wrong_sense", "locality", "threshold",
                "false_claim", "unnecessary_abstention")


def score_errors(cases):
    """Score error kinds separately on a fixed denominator.

    Each case: expected (claim/abstain) and predicted (claim/abstain)
    plus optional error_kind. Abstaining on insufficient evidence is
    correct, not an error. Rates are null when denominator is zero —
    never invented. No single blended accuracy number is produced.
    """
    counts = {k: 0 for k in _ERROR_KINDS}
    total = correct_abstentions = correct_claims = 0
    for case in cases or []:
        if not isinstance(case, dict):
            continue
        expected, predicted = case.get("expected"), case.get("predicted")
        if expected not in ("claim", "abstain") or predicted not in ("claim", "abstain"):
            continue
        total += 1
        if expected == "abstain" and predicted == "abstain":
            correct_abstentions += 1
        elif expected == "claim" and predicted == "claim":
            correct_claims += 1
        kind = case.get("error_kind")
        if kind in counts and expected != predicted:
            counts[kind] += 1
        elif expected == "abstain" and predicted == "claim":
            counts["false_claim"] += 1
        elif expected == "claim" and predicted == "abstain":
            counts["unnecessary_abstention"] += 1
    rates = {k: (round(v / total, 4) if total else None)
             for k, v in counts.items()}
    return {"denominator": total, "error_counts": counts,
            "error_rates": rates,
            "correct_abstentions": correct_abstentions,
            "correct_claims": correct_claims,
            "blended_accuracy": None, "production_use": False}
