#!/usr/bin/env python3
"""Cross-reference quorum: a form is approved by evidence, not by one reviewer.

A term is system-approved when enough independent local evidence shows people
in the place actually use it: multiple sources, multiple periods, sufficient
weighted frequency. Humans review only exceptions (cultural risk, conflicts).
"""
import json, sys, glob

# Thresholds (tunable): approval needs breadth, not one loud source.
MIN_SOURCES = 3        # independent sources
MIN_PERIODS = 2        # distinct observation dates
MIN_WEIGHTED_HITS = 20 # authenticity-weighted occurrences

def judge(entry):
    dyn = entry.get("dynamic", {})
    ev = [e for e in dyn.get("evidence", []) if not e.get("synthetic_demo")]
    sources = {e.get("source") for e in ev if  (e.get("count") or 0) > 0}
    periods = {e.get("date") for e in ev if  (e.get("count") or 0) > 0}
    weighted = sum( (e.get("count") or 0) * e.get("authenticity_weight", 1) for e in ev)
    if entry.get("classification_if_mismatched") == "CULTURAL RISK":
        return "exception — human review (cultural risk)", weighted, len(sources), len(periods)
    if len(sources) >= MIN_SOURCES and len(periods) >= MIN_PERIODS and weighted >= MIN_WEIGHTED_HITS:
        return "approved by cross-reference", weighted, len(sources), len(periods)
    if ev and weighted > 0:
        return "candidate — more local evidence needed", weighted, len(sources), len(periods)
    return "unmeasured — no local evidence yet", weighted, len(sources), len(periods)

def video_verdict(videos, creators, places):
    """Living use corroborated only when 3+ videos, 2+ creators, ONE place.
    Evidence split across places cannot corroborate any single place.
    Corroborated is not validated (Truth Standard, Arturo 2026-12-16)."""
    distinct_places={x for x in (places or []) if x and not x.endswith("/")}
    if videos>=3 and len(creators or [])>=2 and len(distinct_places)==1:
        return "corroborated"
    return "candidate"

def main(files):
    counts = {}
    for f in files:
        data = json.load(open(f))
        entries = data if isinstance(data, list) else data.get("entries", [])
        for e in entries:
            verdict, w, s, p = judge(e)
            counts[verdict] = counts.get(verdict, 0) + 1
            print(f"{e['term']}: {verdict} (weighted hits {w:.0f}, sources {s}, periods {p})")
    print("\nSummary:", json.dumps(counts, ensure_ascii=False))

if __name__ == "__main__":
    main(sys.argv[1:] or sorted(glob.glob("data/*.v2.json")))
