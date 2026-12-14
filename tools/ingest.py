#!/usr/bin/env python3
"""Write Local ingestion — dynamic data starts measuring.

Counts known entry terms in dated, placed text samples and updates each
entry's schema-v2 `dynamic` fields: frequency (per 10k tokens),
first_seen / last_seen, evidence, trend, confidence decay.

Principles (DYNAMIC-DATA.md):
- Refer to what is used in the moment, in the time, in the place, via
  natural, no-pressure local communication. Informal local sources get
  high authenticity weight; formal sources carry register weight.
- Aggregate only: evidence stores {source, date, place, count, tokens}.
  Raw sample text is NEVER written to output data.
- Frequency is evidence, not a norm. No source, no rule.
- Synthetic demo evidence is marked `synthetic_demo: true` on every
  evidence record and can be stripped with --reset-demo.

Input: JSONL samples, one object per line:
  {"text": "...", "country": "EC", "region": "Costa", "city": null,
   "date": "2026-06-01", "source": "public local radio transcript",
   "source_type": "local_radio", "register": "informal"}
Or a single sample via --text with metadata flags.

Output: by default writes `<name>.ingested.json` copies beside each data
file (originals untouched). Use --out-dir DIR to write copies there, or
--in-place to update the .v2.json files directly. --dry-run prints the
report and writes nothing.

Usage:
  python3 tools/ingest.py data/samples/demo-ecuador-samples.jsonl \
      --out-dir data/samples/demo-output --report
  python3 tools/ingest.py --text "Ya llegué, ñaña, ¿me das una yapa veci?" \
      --country EC --region Sierra --date 2026-12-14 \
      --source "manual sample" --register informal --dry-run
  python3 tools/ingest.py --reset-demo --data data/samples/demo-output/ecuador-seed.v2.json
"""
import argparse, copy, json, os, re, sys, unicodedata
from collections import defaultdict
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATA = [
    os.path.join(ROOT, "data", "ecuador-seed.v2.json"),
    os.path.join(ROOT, "data", "ecuador-candidates-local-media.v2.json"),
    os.path.join(ROOT, "data", "mexico-seed.v2.json"),
    os.path.join(ROOT, "data", "argentina-seed.v2.json"),
]
FRESHNESS_DAYS = 24 * 30  # ~24 months, per data/schema-v2.md
CONF_LEVELS = ["low", "medium", "high"]

# Authenticity = how natural / no-pressure the source is (locals talking
# to locals). Register weight = how much it says about formal acceptability.
SOURCE_WEIGHTS = {
    # source_type: (authenticity, register)
    "local_social": (1.0, 0.2),    # public local posts/reels, community pages
    "local_radio": (1.0, 0.3),     # call-ins, ads, local presenters
    "cronica_roja": (0.95, 0.2),   # popular-press headlines/articles
    "local_media": (0.9, 0.4),     # public local news pages
    "corpus_spoken": (0.9, 0.4),   # e.g. PRESEEA-style interviews
    "corpus_web": (0.8, 0.4),      # e.g. CEREAL aggregate counts
    "media": (0.6, 0.7),           # quality media / literature
    "dictionary": (0.4, 1.0),      # DAE, ASALE — descriptive, formal anchor
    "academy": (0.3, 1.0),
    "manual": (0.7, 0.5),
    "synthetic_demo": (0.0, 0.0),  # mechanics only, never evidence of use
}
REGISTER_AUTHENTICITY = {"informal": 1.0, "mixed": 0.8, "formal": 0.55}


def norm(s):
    """Lowercase + strip accents for matching (ñ -> n)."""
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def tokens(text):
    return re.findall(r"[a-z0-9]+", norm(text))


def term_variants(term):
    """'ñaño / ñaña' -> [ñano, ñaña]; 'yapa (ñapa)' -> [yapa, ñapa];
    'coger (el bus / un taxi)' -> [coger]; '¿qué más, ve?' -> [que mas ve]."""
    variants = []
    for part in term.split("/"):
        part = part.strip()
        m = re.match(r"^(.*?)\s*\((.*?)\)\s*$", part)
        if m:
            head, inside = m.group(1).strip(), m.group(2).strip()
            if head:
                variants.append(head)
            # parenthetical counts as a variant only if it is a short
            # alternate form, not a usage note like 'el bus / un taxi'
            if inside and len(inside.split()) <= 2 and "/" not in inside:
                variants.append(inside)
        elif part:
            variants.append(part)
    out = []
    for v in variants:
        v = " ".join(tokens(v))
        if v and v not in out:
            out.append(v)
    return out


def count_term(norm_text, variant):
    return len(re.findall(r"(?<![a-z0-9])" + re.escape(variant) + r"(?![a-z0-9])",
                           norm_text))


def weights(sample):
    st = (sample.get("source_type") or "manual").lower()
    auth, reg = SOURCE_WEIGHTS.get(st, (0.7, 0.5))
    if sample.get("synthetic_demo"):
        return 0.0, 0.0
    auth *= REGISTER_AUTHENTICITY.get((sample.get("register") or "mixed").lower(), 0.8)
    return round(auth, 3), reg


def place_matches(entry, sample):
    ep, sp = entry.get("place") or {}, sample
    if ep.get("country") and sp.get("country") and ep["country"] != sp["country"]:
        return False
    # A region/city entry is measured in its place; country-level samples
    # (region null) still count, other-region samples do not.
    for key in ("region", "city"):
        if ep.get(key) and sp.get(key) and norm(ep[key]) != norm(sp[key]):
            return False
    return True


def parse_date(s):
    return date.fromisoformat(s) if s else None


def measured_evidence(entry):
    """Evidence records that carry a real denominator (count + tokens)."""
    return [e for e in (entry.get("dynamic") or {}).get("evidence", [])
            if e.get("count") is not None and e.get("tokens")]


def compute_trend(entry):
    """Recent half vs older half of measured periods, token-weighted."""
    ev = sorted(measured_evidence(entry), key=lambda e: e["date"])
    if len(ev) < 2:
        return "unknown"
    mid = len(ev) // 2
    def freq(part):
        c = sum(e["count"] for e in part)
        t = sum(e["tokens"] for e in part)
        return c / t if t else 0.0
    older, recent = freq(ev[:mid]), freq(ev[mid:])
    if older == 0 and recent == 0:
        return "unknown"      # searched, never observed: no trend claim
    if older == 0:
        return "rising"
    ratio = recent / older
    if ratio >= 1.5:
        return "rising"
    if ratio <= 0.67:
        return "fading"
    return "stable"


def effective_confidence(entry, as_of):
    """Base confidence decayed by evidence age. Never overwrites the
    human-set `confidence`; returns (effective, age_days, stale)."""
    base = (entry.get("confidence") or "low").lower()
    idx = CONF_LEVELS.index(base) if base in CONF_LEVELS else 0
    last = parse_date((entry.get("dynamic") or {}).get("last_seen"))
    if not last or not as_of:
        return base, None, True
    age = (as_of - last).days
    steps = age // FRESHNESS_DAYS if age > FRESHNESS_DAYS else 0
    return CONF_LEVELS[max(0, idx - steps)], age, age > FRESHNESS_DAYS


def refresh_dynamic(entry, as_of):
    """Recompute frequency/trend/first/last/decay from evidence list."""
    dyn = entry.setdefault("dynamic", {"evidence": []})
    ev = measured_evidence(entry)
    seen = [e["date"] for e in dyn.get("evidence", [])
            if e.get("count") and e.get("date")]
    if seen:
        dyn["first_seen"] = min(seen + ([dyn["first_seen"]] if dyn.get("first_seen") else []))
        dyn["last_seen"] = max(seen)
    if ev:
        latest = max(ev, key=lambda e: e["date"])
        same_day = [e for e in ev if e["date"] == latest["date"]]
        c = sum(e["count"] for e in same_day)
        t = sum(e["tokens"] for e in same_day)
        dyn["frequency"] = round(c / t * 10_000, 3) if t else None
        dyn["frequency_unit"] = "per_10k_tokens"
    else:
        dyn["frequency"] = None
    dyn["trend"] = compute_trend(entry)
    eff, age, stale = effective_confidence(entry, as_of)
    dyn["confidence_decay"] = {"as_of": as_of.isoformat() if as_of else None,
                               "effective_confidence": eff,
                               "evidence_age_days": age, "stale": stale}
    return entry


def ingest(entries, samples, as_of):
    """Append aggregate evidence to entries (in memory). Returns stats.
    Samples are grouped by (date, source, place, register) so one
    evidence record = one observation period, zeros included — a term
    searched for and not found is fading evidence, not missing data."""
    groups = {}
    for s in samples:
        key = (s["date"], s.get("source") or "unspecified",
               s.get("country"), s.get("region"), s.get("city"),
               (s.get("register") or "mixed").lower(),
               bool(s.get("synthetic_demo")))
        g = groups.setdefault(key, {"sample": s, "texts": [], "tokens": 0})
        g["texts"].append(" " + " ".join(tokens(s["text"])) + " ")
        g["tokens"] += len(tokens(s["text"]))
    stats = {"samples": len(samples), "groups": len(groups),
             "tokens": sum(g["tokens"] for g in groups.values()),
             "entries_touched": 0, "hits": 0}
    for entry in entries:
        variants = term_variants(entry["term"])
        touched = False
        for (d, source, country, region, city, register, synthetic), g in sorted(groups.items()):
            probe = dict(g["sample"])
            if not place_matches(entry, probe):
                continue
            count = sum(count_term(t, v) for t in g["texts"] for v in variants)
            auth, reg = weights(probe)
            ev = {"source": source, "date": d,
                  "place": "/".join(x for x in [country, region, city] if x) or None,
                  "count": count, "tokens": g["tokens"],
                  "frequency_per_10k": round(count / g["tokens"] * 10_000, 3) if g["tokens"] else None,
                  "register": register,
                  "authenticity_weight": auth, "register_weight": reg}
            if synthetic:
                ev["synthetic_demo"] = True
            entry.setdefault("dynamic", {"evidence": []}).setdefault("evidence", []).append(ev)
            touched = True
            stats["hits"] += count
        if touched:
            stats["entries_touched"] += 1
            refresh_dynamic(entry, as_of)
    return stats


def reset_demo(entries, as_of):
    """Strip synthetic_demo evidence; recompute from what remains."""
    removed = 0
    for entry in entries:
        dyn = entry.get("dynamic") or {}
        before = len(dyn.get("evidence", []))
        dyn["evidence"] = [e for e in dyn.get("evidence", [])
                           if not e.get("synthetic_demo")]
        removed += before - len(dyn["evidence"])
        # first/last fall back to remaining dated evidence / source date
        dated = [e["date"] for e in dyn["evidence"] if e.get("date")]
        dyn["first_seen"] = min(dated) if dated else None
        dyn["last_seen"] = max(dated) if dated else None
        refresh_dynamic(entry, as_of)
    return removed


def load_samples(path):
    samples = []
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            s = json.loads(line)
            if "text" not in s or "date" not in s:
                sys.exit(f"{path}:{i}: sample needs at least text and date")
            parse_date(s["date"])  # validate ISO date early
            samples.append(s)
    return samples


def main():
    p = argparse.ArgumentParser(description="Ingest placed/dated samples into Write Local dynamic data")
    p.add_argument("samples", nargs="?", help="JSONL samples file")
    p.add_argument("--text", help="single sample text (with metadata flags)")
    p.add_argument("--country"); p.add_argument("--region"); p.add_argument("--city")
    p.add_argument("--date"); p.add_argument("--source", default="manual sample")
    p.add_argument("--source-type", default="manual")
    p.add_argument("--register", default="mixed", choices=["formal", "informal", "mixed"])
    p.add_argument("--data", action="append", help="entry .v2.json file (repeatable)")
    p.add_argument("--out-dir", help="write updated copies to this directory")
    p.add_argument("--in-place", action="store_true", help="update data files directly")
    p.add_argument("--dry-run", action="store_true", help="report only, write nothing")
    p.add_argument("--report", action="store_true", help="print trend report after ingest")
    p.add_argument("--reset-demo", action="store_true",
                   help="strip synthetic_demo evidence from --data files and recompute")
    p.add_argument("--as-of", help="reference date for decay (default: latest sample date or today)")
    a = p.parse_args()

    data_paths = a.data or DEFAULT_DATA
    datasets = [(path, json.load(open(path, encoding="utf-8"))) for path in data_paths]

    if a.reset_demo:
        as_of = parse_date(a.as_of) or date.today()
        for path, entries in datasets:
            removed = reset_demo(entries, as_of)
            out = path if a.in_place else os.path.join(
                a.out_dir or os.path.dirname(path),
                os.path.basename(path).replace(".json", ".ingested.json"))
            if not a.dry_run:
                os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
                json.dump(entries, open(out, "w", encoding="utf-8"),
                          ensure_ascii=False, indent=1)
            print(f"{path}: removed {removed} synthetic_demo evidence records"
                  f"{' (dry-run)' if a.dry_run else ' -> ' + out}")
        return

    if a.text:
        if not a.date:
            sys.exit("--text needs --date (evidence must be dated)")
        samples = [{"text": a.text, "country": a.country, "region": a.region,
                    "city": a.city, "date": a.date, "source": a.source,
                    "source_type": a.source_type, "register": a.register}]
    elif a.samples:
        samples = load_samples(a.samples)
    else:
        sys.exit("Give a JSONL samples file or --text. See --help.")
    as_of = parse_date(a.as_of) or max(parse_date(s["date"]) for s in samples)

    all_entries = []
    for path, entries in datasets:
        entries = copy.deepcopy(entries)
        stats = ingest(entries, samples, as_of)
        all_entries += entries
        if a.in_place:
            out = path
        elif a.out_dir:
            out = os.path.join(a.out_dir, os.path.basename(path))
        else:
            out = path.replace(".json", ".ingested.json")
        if not a.dry_run:
            os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
            with open(out, "w", encoding="utf-8") as f:
                json.dump(entries, f, ensure_ascii=False, indent=1)
                f.write("\n")
            json.load(open(out, encoding="utf-8"))  # validate round-trip
        print(f"{os.path.basename(path)}: {stats['samples']} samples, "
              f"{stats['tokens']} tokens, {stats['groups']} periods, "
              f"{stats['entries_touched']} entries measured, {stats['hits']} term hits"
              f"{' (dry-run, nothing written)' if a.dry_run else ' -> ' + out}")
    if a.report:
        import trend_report
        print()
        print(trend_report.build_report(all_entries, as_of))


if __name__ == "__main__":
    main()
