#!/usr/bin/env python3
"""Discovery/access parameters (v83; city-scope decision v86). Staged only.

City is the smallest required proof scope (Arturo, 2026-12-22).
Neighborhood is optional context/bonus only when a record itself carries
real neighborhood evidence; it is never required, never a gate, and its
absence is honest insufficient neighborhood coverage -- not a city failure.
Queries are plans, not evidence. Nothing here fetches, promotes, or
writes canonical data. Blind/family/rights/context gates in policy.py
apply before any candidate content is inspected.
"""
import json, re, unicodedata
from policy import country_id
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

NEIGHBORHOODS = {
 "Cuenca": ["Centro Histórico","El Ejido","Totoracocha","Monay","Sayausí","Ricaurte","Baños","San Joaquín","Yanuncay","El Valle"],
 "Mendoza": ["Centro","Godoy Cruz","Guaymallén","Las Heras","Maipú","Luján de Cuyo","San Rafael","Tunuyán","San Martín","Rivadavia"],
 "Quito": ["Centro Histórico","La Mariscal","Cumbayá","Calderón","Chillogallo","La Carolina"],
 "Guayaquil": ["Urdesa","Samborondón","Alborada","Sauces","Centro","Durán"],
 "Mexico City": ["Centro","Coyoacán","Iztapalapa","Tlalpan","Azcapotzalco","Gustavo A. Madero","Benito Juárez","Xochimilco"],
 "Guadalajara": ["Centro","Zapopan","Tlaquepaque","Tonalá","Providencia"],
 "Monterrey": ["Centro","San Pedro","Guadalupe","Apodaca","Santa Catarina"],
 "Buenos Aires": ["Palermo","La Boca","San Telmo","Caballito","Flores","Belgrano","Recoleta","Mataderos"],
 "Córdoba": ["Nueva Córdoba","Centro","Alberdi","General Paz","Villa Allende"],
 "Rosario": ["Centro","Pichincha","Fisherton","Arroyito"],
 "Sydney": ["Inner West","Parramatta","Bondi","Newtown","Chatswood"],
 "Melbourne": ["Fitzroy","Brunswick","Footscray","Richmond","St Kilda"],
}
HASHTAGS = {
 "Cuenca": ["#Cuenca","#HablaMorlaca","#Cuencano","#Azuay","#Morlaco"],
 "Mendoza": ["#Mendoza","#Mendocino","#HablaMendocina","#Cuyo","#Vendimia"],
 "Quito": ["#Quito","#Quiteño","#Pichincha"], "Guayaquil": ["#Guayaquil","#Guayaco","#Guayas"],
 "Mexico City": ["#CDMX","#Chilango","#CiudadDeMexico"], "Guadalajara": ["#Guadalajara","#Tapatio","#Jalisco"],
 "Monterrey": ["#Monterrey","#Regio","#NuevoLeon"], "Buenos Aires": ["#BuenosAires","#Porteño","#CABA"],
 "Córdoba": ["#Cordoba","#Cordobes"], "Rosario": ["#Rosario","#Rosarino"],
 "Sydney": ["#Sydney","#AussieSlang"], "Melbourne": ["#Melbourne","#AussieSlang"],
}
SOURCE_TYPES = ["living-video","living-radio-podcast","living-music-video","newspaper",
 "university-newspaper","university-repository","linguistic-corpus","oral-archive",
 "living-oral-history","literature","forum","living-ads","reference","living"]
# Access routes: how evidence can be directly inspected, honestly.
ACCESS_ROUTES = [
 {"route":"youtube_captions","needs":"public caption_url/timedtext","qualifying":"dated natural cue + timestamp"},
 {"route":"podcast_transcript","needs":"public transcript in feed/page","qualifying":"dated natural cue + timestamp"},
 {"route":"radio_stream_transcript","needs":"published transcript/captions","qualifying":"dated natural cue + timestamp"},
 {"route":"local_press_text","needs":"public article text","qualifying":"dated quote/natural use + locator"},
 {"route":"books_literature","needs":"public excerpt/preview","qualifying":"dated edition + page locator"},
 {"route":"forum_public","needs":"public thread, aggregate only","qualifying":"dated post + place signal, no personal data"},
 {"route":"university_repository","needs":"public thesis/archive text","qualifying":"dated fieldwork/oral history + locator"},
 {"route":"corpus_query","needs":"CORPES/PRESEEA/CEREAL aggregate query","qualifying":"country/city frequency, aggregate only"},
 {"route":"dictionary_reference","needs":"DAE/ASALE/academy entry","qualifying":"supporting only, never natural talk alone"},
 {"route":"reviewer_grade","needs":"named reviewer sample","qualifying":"calibration/exception, fallible evidence"},
]
QUERY_TEMPLATES = [
 '"{v}" {city} youtube captions','"{v}" {city} podcast transcript',
 '"{v}" {city} radio entrevista','"{v}" {city} noticia',
 '"{v}" {city} foro','"{v}" {city} universidad tesis',
 '"{v}" {city} corpus',
 '"{v}" {hashtag}','"{v}" {city} vox pop',
 '"{v}" {city} calle entrevista','"{v}" {city} libro cuento',
 '"{v}" {city} diario','"{v}" {city} podcast',
 '"{v}" {city} tiktok','"{v}" {city} instagram reel',
 '"{v}" {city} facebook video','"{v}" {city} oral history',
 '"{v}" {city} archivo oral','"{v}" {city} diccionario',
]
PRIORITY_CITIES = ["Cuenca","Mendoza"]

def variants(expr):
    e = expr.strip()
    out = [e]
    if e.endswith("o"): out += [e[:-1]+"a", e+"s"]
    elif e.endswith("a"): out += [e+"s"]
    elif e.endswith("e"): out += [e+"s"]
    return list(dict.fromkeys(out))

def load_records():
    try:
        return json.loads((ROOT/"data"/"confidence.json").read_text())["records"]
    except Exception:
        return []

def access_registry():
    """Routes derived from the 335-source registry: type counts + domains."""
    try:
        src = json.loads((ROOT/"data"/"sources-registry.json").read_text())["sources"]
    except Exception:
        src = []
    by_type = Counter(s.get("type","unknown") for s in src)
    domains = Counter()
    for s in src:
        m = re.match(r"https?://([^/]+)", s.get("url") or "")
        if m: domains[m.group(1).removeprefix("www.")] += 1
    return {"registered_sources": len(src), "by_type": dict(sorted(by_type.items())),
            "top_domains": domains.most_common(20), "routes": ACCESS_ROUTES}

def priority(record):
    city = (record.get("place") or {}).get("city")
    tier_rank = {"candidate":0,"source-corroborated":1,"strongly-corroborated":2,
                 "conflicting":3,"insufficient":4}.get(record.get("tier"),5)
    city_rank = PRIORITY_CITIES.index(city) if city in PRIORITY_CITIES else 2
    return (city_rank, tier_rank, record.get("expression",""))

def queries_for(record, rotate=0):
    """City-scoped queries by default.

    A neighborhood query is a bonus only if this record already carries a
    real neighborhood value. The NEIGHBORHOODS catalogue is never used to
    invent a required neighborhood target.
    """
    expr = record["expression"]; place = record.get("place") or {}
    city = place.get("city") or ""
    neigh = str(place.get("neighborhood") or "").strip()
    _t = HASHTAGS.get(city, [""]); tag = _t[rotate % len(_t)] if _t else ""
    qs = []
    for v in variants(expr):
        for t in QUERY_TEMPLATES:
            q = t.format(v=v, city=city, hashtag=tag).strip()
            if q not in qs: qs.append(q)
        if neigh:
            q = f'"{v}" {neigh} {city}'.strip()
            if q not in qs: qs.append(q)
    return qs

def _restricted(r):
    n = lambda v: str(v or "").strip().lower().replace("_", "-")
    return (r.get("holdout") in (True, 1, "true", "yes")
            or n(r.get("split")) in ("holdout", "blind", "blind-holdout")
            or n(r.get("rights_status")) in ("pending", "pending-rights", "unknown", "restricted")
            or n(r.get("rights")) in ("pending", "pending-rights", "unknown", "restricted"))

def plan(records=None, offset=0, limit=24):
    """One cycle slice: rotating expressions, queries staged as plan only.
    Holdout/pending-rights records never generate discovery queries."""
    records = sorted([r for r in (records if records is not None else load_records())
                      if not _restricted(r)], key=priority)
    if not records: return {"offset":0,"next_offset":0,"items":[],"total_records":0}
    offset %= len(records)
    items = []
    for r in (records[offset:]+records[:offset])[:limit]:
        items.append({"expression":r["expression"],
                      "city":(r.get("place") or {}).get("city"),
                      "country":country_id((r.get("place") or {}).get("country")),
                      "neighborhood":(r.get("place") or {}).get("neighborhood"),
                      "required_scope":"city",
                      "neighborhood_required":False,
                      "neighborhood_status":("optional_bonus_evidence_present"
                          if (r.get("place") or {}).get("neighborhood")
                          and r.get("qualifying_strands", 0) > 0
                          and not r.get("conflict_gate")
                          and r.get("tier") not in ("insufficient", "candidate", "conflicting")
                          else "optional_insufficient_coverage"),
                      "tier":r.get("tier"),"queries":queries_for(r, rotate=offset)[:8],
                      "qualifying_for_tier":False,"production_use":False})
    return {"offset":offset,"next_offset":(offset+limit)%len(records),
            "total_records":len(records),"items":items}

def parameters():
    records = load_records()
    cities = Counter((r.get("place") or {}).get("city") for r in records)
    return {"expressions":len(records),"cities":len([c for c in cities if c]),
            "smallest_required_scope":"city",
            "neighborhood_required":False,
            "neighborhood_role":"optional_bonus_only_with_real_evidence",
            "neighborhood_catalogue_optional":sum(len(v) for v in NEIGHBORHOODS.values()),
            "neighborhood_catalogue_cities_optional":len(NEIGHBORHOODS),
            "hashtags":sum(len(v) for v in HASHTAGS.values()),
            "source_types":len(SOURCE_TYPES),"access_routes":len(ACCESS_ROUTES),
            "query_templates":len(QUERY_TEMPLATES),
            "generated_queries_total":sum(len(queries_for(r)) for r in records)}

INTEGRATION_CRITERIA = [
 "staged candidate passes blind/family/rights/context gates before inspection",
 "direct inspection: locator or timestamp, date, creator family, place label",
 "explicit natural use true for natural-talk strand; mention/list supporting only",
 "independent family not already counted for that expression+city",
 "counter-evidence checked; unresolved conflict gates promotion",
 "city is smallest required scope; neighborhood optional bonus only, never a gate",
 "batch integration only: registry count rises by accepted sources, never staged",
 "Arturo release before canonical merge/push; benchmark gate unchanged",
]
def integration_ready(candidate):
    need = ["url","creator_family","city","expression","date","locator"]
    missing = [k for k in need if not candidate.get(k)]
    if candidate.get("rights") != "aggregate-only": missing.append("rights")
    if _restricted(candidate): missing.append("restricted")
    if candidate.get("explicit_natural") is not True: missing.append("explicit_natural")
    if candidate.get("context") != "possible_natural_use_needs_review": missing.append("context")
    return (not missing, missing)

if __name__ == "__main__":
    print(json.dumps({"parameters":parameters(),"access":access_registry(),
                      "integration_criteria":INTEGRATION_CRITERIA}, ensure_ascii=False))
