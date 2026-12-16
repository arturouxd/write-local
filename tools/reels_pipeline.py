#!/usr/bin/env python3
"""Reels/living-video pipeline: transcript -> candidate words -> quorum.

Input JSONL, one public video per line:
{"url":..., "platform":"instagram|tiktok|facebook|youtube|radio",
 "creator":"@name", "place":{"country":"EC","city":"Cuenca"},
 "date":"2026-12-15", "kind":"vocabulario-tipico|natural-use",
 "transcript":"...words spoken..."}
Raw transcript is counted and discarded; only aggregate evidence is kept.
Words are data; creators' scripts are never republished. Public videos only,
credit creator/platform/date/place. Platform rules bind access method.

Quorum (Arturo): word in 3+ independent videos, 2+ creators, ONE place =
corroborated living use (not validated). Split places stay candidate. Natural-use weighs more than teaching slang.
Known database words get living evidence; unknown frequent words become
new candidates for reviewer confirmation. Nothing auto-publishes derogatory.
"""
import json, re, sys, unicodedata
from collections import Counter, defaultdict

STOP=set("el la los las un una unos unas de del al en y o que es se no si sí con por para como más mas pero sus le ya este esta esto entre cuando muy sin sobre también me hasta hay donde quien desde todo nos durante uno ni contra otros ese eso ante ellos esto mí antes algunos qué unos yo otro otras otra él tanto esa estos mucho quienes nada muchos cual poco ella estar estas algunas algo nosotros mi mis tú te ti tu tus ellas nosotras vosotros vosotras os mío mía tuyo suya nuestro vuestro vuestra esos esas estoy estás está estamos están ser soy eres somos son era fue fueron he has ha hemos han había tiene tienen tenía tener hacer hace hacen digo dice dicen ver va van venir viene quiero quieres quiere poder puede pueden saber sé sabes sabe poner pongo pone salir salgo sale traer traigo trae conocer conozco seguir sigo sigue pensar pienso piensa sentir siento siente vivir vivo vive morir muero muere abrir abro abre escribir escribo escribe hablar hablo habla mirar miro mira escuchar escucho escucha comer como come beber bebo bebe dormir duermo duerme jugar juego juega leer leo lee estudiar estudio estudia trabajar trabajo trabaja llegar llego llega pasar pasa quedar queda seguir".split())

def norm(w):
    return unicodedata.normalize("NFKD",w.lower()).encode("ascii","ignore").decode()

def words(text):
    return [norm(w) for w in re.findall(r"[a-záéíóúñü]{3,}",text.lower()) if norm(w) not in STOP]

def load_known():
    known={}
    import os
    root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for f in ["ecuador-seed.json","ecuador-candidates-local-media.json","mexico-seed.json","argentina-seed.json"]:
        try:
            for e in json.load(open(os.path.join(root,"data",f))):
                known[norm(e["term"].split("/")[0].strip())]=e["term"]
        except Exception: pass
    try:
        d=json.load(open(os.path.join(root,"data","cuenca-morlaco-candidates.json")))
        for e in d["entries"]: known[norm(e["term"].split("/")[0].strip())]=e["term"]
    except Exception: pass
    return known

def run(path):
    known=load_known()
    evidence=defaultdict(lambda:{"videos":set(),"creators":set(),"count":0,"places":set(),"kinds":Counter()})
    videos=0
    for line in open(path,encoding="utf-8"):
        if not line.strip(): continue
        v=json.loads(line); videos+=1
        place=v.get("place",{}); pk=f"{place.get('country','?')}/{place.get('city','')}"
        seen=set()
        for w in words(v.get("transcript","")):
            e=evidence[w]; e["count"]+=1
            if w not in seen:
                e["videos"].add(v["url"]); e["creators"].add(v.get("creator","?"))
                e["places"].add(pk); e["kinds"][v.get("kind","natural-use")]+=1; seen.add(w)
    out={"videos":videos,"corroborated_living":[],"candidates":[],"new_candidates":[]}
    for w,e in sorted(evidence.items(),key=lambda kv:-len(kv[1]["videos"])):
        rec={"word":known.get(w,w),"known":w in known,"videos":len(e["videos"]),
             "creators":sorted(e["creators"]),"count":e["count"],
             "places":sorted(e["places"]),"kinds":dict(e["kinds"])}
        places={x for x in e["places"] if x and not x.endswith("/")}
        if len(e["videos"])>=3 and len(e["creators"])>=2 and len(places)==1:
            out["corroborated_living"].append(rec)
        elif w in known and len(e["videos"])>=1:
            out["candidates"].append(rec)
        elif e["count"]>=3:
            out["new_candidates"].append(rec)
    return out

if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),ensure_ascii=False,indent=1))
