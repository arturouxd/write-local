#!/usr/bin/env python3
"""Write Local trend report — plain language, minimum human interaction.

Reads entry .v2.json files (default: the Ecuador pilot, or the demo
output with --demo) and reports:
- rising / fading / stable / unknown forms, with frequency per 10k tokens
- stale entries needing fresh evidence (confidence decayed)
- the exception queue: what a human actually has to look at
  (cultural-risk terms, low effective confidence, term conflicts)

Synthetic demo evidence is flagged loudly: it proves mechanics,
never real frequency.

Usage:
  python3 tools/trend_report.py
  python3 tools/trend_report.py --demo
  python3 tools/trend_report.py data/samples/demo-output/ecuador-seed.v2.json
"""
import argparse, json, os, sys
from collections import defaultdict
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ingest as ing

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fmt(entry):
    dyn = entry.get("dynamic") or {}
    freq = dyn.get("frequency")
    place = entry.get("place") or {}
    where = "/".join(x for x in [place.get("country"), place.get("region")] if x)
    return (f"  {entry['term']} [{where}] "
            f"freq={freq if freq is not None else 'unmeasured'}/10k "
            f"last_seen={dyn.get('last_seen')}")


def build_report(entries, as_of):
    lines = [f"Write Local trend report — as of {as_of.isoformat()}, "
             f"{len(entries)} entries"]
    synthetic = sum(1 for e in entries
                    for ev in (e.get("dynamic") or {}).get("evidence", [])
                    if ev.get("synthetic_demo"))
    if synthetic:
        lines.append(f"WARNING: {synthetic} evidence records are SYNTHETIC DEMO "
                     "data. Trends below prove pipeline mechanics only — "
                     "they are not real frequency.")
    by_trend = defaultdict(list)
    for e in entries:
        by_trend[(e.get("dynamic") or {}).get("trend", "unknown")].append(e)
    for trend in ("rising", "fading", "stable", "unknown"):
        group = sorted(by_trend.get(trend, []),
                       key=lambda e: -((e.get("dynamic") or {}).get("frequency") or 0))
        lines.append(f"\n{trend.upper()} ({len(group)})")
        lines += [fmt(e) for e in group[:15]]
        if len(group) > 15:
            lines.append(f"  … and {len(group) - 15} more")

    stale = []
    for e in entries:
        eff, age, is_stale = ing.effective_confidence(e, as_of)
        if is_stale or (e.get("dynamic") or {}).get("frequency") is None:
            stale.append((e, eff, age))
    lines.append(f"\nSTALE / UNMEASURED — needs fresh evidence ({len(stale)})")
    for e, eff, age in stale[:15]:
        lines.append(fmt(e) + f" effective_confidence={eff}"
                     + (f" evidence_age={age}d" if age is not None else ""))
    if len(stale) > 15:
        lines.append(f"  … and {len(stale) - 15} more")

    # Exception queue: the only part a human must touch.
    exceptions = []
    seen_terms = defaultdict(list)
    for e in entries:
        for v in ing.term_variants(e["term"]):
            seen_terms[v].append(e)
    conflicted = {id(e) for group in seen_terms.values() if len(group) > 1
                  for e in group}
    for e in entries:
        reasons = []
        if e.get("classification_if_mismatched") == "CULTURAL RISK":
            reasons.append("cultural-risk: human framing required, never auto-recommend")
        eff, _, _ = ing.effective_confidence(e, as_of)
        if eff == "low":
            reasons.append("effective confidence low")
        if id(e) in conflicted:
            reasons.append("term appears in multiple entries: check conflict")
        if reasons:
            exceptions.append((e, reasons))
    lines.append(f"\nEXCEPTION QUEUE — human review ({len(exceptions)})")
    for e, reasons in exceptions:
        lines.append(fmt(e) + " — " + "; ".join(reasons))
    lines.append("\nEverything not in the exception queue flows automatically: "
                 "ingest -> count -> compare -> update with provenance.")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description="Plain trend report for Write Local entries")
    p.add_argument("data", nargs="*", help="entry .v2.json files")
    p.add_argument("--demo", action="store_true",
                   help="report on data/samples/demo-output/ instead of real data")
    p.add_argument("--as-of", help="reference date YYYY-MM-DD (default today)")
    a = p.parse_args()
    if a.data:
        paths = a.data
    elif a.demo:
        d = os.path.join(ROOT, "data", "samples", "demo-output")
        paths = [os.path.join(d, n) for n in sorted(os.listdir(d))
                 if n.endswith(".json")]
    else:
        paths = ing.DEFAULT_DATA
    entries = []
    for path in paths:
        entries += json.load(open(path, encoding="utf-8"))
    as_of = ing.parse_date(a.as_of) or date.today()
    print(build_report(entries, as_of))


if __name__ == "__main__":
    main()
