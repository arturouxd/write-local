#!/usr/bin/env python3
import collections,json,pathlib,subprocess,sys
ROOT=pathlib.Path(__file__).parent.parent; HERE=pathlib.Path(__file__).parent
r=json.load(open(HERE/"sense-records.json"))["records"]; c=json.load(open(ROOT/"data/confidence.json")); s=json.load(open(HERE/"summary.json"))
assert dict(collections.Counter(x["tier"] for x in r))==c["tier_counts"]==s["tiers_after"]
assert c["usable_in_production"]==0 and s["observations_added"]==56
new=[o for x in r for o in x["observations"] if o.get("direct_inspection_2026_12_21")]
assert len(new)==56 and all(o["locator"] and o["context_note"] and isinstance(o["natural_use"],bool) for o in new)
assert all(not o["verified_natural_use"] for o in new if o["inspection_basis"]=="summary" or o["natural_use"] is False)
strong={x["expression"] for x in r if x["tier"]=="strongly-corroborated"}; assert strong=={"acequia","topar","zonda"},strong
assert all(x["dated_natural_use_evidence"] for x in r if x["tier"]=="strongly-corroborated")
h1={n:(HERE/n).read_bytes() for n in ["sense-records.json","summary.json"]}
subprocess.run([sys.executable,str(HERE/"build_v80.py")],capture_output=True,check=True)
assert all((HERE/n).read_bytes()==b for n,b in h1.items())
print("v80 direct-inspection regression passed (7 checks)")
