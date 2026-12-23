#!/usr/bin/env python3
"""Transcript pipeline: public captions/transcripts only, staged, aggregate.

Parses WebVTT, SRT, YouTube timedtext XML, podcast transcript HTML/text.
Exact timestamp locator, explicit natural flag, no transcript text stored:
only hash + metadata. Platform TOS: public caption/transcript URLs supplied
in targets; no login, no circumvention, no bulk scraping, rate = 6h cycle.
"""
import hashlib, html, json, re, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from policy import classify_context, contains_expression, family_key, norm, vet

def ts(s):
    s=s.strip().replace(",",".")
    p=s.split(":")
    try:
        if len(p)==3: return int(p[0])*3600+int(p[1])*60+float(p[2])
        if len(p)==2: return int(p[0])*60+float(p[1])
        return float(s)
    except Exception: return None

def fmt(sec):
    sec=int(sec); return f"{sec//3600:02d}:{sec%3600//60:02d}:{sec%60:02d}"

def parse_cues(text):
    cues=[]
    # YouTube timedtext XML
    for m in re.finditer(r'<text start="([0-9.]+)"[^>]*>(.*?)</text>',text,re.S):
        t=html.unescape(re.sub(r"<[^>]+>"," ",m.group(2)))
        cues.append((float(m.group(1))," ".join(t.split())))
    if cues: return cues
    # VTT/SRT
    for m in re.finditer(r'((?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{3})\s*-->\s*((?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{3})[^\n]*\n(.*?)(?=\n\s*\n|\Z)',text,re.S):
        t=html.unescape(re.sub(r"<[^>]+>"," ",m.group(3)))
        cues.append((ts(m.group(1))," ".join(t.split())))
    if cues: return cues
    # Podcast transcript HTML/text with [hh:mm:ss] or mm:ss markers
    plain=html.unescape(re.sub(r"<[^>]+>"," ",text))
    for m in re.finditer(r'\[?((?:\d{1,2}:)?\d{2}:\d{2})\]?\s+(.*?)(?=\[?(?:\d{1,2}:)?\d{2}:\d{2}\]?\s+|\Z)',plain,re.S):
        cues.append((ts(m.group(1))," ".join(m.group(2).split())[:2000]))
    return [(s,t) for s,t in cues if s is not None and t]

VARIANTS={"chendo":["chendo","es chendo"],"caldoso":["caldoso","caldosa","caldosos"],
"gara":["gara","garísima","garisima"],"guambra":["guambra","guambras"],
"manso":["manso","mansa","mansos"],"pandito":["pandito","pandita","panditos"],
"chiflete":["chiflete","chifletes"],"topar":["topar","topa","donde topa"],
"acequia":["acequia","acequias"],"zonda":["zonda"],"choco":["choco","chocos"],
"lomito":["lomito","lomitos"]}
NEIGHBORHOODS={"Cuenca":["Centro Histórico","El Ejido","Totoracocha","Monay","Sayausí","Ricaurte","Baños","San Joaquín"],
"Mendoza":["Centro","Godoy Cruz","Guaymallén","Las Heras","Maipú","Luján de Cuyo","San Rafael","Tunuyán"]}
HASHTAGS={"Cuenca":["#Cuenca","#HablaMorlaca","#Cuencano","#Azuay"],"Mendoza":["#Mendoza","#Mendocino","#HablaMendocina","#Cuyo"]}

def discovery_queries(city,expression,neighborhood=None):
    """City-scoped by default (v86). Neighborhood query only as optional
    bonus when exact neighborhood evidence/context is supplied; the
    NEIGHBORHOODS catalogue never creates a required target."""
    qs=[]
    for v in VARIANTS.get(norm(expression),[expression]):
        qs += [f'"{v}" {city} youtube captions',f'"{v}" {city} podcast transcript',
               f'"{v}" {city} radio entrevista']
        if neighborhood:
            qs += [f'"{v}" {neighborhood} {city}']
        qs += [f'"{v}" {h}' for h in HASHTAGS.get(city,[])[:2]]
    return qs

def inspect_transcript(target,text,seen):
    """Return staged observations. Qualifying only possible-natural + dated +
    creator family + place + locator; mention/counter never qualify."""
    cand=dict(target)
    ok,reason=vet(cand,seen)
    if not ok: return [],reason
    fam=family_key(target.get("creator_family",""),target.get("url",""))
    variants=VARIANTS.get(norm(target["expression"]),[target["expression"]])
    out=[]
    for start,cue in parse_cues(text):
        if not any(contains_expression(cue, v) for v in variants): continue
        ctx=classify_context(cue,target["expression"])
        natural = ctx=="possible_natural_use_needs_review"
        qualifying = bool(natural and target.get("date") and target.get("city")
                          and target.get("creator_family"))
        oid=hashlib.sha256(f"{target['id']}|{start}|{norm(cue)[:200]}".encode()).hexdigest()[:16]
        out.append({"id":oid,"expression":target["expression"],"city":target["city"],
          "neighborhood":None,"target_neighborhood":target.get("neighborhood"),
          "required_scope":"city","neighborhood_required":False,
          "neighborhood_claim":"insufficient_coverage_no_claim",
          "family":fam,"url":target["url"],
          "source_type":target.get("source_type","transcript"),
          "locator":f"t={fmt(start)}","timestamp_seconds":start,
          "date":target.get("date"),"register":target.get("register","unknown"),
          "speech_mode":target.get("speech_mode","spoken"),
          "explicit_natural":natural,"context":ctx,
          "qualifying_strand":qualifying,"status":"staged_review" if qualifying else "supporting_only",
          "production_use":False,"rights":"aggregate-only","split":"research",
          "rights_decision":target.get("rights_decision"),"creator":target.get("creator_family"),
          "platform":target.get("platform") or target.get("source_type"),
          "speaker_id":target.get("speaker_id"),"origin_id":target.get("origin_id"),
          "origin_checked":target.get("origin_checked"),
          "excerpt_hash":hashlib.sha256(norm(cue).encode()).hexdigest()[:16]})
    return out,f"accepted:{fam}:cues_{len(out)}"
