#!/usr/bin/env python3
import collections, json, pathlib, sys, subprocess
from build_fix import eligible,natural,recent,qualify,digest,HERE,ROOT,SOURCE
sys.path.insert(0,str(ROOT))
import confidence
from checker import check
def read(p): return json.loads(p.read_text(encoding="utf-8"))
def observation(**kw):
    o=dict(qualifying_for_tier=True,inspection_basis="transcript",natural_use=True,
           locator="02:10",note="context-bearing observation",observed_date="2025-01-01",
           recency="dated-recent",strand_key="creator:test",type="living-video")
    o.update(kw);return o
def fixture():
    q=[observation(strand_key=f"creator:{i}",type="living-video" if i<4 else "living") for i in range(5)]
    return dict(tier="candidate",qualifying_strand_count=0,observations=q,reviewer={},counter_evidence_records=[],capture={},gates={})
before=read(SOURCE)["records"]; r=read(HERE/"sense-records.json")["records"]; summary=read(HERE/"summary.json")
c=read(ROOT/"data/confidence.json");work=read(HERE/"worklist.json")["worklist"]; m=read(HERE/"manifest.json")
tests=[]
def ck(name,condition):
    tests.append(name);assert condition,name
ck("explicit false is not natural despite source genre",not natural(observation(natural_use=False)))
ck("unknown natural is not natural",not natural(observation(natural_use=None)))
ck("missing context isn't evidence",not natural(observation(note="")))
ck("missing locator isn't natural evidence",not natural(observation(locator=None)))
ck("summary never natural by type",not natural(observation(inspection_basis="summary")))
ck("metadata-only cannot enter qualifying strands",not eligible(observation(inspection_basis="public-metadata")))
ck("unknown inspection basis fails closed",not eligible(observation(inspection_basis="unexpected")))
ck("genuine inspected evidence can qualify",natural(observation()))
ck("undated never recent",not recent(observation(observed_date=None)))
ck("invalid and future dates not recent",not recent(observation(observed_date="invalid")) and not recent(observation(observed_date="2027-01-01")))
f=fixture(); ck("five verified independent strands allow provisional tier",qualify(f)["tier"]=="strongly-corroborated")
for i,o in enumerate(f["observations"]): o.update(natural_use=i==0,observed_date=None if i==0 else "2025-01-01")
ck("dated non-natural plus undated natural not strongly corroborated",qualify(f)["tier"]=="source-corroborated")
f=fixture();f["conflict_gate_blocks_use"]=True;f["reviewer"]={"named_yes":10,"no":0}
ck("conflict before votes",qualify(f)["tier"]=="conflicting")
f=fixture();f["reviewer"]={"named_yes":3,"no":0};ck("reviewer tier preserved",qualify(f)["tier"]=="reviewer-corroborated")
ck("all 438 sense identities preserved",{x["sense_id"] for x in before}=={x["sense_id"] for x in r} and len(r)==438)
ck("all observations preserved",sum(len(x["observations"]) for x in before)==sum(len(x["observations"]) for x in r))
ck("all source rights and observation provenance preserved",all(all(all(old.get(k)==new.get(k) for k in ("source_id","url","source_name","strand_key","rights","observed_date","natural_use","note","inspection_basis","counter_evidence")) for old,new in zip(b["observations"],a["observations"])) for b,a in zip(before,r)))
ck("no metadata-only qualifying observation",all(eligible(o) for x in r for o in x["observations"] if o.get("qualifying_for_tier")))
ck("no production claims",c["usable_in_production"]==0 and c["benchmark_gate"]=="not passed" and all(not x["usable_in_production"] for x in r))
ck("three conflict records preserved",sum(x["tier"]=="conflicting" for x in r)==3)
ck("no strong record without dated direct natural use",all(x["dated_natural_use_evidence"] for x in r if x["tier"]=="strongly-corroborated"))
ck("only qualified strands fed to confidence",all(set(x["qualifying_strands"])=={o["strand_key"] for o in x["observations"] if eligible(o)} for x in r))
ck("counts reconciled into product and worklist",dict(collections.Counter(x["tier"] for x in r))==c["tier_counts"]==summary["tiers_after"] and len(work)==summary["worklist_count"])
ck("dashboard matches generated counts",all(f"{k} {v}" in (ROOT/"sources-dashboard.html").read_text() for k,v in c["tier_counts"].items()))
ck("worklist does not score false natural",all(w["score_components"]["dated_natural_talk"]==0 for w in work if "dated, directly inspected natural-use observation with context and locator" in w["missing"]))
ck("checker returns corrected confidence counts and no usable",check("manso", "AR","informal")["confidence"]["tier_counts"]==c["tier_counts"] and check("manso","AR","informal")["confidence"]["usable_in_production"]==0)
ck("manifest source and outputs match",digest(SOURCE)==m["source_sha256"] and all(digest(HERE/n)==h for n,h in m["outputs"].items()))
files=[HERE/n for n in ["sense-records.json","worklist.json","summary.json","manifest.json"]]+[ROOT/"data/confidence.json"]
hashes=[digest(p) for p in files]
subprocess.run([sys.executable,str(HERE/"build_fix.py")],capture_output=True,check=True)
subprocess.run([sys.executable,str(ROOT/"tools/build_confidence.py")],capture_output=True,check=True)
ck("reproducibility exact",hashes==[digest(p) for p in files])
print(f"{len(tests)}/{len(tests)} inspection-fix checks PASS")
