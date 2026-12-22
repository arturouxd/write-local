#!/usr/bin/env python3
"""Generate the Write Local static read-only API under api/.

GitHub Pages serves these JSON files, so any AI or system can GET local
forms with sources, no account and no server:

  api/index.json            door map + counts
  api/forms/ec.json|mx.json|ar.json   all entries for a country
  api/lookup.json           every term variant -> entries
  api/lookup/<slug>.json    one term variant (accent-folded slug)

Read-only by design: POST /check needs a hosted server (see server.py
and openapi.yaml). Data JSON in data/ stays the source of truth;
regenerate after data changes:  python3 tools/build_api.py
"""
import json, os, re, shutil, unicodedata
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
API = os.path.join(ROOT, "api")
BASE = "https://arturouxd.github.io/write-local"
COUNTRIES = {"EC": "Ecuador", "MX": "Mexico", "AR": "Argentina"}


def slug(term):
    s = unicodedata.normalize("NFKD", term.lower().strip())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def _scope(e):
    place = e.get("place") or {}
    return {**e, "required_scope": "city",
            "evidence_scope": "city" if place.get("city") else "country",
            "city_claim": "city_evidence_recorded" if place.get("city") else "insufficient_coverage_no_claim",
            "neighborhood_required": False,
            "neighborhood_claim": "insufficient_coverage_no_claim"}

def load_entries():
    entries = []
    for name in sorted(os.listdir(DATA)):
        if not name.endswith(".json") or name.endswith(".v2.json"):
            continue
        data = json.load(open(os.path.join(DATA, name), encoding="utf-8"))
        if isinstance(data, list):
            entries.extend(_scope(e) for e in data
                           if isinstance(e, dict) and "term" in e and "place" in e)
    return entries


def main():
    entries = load_entries()
    if os.path.isdir(API):
        shutil.rmtree(API)
    os.makedirs(os.path.join(API, "forms"))
    os.makedirs(os.path.join(API, "lookup"))

    by_country = {}
    for cc, label in COUNTRIES.items():
        rows = [e for e in entries if (e.get("place") or {}).get("country") == cc]
        by_country[cc] = rows
        doc = {"tool": "write-local", "country": cc, "country_name": label,
               "place_scope": {"required_scope": "city", "neighborhood_required": False,
                               "neighborhood_role": "optional_bonus_only_with_exact_evidence"},
               "count": len(rows), "generated": date.today().isoformat(),
               "note": "Local forms are identity to conserve, not errors to fix. "
                       "Entries carry source, status, and confidence; draft means draft.",
               "entries": rows}
        with open(os.path.join(API, "forms", cc.lower() + ".json"), "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=2)

    lookup = {}
    for e in entries:
        for variant in [v.strip() for v in e["term"].split("/")]:
            if variant:
                lookup.setdefault(slug(variant), []).append(e)
    with open(os.path.join(API, "lookup.json"), "w", encoding="utf-8") as f:
        json.dump({"tool": "write-local", "generated": date.today().isoformat(),
                   "terms": {k: {"found": len(v), "entries": v}
                             for k, v in sorted(lookup.items())}},
                  f, ensure_ascii=False, indent=2)
    for key, rows in lookup.items():
        with open(os.path.join(API, "lookup", key + ".json"), "w", encoding="utf-8") as f:
            json.dump({"tool": "write-local", "term_slug": key, "found": len(rows),
                       "entries": rows,
                       "note": "Accent-folded slug. No file for a term means no "
                               "sourced entry — do not invent a regional norm."},
                      f, ensure_ascii=False, indent=2)

    index = {
        "tool": "write-local",
        "tagline": "AI writing that sounds like home, not like a translation.",
        "place_scope": {"required_scope": "city", "neighborhood_required": False,
                        "neighborhood_role": "optional_bonus_only_with_exact_evidence"},
        "generated": date.today().isoformat(),
        "read_only_static_api": True,
        "base": BASE + "/api",
        "endpoints": {
            "index": BASE + "/api/index.json",
            "forms_by_country": {cc: f"{BASE}/api/forms/{cc.lower()}.json"
                                 for cc in COUNTRIES},
            "lookup_all": BASE + "/api/lookup.json",
            "lookup_one": BASE + "/api/lookup/<term-slug>.json",
        },
        "counts": {cc: len(rows) for cc, rows in by_country.items()},
        "lookup_terms": len(lookup),
        "check": "POST /check is not static. Use the web app, MCP server, "
                 "CLI, or deploy server.py (see DOORS.md and openapi.yaml).",
        "web": BASE + "/",
        "repo": "https://github.com/arturouxd/write-local",
    }
    with open(os.path.join(API, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    print(f"api/: {sum(len(r) for r in by_country.values())} entries, "
          f"{len(lookup)} lookup terms, counts={index['counts']}")


if __name__ == "__main__":
    main()
