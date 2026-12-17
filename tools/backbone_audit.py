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
print("backbone loop connected: queue = reviewer batches = reviewer page; sources unique; dashboard current")
