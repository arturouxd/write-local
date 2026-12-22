#!/usr/bin/env python3
"""v77 confidence layer (D1-D10, 2026-12-21). Provisional tiers, honest gates.

Counts and provenance only -- no percentages. Candidate / insufficient /
conflicting abstain or use neutral fallback. Source/strongly corroborated
are provisional and NOT usable in production until the Cuenca+Mendoza
benchmark passes (usable_in_production stays 0). Undated is never recent,
unresolved conflict gates use, unknown rights are aggregate-only, and
AI output is never evidence for itself.

Place scope (Arturo, 2026-12-22): city is the smallest required proof
scope. Neighborhood is optional context/bonus only with exact real
evidence; otherwise neighborhood coverage is insufficient and no
neighborhood claim is made. Missing neighborhood never blocks city proof.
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

def place_scope(record, neighborhood=None):
    place = record.get("place") or {}
    qualifying = bool(record.get("qualifying_strands") or
                      record.get("strand_keys"))
    exact = bool(neighborhood and place.get("neighborhood") and
                 str(place["neighborhood"]).lower() == str(neighborhood).lower() and
                 qualifying and not record.get("conflict_gate") and
                 record.get("tier") not in ("insufficient", "candidate", "conflicting"))
    return {
        "required_scope": "city",
        "evidence_scope": "city" if place.get("city") else "country",
        "city_claim": ("city_evidence_recorded" if place.get("city") else
                       "insufficient_coverage_no_claim"),
        "neighborhood_required": False,
        "neighborhood_claim": ("exact_evidence_present" if exact else
                               "insufficient_coverage_no_claim"),
    }

def matched(text, country, city=None, neighborhood=None):
    data = load(); t = " " + (text or "").lower() + " "; out = []
    for r in data["records"]:
        if r["place"]["country"] != country:
            continue
        if city and r["place"].get("city") and r["place"]["city"].lower() != city.lower():
            continue
        if re.search(r"(?<![a-záéíóúñ])" + re.escape(r["expression"].lower()) +
                     r"(?![a-záéíóúñ])", t):
            out.append({**r, "policy": policy_for(r),
                        "place_scope": place_scope(r, neighborhood)})
    return out

def summary(text="", country="MX", city=None, neighborhood=None):
    data = load()
    return {"benchmark_gate": data["benchmark_gate"],
            "usable_in_production": data["usable_in_production"],
            "total_records": data["total_records"],
            "tier_counts": data["tier_counts"],
            "place_scope": {"smallest_required_scope": "city",
                            "neighborhood_required": False,
                            "neighborhood_role": "optional_bonus_only_with_exact_evidence",
                            "neighborhood_input": neighborhood or None,
                            "neighborhood_claim_without_exact_evidence": "insufficient_coverage_no_claim"},
            "matched": matched(text, country, city, neighborhood) if text else [],
            "note": "Counts/denominators and provenance only; no percentages. "
                    "Undated never recent; conflict gates use; unknown rights "
                    "aggregate-only; AI output never evidence. City is "
                    "the smallest required proof scope; neighborhood is "
                    "optional bonus only and never a gate."}
