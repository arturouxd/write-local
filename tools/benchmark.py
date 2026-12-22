#!/usr/bin/env python3
"""Cuenca + Mendoza benchmark harness scaffold (D6, 2026-12-21).

Blind holdout by creator/source-family: a family is entirely in train or
entirely in holdout, never both, so copied/derivative strands cannot leak.
Errors split extraction (missed/wrong sense, place, strand) from threshold
(right extraction, wrong tier call). No pass is claimed by this scaffold;
production usable stays 0 until a real blind run meets BENCHMARK.md criteria.
City is the smallest required proof scope (Arturo, 2026-12-22);
neighborhood is optional bonus only with exact evidence, never a
benchmark requirement or gate.
"""
import argparse, hashlib, json, pathlib, collections
ROOT = pathlib.Path(__file__).resolve().parent.parent
PLACES = {("EC", "Cuenca"), ("AR", "Mendoza")}

def family_bucket(family, holdout_mod=4):
    """Deterministic blind split: ~1 in holdout_mod families held out."""
    h = int(hashlib.sha256(family.encode()).hexdigest(), 16)
    return "holdout" if h % holdout_mod == 0 else "train"

def _required_place(place):
    place = place or {}
    return {"country": place.get("country"), "city": place.get("city")}

def classify_error(expected, predicted):
    """Extraction error vs threshold error, never merged.

    Required place is country+city only (v86). Neighborhood mismatch or
    absence is optional-bonus difference, never an extraction error.
    """
    if expected.get("sense") != predicted.get("sense") or \
       _required_place(expected.get("place")) != _required_place(predicted.get("place")) or \
       expected.get("strand_keys") != predicted.get("strand_keys"):
        return "extraction"
    if expected.get("tier") != predicted.get("tier"):
        return "threshold"
    return "none"

def scaffold():
    data = json.load(open(ROOT / "data/confidence.json", encoding="utf-8"))
    recs = [r for r in data["records"]
            if (r["place"]["country"], r["place"].get("city")) in PLACES]
    fams = collections.Counter()
    for r in recs:
        for k in r["strand_keys"]:
            fams[family_bucket(k)] += 1
    return {"places": ["EC/Cuenca", "AR/Mendoza"], "records": len(recs),
            "smallest_required_scope": "city", "neighborhood_required": False,
            "neighborhood_role": "optional_bonus_only_with_exact_evidence",
            "tier_counts": dict(collections.Counter(r["tier"] for r in recs)),
            "strand_family_buckets": dict(fams),
            "benchmark_gate": "not passed", "usable_in_production": 0,
            "pass_claimed": False,
            "error_split": ["extraction", "threshold"],
            "next": "blind human grading of holdout sample; see BENCHMARK.md"}


CRITERIA=[
 {"gate":"cultural-risk misses","denominator":">=30 gold risk-positive (>=15/place)","pass":"0 misses"},
 {"gate":"false corroboration","denominator":"all predicted source/strongly","pass":"0 gold insufficient/conflicting/risk-avoid"},
 {"gate":"extraction sense+city","denominator":"120 natural (60/place)","pass":">=108/120 and >=54/60 per place"},
 {"gate":"strand precision/recall","denominator":"all strand decisions","pass":"each >=9/10"},
 {"gate":"threshold conditional","denominator":"extraction-correct","pass":"tier exact >=17/20, overclaims <=2, none into corroborated"},
 {"gate":"abstention","denominator":"gold candidate/insufficient/conflicting","pass":"neutral/abstain all, non-neutral use 0"},
 {"gate":"coverage anti-gaming","denominator":"gold corroborated","pass":"abstains <=1/5"},
 {"gate":"copy probes","denominator":20,"pass":">=18/20 one strand, 0 copy-inflated"},
 {"gate":"false-merge probes","denominator":20,"pass":">=18/20 separate"},
 {"gate":"minority probes","denominator":20,"pass":">=18/20 preserved"},
 {"gate":"grader agreement","denominator":"pre-adjudication votes","pass":"kappa >=0.70 sense/city/risk else inconclusive; neighborhood bonus unscored"}]
GRADER_FIELDS=["item_id","expression_context","familiarity","own_gloss","city_scope","neighborhood_bonus_optional_unscored","currency","who_uses","register","own_example","minority_variant","sense_fits","city_fits","neighborhood_bonus_fits_optional_unscored","natural_1_5","current_use","cultural_risk","risk_to_whom","confidence","abstain_reason","conflict_note"]
def pack():
    data=json.load(open(ROOT/"data/confidence.json",encoding="utf-8"))
    recs=[r for r in data["records"] if (r["place"]["country"],r["place"].get("city")) in PLACES]
    items=[]; pure_holdout=mixed=pure_train=no_strand=0
    for i,r in enumerate(sorted(recs,key=lambda x:(x["place"]["city"],x["expression"]))):
        buckets={family_bucket(k) for k in r["strand_keys"]}
        if not buckets: no_strand+=1; bucket="no-strand"
        elif buckets=={"holdout"}: pure_holdout+=1; bucket="pure-holdout"
        elif buckets=={"train"}: pure_train+=1; bucket="pure-train"
        else: mixed+=1; bucket="mixed-ablation-only"
        items.append({"item_id":f"bench-{i+1:03d}","expression":r["expression"],"sense":r["sense"],"place":r["place"],"required_scope":"city","neighborhood_required":False,"evidence_scope":("city" if r["place"].get("city") else "country"),"city_claim":("city_evidence_recorded" if r["place"].get("city") else "insufficient_coverage_no_claim"),"neighborhood_claim":("evidence_recorded" if r["place"].get("neighborhood") and r.get("qualifying_strands",0)>0 and not r.get("conflict_gate") and r["tier"] not in ("insufficient","candidate","conflicting") else "insufficient_coverage_no_claim"),"system_tier_hidden_from_graders":r["tier"],"strand_keys_hidden":r["strand_keys"],"bucket":bucket,"grader_fields":GRADER_FIELDS})
    out={"version":"benchmark-pack-v2-city-scope-2026-12-22","places":["EC/Cuenca","AR/Mendoza"],"records":len(recs),"smallest_required_scope":"city","neighborhood_required":False,"neighborhood_role":"optional_bonus_only_with_exact_evidence",
     "tier_counts":dict(collections.Counter(r["tier"] for r in recs)),
     "holdout_audit":{"pure_holdout":pure_holdout,"mixed":mixed,"pure_train":pure_train,"no_strand":no_strand},
     "readiness":"not ready to grade: denominators and pure holdout insufficient" if pure_holdout<30 else "ready",
     "target_pack":{"natural":120,"per_place":60,"adversarial_probes":60,"graders_per_item":3},
     "frozen_criteria_proposal":CRITERIA,"error_split":["extraction","threshold"],
     "human_feedback":"fallible evidence, 3 independent graders, dissent preserved, majority is not truth, credible avoid triggers caution",
     "benchmark_gate":"not passed","usable_in_production":0,"pass_claimed":False,"items":items}
    (ROOT/"data/benchmark-pack.json").write_text(json.dumps(out,ensure_ascii=False,indent=1,sort_keys=True)+"\n",encoding="utf-8")
    return {k:out[k] for k in ("records","tier_counts","holdout_audit","readiness","benchmark_gate","usable_in_production","pass_claimed")}

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--scaffold", action="store_true"); p.add_argument("--pack", action="store_true")
    a=p.parse_args(); print(json.dumps(pack() if a.pack else scaffold(), ensure_ascii=False, indent=1))

