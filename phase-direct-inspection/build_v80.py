#!/usr/bin/env python3
"""v80 direct-inspection digestion: add inspected observations, requalify v79 rules."""
import collections, copy, datetime, hashlib, json, pathlib
HERE=pathlib.Path(__file__).parent; ROOT=HERE.parent
RULES="v79-inspection-fix+direct-inspection-2026-12-21"
DIRECT={"transcript","full-text","audio-listened","video-watched","direct-observation"}
def eligible(o): return o.get("qualifying_for_tier") is True and o.get("inspection_basis") in DIRECT|{"summary"}
def natural(o): return eligible(o) and o.get("natural_use") is True and o.get("inspection_basis") in DIRECT and bool(o.get("locator")) and bool(o.get("context_note"))
def recent(o):
 d=o.get("observed_date")
 if not eligible(o) or not d: return False
 try: return datetime.date(2024,1,1)<=datetime.date.fromisoformat(d)<=datetime.date(2026,12,21)
 except: return False
def qualify(r):
 q=[o for o in r["observations"] if eligible(o)]
 strands=sorted({o["strand_key"] for o in q}); types=sorted({o["type"] for o in q})
 nat=any(natural(o) for o in q); rec=any(recent(o) for o in q); dn=any(natural(o) and recent(o) for o in q)
 counter=r.get("counter_evidence_records") or []
 conflict=bool(r.get("conflict_gate_blocks_use")) or any(c.get("material") and c.get("status")=="unresolved" and c.get("gates_promotion") for c in counter)
 v=r.get("reviewer") or {}; yes=v.get("named_yes") or 0; no=v.get("no") or 0
 if conflict: tier="conflicting"
 elif yes>=10 and yes>no: tier="reviewer-validated"
 elif yes>=3 and yes>no: tier="reviewer-corroborated"
 elif len([s for s in strands if s!="unknown-creator"])>=5 and len(types)>=2 and dn and not counter: tier="strongly-corroborated"
 elif len(strands)>=3: tier="source-corroborated"
 elif len(strands)==2 or (len(strands)==1 and nat): tier="candidate"
 else: tier="insufficient"
 r.update(tier=tier,qualifying_strands=strands,strands=strands,strand_count=len(strands),qualifying_strand_count=len(strands),source_types=types,supporting_observation_count=len(r["observations"])-len(q),natural_use_evidence=nat,recent_evidence=rec,has_dated_recent=rec,dated_natural_use_evidence=dn,conflict_gate_blocks_use=conflict,usable_in_production=False,rules_version=RULES,natural_talk_evidence=nat,list_only=bool(q) and not nat)
 for o in r["observations"]: o["verified_natural_use"]=natural(o)
 cap=r.get("capture") or {}
 if "specific_terminology" in cap: cap["specific_terminology"]={"state":"captured" if q else "insufficient","evidence":f"{len(strands)} qualifying strand(s); provisional, benchmark closed"}
 if "idiomatic_expressions" in cap and q: cap["idiomatic_expressions"]={"state":"captured","evidence":f"{len(strands)} qualifying strand(s) direct-inspected"}
 return r
def main():
 src=json.load(open(ROOT/"phase-evidence-fix/sense-records.json"))["records"]
 obs=json.load(open(HERE/"observations.json"))
 before={r["sense_id"]:(r["tier"],r["qualifying_strand_count"]) for r in src}
 recs=copy.deepcopy(src); idx={(r["expression"],r["place"].get("city")):r for r in recs}
 added=0
 for expr,city,strand,date,basis,nat,typ,url,loc,ctx in obs["observations"]:
  r=idx[(expr,city)]
  if any(o.get("url")==url and o.get("strand_key")==strand and o.get("direct_inspection_2026_12_21") for o in r["observations"]): continue
  r["observations"].append({"strand_key":strand,"observed_date":date,"inspection_basis":basis,"natural_use":nat,"type":typ,"url":url,"locator":loc,"context_note":ctx,"qualifying_for_tier":True,"tier_role":"qualifying","place_label_type":"about/set-in/creator-from as inspected","direct_inspection_2026_12_21":True,"rights":"unknown-aggregate-only"})
  added+=1
 recs=[qualify(r) for r in recs]
 counts=lambda rs:dict(sorted(collections.Counter(r["tier"] for r in rs).items()))
 changes=[{"expression":r["expression"],"place":r["place"],"before":before[r["sense_id"]][0],"after":r["tier"],"strands_before":before[r["sense_id"]][1],"strands_after":r["qualifying_strand_count"],"dated_natural":r["dated_natural_use_evidence"]} for r in recs if before[r["sense_id"]]!=(r["tier"],r["qualifying_strand_count"])]
 # worklist Cuenca/Mendoza needing strands or dated natural
 work=[]
 for r in recs:
  if r["place"].get("city") in ("Cuenca","Mendoza") and r["tier"] not in ("strongly-corroborated","conflicting"):
   work.append({"expression":r["expression"],"place":r["place"],"tier":r["tier"],"qualifying_strands":r["qualifying_strand_count"],"dated_natural":r["dated_natural_use_evidence"],"missing":([] if r["qualifying_strand_count"]>=3 else [f"{3-r['qualifying_strand_count']} strand(s) to source"])+([] if r["dated_natural_use_evidence"] else ["dated direct natural use"])})
 work.sort(key=lambda x:(x["place"]["city"],-x["qualifying_strands"],x["expression"]))
 summary={"rules_version":RULES,"records":len(recs),"tiers_before":counts(src),"tiers_after":counts(recs),"observations_added":added,"inspected":obs["inspected"],"changes":changes,"worklist_count":len(work),"benchmark":{"scoped_cuenca_mendoza":37,"pure_holdout":0,"readiness":"not ready to grade; new families used as train, reserve fresh families for holdout"},"usable_in_production":0,"pending_sources":74,"pending_note":"47 social/video listening, 20 radio/podcast episode+listening, only ASALE direct text country-level"}
 for name,obj in [("sense-records.json",{"rules_version":RULES,"records":recs}),("worklist.json",{"rules_version":RULES,"worklist":work}),("summary.json",summary)]:
  (HERE/name).write_text(json.dumps(obj,ensure_ascii=False,indent=1,sort_keys=True)+"\n")
 manifest={"rules_version":RULES,"outputs":{n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in ["sense-records.json","worklist.json","summary.json","observations.json"]}}
 (HERE/"manifest.json").write_text(json.dumps(manifest,indent=1,sort_keys=True)+"\n")
 print(json.dumps({k:v for k,v in summary.items() if k!="changes"},indent=1)); print("changes",len(changes))
 for c in changes: print(c)
if __name__=="__main__": main()
