#!/usr/bin/env python3
"""Cuenca + Mendoza benchmark harness scaffold (D6, 2026-12-21).

Blind holdout by creator/source-family: a family is entirely in train or
entirely in holdout, never both, so copied/derivative strands cannot leak.
Errors split extraction (missed/wrong sense, place, strand) from threshold
(right extraction, wrong tier call). No pass is claimed by this scaffold;
production usable stays 0 until a real blind run meets BENCHMARK.md criteria.
"""
import argparse, hashlib, json, pathlib, collections
ROOT = pathlib.Path(__file__).resolve().parent.parent
PLACES = {("EC", "Cuenca"), ("AR", "Mendoza")}

def family_bucket(family, holdout_mod=4):
    """Deterministic blind split: ~1 in holdout_mod families held out."""
    h = int(hashlib.sha256(family.encode()).hexdigest(), 16)
    return "holdout" if h % holdout_mod == 0 else "train"

def classify_error(expected, predicted):
    """Extraction error vs threshold error, never merged."""
    if expected.get("sense") != predicted.get("sense") or \
       expected.get("place") != predicted.get("place") or \
       expected.get("strand_keys") != predicted.get("strand_keys"):
        return "extraction"
    if expected.get("tier") != predicted.get("tier"):
        return "threshold"
    return "none"

def scaffold():
    data = json.load(open(ROOT / "data/confidence.json", encoding="utf-8"))
    recs = [r for r in data["records"]
            if (r["place"]["country"], r["place"].get("city")) in PLACES]
    fams = collections.Counter()
    for r in recs:
        for k in r["strand_keys"]:
            fams[family_bucket(k)] += 1
    return {"places": ["EC/Cuenca", "AR/Mendoza"], "records": len(recs),
            "tier_counts": dict(collections.Counter(r["tier"] for r in recs)),
            "strand_family_buckets": dict(fams),
            "benchmark_gate": "not passed", "usable_in_production": 0,
            "pass_claimed": False,
            "error_split": ["extraction", "threshold"],
            "next": "blind human grading of holdout sample; see BENCHMARK.md"}

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--scaffold", action="store_true")
    p.parse_args(); print(json.dumps(scaffold(), ensure_ascii=False, indent=1))
