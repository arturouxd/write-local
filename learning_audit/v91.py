"""v91 checklist batch: permission packets, benchmark quotas, recovery drill.

Offline mechanisms only. Permission packets are drafts for Arturo review;
nothing is sent and no source is cleared. Benchmark quotas plan fresh-family
intake without inspecting reserved families. The recovery drill is a
simulation and never counts as real unattended proof.
"""
import copy
import json

from v90 import RIGHTS_REFERENCE_SAMPLE, benchmark_overlap_audit

PILOT_CITIES = ("EC/Cuenca", "AR/Mendoza")


# ------------------------------------------------------- permission packets
def permission_request_packet(row):
    """Draft-only packet asking explicit aggregate-research permission."""
    return {
        "source_id": row["source_id"],
        "place": f"{row['country']}/{row['city']}",
        "status": "draft_not_sent",
        "send_requires": "arturo_explicit_approval_and_named_recipient",
        "requested_scope": {
            "use": "aggregate linguistic research metadata only",
            "stored": ["expression", "city", "date", "creator family",
                       "locator or timestamp", "context classification"],
            "not_stored": ["article text", "transcripts", "lyrics",
                           "scripts", "personal data"],
            "attribution": "source credited in provenance",
            "commercial_product_use": "must be answered explicitly",
            "revocation": "stop future inspection and remove staged leads",
            "expiry": "permission record must carry a review date",
        },
        "current_finding": row["finding"],
        "cleared_for_inspection": False,
        "permission_claim": "none_inferred",
        "production_use": False,
    }


def permission_packet_audit(rows=RIGHTS_REFERENCE_SAMPLE):
    packets = [permission_request_packet(r) for r in rows]
    return {
        "packets": packets,
        "packet_count": len(packets),
        "sent": 0,
        "cleared_for_inspection": 0,
        "next": "Arturo approves recipient and exact text before any send; "
                "a reply clears only when recorded as a dated rights ref.",
        "production_use": False,
    }


# --------------------------------------------------------- benchmark quotas
def benchmark_intake_plan(min_pure_per_city=10, pure_by_city=None, pure_family_ids_by_city=None):
    """Fresh-family shortfall per pilot city; reserve before inspection."""
    if min_pure_per_city < 1:
        raise ValueError("min_pure_per_city must be positive")
    audit = benchmark_overlap_audit()
    pure_by_city = pure_by_city or {}
    ids_by_city = pure_family_ids_by_city or {}
    rows = []
    for place in PILOT_CITIES:
        ids = [str(x).casefold() for x in ids_by_city.get(place, ())]
        pure = len(set(ids)) if ids else 0
        rows.append({
            "place": place,
            "pure_holdout_known": pure,
            "minimum_pure_holdout": min_pure_per_city,
            "fresh_families_still_needed": max(0, min_pure_per_city - pure),
            "rule": "assign holdout before opening content; reserved "
                    "families stay untouched until grading",
        })
    total_needed = sum(r["fresh_families_still_needed"] for r in rows)
    return {
        "current_pack_pure_holdout_total": audit["pure_holdout"],
        "per_city": rows,
        "fresh_families_still_needed_total": total_needed,
        "ready_to_grade": total_needed == 0 and bool(ids_by_city),
        "pass_claimed": False,
        "usable_in_production": 0,
        "channels": ["new local creators", "university/radio partners",
                     "reviewer-submitted source families"],
        "stop_rule": "never inspect a reserved family to fill a quota",
        "production_use": False,
    }


# ---------------------------------------------------------- recovery drill
def recovery_drill():
    """Simulate restart + blocked retry + replay dedupe on a toy state.

    Proves the state logic shape only. Real proof still needs logged
    restart/blocked recovery from unattended runs (task 28 stays open).
    """
    state = {"observations": [], "jobs": {}}
    # cycle 1: one success, one blocked with retry date
    state["observations"].append({"hash": "obs-1", "qualifying": False})
    state["jobs"]["t-blocked"] = {"status": "blocked",
                                  "retry_after": "2026-12-24T00:00:00Z"}
    # restart: serialize and reload, nothing lost
    restored = json.loads(json.dumps(state))
    restart_ok = restored == state
    # replay cycle 1: same observation hash adds no duplicate
    hashes = {o["hash"] for o in restored["observations"]}
    if "obs-1" not in hashes:
        restored["observations"].append({"hash": "obs-1",
                                         "qualifying": False})
    replay_no_duplicates = len(restored["observations"]) == 1
    # blocked job becomes due after retry date and then succeeds
    job = restored["jobs"]["t-blocked"]
    due = "2026-12-24T00:00:01Z" > job["retry_after"]
    if due:
        restored["jobs"]["t-blocked"] = {"status": "done"}
    blocked_recovered_simulated = restored["jobs"]["t-blocked"]["status"] == "done"
    return {
        "simulation_only": True,
        "restart_state_preserved": restart_ok,
        "replay_no_duplicates": replay_no_duplicates,
        "blocked_retry_recovered": blocked_recovered_simulated,
        "real_unattended_proof_complete": False,
        "missing_real_proof": ["logged restart recovery in unattended run",
                               "logged blocked recovery in unattended run"],
        "production_use": False,
    }


# ----------------------------------------------------- weekly delta guard
def weekly_delta_guard(before, after):
    """Compare complete scorecards only on identical cohort denominators."""
    def shape(x):
        if not isinstance(x,dict): return None
        rec=x.get("records"); src=x.get("sources")
        if isinstance(rec,dict) and isinstance(src,dict):
            tiers=rec.get("tiers") or {}
            total=rec.get("total"); stotal=src.get("total")
            cohort=x.get("cohort_id") or (f"records-{total}:sources-{stotal}" if total is not None and stotal is not None else None)
            vals={k:tiers.get(k) for k in ("insufficient","candidate","source-corroborated","strongly-corroborated","conflicting")}
            if cohort and isinstance(total,int) and isinstance(stotal,int) and all(isinstance(v,int) for v in vals.values()) and sum(vals.values())==total:
                vals["usable"]=rec.get("usable_in_production",0)
                return cohort,total,stotal,vals
            return None
        # Legacy flat shape only with explicit cohort + complete tiers.
        vals={k:x.get(k) for k in ("insufficient","candidate","source_corroborated","strongly_provisional","conflicting","usable")}
        if x.get("cohort_id") and isinstance(x.get("records"),int) and isinstance(x.get("sources"),int) and all(isinstance(v,int) for v in vals.values()):
            return x["cohort_id"],x["records"],x["sources"],vals
        return None
    b,a=shape(before),shape(after)
    if not b or not a or b[:3]!=a[:3]:
        return {"status":"denominator_changed_no_delta_claim","learning_claim":None,"production_use":False}
    delta={k:a[3][k]-b[3][k] for k in b[3]}
    return {"status":"comparable_fixed_denominator","cohort_id":b[0],"delta":delta,
            "learning_claim":"tier movement only; accuracy needs benchmark","production_use":False}
