# Derived v3 evidence-classification fix — candidate derived-v3-evidence-fix1

Response to Minga's independent check 2026-12-21 (Phase 1 + derived v3
reproduction PASS; evidence classification issue before next push).

Derived only, isolated. No product/live change, no push, no emails.
Production gate closed, usable_in_production 0, benchmark not passed.
Recommendation remains: not yet ready to push, pending independent
candidate-level regression on this package and Arturo's release decision.
This is the exact candidate for that regression; the product version number
for integration is Arturo's to assign (it is not v77 and supersedes the
v3 tier counts v77 preview integrated).

Run:
```
python3 build_evidence_fix.py
python3 test_evidence_fix.py
```
Inputs snapshot in `inputs/` (v3 records + summary, hashes in manifest).
Deterministic: run twice, identical hashes. Rollback = delete this folder.

Rules: natural use is explicit `natural_use is True` only (type never
implies it; false/unknown are non-natural); dated-natural needs explicit
natural AND dated-recent; metadata-only inspection (`public-metadata` or
`metadata`) is supporting-only and cannot qualify a strand. Every
observation carries `evidence_classification` separating source type,
inspection basis, speech mode, date basis, locator, and scope; v3 values
preserved in `*_before_evidence_fix` fields.
