# Write Local evidence-classification fix — derived-v3-evidence-fix1 (2026-12-21)

Minga independently reproduced Phase 1 (15/15) and derived v3 (18/18);
reproduction verified, original strand correctness not established.
Her logic issue is conceded and fixed here in an isolated derived package.
No product/live change, no push, no email sent. Production gate closed,
usable 0, benchmark not passed. Not yet ready to push.

## Fixes
1. Natural use explicit only: `natural_use is True`. `type in NATURAL`
   removed from tier and dated-natural worklist logic. Explicit false
   (promoted list/explainer) and unknown are non-natural.
2. Metadata-only supporting: `inspection_basis` in {public-metadata (18),
   metadata (12)} demoted to supporting-only, 30 observations total.
   They are not declared invalid; they need a context-bearing
   locator/timecode (as rights permit) to qualify again.
3. Every observation gains `evidence_classification`: source type vs
   inspection basis, metadata-only/basis-debt flags, explicit natural,
   speech mode (scripted/elicited/list-explainer only when the note says
   so, else unknown-not-recorded), date basis (observed vs published not
   distinguished in source data — flagged, undated never recent),
   locator + status, scope place-label type. V3 history preserved in
   `*_before_evidence_fix` fields.

Scope boundary: bases other than metadata-only keep v3 qualifying status
for comparability; not-recorded/not-inspected/unknown/catalogue are
flagged basis debt to backfill before benchmark/production use.

## Recomputed tiers (438 records)
- Before: insufficient 313, candidate 111, source-corroborated 8,
  strongly-corroborated 3 (provisional), conflicting 3, usable 0.
- After: insufficient 382, candidate 46, source-corroborated 7,
  strongly-corroborated 0, conflicting 3, usable 0.
- manso/pandito/topar: 5/6/7 strands strongly -> 4 strands each
  source-corroborated, matching Minga's exclusion calculation.
- No source-corroborated record now has explicit natural evidence.
- Worklist recomputed: 72 -> 70, dated-natural scoring explicit-only,
  missing reasons distinguish dated-non-natural vs undated-natural.

## Verification
31/31 regression tests pass, including explicit-false living-video,
unknown natural, dated non-natural and undated natural separately,
metadata-only demotion, tier gates, history preservation, usable 0.
Builder deterministic (identical SHA-256 on rerun, manifest included).

## Next
Independent candidate-level regression by Minga on this exact package,
then Arturo decides integration version and any push. Benchmark/release
conditions still gate production use.
