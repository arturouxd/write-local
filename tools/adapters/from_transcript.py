#!/usr/bin/env python3
"""Radio/podcast transcript (plain, SRT, VTT) -> dated ingest JSONL.
Timestamps and speaker labels are stripped; lines are grouped into chunks.
Usage: python3 tools/adapters/from_transcript.py show.srt --country EC
  --region Costa --city Guayaquil --date 2026-12-14
  --source "public local radio transcript" --register informal --out s.jsonl
"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import add_meta_args, emit, make_sample, meta_from

TS=re.compile(r"^\s*(?:\[\s*)?\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?\s*(?:\])?\s*(?:-->\s*\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?)?\s*")
SPEAKER=re.compile(r"^[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑ .'-]{0,30}:\s+")

def parse(text):
    lines=[]
    for raw in text.splitlines():
        line=raw.strip()
        if not line or line.isdigit() or line.upper().startswith(("WEBVTT","NOTE")): continue
        line=TS.sub("",line); line=SPEAKER.sub("",line)
        if line: lines.append(line)
    return lines

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("files", nargs="+")
    p.add_argument("--chunk-lines", type=int, default=8)
    add_meta_args(p, "local_radio", register="informal")
    a=p.parse_args()
    if not a.date: p.error("--date required (broadcast date)")
    meta=meta_from(a); samples=[]
    for f in a.files:
        lines=parse(open(f,encoding="utf-8",errors="replace").read())
        for i in range(0,len(lines),a.chunk_lines):
            samples.append(make_sample(" ".join(lines[i:i+a.chunk_lines]),meta))
    emit(samples[:a.limit], a.out)
if __name__=="__main__": main()
