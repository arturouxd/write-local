"""Shared adapter plumbing: clean, validate, dedupe, emit ingest JSONL.

Every adapter emits samples shaped for tools/ingest.py:
  {text, country, region, city, date, source, source_type, register}
Raw text is transient evidence input only. Ingestion stores aggregate
counts; adapter output files should not be committed for copyrighted
sources. Personal data (emails, @handles, phone-like numbers, URLs)
is stripped here, before anything is written.
"""
import argparse, hashlib, html, json, re, sys
from datetime import date
from html.parser import HTMLParser

SOURCE_TYPES = {"local_social","local_radio","cronica_roja","local_media",
    "corpus_spoken","corpus_web","media","dictionary","academy","manual"}
REGISTERS = {"formal","informal","mixed"}

class _Stripper(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]; self.skip=False
    def handle_starttag(self, tag, attrs):
        if tag in ("script","style"): self.skip=True
        if tag in ("p","br","li","div","h1","h2","h3"): self.parts.append("\n")
    def handle_endtag(self, tag):
        if tag in ("script","style"): self.skip=False
    def handle_data(self, data):
        if not self.skip: self.parts.append(data)

def strip_html(text):
    if "<" in (text or "") and ">" in text:
        p=_Stripper(); p.feed(text); text="".join(p.parts)
    return html.unescape(text or "")

def clean_text(text):
    text = strip_html(text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)          # md images
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)       # md links keep label
    text = re.sub(r"https?://\S+|www\.\S+", " ", text)         # URLs
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", " ", text)       # emails
    text = re.sub(r"@[\w.]+", " ", text)                       # @handles
    text = re.sub(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)", " ", text)  # phone-like
    text = re.sub(r"[#*_>`]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()

def validate(sample):
    errs=[]
    if not sample.get("text") or len(sample["text"].split()) < 2:
        errs.append("text too short")
    c=sample.get("country") or ""
    if not re.fullmatch(r"[A-Z]{2}", c): errs.append(f"country must be ISO-2 uppercase, got {c!r}")
    try: date.fromisoformat(sample.get("date") or "")
    except ValueError: errs.append(f"date must be ISO YYYY-MM-DD, got {sample.get('date')!r}")
    if sample.get("register") not in REGISTERS: errs.append("register must be formal|informal|mixed")
    if sample.get("source_type") not in SOURCE_TYPES: errs.append(f"unknown source_type {sample.get('source_type')!r}")
    if not sample.get("source"): errs.append("source required (provenance)")
    return errs

def make_sample(text, meta, date_override=None):
    s={"text":clean_text(text),"country":meta["country"],"region":meta.get("region"),
       "city":meta.get("city"),"date":date_override or meta["date"],
       "source":meta["source"],"source_type":meta["source_type"],
       "register":meta["register"]}
    return s

def emit(samples, out_path, strict=False):
    seen=set(); kept=[]; dropped=0
    for s in samples:
        errs=validate(s)
        if errs:
            dropped+=1
            print(f"skip: {'; '.join(errs)} :: {s.get('text','')[:60]!r}", file=sys.stderr)
            if strict: sys.exit(2)
            continue
        key=hashlib.sha256((s["source"]+"|"+s["date"]+"|"+s["text"].lower()).encode()).hexdigest()
        if key in seen: dropped+=1; continue
        seen.add(key); kept.append(s)
    lines=[json.dumps(s,ensure_ascii=False) for s in kept]
    if out_path and out_path!="-":
        open(out_path,"w",encoding="utf-8").write("\n".join(lines)+("\n" if lines else ""))
    else:
        print("\n".join(lines))
    print(f"adapter: {len(kept)} samples written, {dropped} dropped/deduped", file=sys.stderr)
    return kept

def add_meta_args(p, source_type, register="mixed"):
    p.add_argument("--country", required=True, help="ISO-2, e.g. EC")
    p.add_argument("--region"); p.add_argument("--city")
    p.add_argument("--date", help="ISO date; required unless source carries dates")
    p.add_argument("--source", required=True, help="provenance name, no personal data")
    p.add_argument("--source-type", default=source_type, choices=sorted(SOURCE_TYPES))
    p.add_argument("--register", default=register, choices=sorted(REGISTERS))
    p.add_argument("--out", default="-", help="output JSONL path, - for stdout")
    p.add_argument("--limit", type=int, default=200)
    return p

def meta_from(a):
    return {"country":a.country,"region":a.region,"city":a.city,"date":a.date,
            "source":a.source,"source_type":a.source_type,"register":a.register}
