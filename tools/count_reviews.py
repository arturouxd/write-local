#!/usr/bin/env python3
"""Counting loop: reads reviewer GitHub issues, counts agreement per word/grade.
Agreement is truth, not one reviewer. Writes data/trust.json. Read-only on GitHub."""
import json, urllib.request, collections, os, re
URL="https://api.github.com/repos/arturouxd/write-local/issues?state=all&per_page=100"
req=urllib.request.Request(URL,headers={"User-Agent":"WriteLocal-count","Accept":"application/vnd.github+json"})
issues=json.load(urllib.request.urlopen(req,timeout=30))
words=collections.defaultdict(collections.Counter); grades=collections.defaultdict(collections.Counter)
places=collections.Counter(); reviewers=set(); sources=[]
for i in issues:
    body=i.get("body") or ""
    m=re.search(r"WRITE-LOCAL-REVIEWER-JSON-BEGIN -->\s*(\{.*?\})\s*<!--",body,re.S)
    if not m: continue
    try: d=json.loads(m.group(1))
    except Exception: continue
    place=d.get("place",{}); key=f"{place.get('country','?')}/{place.get('city','')}".strip("/")
    places[key]+=1
    if d.get("credit_name"): reviewers.add(d["credit_name"])
    for term,ans in (d.get("answers") or {}).items():
        if term.startswith("grade-comment:"): continue
        if term.startswith("grade:"): grades[term[6:]][ans]+=1
        else: words[f"{key}:{term}"][ans]+=1
    for line in (d.get("sources") or "").splitlines():
        if line.strip().startswith("http"): sources.append(line.strip())
def verdict(c):
    yes=c.get("Yes, we say it",0); total=sum(c.values())
    return {"counts":dict(c),"total":total,"agreement":"confirmed" if yes>=3 else "candidate" if total else "unmeasured"}
trust={"generated_from_issues":len(issues),"reviewers_credited":sorted(reviewers),
 "submissions_by_place":dict(places),
 "words":{k:verdict(v) for k,v in sorted(words.items())},
 "grades":{k:{"counts":dict(v),"total":sum(v.values()),
   "publish_ready":v.get("Sounds local, publish it",0),
   "small_fix":v.get("Sounds local, small fix",0)} for k,v in sorted(grades.items())},
 "source_links_submitted":sorted(set(sources)),
 "rule":"3+ independent yes from same place confirms; disagreement kept as register/age data; grades publish honest counts, never invented."}
out=os.path.join(os.path.dirname(__file__),"..","data","trust.json")
json.dump(trust,open(out,"w"),ensure_ascii=False,indent=1)
print(json.dumps(trust,ensure_ascii=False,indent=1)[:1500])
