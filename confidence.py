#!/usr/bin/env python3
"""v77 confidence layer (D1-D10, 2026-12-21). Provisional tiers, honest gates.

Counts and provenance only -- no percentages. Candidate / insufficient /
conflicting abstain or use neutral fallback. Source/strongly corroborated
are provisional and NOT usable in production until the Cuenca+Mendoza
benchmark passes (usable_in_production stays 0). Undated is never recent,
unresolved conflict gates use, unknown rights are aggregate-only, and
AI output is never evidence for itself.
"""
import json, os, re

_PATH = os.path.join(os.path.dirname(__file__), "data", "confidence.json")
_CACHE = None

def load():
    global _CACHE
    if _CACHE is None:
        try:
            _CACHE = json.load(open(_PATH, encoding="utf-8"))
        except Exception:
            _CACHE = {"tier_counts": {}, "total_records": 0, "records": [],
                      "benchmark_gate": "not passed", "usable_in_production": 0}
    return _CACHE

def policy_for(record):
    tier = record["tier"]
    if tier == "conflicting" or record.get("conflict_gate"):
        return "abstain — unresolved conflict gates use; neutral fallback"
    if tier in ("candidate", "insufficient"):
        return "abstain or neutral fallback — evidence below corroboration"
    return ("provisional evidence shown with provenance; not a production "
            "claim until benchmark passes")

def matched(text, country, city=None):
    data = load(); t = " " + (text or "").lower() + " "; out = []
    for r in data["records"]:
        if r["place"]["country"] != country:
            continue
        if city and r["place"].get("city") and r["place"]["city"].lower() != city.lower():
            continue
        if re.search(r"(?<![a-záéíóúñ])" + re.escape(r["expression"].lower()) +
                     r"(?![a-záéíóúñ])", t):
            out.append({**r, "policy": policy_for(r)})
    return out

def summary(text="", country="MX", city=None):
    data = load()
    return {"benchmark_gate": data["benchmark_gate"],
            "usable_in_production": data["usable_in_production"],
            "total_records": data["total_records"],
            "tier_counts": data["tier_counts"],
            "matched": matched(text, country, city) if text else [],
            "note": "Counts/denominators and provenance only; no percentages. "
                    "Undated never recent; conflict gates use; unknown rights "
                    "aggregate-only; AI output never evidence."}
