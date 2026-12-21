"""Backbone audit: collect -> cross-reference -> qualify. Bulletproof checks."""
import json,pathlib,re,collections
root=pathlib.Path(__file__).resolve().parent.parent
def load(p):
 try:return json.load(open(root/p))
 except Exception as e:return {"_error":str(e)}
q=load("data/candidate-queue.json"); rq=load("data/reviewer-queue.json"); qe=load("data/quorum-evidence.json")
sources=load("data/sources-registry.json"); exam=load("data/grade-exam.json"); dash=load("data/source-dashboard-summary.json")
src=sources.get("sources",[])
checks=[("queue candidates",len(q.get("candidates",[]))),("reviewer batches words",sum(len(v) for v in rq.get("batches",{}).values())),("video quorum records",len(qe.get("evidence",[]))),("sources registered",len(src)),("grade exam texts",len(exam.get("items",[])))]
for name,n in checks: print(name,n)
assert checks[0][1]==checks[1][1], "queue != reviewer batches: loop broken"
urls=[s["url"].rstrip("/") for s in src if s.get("url")]
assert len(urls)==len(set(urls)), "duplicate source URLs in registry"
keys=[(c["place"]["country"],c["place"].get("city",""),c["term"].lower()) for c in q.get("candidates",[])]
assert len(keys)==len(set(keys)), "duplicate candidate queue place+term"
# reviewer page must actually offer every queued candidate (connect loop end-to-end)
rev=(root/"reviewer.html").read_text(encoding="utf-8")
places=json.loads(re.search(r"const PLACES=(\{.*?\});const EXAM=",rev,re.S).group(1))
names={"EC":"Ecuador","MX":"Mexico","AR":"Argentina","AU":"Australia"}
for c in q.get("candidates",[]):
    offered={e["term"].lower() for e in places[names[c["place"]["country"]]]}
    assert c["term"].lower() in offered, f"queued candidate not offered to reviewers: {c['place']} {c['term']}"
for e in qe.get("evidence",[]):
    if e.get("living_use")=="corroborated":
        distinct={x for x in e.get("places",[]) if x and not x.endswith("/")}
        assert e["videos"]>=3 and len(e.get("creators",[]))>=2 and len(distinct)==1, f"corroborated without quorum: {e}"
if dash and "_error" not in dash:
    assert dash["sources"]==len(src) and dash["queue"]==len(q.get("candidates",[])), "dashboard summary stale: rerun build_source_dashboard.py"

# v74 grade exam: 10 texts per place, reviewer EXAM identical to data file
import collections as _c
_items=exam.get("items",[])
assert len(_items)==40 and len({e["id"] for e in _items})==40, "grade exam must be 40 unique texts"
assert set(_c.Counter((e["country"],e["city"]) for e in _items).values())=={10}, "grade exam must be 10 per place"
_embedded=json.loads(re.search(r"const EXAM=(\[.*?\]);\s*const KEY=",rev,re.S).group(1))
assert _embedded==_items, "reviewer EXAM != data/grade-exam.json"
# v76 digestion: every pending source carries an explicit structured
# pending_reason; checked sources must not still claim one.
for _s in src:
    if _s.get("evidence_state") == "pending":
        assert _s.get("pending_reason"), f"pending source without reason: {_s.get('name')}"
    if _s.get("evidence_state") == "checked":
        assert not _s.get("pending_reason"), f"checked source still pending_reason: {_s.get('name')}"
print("pending reasons recorded:", sum(1 for _s in src if _s.get("evidence_state")=="pending"))
print("backbone loop connected: grade exam 40 = reviewer EXAM;  queue = reviewer batches = reviewer page; sources unique; dashboard current")
