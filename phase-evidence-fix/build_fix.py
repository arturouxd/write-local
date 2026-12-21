#!/usr/bin/env python3
"""Reconcile Minga inspection-fix + evidence-fix1 onto v78 targeted records. v4/original preserved."""
import collections, copy, datetime, hashlib, json, pathlib
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = ROOT / "phase-derived-v4/sense-records-v4.json"
RULES = "derived-rules-v2+targeted-v4-2026-12-21+inspection-fix-v1+evidence-classification-fix"
UNVERIFIED = {None, "", "unknown", "not-recorded", "not-inspected", "metadata", "public-metadata", "catalogue"}
DIRECT = {"transcript", "full-text", "audio-listened", "video-watched", "direct-observation"}
FIRST_PROOF = {("EC", "Cuenca"), ("AR", "Mendoza")}

def eligible(o):
    return o.get("qualifying_for_tier") is True and o.get("inspection_basis") in DIRECT | {"summary"}

def natural(o):
    # Source genre does not establish observed usage. False/unknown is not true.
    return (eligible(o) and o.get("natural_use") is True
            and o.get("inspection_basis") in DIRECT
            and bool(o.get("locator") or o.get("timecode") or o.get("evidence_locator"))
            and bool(o.get("context_note") or o.get("note")))

def recent(o):
    # Keep the existing dated-recent rule but never substitute the hunt date.
    d = o.get("observed_date")
    if not eligible(o) or o.get("recency") != "dated-recent" or not d:
        return False
    try:
        return datetime.date(2024, 1, 1) <= datetime.date.fromisoformat(d) <= datetime.date(2026, 12, 21)
    except (TypeError, ValueError):
        return False

def qualify(record):
    r = copy.deepcopy(record)
    r["tier_before_inspection_fix"] = r["tier"]
    r["qualifying_strands_before_inspection_fix"] = r["qualifying_strand_count"]
    for o in r["observations"]:
        if o.get("qualifying_for_tier") is True and not eligible(o):
            o["qualifying_before_inspection_fix"] = True
            o["qualifying_for_tier"] = False
            o["tier_role"] = "supporting-only-cannot-raise-tier"
            o["supporting_reason"] = "inspection basis missing or metadata-only; inspect context-bearing evidence before qualification"
        # Do not rewrite the original assertion; expose whether it is verified.
        o["verified_natural_use"] = natural(o)
        o["evidence_classification"] = {
            "source_type": o.get("type"), "inspection_basis": o.get("inspection_basis"),
            "metadata_only": o.get("inspection_basis") in {"public-metadata","metadata"},
            "basis_debt": o.get("inspection_basis") not in DIRECT | {"summary"},
            "natural_use_explicit": o.get("natural_use") if isinstance(o.get("natural_use"), bool) else None,
            "verified_natural_use": o["verified_natural_use"],
            "date_basis": "recorded-observed-date" if o.get("observed_date") else "undated-never-recent",
            "locator_status": "evidence-locator" if (o.get("locator") or o.get("timecode") or o.get("evidence_locator")) else "url-only-not-locator" if o.get("url") else "no-locator",
            "scope_place_label_type": o.get("place_label_type")}
    q = [o for o in r["observations"] if eligible(o)]
    strands = sorted({o["strand_key"] for o in q})
    types = sorted({o["type"] for o in q})
    nat = any(natural(o) for o in q)
    rec = any(recent(o) for o in q)
    dated_nat = any(natural(o) and recent(o) for o in q)
    counter = r.get("counter_evidence_records") or []
    conflict = bool(r.get("conflict_gate_blocks_use")) or any(
        c.get("material") and c.get("status") == "unresolved" and c.get("gates_promotion") for c in counter)
    v = r.get("reviewer") or {}; yes = v.get("named_yes") or 0; no = v.get("no") or 0
    if conflict: tier = "conflicting"
    elif yes >= 10 and yes > no: tier = "reviewer-validated"
    elif yes >= 3 and yes > no: tier = "reviewer-corroborated"
    elif len([s for s in strands if s != "unknown-creator"]) >= 5 and len(types) >= 2 and dated_nat and not counter: tier = "strongly-corroborated"
    elif len(strands) >= 3: tier = "source-corroborated"
    elif len(strands) == 2 or (len(strands) == 1 and nat): tier = "candidate"
    else: tier = "insufficient"
    r.update(tier=tier, qualifying_strands=strands, strands=strands, strand_count=len(strands),
             qualifying_strand_count=len(strands), source_types=types,
             supporting_observation_count=len(r["observations"])-len(q), natural_use_evidence=nat,
             recent_evidence=rec, has_dated_recent=rec, dated_natural_use_evidence=dated_nat,
             conflict_gate_blocks_use=conflict, usable_in_production=False, rules_version=RULES, natural_talk_evidence=nat, list_only=bool(q) and not nat)
    # Existing capture claims use old strand counts; update the specific terminology facet.
    cap = r.get("capture") or {}
    if cap.get("specific_terminology", {}).get("state") == "captured":
        cap["specific_terminology"] = {"state": "captured" if q else "insufficient",
            "evidence": f"{len(strands)} qualifying strand(s); provisional, benchmark closed"}
    if "idiomatic_expressions" in cap and not q and cap["idiomatic_expressions"].get("state") == "captured":
        cap["idiomatic_expressions"] = {"state": "insufficient", "evidence": "no qualifying observation after inspection fix"}
    # Reflect requalification in existing gates; never open benchmark.
    if isinstance(r.get("gates"), dict):
        r["gates"].update(quality=bool(q), conflict_clear=not conflict, benchmark_passed=False)
    return r

def worklist(records):
    result=[]
    for r in records:
        if r["tier"] in {"strongly-corroborated","reviewer-validated","reviewer-corroborated","conflicting"}: continue
        place=(r["place"]["country"],r["place"].get("city"))
        q=r["qualifying_strand_count"]; supp=r["supporting_observation_count"]
        # Include target-place records needing inspection instead of hiding their downgrades.
        if q < 2 and not (place in FIRST_PROOF and (q or supp)): continue
        comps={"first_proof_place":30 if place in FIRST_PROOF else 0,
               "dated_natural_talk":25 if r["dated_natural_use_evidence"] else 0,
               "natural_talk":15 if r["natural_use_evidence"] else 0,
               "dated_recent":15 if r["recent_evidence"] else 0,
               "city_scope":15 if place[1] else 0,"type_diversity":5*len(r["source_types"]),
               "qualifying_strands":5*q,"supporting_leads":min(10,2*supp)}
        missing=[]
        if q<3: missing.append(f"{3-q} qualifying independent strand(s) to source-corroborated")
        if not r["dated_natural_use_evidence"]: missing.append("dated, directly inspected natural-use observation with context and locator")
        if not place[1]: missing.append("city scope")
        if supp: missing.append("inspect supporting leads or obtain verified alternatives")
        result.append(dict(sense_id=r["sense_id"],expression=r["expression"],place=r["place"],
            tier=r["tier"],qualifying_strand_count=q,supporting_observation_count=supp,
            source_types=r["source_types"],quality_score=sum(comps.values()),score_components=comps,missing=missing))
    result.sort(key=lambda x:(-x["quality_score"],x["expression"].casefold(),x["place"]["country"],x["sense_id"]))
    for i,w in enumerate(result,1): w["rank"]=i
    return result

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(name, obj):
    (HERE/name).write_text(json.dumps(obj,ensure_ascii=False,indent=1,sort_keys=True)+"\n",encoding="utf-8")

def main():
    before=json.loads(SOURCE.read_text(encoding="utf-8"))["records"]
    after=[qualify(r) for r in before]; work=worklist(after)
    counts=lambda rs: dict(sorted(collections.Counter(r["tier"] for r in rs).items()))
    changes=[{"sense_id":r["sense_id"],"expression":r["expression"],"place":r["place"],
              "before":r["tier_before_inspection_fix"],"after":r["tier"],
              "strands_before":r["qualifying_strands_before_inspection_fix"],"strands_after":r["qualifying_strand_count"]}
             for r in after if r["tier"]!=r["tier_before_inspection_fix"] or r["qualifying_strand_count"]!=r["qualifying_strands_before_inspection_fix"]]
    summary=dict(rules_version=RULES,records=len(after),tiers_before=counts(before),tiers_after=counts(after),
                 observations_reclassified=sum(o.get("qualifying_before_inspection_fix") is True for r in after for o in r["observations"]),
                 changes=changes,worklist_count=len(work),benchmark_gate="not passed",usable_in_production=0)
    dump("sense-records.json",{"rules_version":RULES,"records":after})
    dump("worklist.json",{"rules_version":RULES,"worklist":work})
    dump("summary.json",summary)
    dump("manifest.json",{"rules_version":RULES,"source_sha256":digest(SOURCE),"builder_sha256":digest(pathlib.Path(__file__)),
                        "outputs":{n:digest(HERE/n) for n in ["sense-records.json","worklist.json","summary.json"]}})
    print(json.dumps({k:v for k,v in summary.items() if k!="changes"},indent=1))
if __name__=="__main__": main()
