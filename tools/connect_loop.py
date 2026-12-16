"""Connect core loop: candidate queue -> reviewer batches data,
video evidence -> quorum cross-reference. Run after queue/evidence updates.
Writes data/reviewer-queue.json and data/quorum-evidence.json. Nothing auto-approved."""
import json, pathlib, collections, sys
sys.path.insert(0,str(pathlib.Path(__file__).parent))
from quorum import video_verdict
root=pathlib.Path(__file__).resolve().parent.parent
q=json.load(open(root/"data/candidate-queue.json"))["candidates"]
by=collections.defaultdict(list)
names={"EC":"Ecuador","MX":"Mexico","AR":"Argentina","AU":"Australia"}
for c in q:
    country=names.get(c["place"]["country"],c["place"]["country"])
    by[country].append({"term":c["term"],"meaning":c["meaning"],"city":c["place"].get("city",""),"status":"candidate"})
json.dump({"generated":"connect_loop","batches":dict(by)},open(root/"data/reviewer-queue.json","w"),ensure_ascii=False,indent=1)
# video evidence -> quorum
ev=json.load(open(root/"data/reels-evidence-2026-12-15.json"))
out=[]
for c in ev.get("candidates",[]):
    corroborated=video_verdict(c["videos"],c["creators"],c.get("places"))=="corroborated"
    out.append({"word":c["word"],"videos":c["videos"],"creators":c["creators"],"places":c["places"],
                "living_use":"corroborated" if corroborated else "candidate",
                "rule":"3+ independent videos, 2+ creators, same place"})
json.dump({"generated":"connect_loop","evidence":out},open(root/"data/quorum-evidence.json","w"),ensure_ascii=False,indent=1)
print({k:len(v) for k,v in by.items()}, "video words", len(out))
