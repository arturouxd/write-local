# Write Local — Bug Register

Historical failures, corrections and regression tests (Constitution
principle 5: a bug becomes reusable knowledge). Earlier hunts
BUG-001..BUG-042 are recorded in TODO.md and encoded as permanent
regressions in tools/bug_audit_regression.py; this register starts
with the V71 independent bug hunt (ChatGPT, 2026-12-17, forwarded by
Arturo) and continues from there. Every entry names its regression.

## BUG-043 — HIGH — Localization result mislabeled after location change

- Found: V71 bug hunt, offline Chromium, mocked delayed response.
  Submit for EC/Cuenca, switch form to AR/Córdoba while pending,
  resolve: request was EC/Cuenca but the result context and register
  assessment read current DOM values after `await` and claimed
  Argentina / Córdoba.
- Fix (v72 preview): the submit handler freezes a snapshot of every
  request field (text, country + label, city, neighborhood, purpose,
  register/audience + label, tone + label) before the first await and
  renders only from that snapshot. A sequence counter drops stale
  responses and stale errors, so an older response can never overwrite
  a newer result.
- Regression: tools/bug_audit_regression.py v72 homepage — delayed
  EC/Cuenca response after switching to AR/Córdoba still renders
  "Ecuador / Cuenca / Centro · Customers …"; stale-response overwrite
  test. Principles: 1 truth over confidence, 16 one source of truth,
  19 honesty over appearance.

## BUG-044 — HIGH — Meaning guard ignored by the front end

- Found: V71 bug hunt, mocked backend. "Do not pay $100" localized as
  "Pague $200" with `meaning_guard={numbers_preserved:false,
  negation_source:true, negation_localized:false}` and no checker
  flags; the page showed the changed amount/negation under
  "No flags from checker inside" with no guard warning. (No live
  mistranslation claimed; the guard existed server-side but was never
  rendered.)
- Fix (v72 preview): guard state is part of the Correct dimension.
  Failure (numbers changed, negation lost, negation added) renders a
  prominent role="alert" warning above the result, changes the
  eyebrow and Correct heading, opens the meaning preview, and never
  shows a reassuring "no flags" verdict. Missing/incomplete guard
  data renders as "meaning not verified", never as safe. A pass is
  labelled deterministic-only — not independent verification, and the
  meaning preview is named a same-system back-translation. Original
  and localized text always stay visible for comparison.
- Regression: tools/bug_audit_regression.py v72 homepage — exact
  mocked failure, missing-guard, and guard-pass cases. Principles:
  1, 2 evidence over assumptions, 8 reliability before growth,
  9 unknown is not negative evidence, 18 prove before publishing.

## BUG-045 — MEDIUM — City alias mismatch (Córdoba vs Cordoba)

- Found: V67, persisted V71. Reviewer candidate selection compared
  lowercased city strings, so Argentina + "Córdoba" showed 38
  candidates (10 city-tagged) while "Cordoba" showed 28 (0 tagged).
  The same split existed in local answer/draft keys, stored records
  and evidence counting.
- Fix (v72 preview): one canonical place identity.
  data/place-aliases.json is the source of truth (known places,
  canonical geographic IDs, aliases); place_identity.py serves the
  server, counting loop and dashboard; reviewer.html embeds the same
  table (parity regression-checked). Matching is country-scoped and
  alias-based: accents/case fold only for known places, so
  Cordoba = Córdoba = CÓRDOBA in Argentina, Ciudad de México/CDMX =
  Mexico City, while ambiguous names never guess-merge ("Mexico" is
  not Mexico City, "Tucumán" is not San Miguel de Tucumán, Córdoba in
  Spain is not Córdoba in Argentina, unknown towns keep exact
  spelling in their identity). Applied consistently to candidate
  selection, done/settled checks, answer/draft keys (legacy
  alias-spelled drafts merge into the canonical place), SEND grouping
  and anonymous reviewer identity, the server stored record
  (canonical city + place_id recomputed server-side, client-sent
  place_id never trusted), evidence counting (legacy alias spellings
  count as one place; trust.json gains place_ids), dashboard city
  grouping, and localize place echo. The reviewer's entered spelling
  is preserved everywhere it matters: the city field is never
  rewritten, payloads carry city_original/city_originals, stored
  records keep them, and the issue title notes "(entered as …)".
  Idempotency hashing binds the new fields only when sent, so
  outstanding pre-fix SEND snapshots still reconcile exactly.
- Regression: tools/bug_audit_regression.py v72 reviewer + counting +
  stored-record cases (38/10 for every spelling, ambiguity guards,
  legacy draft merge, partial-typing pollution guard);
  tools/test_source_dashboard.py BUG-045 checks (32 total).
  Principles: 10 preserve diversity, 12 improve without destroying,
  13 assess connections, 16, 17 trace decisions.

## Release status

v72 is a preview only. No production push or release authorization;
Arturo decides. Deployed V71 parity, real AI responses and
physical-device behavior remain unverified.
