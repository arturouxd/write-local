#!/usr/bin/env python3
"""Run the 30-case eval against checker.py. Pass = every expected flag
category is raised, and clean cases (expect=[]) raise no flags."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from checker import check

cases = json.load(open(os.path.join(os.path.dirname(__file__), "cases.json"), encoding="utf-8"))
passed = 0
for c in cases:
    r = check(c["text"], c["country"], c["register"])
    got = {f["category"] for f in r["flags"]}
    ok = set(c["expect"]).issubset(got) if c["expect"] else len(got) == 0
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'} #{c['id']:2d} {c['country']}/{c['register']:8s} "
          f"expect={c['expect']} got={sorted(got)}")
print(f"\n{passed}/{len(cases)} passed")
