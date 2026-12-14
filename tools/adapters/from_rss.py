#!/usr/bin/env python3
"""Public RSS/Atom feed -> ingest JSONL. One request per feed per run,
robots.txt checked first, identifying user-agent. --file reads a saved
feed instead (fixtures/tests, no network).
Usage: python3 tools/adapters/from_rss.py https://example.ec/feed.xml
  --country EC --region Costa --source "Diario local RSS"
  --source-type cronica_roja --register mixed --out samples.jsonl
"""
import argparse, os, sys, urllib.request, urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import add_meta_args, emit, make_sample, meta_from

UA="WriteLocal-Research/0.7 (+https://github.com/arturouxd/write-local; aggregate language statistics only)"

def fetch(url):
    # robots.txt check (one small request), then exactly one feed request.
    from urllib.parse import urlparse
    base=f"{urlparse(url).scheme}://{urlparse(url).netloc}"
    rp=urllib.robotparser.RobotFileParser(); rp.set_url(base+"/robots.txt")
    try:
        rp.read()
        if not rp.can_fetch(UA, url):
            sys.exit(f"robots.txt disallows fetching {url} — respecting it, stopping.")
    except SystemExit: raise
    except Exception as e:
        print(f"robots.txt unreadable ({e}); proceeding cautiously, one request", file=sys.stderr)
    req=urllib.request.Request(url, headers={"User-Agent":UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()

def local(tag): return tag.rsplit("}",1)[-1].lower()

def parse_feed(xml_bytes):
    root=ET.fromstring(xml_bytes); items=[]
    for el in root.iter():
        if local(el.tag) not in ("item","entry"): continue
        fields={}
        for child in el:
            name=local(child.tag)
            if name in ("title","description","summary","pubdate","published","updated","date"):
                fields[name]=(child.text or "").strip()
        text=" ".join(x for x in [fields.get("title"),fields.get("description") or fields.get("summary")] if x)
        raw_date=fields.get("pubdate") or fields.get("published") or fields.get("updated") or fields.get("date")
        items.append((text, raw_date))
    return items

def to_iso(raw, fallback):
    if raw:
        for parse in (lambda s: parsedate_to_datetime(s),
                      lambda s: datetime.fromisoformat(s.replace("Z","+00:00"))):
            try: return parse(raw).astimezone(timezone.utc).date().isoformat()
            except Exception: pass
    return fallback

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("url", nargs="?", help="feed URL (omit with --file)")
    p.add_argument("--file", help="saved RSS/Atom file instead of fetching")
    add_meta_args(p, "local_media")
    a=p.parse_args()
    if bool(a.url)==bool(a.file): p.error("give exactly one of URL or --file")
    data=open(a.file,"rb").read() if a.file else fetch(a.url)
    meta=meta_from(a); samples=[]
    for text, raw_date in parse_feed(data)[:a.limit]:
        d=to_iso(raw_date, a.date)
        if not d:
            print("skip: item has no parseable date and no --date fallback", file=sys.stderr); continue
        samples.append(make_sample(text, meta, date_override=d))
    emit(samples, a.out)
if __name__=="__main__": main()
