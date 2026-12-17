"""Connect core loop: candidate queue -> reviewer batches data,
video evidence -> quorum cross-reference. Run after queue/evidence updates.
Writes data/reviewer-queue.json and data/quorum-evidence.json. Nothing auto-approved.
Aggregates every data/reels-evidence*.json file; identical video URLs count once."""
import json, pathlib, collections, sys, unicodedata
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
def norm(w): return unicodedata.normalize("NFKD",w.lower()).encode("ascii","ignore").decode()
merged={}
for path in sorted((root/"data").glob("reels-evidence*.json")):
    ev=json.load(open(path))
    for c in ev.get("candidates",[])+ev.get("corroborated_living",[])+ev.get("corroborated",[]):
        places=tuple(sorted(c.get("places",[])))
        key=(norm(c["word"]),places)
        m=merged.setdefault(key,{"word":c["word"],"videos":0,"creators":set(),"places":list(places),"urls":set(),"legacy_videos":0})
        urls=set(c.get("urls",[]))
        if urls:
            m["urls"].update(urls)
        else:
            m["legacy_videos"]=max(m["legacy_videos"],c.get("videos",0))
        m["creators"].update(c.get("creators",[]))
out=[]
for m in merged.values():
    videos=len(m["urls"])+m["legacy_videos"]
    corroborated=video_verdict(videos,sorted(m["creators"]),m["places"])=="corroborated"
    out.append({"word":m["word"],"videos":videos,"creators":sorted(m["creators"]),"places":m["places"],
                "urls":sorted(m["urls"]),"living_use":"corroborated" if corroborated else "candidate",
                "rule":"3+ independent videos, 2+ creators, same place"})
out.sort(key=lambda x:(-x["videos"],x["word"].lower(),x["places"]))
json.dump({"generated":"connect_loop","evidence":out},open(root/"data/quorum-evidence.json","w"),ensure_ascii=False,indent=1)
print({k:len(v) for k,v in by.items()}, "video evidence records", len(out), "corroborated", sum(x["living_use"]=="corroborated" for x in out))
