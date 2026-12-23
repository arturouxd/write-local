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

## V72 live retest (ChatGPT/Dot, 2026-12-18, Arturo reports V72 pushed)

- BUG-045: PASS at reviewer UI level (Córdoba/Cordoba 38 eligible words,
  shared draft, Mendoza did not inherit; Mexico City/Ciudad de
  México/CDMX 55, Guadalajara 51). Server storage/counting unverified.
- BUG-044: PARTIAL PASS. Two real fixed-location translations kept
  amounts/negation and showed the deterministic-only limitation.
  Failure/missing-guard cases remain mocked-test only (regression above).
- BUG-043: NOT VERIFIED live. Both changed-context tests (EC/Cuenca →
  AR/Córdoba while pending) ended "AI unavailable right now"; fixed-
  location controls succeeded; no mislabeled result displayed.
  Investigation (v73 preview): changing the form never cancels the
  request in code (no abort; sequence guard only drops stale responses
  after a newer submit), so the live failures were masked server/network
  errors. The UI now distinguishes server error (with status, naming the
  original request place) from network failure and from an empty result,
  and states nothing was localized or relabeled. Delayed-success live
  handling remains unverified; mocked delayed/stale/error cases are
  permanent regressions.

## BUG-046 — HIGH — Reviewer grade samples cross place

- Found: V72 live bug hunt. Ecuador/Quito was shown two Cuenca-tagged
  grade samples under "Our tool localized this for your place";
  AR/Córdoba got the Buenos Aires sample. Quito word queue correctly
  identified Quito (23). Storage impact was not tested live.
- Fix (v73 preview): grade samples are place-scoped in the reviewer
  (country + canonical city; no compatible sample = honest "No grading
  text for {city} yet", another city's text is never shown) and on the
  server (grade/grade-comment rejected unless the respondent's canonical
  place is the sample's place). A legacy grade collected under the wrong
  place is held visibly on the device, never sent as that place's
  evidence and never silently deleted.
- Regression: tools/bug_audit_regression.py v73 — Quito 23 words/no
  Cuenca sample, Córdoba no Buenos Aires sample, Cuenca sample shown,
  legacy cross-place grade held + not sent; server Quito/Córdoba grades
  rejected, Cuenca accepted. Principles: 1, 2, 6, 9, 18.
- Reviewer invitations: Dot recommends holding broader invitations
  until this is corrected live or review is limited to compatible
  locations. Arturo decides; v73 is preview only.

## BUG-047 — HIGH — Explanation/translation mismatch

- Found: V72 live bug hunt. EC/Cuenca result "No transfieras $75 antes
  del lunes." — "Why these words?" claimed use of "realizar una
  transferencia" and "evita", neither in the result; Local said no
  conserved local form matched, yet the explanation attributed phrases
  to local business ads.
- Fix (v73 preview): choices are anchored in the displayed text on the
  server and again in the homepage. A choice whose term does not appear
  in the localized result (accent/case-folded) is dropped; an explanation
  quoting absent phrases is replaced with an honest not-evidence note;
  with no anchored choice the UI says no local-word explanation is
  anchored and no local choice is claimed. The localize prompt now
  requires terms copied from the result and forbids attributing wording
  to ads/reviewers/sources unless it is in the result.
- Regression: tools/bug_audit_regression.py v73 — Dot's exact case
  server + homepage, anchored choice still shown, Local dimension does
  not claim a match. Principles: 1, 2, 16, 19.

## BUG-048 — MEDIUM — Other/Paris place identity + empty coverage

- Found: V72 live bug hunt. Other/Paris had no separate country-name
  input and drafts were labelled "Other, Paris"; Section 03 said both
  "No batch for your place yet" and "All words reviewed for this city".
  Empty coverage is not completed review.
- Fix (v73 preview): selecting Other shows a Country name input; the
  actual country (France, Paris) is the place identity for drafts,
  answers, labels and the SEND payload (country + country_original),
  never inferred from the city and never stored as a bare "Other".
  Legacy "Other, Paris" drafts migrate to the named country. Server
  stores the actual country for free-text place-starting submissions
  while word/grade answers remain bounded by the canonical inventory.
  Empty coverage now reads "coverage unknown, not completed" in both
  progress and batch areas; "All words reviewed" only after a real
  batch is exhausted.
- Regression: tools/bug_audit_regression.py v73 — input shown, draft
  migration, France/Paris label + payload, honest empty states, server
  France stored / word answer still rejected. Principles: 9, 10, 19.

## BUG-049 — LOW — Next five silent with zero answers

- Found: V72 live bug hunt. Next five silently stayed on the same five
  when zero answers were selected.
- Fix (v73 preview): zero-answer Next five gives actionable feedback
  ("Answer at least one word above… or press Skip these five…") and
  settles/skips nothing. Skip these five is a separate labelled action:
  skipped words are local-only, never sent, never counted as reviewed,
  progress says so, and skipped words can be shown again.
- Regression: tools/bug_audit_regression.py v73 — feedback shown, same
  five stay, skip moves on without reviewed count, un-skip restores.
  Principles: 12, 14, 19.

## Release status

v72 was pushed by Arturo (public main ecf469c, "Write Local v72: stale
results meaning guard Cordoba aliases", read 2026-12-18). v73 fixes
above were pushed by Arturo 2026-12-20 (ecf469c..151feb6), so BUG-046
place-scoped grades are live. v74 bigger grade exam (40 texts,
10/place) is preview only — Arturo decides release. Live server
storage/counting, BUG-043 delayed success, failure/missing-guard live
cases and physical-device behavior remain unverified.


## Evidence classification fix integrated v79 preview (2026-12-21)
- Type/genre cannot prove natural use; explicit false/unknown is not natural; metadata/unknown inspection cannot qualify strands. Fixed in phase-evidence-fix, regression test_fix.py 28 checks in bug audit. Tiers drop honestly to 430/3/2/0/3. No live claim until Arturo release + benchmark.

## Minga v84 bug hunt — BUG-050..058 (v85 preview, 2026-12-21)

All nine reproduced against v84 before fixing; regressions in
automation/test_v85_bugs.py + tools/bug_audit_regression.py v85 section.
Preview only, no push, no emails.

- BUG-050 HIGH privacy: reviewer name/age/neighborhood were sent even
  with public consent unchecked (server stripped them, but they left
  the device). Client payload now omits all three unless consent;
  legacy outstanding snapshots scrub on retry; server normalizes
  before hash/record. Pseudonymous reviewer_id still sent, so
  counting (one reviewer, latest wins) is unchanged.
- BUG-051 HIGH state loss: truncated automation state loaded silently
  as empty; workflow restore tolerated failure and persist force-pushed
  over the last good state. load_state fail-closed (corrupt/empty
  raises, file untouched), atomic fsync save + .bak, workflow restore
  fails the job on corrupt/missing state on an existing branch, and
  persist is fast-forward only (no force-push).
- BUG-052 HIGH restrictions ignored: split=holdout / rights=pending
  were overwritten to research/aggregate-only in run_cycle,
  inspect_route and transcript. vet() now gates holdout/blind/
  pending/unknown/restricted before any fetch; callers preserve
  restrictions (setdefault); discovery plan/integration exclude them.
- BUG-053 MEDIUM false substring: "gara" matched garantizan/garantias
  and the false hit occupied the family dedupe slot, suppressing a
  genuine use. Whole-expression word-boundary matching everywhere;
  mention/counter leads never occupy the family slot.
- BUG-054 HIGH geography lost: discovery expressions reached routes
  without their city, so achachay (Cuenca) could stage as Mexico City.
  Plan items carry city/country/neighborhood; routes match only
  own-city items; mismatches flagged (geography_mismatch_N), staged
  observations retain target geography.
- BUG-055 MEDIUM sitemap coverage: 601 URLs logged, 600 scanned, the
  601st match missed silently. Full index/pages scanned within a
  stated sub-sitemap budget; log reports scanned/total, sub x/y and
  queued-unscanned honestly.
- BUG-056 MEDIUM malformed RSS: parse error returned empty feed
  (feed_items_0). Now reported as malformed_feed/malformed_sitemap/
  not_a_feed, distinct from a valid empty feed.
- BUG-057 LOW empty queue: discovery.plan([]) omitted next_offset
  (KeyError in engine). Returns next_offset=0.
- BUG-058 MEDIUM stale neighborhood: El Vergel (Cuenca) rode along
  after country/city switch on the homepage request/result, and on
  the reviewer's first city change after load. Homepage clears hood
  on country+city change; reviewer clears/restores per exact
  country+city, seeded at load.
- BUG-059 HIGH (Minga live replay 2026-12-23) required REGISTER flag
  hidden: checker flags carry `classification`, homepage read `cls`, so
  a high-severity required flag rendered "undefined" under "✓ Correct"
  and "No register flag." Fixed v97 (Minga register.patch, both pages
  identical): classification normalized, required/high or check.ok=false
  shows "⚠ Review wording before use", register panel points to flag.
  Regression replays the exact Cuenca case. Same release: recurrence
  guard — "on Saturday" localized as "los sábados" now fails the
  deterministic meaning guard instead of passing silently.
