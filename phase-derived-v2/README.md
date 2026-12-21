# Phase Derived V2 — verification package

Rules derived-rules-v2. Fixes Minga Phase 1 challenges: supporting-only
observations cannot raise tier; canonical creator/family strand identity;
structured conflict gate; worklist ranked by evidence quality.

Rerun from clean unzip:
```
python3 build_v2.py
python3 test_v2.py
```
Expected: tiers insufficient 311, candidate 113, source-corroborated 11,
conflicting 3, strongly 0, usable 0, worklist 75, tests 22/22 PASS.
Inputs snapshot in inputs/ with SHA-256 in summary-v2.json / manifest-v2.json.
Derived only. No production claim, benchmark gate not passed.
