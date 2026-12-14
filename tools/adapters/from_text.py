#!/usr/bin/env python3
"""Local text/markdown files -> ingest JSONL.
Usage: python3 tools/adapters/from_text.py notes.md --country EC --region Sierra
  --city Cuenca --date 2026-12-14 --source "public local page capture"
  --source-type local_media --register informal --split paragraph --out samples.jsonl
"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import add_meta_args, emit, make_sample, meta_from

def chunks(text, mode):
    if mode=="whole": return [text]
    if mode=="line": return [l for l in text.splitlines() if l.strip()]
    return [p for p in re.split(r"\n\s*\n", text) if p.strip()]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("files", nargs="+")
    p.add_argument("--split", default="paragraph", choices=["paragraph","line","whole"])
    add_meta_args(p, "local_media")
    a=p.parse_args()
    if not a.date: p.error("--date required (evidence must be dated)")
    meta=meta_from(a); samples=[]
    for f in a.files:
        text=open(f,encoding="utf-8",errors="replace").read()
        samples += [make_sample(c,meta) for c in chunks(text,a.split)]
    emit(samples[:a.limit], a.out)
if __name__=="__main__": main()
