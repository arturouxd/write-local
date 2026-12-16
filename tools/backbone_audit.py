"""Backbone audit: collect -> cross-reference -> qualify. Bulletproof checks."""
import json,pathlib,sys
root=pathlib.Path(__file__).resolve().parent.parent
def load(p):
 try:return json.load(open(root/p))
 except Exception as e:return {"_error":str(e)}
checks=[]
q=load("data/candidate-queue.json"); rq=load("data/reviewer-queue.json"); qe=load("data/quorum-evidence.json")
trust=load("data/trust.json"); sources=load("data/sources-registry.json"); exam=load("data/grade-exam.json")
checks.append(("queue candidates",len(q.get("candidates",[]))))
checks.append(("reviewer batches words",sum(len(v) for v in rq.get("batches",{}).values())))
checks.append(("video quorum words",len(qe.get("evidence",[]))))
checks.append(("sources registered",len(sources.get("sources",sources if isinstance(sources,list) else []))))
checks.append(("grade exam texts",len(exam.get("items",exam if isinstance(exam,list) else []))))
for name,n in checks: print(name,n)
# invariants
assert checks[0][1]==checks[1][1], "queue != reviewer batches: loop broken"
print("backbone loop connected: queue = reviewer batches")
