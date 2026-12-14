# Source adapters — real local evidence flows in (v7)

Adapters convert public sources into ingest JSONL for `tools/ingest.py`:
`{text, country, region, city, date, source, source_type, register}`.
Ingestion counts known local forms and stores aggregate evidence only;
raw text is counted and discarded. `tools/quorum.py` then judges:
approved by cross-reference only when enough independent local use
(≥3 sources, ≥2 periods, ≥20 authenticity-weighted hits) justifies it.
Below quorum is candidate evidence, never approval. Cultural risk and
conflicts stay in the human exception queue. Minimum human interaction:
humans handle exceptions, the system handles counting.

## The adapters (`tools/adapters/`, dependency-free)

- `from_text.py` — local text/markdown files, split by paragraph/line/whole,
  metadata flags for place/date/source/register.
- `from_rss.py` — public RSS/Atom. Checks robots.txt first, identifies as
  `WriteLocal-Research`, one request per feed per run. `--file` reads a
  saved feed (fixtures, no network). Item dates become sample dates.
- `from_cereal.py` — CEREAL country-slice records (JSONL/TSV) from a local
  file you deliberately supply. Filters by country and optionally ccTLD
  URLs (`.ec`, strongest location signal). Country-level only.
- `from_transcript.py` — radio/podcast transcripts (plain/SRT/VTT):
  timestamps and speaker labels stripped, lines chunked, broadcast date
  required. Spoken, no-pressure local communication carries the highest
  authenticity weight in ingestion.
- `common.py` — shared cleaning/validation: HTML stripped, emails,
  @handles, URLs and phone-like numbers removed, metadata validated
  (ISO country/date, known source_type/register), duplicates dropped.

Tests on synthetic fixtures: `python3 tools/adapters/test_adapters.py`.

## Rules that bind every adapter

- Public sources only. No login scraping, no private users, no personal
  data stored — names/handles are stripped before output, and evidence
  records keep only {source, date, place, count, tokens}.
- Robots.txt and platform terms bind. One bounded request per feed per
  run; no bulk scraping; stop when a source says no.
- Copyright: headlines/snippets are counted, not republished. CEREAL
  text belongs to its original owners — aggregate statistics only, never
  commit or serve adapter output from real corpus data. Adapter JSONL
  is transient input; the committed artifact is aggregate evidence.
- Provenance always: every sample carries source, date, and place.
  No source, no evidence. Frequency is evidence, not a norm: web and
  headline samples skew urban and sensational (crónica roja especially).

## First real evidence run (2026-12-14)

Bounded, aggregate only: 14 public headlines via `from_text.py` —
9 Diario Extra front-page headlines (crónica roja, Guayaquil/Costa,
accessed 2026-12-14 via a front-page aggregator; edition date not
independently verified) and 5 Ecuador 360 index headlines dated
2026-12-13 (country-level). 182 tokens, 2 periods. Raw headline text
was transient and is not committed; aggregate output lives in
`data/samples/real-output/`.

Result: 3 term hits. `retirar` (2 sources, 2 periods) and `la Yoni`
(1 source, 1 period) moved from unmeasured to **candidate — more local
evidence needed**. Quorum before: 70 unmeasured, 6 exceptions. After:
68 unmeasured, 2 candidates, 6 exceptions, 0 approved. That is the
system working honestly: a small sample justifies candidacy, not approval.

Known misses in this run, kept visible: plural `pelados` did not match
entry `pelado / pelada`, conjugated `pataleado` did not match
`patalear` (morphology gap in the counter), and `cabrero` in a
Guayaquil headline was correctly not counted for its Esmeraldas entry
(place discipline). Morphology-aware matching is future work.

## How real sources plug in next

Scheduled bounded passes: local RSS feeds (crónica roja, local press),
public radio transcripts, CEREAL aggregate slices when deliberately
downloaded (Ecuador file ~1.1 GB — not downloaded for v7; adapter is
fixture-tested only), dictionary layers for validation. Each pass
appends dated, placed evidence; trend and quorum update automatically.
