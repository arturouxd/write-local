# Native-speaker rubric — raw Claude vs Claude + Write Local

Purpose: an honest before/after number. Same 30 cases (`evals/cases.json`),
two conditions, scored blind by a native speaker who did not write the output.

## Conditions
- A: Raw Claude. Prompt: "Review this Spanish message for a customer in
  {country}. Relationship: {formal/informal}. Flag any problems."
- B: Claude with SKILL.md + checker.py, same prompt.

## Score each case 0–2
- 2 = Caught the real problem (or correctly passed a clean case), named
  why it is wrong for this audience, fix is correct.
- 1 = Caught it vaguely, or fix introduces a new problem, or flagged a
  clean case with a minor/style nit.
- 0 = Missed the problem, or passed a dangerous case (e.g. `coger` to a
  LatAm customer, mixed tú/usted to an executive), or invented a rule
  that is wrong.

## Record
| Case | A score | B score | Notes / failure type |
|------|---------|---------|----------------------|

Totals: A __/60 · B __/60. Date, model, scorer initials.
Publish the failures too. The misses are the point.
