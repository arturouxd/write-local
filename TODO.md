
## Signs (discovery) — Arturo approved 2026-12-15, do AFTER tool stronger
- MCP directories listing
- Skill marketplaces (Agensi package ready, free listing decision pending)
- llms.txt on web: what tool does, when AI should use it
- GitHub topics/README discovery words (spanish localization, MCP)
- Examples on README (Texas->Cuenca)

## Audit 2026-12-15 walk pause
- eval 30/30, self-audit 545/545, health ok, web 200, reviewer 200
- no keys/personal notes in repo grep
- v25 clean zip ready unpushed; SEND option 3 (server creates GitHub issue) awaiting Arturo go
- v26 built 2026-12-15 (private prep, unpushed): includes v25 clean data + POST /reviewer server-creates-issue, answers marked sent only after server confirms storage, GitHub fallback loses nothing. To activate after push: Arturo creates fine-grained GitHub token (only arturouxd/write-local, Issues read/write) and adds it in Render as GITHUB_ISSUES_TOKEN — never in chat/code/screenshot. Until then SEND falls back to GitHub page. Eval 30/30, self-audit 545/545, mock GitHub test 201.
- Batch localize API: WAIT (Arturo 2026-12-15). Database power first.

## Audit 2026-12-15 break (Arturo away)
Healthy: eval 30/30, self-audit 545/545, web/reviewer 200, Australia live on reviewer, hosted health ok all doors, Pip sent AU feedback request (sent, delivery unconfirmed).
Missing / next thinking:
- AU not in checker/localize doors yet (reviewer+exam only); add AU to checker, web country, static API, self-audit pairs.
- Grade exam grown to 10/place in v74 preview (40 texts, unpushed 2026-12-20); next is native grades per place, then publish-ready counts with honest denominators.
- Score summary not yet on web; needs reviewer grades first.
- City batches Quito/Guayaquil/Buenos Aires candidates not in reviewer yet.
- Signs/discovery after stronger; Agensi decision; batch API deferred.
- Anthropic wait, five confirmations his.


## Later — cost blockers (Arturo, 2026-12-16)
- Academic direct PDF upload: file storage, virus/size checks, rights workflow. Cost/complexity blocker. Link+metadata form live first; build upload when institutions actually come.
- Batch localize API: deferred, database power first.
- Own Write Local domain/hosting: later with bulk proof; never El Nomad domain/hosting.
- Paid AI API: free Groq as long as possible.
- Later discuss: offensive/cultural-risk final adjudication (Arturo 2026-12-16).

## Credit / future watch (Arturo, 2026-12-16)
- v58: Apache-2.0 code + NOTICE, CC BY 4.0 data/docs, CITATION.cff, README credit, tool.json attribution.
- Watch (see CREDIT-AND-FUTURE-WATCH.md): trademark search/registration when traction, own domain (never El Nomad), AI discovery signs carry credit line, copies without credit, contributor inbound terms before scaling reviewers, third-party source rights, annual review.
- v60 Dot blockers fixed locally (preview first, unpushed): place-keyed drafts, no GitHub fallback, idempotency keys (server in-memory dedupe; counting should also dedupe by idempotency_key in issue record after restart), empty-city block+orphan repair, g'day delegation, city-specific done, free text public only with consent. Later: private storage route for free text without public consent; real iPhone/Android test vs isolated storage before wide sharing.

## Pip feedback 2026-12-16 (Arturo approved)
- v61: tone casual/formal dimension (homepage localize + reviewer grade context), notes/comments + Other, progressive word disclosure Yes/Sometimes/No/It's offensive/Other then Older/Younger/Both/contexts, contributor incentive copy (credit/proud, private default).
- Later (business): let businesses add their own content standards/guidelines so their communication style is reflected in localization (Pip point 5). Needs business accounts/profiles design first; do not build into reviewer.
- v63 Dot Bug Hunt 03 fixed BUG-018..024, >200 chunking, changed-payload idempotency. Honest limit: durable dedupe scans latest 300 GitHub issues for key+hash; real private storage/idempotency store still later before wide scale.
- v64 Dot Bug Hunt 04 fixed BUG-025..032 + academic schema: known-country drafts never re-home, in-flight edits kept, exact receipts (accepted_ids/free_text_stored), whole-record chunking, acked free text not replayed, canonical inventory validation, dedupe lookup failure = 503 (no create), idempotency key required, source-only partial disclosed. Honest limits: durable dedupe still scans latest 300 GitHub issues (fail-safe on lookup error, but a key older than 300 issues could duplicate after restart); genuinely unscoped drafts adopt the place entered next; real phone test + private/durable storage still later before wide scale.
- v65 Dot Bug Hunt 05 fixed BUG-033..038 (preview, unpushed): immutable outstanding SEND snapshots (reviewer + academic) reconcile exact payload/key before edited retry may send; oversized fields rejected field-specifically client+server, never truncated; held private drafts/notes visible + removable with consent-scope preview listing places; academic place worldwide "Country, city" required; legacy Old/Young primary migrated client + normalized counting, server rejects it and detached ::note/grade-comment (parent travels with note); source lines must be real http(s) links client+server; counting dedupes by idempotency_key. Honest limits: outstanding snapshot lives in same browser/device storage (cleared storage loses it; server dedupe still scans latest 300 GitHub issues); real phone test + private/durable storage still later before wide scale.
- v66 Dot Bug Hunt 06 fixed BUG-039..042 (preview, unpushed): consent withdrawn before retry sends redacted reconcile (server confirms original if stored, else stores answers only; non-redacted changed payload still 409); stable pseudonymous per-place reviewer_id so held-note resend counts once (votes stored before v66 have no id, so a pre-v66 anonymous parent + post-v66 note resend can still double-count once); counting paginates all GitHub issues; academic fingerprint+idempotency key persist across reload (identical resubmit reuses key, reconcile-only after lost response). Honest limits: server durable dedupe still scans latest 300 issues; reviewer_id is pseudonymous and linkable within a place in the public record; real phone test + private/durable storage still later before wide scale.

## North Star v0.2 — operating decisions preserved (2026-12-17)
- NORTH.md is now v0.2 (Arturo-approved stronger version, from Drive NORTH-v0.2.md); previous NORTH.md preserved as NORTH-v0.1.md. TRUTH-STANDARD.md now present (copy of TRUTH-STANDARD-v0.1.md, which stays as history); BACKBONE.md and this TODO.md keep implementation/priorities. No website or technical change authorized by this revision; nothing deployed.
- Product core stays: best localize tool AI and humans can use; AI writing sounds like home, not translation; correct ≠ locally natural ≠ socially appropriate; local is identity to conserve, never an error to fix; required proof place country→city; neighborhood optional bonus only with exact evidence, never a gate (Arturo 2026-12-22; detail in DECISIONS.md/VISION.md).
- Evidence/counting stays: dictionaries + living use + reviewers cross-referenced, disagreement kept as data, insufficient ≠ not local, 3 named yes = corroborated / 10 named yes + yes ahead = validated, honest counts (detail in TRUTH-STANDARD.md and BACKBONE.md).
- Privacy/credit/cost stays: attribution private by default, consent before publishing contributions, credit Arturo, free as long as possible, Write Local never uses El Nomad domain/hosting.
- Design/process stays: approved design implemented exactly (DESIGN.md), preview before site changes, never present demo data as real, every bug becomes a regression test.
- Roles stay: Dot owns visual/UX, Takeshi owns technical/integrity, Arturo decides; no new direction or features without Arturo; every change checked against NORTH.md.
- Future bug-hunt emails include the fundamental principles, connecting technical findings to the North Star (Arturo request, 2026-12-17 email).
- Source hunt 2026-12-17 follow-ups: transcribe/capture 31 pending videos/carousels before quorum use; reviewer volume now main missing input; city batches for MX/AR/AU regions need local reviewers per city; AU still reviewer/exam only in engine.
- v72 V71 bug hunt fixed BUG-043..045 (preview, unpushed): frozen localize request snapshot + stale-response guard; meaning_guard rendered prominently (failure/missing never safe, pass = deterministic only); canonical known-alias place identity across reviewer selection/local keys/server record/counting/dashboard, entered spelling preserved, ambiguity never guess-merged. Honest limits: deployed V71 parity, real AI responses, physical-device/390px browser layout not verified in this pass (node DOM harness + mocked responses); alias table covers known candidate cities — new city batches must add their place to data/place-aliases.json (regression enforces candidate-city coverage).
- v73 V72 live bug hunt fixed BUG-046..049 + BUG-043 error surfacing (pushed by Arturo 2026-12-20, ecf469c..151feb6): grade samples place-scoped client+server (legacy cross-place grades held, never sent); localize explanations anchored in displayed text server+homepage; Other-country name input with actual-country place identity/draft migration and honest empty-coverage states; Next-five zero-answer feedback + labelled Skip (never counted reviewed). Dot live retest: BUG-045 PASS UI, BUG-044 PARTIAL, BUG-043 NOT VERIFIED (masked server/network error; now distinguished). Hold broader reviewer invitations until BUG-046 live or review limited to compatible locations — Arturo decides. Honest limits: live storage/counting, delayed-success, physical device unverified.
- v74 bigger grade exam (preview, unpushed, Arturo 2026-12-20): grade exam 6 -> 40 texts, 10 each Cuenca/Mexico City/Buenos Aires/Sydney, original 6 IDs/texts unchanged, 20 informal / 20 formal, varied use cases (ad, appointment, shop, WhatsApp, job, event, apology, offer, directions, community), some borderline unlabelled so grading discriminates. Reviewer EXAM embedded from data/grade-exam.json in both reviewer files (approved visual untouched); server canonical inventory + counting data-driven; backbone asserts 40/10-per-place/EXAM=data; regression covers new-id place scope. New texts are drafts — native grading is the evidence, no correctness claimed. Next: Arturo push decision, then invite reviewers per city.
- v75 UNESCO four-dimension capture (preview, unpushed, Arturo 2026-12-20, on v74): context/nuance/idiom/terminology captured-flagged-insufficient with evidence; grade miss tags [context]/[nuance]/[idiom]/[terminology]. Next: Arturo push decision (v74+v75 together), Dot retest, native grades/tags per place. Later: explicit kind field in data entries when schema next touched (derivation now), AU capture when AU enters engine.
- v76 pending-source digestion (preview, unpushed, Arturo 2026-12-21): checked 261/335, pending 74 (listening 38, episode+listening 20, transcript/capture 9, access/consent 2, fetch-failed 2, lookup-only 1, place-scope 1, text-access 1), queue 438. Next digestion: listening/transcription pass natural+recent+city first (Los Tripl3ts, Tila Maria Sesto, South West Sydney rap, ABC Melbourne talkback, PRESEEA Quito access, Radio U UNCUYO retry); reviewer confirmation of 113 new candidates; dunny counter-evidence check. Next: Arturo push decision v74+v75+v76, Dot retest.
