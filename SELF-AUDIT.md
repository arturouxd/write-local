# Self-audit — rules checked and created by the system

Problem (Arturo, 2026-12-14): a human caught ñaños -> formal Spain passing.
First run or not, the system must not depend on a human to spot rule bugs.

## How rules get checked (no human spotter)
`tools/self_audit.py` generates tests from the data itself and verifies
invariants for every entry, every country pair:
1. Conserved at home — local form for its own country is conserved, not flagged.
2. Foreign away — same form for another country flags LOCALE.
3. Plural matches singular entry.
4. Informal local form flags REGISTER for formal audiences abroad.
545/545 invariant checks passed on first run (2026-12-14). Run before every
release; a failure blocks the push. New country or entry automatically gets
the full matrix — coverage grows with data, not with human attention.

## How rules get created (AI + evidence, minimum human)
1. Adapters ingest natural, no-pressure local communication with place/date.
2. Cross-reference quorum approves forms by sufficient local use
   (3+ sources, 2+ periods, weighted frequency) — see DYNAMIC-DATA.md.
3. Approved forms become entries; entries generate checker behavior and
   self-audit tests automatically. No hand-written rule per word.
4. Adversarial generation: the system creates wrong-audience, wrong-register,
   plural/conjugated variants of every entry and verifies flags fire.
5. Humans touch only the exception queue: cultural risk, source conflicts,
   quorum borderlines. Judgment where judgment is irreplaceable, nowhere else.

## Honest limits
Invariants catch structural rule bugs, not wrong linguistic judgment in an
entry. Entry truth still comes from sources + quorum + native exceptions.
Morphology beyond plural (conjugation) is designed, not complete.
