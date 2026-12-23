"""v89 checklist batch: rights sample, fresh reserve, unattended proof.

Offline mechanisms only. Nothing here clears a source, grades language,
promotes a claim, or publishes output. A rights record clears only with a
complete, explicit, dated reference; benchmark reserve assignment happens
before collection; unattended proof requires a real ledger.
"""
import hashlib
import re
from datetime import date
from urllib.parse import urlsplit

from rights import audit as rights_audit

# ---------------------------------------------------------- rights sample

REQUIRED_RIGHTS_FIELDS = (
    "source_id", "city", "country", "rights_ref", "licence_or_terms",
    "aggregate_research_use", "consent_basis", "checked_on", "checked_by",
)


def rights_sample_worksheet(limit=12):
    """Deterministic first sample from the verification queue (task 08).

    Every row starts unverified and uncleared. Filling a row requires
    checking the actual licence/terms; public availability never clears.
    """
    queue = rights_audit()["verification_queue"]
    rows = []
    for item in queue[:limit]:
        rows.append({
            "queue_kind": item["kind"],
            "id": item.get("id") or item.get("row"),
            "name": item.get("name"),
            "city": item.get("city"),
            "country": item.get("country"),
            "question": item["question"],
            "required_fields": list(REQUIRED_RIGHTS_FIELDS),
            "status": "unverified",
            "cleared_for_inspection": False,
            "permission_claim": "none_inferred",
        })
    return {"sample_size": len(rows), "rows": rows,
            "cleared": 0, "production_use": False,
            "next": "Verify each row against its actual licence/terms and "
                    "record a dated https rights_ref, or keep it blocked."}


def validate_rights_reference(record):
    """Strict clearance check for one completed rights record.

    Clears only when every field is present, the reference is https, the
    check date is a real past-or-today date, and aggregate research use
    is explicitly allowed. Anything else stays blocked with reasons.
    """
    reasons = []
    for field in REQUIRED_RIGHTS_FIELDS:
        if record.get(field) in (None, "", [], {}):
            reasons.append("missing:" + field)
    ref = record.get("rights_ref") or ""
    if ref and urlsplit(ref).scheme != "https":
        reasons.append("rights_ref_not_https")
    if record.get("aggregate_research_use") is not True:
        reasons.append("aggregate_use_not_explicitly_allowed")
    checked = record.get("checked_on")
    if checked:
        try:
            if date.fromisoformat(str(checked)) > date.today():
                reasons.append("checked_on_in_future")
        except ValueError:
            reasons.append("checked_on_not_a_date")
    return {"cleared_for_inspection": not reasons,
            "blocked_reasons": reasons,
            "permission_claim": "explicit_reference" if not reasons
            else "none_inferred"}

# ------------------------------------------------- fresh benchmark reserve


def reserve_fresh_families(candidates, known_families, seed,
                           holdout_percent=30, min_per_city=10):
    """Assign fresh creator families to holdout before collection (task 19).

    Candidates need family, city, country. Families already known (train,
    existing holdout, or previously inspected) are excluded untouched.
    Assignment is a seeded hash bucket, reproducible and auditable.
    Readiness stays false until each pilot city reaches min_per_city
    pure-holdout families; assignment alone is not a benchmark pass.
    """
    if not 0 < holdout_percent < 100:
        raise ValueError("holdout_percent must be between 1 and 99")
    known = {str(f).casefold() for f in known_families}
    holdout, research, excluded = [], [], []
    seen = set()
    for cand in candidates:
        family = str(cand.get("family") or "").strip()
        key = family.casefold()
        if not family or not cand.get("city") or not cand.get("country"):
            excluded.append(dict(cand, reason="missing_family_or_city"))
            continue
        if key in known:
            excluded.append(dict(cand, reason="known_family_not_fresh"))
            continue
        if key in seen:
            excluded.append(dict(cand, reason="duplicate_family"))
            continue
        seen.add(key)
        bucket = int(hashlib.sha256(
            f"{seed}:{key}".encode()).hexdigest()[:8], 16) % 100
        row = dict(cand, bucket=bucket)
        if bucket < holdout_percent:
            holdout.append(dict(row, split="holdout_reserved_untouched"))
        else:
            research.append(dict(row, split="research"))
    per_city = {}
    for row in holdout:
        place = f"{row['country']}/{row['city']}"
        per_city[place] = per_city.get(place, 0) + 1
    ready = bool(per_city) and all(
        n >= min_per_city for n in per_city.values())
    return {"holdout": holdout, "research": research, "excluded": excluded,
            "holdout_per_city": dict(sorted(per_city.items())),
            "min_per_city": min_per_city,
            "ready_to_grade": ready,
            "pass_claimed": False, "usable_in_production": 0,
            "status": "reserve_assigned_before_collection" if holdout
            else "no_fresh_families_reserved"}

# ------------------------------------------------------ unattended proof

_RUN_RE = re.compile(r"(?<!replay_)run_id=([0-9a-f]{16,})")
_REPLAY_RE = re.compile(r"replay_run_id=([0-9a-f]{16,})")


def unattended_proof_from_log(text):
    """Extract proof facts from a real shadow/automation run log (task 28).

    Counts distinct run IDs, replay IDs with no-duplicate evidence, and
    blind/family rejections. Restart and blocked recovery are claimed
    only when the log says so; absence stays unproven.
    """
    runs = _RUN_RE.findall(text)
    replays = _REPLAY_RE.findall(text)
    return {
        "runs_recorded": len(runs),
        "unique_run_ids": len(set(runs)),
        "replay_runs": len(replays),
        "replay_no_duplicates": "no duplicates" in text,
        "blind_rejections_logged": text.count("blind_family_reserved"),
        "family_duplicate_rejections_logged":
            text.count("family_duplicate"),
        "restart_recovered": "restart_recovered" in text
        or "restart recovered" in text,
        "blocked_recovered": "blocked_recovered" in text
        or "blocked recovered" in text,
        "proof_complete": bool(
            len(set(runs)) >= 2 and replays
            and "no duplicates" in text
            and ("restart_recovered" in text
                 or "restart recovered" in text)
            and ("blocked_recovered" in text
                 or "blocked recovered" in text)),
        "status": "proof_open_until_restart_and_blocked_recovery_logged",
        "production_use": False,
    }
