#!/usr/bin/env python3
"""Migrate Write Local entries to schema v2 (dynamic fields).

Adds a `dynamic` object (first_seen, last_seen, frequency, trend,
evidence) to each entry. Defaults come from the entry's own source
date; frequency stays null and trend stays "unknown" until measured —
never guessed. Originals are not modified: output goes to
<name>.v2.json beside the input (or --out PATH).

Usage:
  python3 tools/migrate_schema.py data/ecuador-seed.json
  python3 tools/migrate_schema.py data/ecuador-candidates-local-media.json
"""
import argparse, copy, json, os, sys


def migrate_entry(entry):
    e = copy.deepcopy(entry)
    if "dynamic" in e:
        return e, False
    src = e.get("source") or {}
    date = src.get("date")
    place = (e.get("place") or {}).get("country")
    e["dynamic"] = {
        "first_seen": date,
        "last_seen": date,
        "frequency": None,
        "trend": "unknown",
        "evidence": [{"source": src.get("name"), "date": date,
                      "place": place, "count": None}] if src else [],
    }
    return e, True


def main():
    p = argparse.ArgumentParser(description="Add schema-v2 dynamic fields to entries")
    p.add_argument("input", help="JSON file: array of entries")
    p.add_argument("--out", help="Output path (default: <input stem>.v2.json)")
    a = p.parse_args()
    data = json.load(open(a.input, encoding="utf-8"))
    if not isinstance(data, list):
        sys.exit("Expected a JSON array of entries.")
    migrated, changed = [], 0
    for entry in data:
        e, did = migrate_entry(entry)
        migrated.append(e)
        changed += did
    out = a.out or (os.path.splitext(a.input)[0] + ".v2.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(migrated, f, ensure_ascii=False, indent=1)
        f.write("\n")
    # validate round-trip
    json.load(open(out, encoding="utf-8"))
    print(f"{a.input}: {len(migrated)} entries, {changed} migrated -> {out} (JSON valid)")


if __name__ == "__main__":
    main()
