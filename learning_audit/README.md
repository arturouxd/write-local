# Write Local by Arturo Gárate
## Evidence audit • v87 integrated research code • 22 December 2026

Minga's learning_audit preview was independently reviewed and integrated in
v87 after Arturo approved it. Code, tests and synthetic fixtures live in the
repo; generated reports and private snapshot outputs
(`v86-baseline.json`, `source_inventory.json`, `forecasts.json`) are not
committed or published on the site and remain in the shared Drive package.
Base v86 archive SHA-256 is
505c6b4a0dea3c81f84c9945dd95981d17ddaf3c93fc7c79175483339158971d.
Python 3.10+ standard library only. Run from write-local/.

    python3 -B -m unittest discover -s learning_audit
    python3 -B learning_audit/review.py
    python3 -B learning_audit/review.py --previous /path/to/earlier/sense-records.json

The command prints a private JSON report. Keep the original snapshots to reproduce changes. Do not publish this report, run against hidden benchmark data or import the counts as new tiers. The first audit baseline is retained privately in Drive. No longitudinal score exists yet.

### Read the output

The audit groups only explicit previous derivative links within each sense. Distinct recorded keys may still share an origin. Missing identity fields are uncertain. Group counts are a sensitivity check, never proof of independent people. Check the original passages, timing, bylines and source citations before resolving the four flags. Direct inspection of the same derivative text does not independently corroborate its origin.

The pilot queue suggests counterexamples first, then provenance, then dated natural speech, unresolved identity and continued testing. A dated observation is not necessarily recent. The matrix compares available meanings for exact normalized forms. Empty city cells are unknown. It cannot estimate relative frequency. Weekly comparison uses identical sense IDs, reports additions and removals separately and refuses silent scope changes. It compares audit fields, not every unrelated metadata field.

### Integration boundary

Offline read-only research. No scheduler, site link, live tier or benchmark
change; every decision abstains and `production_use` is false. City is the
smallest required proof scope; neighborhood is optional bonus only with
exact evidence. Next review the flagged family links and test an explicit
mapping between speakers, guest appearances, publisher aliases and reposts
on disjoint source samples. Keep provenance changes versioned. Retain the
old evidence and add decisions separately. Rollback: remove
`learning_audit/` and its workflow test step.

## v88 checklist continuation (22 December 2026)

Offline/private mechanism layer added after v87 was pushed (f3d5d20):
`rights.py` (task 08-10 rights/coverage audit, configured-input gate
mapping, AV/everyday coverage gaps, verification queue — permission is
never inferred; 246/335 sources still lack an access note and 16/16
configured inputs remain not cleared), `challenges.py` (task 21
adversarial probes, run by the workflow tests every cycle; includes the
AI-output exclusion regression), and `learning.py` (task 19 benchmark
reserve audit, 23 reviewer sampling/disagreement, 24 correction ledger,
26 proof-card data, 27 weekly scorecard, 28 unattended-ledger validator,
30 privacy/retention model). Generated outputs stay private/outside the
public repo. No site, data, tier, schedule or claim change; benchmark
closed, usable 0. Rollback: remove the three modules and test_v88.py.

## v89-v90 checklist batches (22-23 December 2026)

`v89.py`: rights sample worksheet + strict rights-reference validator,
fresh-family benchmark reserve assignment, unattended proof extraction.
`v90.py`: actual dated rights-reference check of six configured routes
(0 cleared: no terms found for Notimercio/Los Andes/Diario Uno,
item-level unspecified CC at UCuenca, MDZ copyright/all-rights-reserved,
PRESEEA research-only noncommercial), benchmark overlap audit (pure
holdout 2, not ready), forecast revisit judgeability (task 22), matched
city comparison with Wilson intervals (task 15), unattended status with
named gaps (task 28: restart/blocked recovery still unproven). No site,
data, tier or claim change; usable 0. Rollback: remove v89/v90 modules
and their tests.

## v93 checklist batch (23 December 2026)

`v93.py`: task 16 language-change audit (emerging/declining/rising/
falling, meaning and sensitivity shift candidates, migration pairing —
matched medium/register/audience strata only; source-mix shift returns
inconclusive, never a change claim), task 29 six-month autonomy
demonstration record (simulation distinguished from real elapsed
operation; real record needs >=180 days, distinct scheduled successful
runs, cost at both ends; public claims still gated by task 32), and
task 25 strategy trial guard (equal budget/cohort, predeclared quality
and coverage margins, rollback on loss, never auto-activates). Offline
only; no site, data, tier or claim change; usable 0. Rollback: remove
`v93.py` and `test_v93.py`.

## v94 checklist batch (23 December 2026)

`v94.py`: task 11 unknown-phrase mining (recurring phrases outside the
known list stage only with 2+ distinct families in the same city,
rights-cleared, dated, locator-bearing; single family is a lead),
task 12 whole-phrase/sense digest (ready for cross-reference only with
gloss/kind/purpose/register/city/family/locator/date and explicit
natural use; mentions supporting-only; variants need a parent), and
task 13 cultural-context assessment (speaker/audience/relationship/
tone/humor/intent/reception/risk known only with value + locator;
appropriateness unknown unless audience, relationship and reception
are evidenced, unresolved when risk is flagged). Offline only; no
site, data, tier or claim change; usable 0. Rollback: remove `v94.py`
and `test_v94.py`.

## v95 checklist batch (23 December 2026)

`v95.py`: task 14 real use vs explanation (only spontaneous explicit
natural use with city/family/locator/date qualifies; teaching,
quotation, fiction, advertising, names, lyrics, explanation are
supporting-only; AI output blocked; counterevidence preserved as
opposing), task 17 independent claim assessment (meaning, naturalness,
frequency, currency, scope, appropriateness, independence,
contradiction each evidenced/unknown/contradicted with locator; any
unknown or contradiction abstains, no blended score), and task 20
error/abstention scoring (extraction, wrong sense, locality,
threshold, false claim, unnecessary abstention counted separately on
a fixed denominator; correct abstention is not an error; zero
denominator rates are null). Offline only; no site, data, tier or
claim change; usable 0. Rollback: remove `v95.py` and `test_v95.py`.

## v96 checklist batch (23 December 2026)

`v96.py`: task 18 threshold-rule comparison (competing 3/5-strand
rules compared only on protected blind-holdout cases with predeclared
minimum cases and false-claim ceiling; thin/unprotected data not
evaluable, ties no winner, never auto-activates), task 19 benchmark
freeze manifest (Cuenca+Mendoza distinct pure-holdout quotas, train
overlap rejected, slices/grading rules/pass criteria hashed before
grading; freezing never passes), and task 22 frozen predictions
(hash-verified, 30/60/90-day revisits judgeable only with fresh
unseen rights-cleared natural evidence matched to sense/country/
city). Offline only; no site, data, tier or claim change; usable 0.
Rollback: remove `v96.py` and `test_v96.py`.
