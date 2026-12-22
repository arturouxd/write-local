# Write Local — Automated Collection (Arturo, 2026-12-15)

Goal: very strong source of truth, improving and evolving as it grows.
All three layers at the same time. Minimum human interaction.
Humans confirm; system collects, cross-references, counts.

## Limits, plain
We analyze which words are used. We do not copy or republish creators' videos/scripts.
Public videos only. Aggregate words only. No private users, no personal data.
Credit source (creator/platform/date/place). Platform rules bind access method:
official APIs / public pages / manual links a human shares — no bypassing logins or blocks.
Words and facts are data; a creator's script is theirs.

## Layer 1 — Reference (dictionaries)
Sources: Morlaco (Cuenca gov), DAE, ASALE, Academia, city/region glossaries.
Weekly AI search for NEW sources like these: queries per place
("diccionario + city", "vocabulario típico + region", "glosario + place", university/municipal PDFs).
New source -> registry (data/sources-registry.json) with trust level.
Extract entries -> candidates -> cross-reference existing data:
confirm (matches), enrich (new meaning/example), flag (conflict -> human queue).

## Layer 2 — Living (reels, TikTok, Facebook, radio, crónica roja)
Always looking: weekly search per place for "vocabulario típico", "cómo hablamos en X",
local creators, local radio transcripts, crónica roja headlines.
Pipeline: public video -> transcribe -> extract candidate words -> count per place/date/creator.
Raw transcript discarded after counting; aggregate evidence kept.
QUORUM VIDEO RULE (Arturo): word used in 3+ independent videos from same region/location
= confirmed living use. 1-2 videos = candidate, waits. Performance caveat:
videos teaching slang prove recognition; natural-use videos weigh more.

## Layer 3 — Human (contributors)
Website Become a Reviewer: start where are you from (country/city; neighborhood optional),
then friendly form in batches of five, like Arturo's first review:
word, meaning, example -> Yes we say it / No / Old people / Young people / Offensive.
Only own place. Exceptions + cultural risk always human.
Reviewer answers are evidence in quorum, credited.

## Quorum connects all
Approved when independent evidence crosses threshold across layers:
reference + living, or 3+ living videos, or living + contributor confirm.
Below: candidate. Conflict/derogatory: human exception queue, never auto-approved.
Every entry keeps evidence trail: source, date, place, count. Confidence rises/fades with time.

## Weekly automation loop
1. Search new reference sources + new living videos per place.
2. Ingest, transcribe, extract, count.
3. Cross-reference vs database: confirm / enrich / flag / new candidate.
4. Quorum decisions; exception queue for humans.
5. Report: new words, confirmed, fading, conflicts. Arturo reviews exceptions only.

## Source of truth criteria (Arturo asked 2026-12-15)
No single reviewer is truth; agreement is. Independent reviewers from same place,
place match (Cuenca counts for Cuenca), cross-reference dictionary+videos+reviewers,
disagreement kept as register data (old/young/offensive), cultural-risk/ties human queue,
every answer credited/auditable/reversible.

## Music videos (Arturo, 2026-12-17)
Source type `living-music-video`, format `music-video`, in Layer 2 living use.
Finder criteria: public official/creator video; artist demonstrably from the place
(not a tourist/feature-only); city evidence recorded; recent preferred but older
songs kept as dated register evidence; independent artists, reposts/covers of the
same song count once; genre + year + age/register caution recorded.
Extraction: aggregate candidate words/expressions only, meanings in our own words.
NEVER copy, store or republish lyrics. Inspection basis honest
(metadata/summary/transcript-fragment); unverified words stay pending, excluded
from quorum. Music performance is recognition/register evidence — it weighs less
than natural conversation and never validates alone; quorum still needs
3+ independent videos, 2+ creators, one place, plus reviewer cross-reference.
Weekly queries: "music video {city} local artist slang",
"video musical {city} artista local", "cancion {city} jerga local",
"rap {city} local lyrics slang", "{city} band song local slang".
Dashboard counts music videos separately and inside video totals, by country.

## Source ecosystem (Dot proposal, critically filtered 2026-12-17)
First three hunts integrated: linguistic corpora, local radio/podcasts, university repositories.
Types: `linguistic-corpus`, `living-radio-podcast`, `university-repository`, reserved `everyday-visual`.
Critical rule: registration is not value. Add only place-tagged, independent, licensable-for-aggregate-analysis sources that fill a gap; gateways, recycled lists, same-corpus derivative papers, historical-only and licence-blocked items are deferred/rejected in SOURCE-ECOSYSTEM-2026-12-17.md, not inflated into counts. Derivative analysis of a corpus is the SAME evidence strand, never corroboration. Radio/podcast = pending until listened/transcribed aggregate; corpora = query aggregates only unless licence clearly allows more; dated layers never prove current use alone.
Everyday visual dimension (menus, signage, markets, local ads): design recorded, collection NOT started. Future contributor photo needs explicit consent, place/date/context, no faces/plates/private data, business copyright respected, aggregate words only, reviewer confirmation. Type reserved so dashboard shows honest zero.
Weekly queries include corpus/radio/podcast/university/everyday-visual per city.

## City proof scope (Arturo, 2026-12-22)
Discovery and cross-reference target city as the smallest required scope.
Neighborhood queries/evidence are optional bonus only when a record or
reviewer supplies exact real neighborhood evidence. The system must not
invent neighborhood targets, require neighborhood material, or gate city
tiers/benchmark/localize claims on neighborhood coverage. Without exact
evidence: neighborhood coverage insufficient, no neighborhood claim.
