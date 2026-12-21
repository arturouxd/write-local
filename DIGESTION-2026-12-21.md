# Write Local v76 — pending-source digestion (2026-12-21, preview, NOT pushed)

Arturo chose digestion as the model-improvement lever. Base: v75 preview
(v73 pushed 151feb6). Tool only.

## Counts
- Sources 335. Checked 205 -> 261. Pending 130 -> 74.
- Processed this pass: 56 (EC 16, MX 15, AR 21, AU 4).
- Candidate queue 325 -> 438 (+113 new candidates: EC 26, MX 27, AR 22, AU 38).
- Corroborated unchanged: manso + pandito (Mendoza) only. Validation: none.
  Nothing auto-validated; every new term is candidate-only for reviewers.

## Pending before, by type (130)
music-video 61, radio/podcast 28, video 22, reference 6, living 6,
oral-archive 3, corpus 2, literature 1, oral-history 1.
By country: MX 39, EC 37, AR 27, AU 26, EC/MX/AR 1.

## Still pending (74), by type
music-video 39, radio/podcast 20, video 8, oral-archive 2, reference 1,
living 1, corpus 1, literature 1, oral-history 1.
By reason (structured pending_reason on every pending source):
listening-required 38, episode-selection-and-listening 20,
transcript-or-onscreen-capture-required 9, access-or-consent-required 2
(PRESEEA Quito, Fondo Afro-Andino), fetch-failed-retry-later 2
(Radio U UNCUYO Mendoza, Voces Mujeres Salta), verification-lookup-only 1
(ASALE), place-scope-verification 1 (Rocola Bacalao), text-access-required 1
(Después del desierto anthology).

## How digestion worked
Public text layer only: metadata, descriptions, summaries, captions,
contents pages, programme listings, one transcript (mmmEnglish).
Aggregate candidate words only — no lyrics, scripts or transcripts copied.
Derivative/recycled lists count as one weak strand (AU VU/IDP/Sydney Tours);
satire/political/tourism sources flagged, not promoted; dated sources
flagged dated; place mismatches flagged (Fito Páez BA-set, Rocola Bacalao).
Sources with no honest text evidence stayed pending with a reason — never guessed.
Rate limits (429) were respected, not retried around.

## Wiring
Registry -> candidate queue -> reviewer batches/page (PLACES sync, visual
identical) -> quorum (unchanged) -> dashboard (pending by type/reason,
"Why still pending") -> weekly hunt queries (digestion-first additions).
General Roca added to place aliases (regression-enforced candidate cities).
Backbone asserts every pending source carries pending_reason and checked
sources carry none.

## Conflicts / flags for reviewers
- dunny (AU): in lists, but mmmEnglish says rarely used now — counter-evidence.
- chendo/gara (Cuenca): three independent Cuenca strands seen this pass —
  corroboration review supported, not auto-validated (video quorum unchanged).
- lonche / sonidero / jiribilla / curada-curado city-scope conflicts noted.
- astarai meaning conflict (hot vs cold) — not ingested.

## Tests
Regression 312 PASS, dashboard 35, simulation 21/21, eval 30/30,
self-audit 545/545, backbone connected (queue 438 = batches = reviewer page).

## Limits
Text-layer digestion is weaker than listening: most processed sources are
summary/metadata basis, shown honestly on the dashboard. Music/radio natural
talk still needs listening/transcription (58 of 74 pending). AU candidates
are mostly national list terms awaiting reviewer/city evidence; AU still
reviewer/exam only in the engine. No live submissions, no push.
