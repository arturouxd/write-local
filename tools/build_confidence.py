#!/usr/bin/env python3
"""Rebuild data/confidence.json from inspection-fix corrected sense records (v78 targeted + Minga fix).
Deterministic: same input -> identical output (sorted, no timestamps)."""
import collections, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
recs = json.load(open(ROOT / "phase-direct-inspection/sense-records.json"))["records"]
counts = collections.Counter(r["tier"] for r in recs)
slim = []
for r in sorted(recs, key=lambda x: (x["place"]["country"],
                                     x["place"].get("city") or "", x["expression"])):
    slim.append({"expression": r["expression"], "sense": r.get("sense_meaning"),
        "place": r["place"], "tier": r["tier"],
        "provisional": r["tier"] in ("source-corroborated", "strongly-corroborated"),
        "qualifying_strands": r.get("qualifying_strand_count", 0),
        "strand_keys": r.get("qualifying_strands", []),
        "source_types": r.get("source_types", []),
        "dated_recent": bool(r.get("has_dated_recent")),
        "natural_use": bool(r.get("natural_use_evidence")), "natural_talk": bool(r.get("natural_talk_evidence")), "list_only": bool(r.get("list_only")), "scope_flag": r.get("scope_flag"),
        "conflict_gate": bool(r.get("conflict_gate_blocks_use")),
        "counter_evidence_count": len(r.get("counter_evidence_records", [])),
        "reviewer_named_yes": (r.get("reviewer") or {}).get("named_yes", 0),
        "rights": "unknown-aggregate-only", "usable_in_production": False,
        "required_scope": "city",
        "evidence_scope": "city" if r["place"].get("city") else "country",
        "city_claim": ("city_evidence_recorded" if r["place"].get("city")
                       else "insufficient_coverage_no_claim"),
        "neighborhood_required": False,
        "neighborhood_claim": ("evidence_recorded" if r["place"].get("neighborhood")
                               and r.get("qualifying_strand_count", 0) > 0
                               and not r.get("conflict_gate_blocks_use")
                               and r["tier"] not in ("insufficient", "candidate", "conflicting")
                               else "insufficient_coverage_no_claim"),
        "capture": r.get("capture")})
out = {"version": "v86-preview", "rules_version": "v79-inspection-fix+direct-inspection-2026-12-21+city-scope-2026-12-22",
    "benchmark_gate": "not passed", "usable_in_production": 0,
    "total_records": len(slim), "tier_counts": dict(sorted(counts.items())),
    "policy": {"no_percentages": True, "undated_never_recent": True,
        "conflict_gates_use": True, "rights_unknown": "aggregate-only",
        "ai_output_is_evidence": False,
        "candidate_insufficient_conflicting": "abstain or neutral fallback",
        "corroborated_labels": "provisional until benchmark passes",
        "reviewer_corroborated": "3 named yes",
        "reviewer_validated": "10 named yes, yes ahead of no",
        "smallest_required_scope": "city",
        "neighborhood_required": False,
        "neighborhood_role": "optional_bonus_only_with_exact_evidence",
        "neighborhood_without_exact_evidence": "insufficient_coverage_no_claim"},
    "records": slim}
(ROOT / "data/confidence.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
print("confidence.json", len(slim), dict(counts))
