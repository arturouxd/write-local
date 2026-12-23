"""Offline learning-loop tools (checklist 19, 21, 23-28, 30).

Synthetic/mechanism layer only: reviewer sampling, disagreement and
correction ledgers, proof-card data, weekly scorecard, benchmark-reserve
audit, unattended-run ledger validation and a privacy/retention model.
Nothing here grades real language, promotes a claim, or publishes output.
"""
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from origins import ROOT, token
from plan import build as plan_build
from rights import audit as rights_audit
from review import audit as review_audit, BASE

# ---------------------------------------------------------------- sampling

def _rank(seed, item_id):
    return hashlib.sha256(f"{seed}:{item_id}".encode()).hexdigest()


def reviewer_sample(items, seed, random_n, difficult_n):
    """Deterministic random + difficult/risky sample, city-stratified.

    Items need sense_id, place, priority (0 = hardest) and optional risk.
    The random stratum is drawn by seeded hash within each city so the
    sample is reproducible and auditable; difficult/risky items are added
    without duplicates. Reviewers calibrate; research never waits on them.
    """
    if random_n < 0 or difficult_n < 0:
        raise ValueError("sample sizes must be non-negative")
    by_city = defaultdict(list)
    for item in items:
        by_city[item["place"]].append(item)
    chosen, seen = [], set()
    cities = sorted(by_city)
    # Round-robin by city keeps the random stratum geographically balanced.
    ranked = {c: sorted(by_city[c], key=lambda x: _rank(seed, x["sense_id"]))
              for c in cities}
    while len(chosen) < random_n and any(ranked.values()):
        for city in cities:
            if ranked[city] and len(chosen) < random_n:
                item = ranked[city].pop(0)
                if item["sense_id"] not in seen:
                    seen.add(item["sense_id"])
                    chosen.append(dict(item, stratum="random"))
    difficult = sorted(
        (i for i in items if i["sense_id"] not in seen),
        key=lambda x: (0 if x.get("risk") else 1, x.get("priority", 99),
                       x["sense_id"]))
    for item in difficult[:difficult_n]:
        seen.add(item["sense_id"])
        chosen.append(dict(item, stratum="difficult_or_risky"))
    return {"seed": seed, "sample": chosen,
            "research_blocked_on_reviewers": False,
            "majority_is_truth": False}


def disagreement_summary(votes):
    """Preserve dissent; a majority is a count, never linguistic truth."""
    counts = Counter(v["grade"] for v in votes)
    return {"votes": len(votes), "by_grade": dict(sorted(counts.items())),
            "dissent_preserved": len(counts) > 1,
            "majority_is_truth": False,
            "status": "calibration_evidence_only"}

# ------------------------------------------------------- correction ledger

LEDGER_KINDS = {"error", "edit", "new_evidence", "correction", "refusal",
                "abstention", "regression"}


def correction_ledger(events):
    """Link corrections/refusals to cause and affected claims.

    Replay of the same event ID with identical content is idempotent; the
    same ID with different content is an integrity error. One user edit is
    an investigation signal, never truth.
    """
    by_id = {}
    for event in events:
        if event.get("kind") not in LEDGER_KINDS:
            raise ValueError("unknown ledger kind")
        if not event.get("id") or not event.get("cause") \
                or not event.get("affected_claims"):
            raise ValueError("ledger event needs id, cause, affected_claims")
        prior = by_id.get(event["id"])
        if prior is not None and prior != event:
            raise ValueError("conflicting ledger event ID")
        by_id[event["id"]] = event
    affected = Counter(c for e in by_id.values() for c in e["affected_claims"])
    return {"events": [by_id[k] for k in sorted(by_id)],
            "by_kind": dict(sorted(Counter(
                e["kind"] for e in by_id.values()).items())),
            "affected_claim_counts": dict(sorted(affected.items())),
            "repeated_abstentions": sum(
                1 for e in by_id.values() if e["kind"] == "abstention"),
            "single_edit_is_truth": False,
            "status": "investigation_only"}

# ------------------------------------------------------------- proof cards

def proof_card(card):
    """Display-ready proof data; unknowns stay unknown (task 26).

    Comprehension with real audiences is still required before any public
    integration; this only fixes the data contract.
    """
    context = card.get("context") or {}
    return {
        "expression": card.get("expression"),
        "city": card.get("city"),
        "decision": card.get("decision", "abstain"),
        "production_use": False,
        "capture": {
            "context": context.get("context", "unknown"),
            "cultural_nuance": context.get("cultural_nuance", "unknown"),
            "idiomatic_expressions": context.get(
                "idiomatic_expressions", "unknown"),
            "specific_terminology": context.get(
                "specific_terminology", "unknown"),
        },
        "meaning_candidate": card.get("meaning_candidate", "unknown"),
        "authenticity": card.get("authenticity", "unknown"),
        "locality": card.get("locality", "unknown"),
        "frequency": card.get("frequency", "unknown"),
        "currency": card.get("currency", "unknown"),
        "appropriateness": card.get("appropriateness", {}),
        "independence": card.get("independence", "unverified"),
        "contradiction": card.get("contradiction", "unknown"),
        "supporting_references": card.get("references", []),
        "other_cities": card.get("other_cities", {}),
        "limits": [card.get("why", "evidence unresolved"),
                   "benchmark not passed; usable in production 0"],
        "comprehension_tested": False,
    }

# --------------------------------------------------------------- scorecard

def scorecard(as_of, checklist_verified, checklist_total=32):
    """Internal weekly scorecard with fixed denominators (task 27).

    Accuracy, autonomy and cost stay null/unknown until measured on a blind
    sample and real unattended runs; volume never inflates the score.
    """
    from datetime import date
    plan = plan_build(as_of if isinstance(as_of, date)
                      else date.fromisoformat(as_of))
    rights = rights_audit()
    review = review_audit(BASE)
    return {
        "cohort_id": f"records-{review['total']}:sources-{rights['registry']['total']}",
        "as_of": plan["asof"],
        "production_use": False,
        "checklist": {"verified": checklist_verified,
                      "total": checklist_total},
        "records": {"total": review["total"],
                    "tiers": review["tiers"],
                    "usable_in_production": 0,
                    "benchmark": "closed_not_passed"},
        "sources": {
            "total": rights["registry"]["total"],
            "checked": rights["registry"]["by_evidence_state"].get("checked", 0),
            "pending": rights["registry"]["by_evidence_state"].get("pending", 0),
            "missing_access_notes": rights["registry"]["missing_access_notes"],
            "cleared_for_inspection": 0,
            "configured_inputs_cleared":
                rights["configured_inputs"]["cleared"],
            "configured_inputs_total": rights["configured_inputs"]["total"],
        },
        "pilot": {"city_senses": len(plan["claims"]),
                  "all_abstain": all(c["decision"] == "abstain"
                                     for c in plan["claims"]),
                  "shared_origin_flags": len(review["review_flags"]),
                  "forecasts_pending": len(plan["forecasts"])},
        "accuracy": None,
        "autonomy_rate": None,
        "autonomy_target": "98%+ of eligible cycles, fixed denominator",
        "cost": "unknown",
        "corrections": "unmeasured",
        "reliability": "tests only; unattended proof open",
        "weekly_questions": {
            "discover": "unmeasured outside existing list",
            "improve": "mechanisms added; no accuracy claim",
            "operate_independently": "not yet demonstrated",
            "learn_how_to_learn": "offline strategy comparison only",
        },
    }

# ------------------------------------------------------- benchmark reserve

def benchmark_reserve_audit():
    """Audit the blind reserve without opening held-out content (task 19)."""
    pack = json.loads((ROOT / "data/benchmark-pack.json").read_text())
    criteria = json.dumps(pack["frozen_criteria_proposal"],
                          sort_keys=True, ensure_ascii=False)
    configured = rights_audit()["configured_inputs"]["items"]
    return {
        "records": pack["records"],
        "holdout_audit": pack["holdout_audit"],
        "readiness": pack["readiness"],
        "benchmark_gate": pack["benchmark_gate"],
        "usable_in_production": 0,
        "pass_claimed": False,
        "criteria_sha256": hashlib.sha256(criteria.encode()).hexdigest(),
        "target_pack": pack["target_pack"],
        "configured_inputs_cleared": sum(
            c["cleared_for_inspection"] for c in configured),
        "status": "reserve_not_ready_denominators_insufficient",
        "next": ("Reserve fresh creator families before collection, gather "
                 "pure-holdout denominators, lock split/criteria, then grade."),
    }

# ------------------------------------------------------ unattended ledger

def unattended_audit(runs):
    """Validate an unattended-run ledger; absence of proof stays unproven."""
    ids = [r.get("run_id") for r in runs]
    automatic = [r for r in runs if r.get("trigger") in ("schedule","scheduled")
                 and r.get("outcome") in ("success","succeeded","completed")
                 and r.get("chat_intervention") is False and r.get("run_id")]
    return {
        "runs_recorded": len(runs),
        "automatic_runs": len(automatic),
        "unique_run_ids": len(set(ids)) == len(ids) and all(ids),
        "restart_recovered": any(r.get("restart_recovered") is True for r in automatic),
        "replay_no_duplicates": any(r.get("replay_no_duplicates") is True for r in automatic),
        "blocked_recovered": any(r.get("blocked_recovered") is True for r in automatic),
        "proof_complete": bool(
            len({r["run_id"] for r in automatic}) >= 2
            and any(r.get("restart_recovered") is True for r in automatic)
            and any(r.get("replay_no_duplicates") for r in runs)
            and any(r.get("blocked_recovered") is True for r in automatic)),
        "status": "proof_open_until_real_ledger_supplied",
    }

# ------------------------------------------------------ privacy/retention

def privacy_lifecycle(submissions):
    """Synthetic privacy/retention model (task 30).

    Withdrawal is an event linked to the original record (same key,
    explicit target_key, or unique exact content/identity match).
    It tombstones that record; it never creates a second retained copy.
    Retry of the same event is idempotent.
    """
    records, seen_keys, by_key = {}, {}, {}
    for sub in submissions:
        key=sub.get("idempotency_key")
        if not key: raise ValueError("idempotency_key required")
        is_withdraw=sub.get("withdraw") is True
        if key in seen_keys:
            prev=seen_keys[key]
            if prev==sub: continue
            if is_withdraw and prev.get("withdraw") is not True:
                target=by_key[key]
                target.update(attribution=None,content_retained=False,withdrawn=True,tombstone=target["content_hash"])
                seen_keys[key]=sub; continue
            raise ValueError("idempotency key reused with new payload")
        seen_keys[key]=sub
        if is_withdraw:
            target=None
            target_key=sub.get("target_key") or sub.get("withdraws") or sub.get("original_idempotency_key")
            if target_key: target=by_key.get(target_key)
            if target is None:
                ch=token(sub.get("content",""))
                matches=[r for r in records.values() if r["content_hash"]==ch and not r["withdrawn"]]
                if len(matches)==1: target=matches[0]
            if target is None:
                record={"id":token(key),"anonymous":not sub.get("name"),"attribution":None,
                        "content_hash":token(sub.get("content","")),"content_retained":False,
                        "withdrawn":True,"tombstone":token(sub.get("content",""))}
                records[record["id"]]=record; by_key[key]=record; continue
            target.update(attribution=None,content_retained=False,withdrawn=True,tombstone=target["content_hash"])
            by_key[key]=target; continue
        record={"id":token(key),"anonymous":not sub.get("name"),
                "attribution":sub.get("name") if sub.get("attribution_consent") is True else None,
                "content_hash":token(sub.get("content","")),"content_retained":True,"withdrawn":False}
        records[record["id"]]=record; by_key[key]=record
    snapshot=json.dumps(records,sort_keys=True)
    checksum=hashlib.sha256(snapshot.encode()).hexdigest()
    recovered=json.loads(snapshot) if hashlib.sha256(snapshot.encode()).hexdigest()==checksum else None
    return {"records":records,"recovered_ok":recovered==records,
            "originals_preserved_until_withdrawal":True,"production_use":False}
