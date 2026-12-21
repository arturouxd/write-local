#!/usr/bin/env python3
"""Targeted regression tests for the evidence-maturity dashboard.

Covers: counts reconcile, pending vs excluded vs unknown stay distinct,
country/city scope, missing values shown as unknown (never inferred),
duplicate evidence counted once, corroboration recomputed from quorum
criteria (label alone never counts), validation never invented.
Run: python3 tools/test_source_dashboard.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from build_source_dashboard import corroborated_pairs, load, render, state_of, summarise, validation_summary

CHECKS = 0


def check(cond, msg):
    global CHECKS
    CHECKS += 1
    assert cond, msg


def src(country="EC", city="Cuenca", state="checked", basis="transcript", **kw):
    s = {"name": kw.pop("name", "S"), "type": "reference", "format": "doc",
         "place": {"country": country, "city": city}, "status": kw.pop("status", "")}
    if state is not None:
        s["evidence_state"] = state
    if basis is not None:
        s["inspection_basis"] = basis
    s.update(kw)
    return s


def cand(term, country="EC", city="Cuenca", sources=1):
    return {"term": term, "place": {"country": country, "city": city},
            "status": "candidate", "sources": [{"name": f"s{i}"} for i in range(sources)]}


def ev(word, videos=3, creators=("a", "b"), places=("AR/Mendoza",), label="corroborated"):
    return {"word": word, "videos": videos, "creators": list(creators),
            "places": list(places), "living_use": label}


# --- counts reconcile; pending / excluded / unknown distinct ---
reg = [src(), src(state="pending", basis="not-inspected"), src(state="excluded"),
       src(state=None, basis=None), src(state="weird")]
s = summarise(reg, [], [], None)["maturity"]
check(s["discovery_sources_registered"] == 5, "discovery total")
check(s["investigation_checked"] == 1 and s["investigation_pending"] == 1
      and s["investigation_excluded"] == 1 and s["investigation_unknown_state"] == 2,
      "states distinct, missing/unrecognised = unknown")
check(s["investigation_checked"] + s["investigation_pending"] + s["investigation_excluded"]
      + s["investigation_unknown_state"] == 5, "states reconcile to total")
check(state_of({"status": "checked 2026-12-17"}) == "unknown",
      "free-text status never inferred into a state")

# --- inspection basis: only checked sources, missing = unknown ---
reg = [src(basis="summary"), src(basis=None), src(state="pending", basis="transcript")]
bases = summarise(reg, [], [], None)["maturity"]["inspection_basis_of_checked"]
check(bases == {"summary": 1, "unknown": 1}, f"basis of checked only, missing unknown: {bases}")

# --- country / city scope; multi-country source counted once in total ---
reg = [src(country="EC/MX/AR", city=None), src(country="EC", city="Quito"),
       src(country="EC", city=None, state="pending", basis="not-inspected")]
q = [cand("a"), cand("b", city=""), cand("c", country="MX", city="Mérida")]
g = summarise(reg, q, [], None)
check(g["maturity"]["discovery_sources_registered"] == 3, "multi-country source once in total")
check(g["geography"]["EC"]["sources"] == 3 and g["geography"]["MX"]["sources"] == 1
      and g["geography"]["AR"]["sources"] == 1, "multi-country source in each country scope")
check(g["geography"]["EC"]["candidate_records"] == 2
      and g["geography"]["MX"]["candidate_records"] == 1, "candidate country scope")
check(g["geography"]["EC"]["cities"]["(city not specified)"]["candidates"] == 1,
      "missing city shown as not specified, not guessed")
check(sum(c["candidates"] for c in g["geography"]["EC"]["cities"].values()) == 2,
      "city candidates reconcile to country")

# --- extraction: records vs unique term+place ---
q = [cand("manso", country="AR", city="Mendoza"), cand("Manso", country="AR", city="Mendoza"),
     cand("manso", country="AR", city="Córdoba")]
m = summarise([], q, [], None)["maturity"]
check(m["extraction_candidate_records"] == 3 and m["extraction_unique_term_place"] == 2,
      "records are not unique words")

# --- BUG-045 city aliases group as one canonical place ---
reg = [src(country="AR", city="Cordoba"), src(country="AR", city="Córdoba")]
q = [cand("manso", country="AR", city="Cordoba"),
     cand("manso", country="AR", city="CÓRDOBA")]
g = summarise(reg, q, [], None)
check(list(g["geography"]["AR"]["cities"]) == ["Córdoba"]
      and g["geography"]["AR"]["cities"]["Córdoba"]["sources"] == 2
      and g["geography"]["AR"]["cities"]["Córdoba"]["candidates"] == 2,
      "BUG-045 dashboard aliases one city")
check(g["maturity"]["extraction_unique_term_place"] == 1,
      "BUG-045 unique term+place canonical")

# --- corroboration recomputed; duplicates once; label alone never counts ---
evidence = [ev("manso"), ev("manso"),  # duplicate record
            ev("pandito", creators=("a", "b", "c")),
            ev("fake", videos=2),                      # label says corroborated, quorum fails
            ev("split", places=("EC/Quito", "EC/Cuenca")),
            ev("solo", creators=("a", "a"))]
pairs = corroborated_pairs(evidence)
check(set(pairs) == {("manso", "AR/Mendoza"), ("pandito", "AR/Mendoza")},
      f"only true quorum pairs, duplicates once: {set(pairs)}")
m = summarise([], [], evidence, None)["maturity"]
check(m["video_evidence_records"] == 6 and m["corroboration_expressions"] == 2,
      "evidence records != corroborated expressions")
check(m["video_evidence_still_candidate"] == 3, "non-quorum records still candidate")

# --- validation never invented ---
check(validation_summary(None) is None, "no trust data -> unknown, not zero")
check(validation_summary({"words": {}}) is None, "empty trust -> unknown, not zero")
v = validation_summary({"words": {"a": {"agreement": "candidate"}},
                        "distinct_named_reviewers": 1})
check(v["validated"] == 0 and v["expressions_with_votes"] == 1, "real data, none validated yet")
html_out = render(summarise([src()], [cand("x")], [ev("manso")], None), [src()])
check("Not yet verified" in html_out, "validation shown as not yet verified")
check("not a funnel" in html_out, "stages explicitly not a funnel")

# --- live data reconciliation ---
registry = load("sources-registry.json")["sources"]
queue = load("candidate-queue.json")["candidates"]
evidence = load("quorum-evidence.json")["evidence"]
trust = load("trust.json")
live = summarise(registry, queue, evidence, trust)
lm = live["maturity"]
check(lm["discovery_sources_registered"] == len(registry), "live discovery = registry")
check(lm["investigation_checked"] + lm["investigation_pending"] + lm["investigation_excluded"]
      + lm["investigation_unknown_state"] == len(registry), "live states reconcile")
check(lm["investigation_unknown_state"] == 0, "every live source has a structured state")
check(sum(live["queue_by_country"].values()) == len(queue), "live queue by country reconciles")
check(lm["corroboration_expressions"] <= lm["video_evidence_records"],
      "corroborated never exceeds evidence records")
urls = [s["url"].rstrip("/") for s in registry if s.get("url")]
check(len(urls) == len(set(urls)), "no duplicate source URLs")
# --- music videos: own type/format, counted in videos + separately ---
reg = [src(type="living-music-video", format="music-video"),
       src(type="living-music-video", format="music-video", state="pending", basis="not-inspected"),
       src(type="living-video", format="video")]
ms = summarise(reg, [], [], None)
check(ms["music_videos"] == 2 and ms["music_videos_checked"] == 1 and ms["music_videos_pending"] == 1,
      "music video counts separate")
check(ms["videos"] == 3 and ms["videos_checked"] == 2, "music videos included in video totals")
check(ms["by_type"].get("living-music-video") == 2 and ms["by_format"].get("music-video") == 2,
      "music type/format counters")
check(ms["geography"]["EC"]["music_videos"] == 2, "music by country")
check("music videos checked" in render(ms, reg), "dashboard renders music counts")
# --- v76 digestion: pending by type/reason, missing reason never guessed ---
reg = [src(type="living-music-video", format="music-video", state="pending",
           basis="metadata", pending_reason="listening-required"),
       src(type="living-radio-podcast", format="podcast", state="pending",
           basis="metadata", pending_reason="listening-required"),
       src(state="pending", basis="not-inspected"),
       src(state="checked")]
ps = summarise(reg, [], [], None)["priorities"]
check(ps["pending_by_type"] == {"living-music-video": 1, "living-radio-podcast": 1,
                                "reference": 1}, f"pending by type: {ps['pending_by_type']}")
check(ps["pending_by_reason"] == {"listening-required": 2, "reason-not-recorded": 1},
      f"pending reasons structured, missing shown: {ps['pending_by_reason']}")
check("Why still pending" in render(summarise(reg, [], [], None), reg)
      and "listening-required 2" in render(summarise(reg, [], [], None), reg),
      "dashboard renders pending reasons")
print(f"source dashboard regression passed ({CHECKS} checks)")
