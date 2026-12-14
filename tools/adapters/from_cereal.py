#!/usr/bin/env python3
"""CEREAL (Corpus del Español REAL) country slice -> ingest JSONL.

CEREAL text copyright stays with original owners (OSCAR/Common Crawl);
annotations are CC0. Safe use is aggregate statistics only: this adapter
emits transient samples for tools/ingest.py, which stores counts and
discards text. Never commit or republish adapter output from real CEREAL
data. Do NOT point this at a download you have not deliberately chosen;
the Ecuador file is ~1.1 GB — this adapter reads a local file you supply.

Accepted inputs: JSONL records or TSV, with text/content plus optional
country/url/domain/date fields. Filters to --country and, with
--cctld-only, to URLs/domains ending in the country ccTLD (most
trustworthy location signal). Region/city are null: CEREAL is country-level.
Usage: python3 tools/adapters/from_cereal.py preview.jsonl --country EC
  --date 2026-12-14 --source "CEREAL EC slice (aggregate only)" --out s.jsonl
"""
import argparse, csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import add_meta_args, emit, make_sample, meta_from

def records(path):
    if path.endswith(".jsonl") or path.endswith(".json"):
        for line in open(path,encoding="utf-8"):
            line=line.strip()
            if line and not line.startswith("#"): yield json.loads(line)
    else:
        with open(path,encoding="utf-8",newline="") as f:
            yield from csv.DictReader(f, delimiter="\t")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file")
    p.add_argument("--cctld-only", action="store_true",
                   help="keep only records whose url/domain ends in the ccTLD")
    p.add_argument("--max-chars", type=int, default=4000)
    add_meta_args(p, "corpus_web")
    a=p.parse_args()
    if not a.date: p.error("--date required (corpus snapshot/access date)")
    meta=meta_from(a); meta["region"]=None; meta["city"]=None
    cctld="."+a.country.lower(); samples=[]; skipped=0
    for r in records(a.file):
        text=r.get("text") or r.get("content") or ""
        country=(r.get("country") or a.country).upper()
        url=(r.get("url") or r.get("domain") or "").lower()
        if country!=a.country or not text: skipped+=1; continue
        if a.cctld_only and cctld not in url: skipped+=1; continue
        samples.append(make_sample(text[:a.max_chars], meta,
                                   date_override=r.get("date") or a.date))
        if len(samples)>=a.limit: break
    print(f"cereal: {skipped} records filtered out", file=sys.stderr)
    print("reminder: aggregate counts only — do not commit/republish this output",
          file=sys.stderr)
    emit(samples, a.out)
if __name__=="__main__": main()
