# Dynamic data — a source of truth that evolves with the language

Plain idea (Arturo, 2026-12-14): always refer to what is being used
**in the moment, in the time, in the place** — by checking the natural,
no-pressure communication of locals. Language moves. The database must
move with it, with minimum human interaction.

## What "natural, no-pressure" means here
People speak differently when nobody is grading them. That unguarded
speech is where local identity lives. So sources are weighted by how
natural they are, not by how official they are:

- **High authenticity weight:** informal local sources — public local
  posts and reels, local radio call-ins and ads, crónica roja headlines,
  community pages. This is locals talking to locals.
- **Register weight:** formal sources — dictionaries (DAE, ASALE),
  CORPES XXI, academies, quality media and literature. These tell us
  what is acceptable in formal/customer communication.
- A form can score high on authenticity and still be wrong for a formal
  customer message. Both signals are kept. Neither erases the other.

## Ingestion (public, aggregate only)
Scheduled passes over public sources, in this order of trust for scale:
1. Published corpora with location signals (e.g. CEREAL country slices,
   PRESEEA city interviews, CORPES XXI frequency queries).
2. Public local media: crónica roja / popular press headlines and
   articles, public local news pages.
3. Public social: local pages and public posts/reels only. No private
   users, no login scraping, platform terms bind.
4. Local radio: public streams/pages; transcription where terms allow.
5. Dictionaries and academies: DAE (descriptive, not prescriptive),
   ASALE, regional academies — seed and validation layer.

Every ingested sample is reduced to aggregate evidence: term, place
signal, date, source type, count. Raw text and personal data are not
stored or republished. Downloadable does not mean licensed — web
corpora are used for frequencies/statistics, not republication.

## Per-entry dynamic fields (schema v2)
Each entry tracks its own life over time:
- `first_seen` / `last_seen` — earliest and latest dated evidence.
- `frequency` — occurrences per million words in its place corpus,
  per period (never a raw count without a denominator).
- `trend` — `rising` / `stable` / `fading` / `unknown`, from comparing
  recent vs older periods.
- `confidence` — decays when evidence goes stale. A form not seen in
  fresh samples for a long window drops in confidence automatically
  and is queued for re-check, not silently kept as current truth.
- `evidence` — list of {source, date, place, count} observations.

See `data/schema-v2.md` and `tools/migrate_schema.py`.

## Drift detection
On each ingestion pass, compare this period against the last:
- **Rising forms:** frequency up sharply in one place vs others →
  candidate new local entry (draft, with numbers attached).
- **Fading forms:** frequency down, last_seen aging → confidence decays;
  entry stays as historical record, marked fading, never deleted.
  Conserving identity includes remembering what a place used to say.
- **Spreading forms:** a neighborhood/city form appearing in wider
  places → place hierarchy widens, with evidence at each level.
- **Register shift:** a slang form entering formal media → register
  field updates, with the formal source cited.

## Where machine learning fits — honestly
- **Now (statistics, not magic):** frequency comparison across places
  (a form 40× more common in Cuenca than Guayaquil is a candidate local
  form), recency weighting, trend and confidence-decay arithmetic.
  This is counting carefully, and it already removes most manual work.
- **Later, when data volume justifies it:** a learned classifier for
  register/classification, embeddings to cluster spelling variants and
  near-synonyms, geolocation models for noisy place signals. Each model
  ships only if it beats the statistical baseline on a held-out,
  native-scored eval — the same discipline as the 30-case test.
- **Never:** a model inventing regional norms, or training on private
  messages. No source, no rule — models propose, evidence decides.

## Minimum human interaction
Humans do not check every entry. Humans check exceptions:
- cultural-risk terms (offensive/vulgar/derogatory framing),
- conflicts the data cannot settle (two forms, both evidenced),
- low-confidence or fast-drifting entries the system queues.
Everything else flows: ingest → count → compare → draft/update →
publish with provenance. A native reviewer approves their own place
only, and their name stays on the entry.

## Privacy and terms limits
Public and aggregate only. No private messages, no scraping private
users, no personal data stored. Platform terms bind (paid/approval
APIs stay paid/approval). Contributors are credited with permission or
anonymous by choice. Frequency is evidence, not a norm: internet
writing skews young, urban, informal, and location signals are noisy —
confidence levels say so on every entry.

## Pipeline — now exists (v4)

`tools/ingest.py` is the measuring instrument; `tools/trend_report.py`
is the plain report. No dependencies, no downloads, no scraping built in.

- **Input:** JSONL samples `{text, country, region, city, date, source,
  source_type, register}` or one `--text` sample with metadata flags.
  Real sources plug in by producing that JSONL (see below).
- **Counting:** known entry terms only, accent-insensitive,
  word-boundary, variants split (`ñaño / ñaña`, `yapa (ñapa)`).
  Region/city entries are measured in their place; country-level
  samples count, other-region samples do not.
- **Evidence:** samples group into observation periods
  (date × source × place × register). Each period appends one aggregate
  record per measured entry — `{source, date, place, count, tokens,
  frequency_per_10k, register, authenticity_weight, register_weight}` —
  zeros included, because searched-and-not-found is fading evidence.
  Raw sample text is counted and discarded, never stored.
- **Weights:** informal local sources (public local posts, radio,
  crónica roja) carry high authenticity weight; dictionaries/academies
  carry register weight. Both are recorded; neither erases the other.
- **Derived fields:** `frequency` = latest period, per 10k tokens
  (`frequency_unit` says so); `first_seen`/`last_seen` move only on
  observed hits; `trend` compares token-weighted recent vs older half
  of measured periods (≥1.5× rising, ≤0.67× fading, else stable;
  never-observed stays `unknown`, no trend claim);
  `confidence_decay` steps effective confidence down per ~24 months
  without fresh evidence, without overwriting the human-set value.
- **Output safety:** default writes `.ingested.json` copies;
  `--out-dir` for a chosen folder; `--in-place` only when explicit;
  `--dry-run` writes nothing.
- **Report:** rising/fading/stable/unknown, stale/unmeasured entries,
  and the exception queue (cultural-risk, low effective confidence,
  term conflicts) — the only part a human must touch.

### Synthetic demo — mechanics, not evidence
`data/samples/demo-ecuador-samples.jsonl` is invented text with
controlled counts over four periods. It proves the pipeline end to end:

```bash
python3 tools/ingest.py data/samples/demo-ecuador-samples.jsonl \
    --out-dir data/samples/demo-output --report
python3 tools/trend_report.py --demo
```

Every demo record and every derived evidence record is marked
`synthetic_demo: true` with zero weights; the report warns loudly;
`tools/ingest.py --reset-demo` strips demo evidence and recomputes.
Demo frequencies are large because demo samples are small — per-10k
arithmetic on ~300-token periods, not real usage rates.

### How real sources plug in
Each source becomes a small adapter that emits the JSONL above, under
its own terms: CEREAL country slices as aggregate counts only (never
republished raw text), public local-media/crónica-roja pages, public
local radio transcripts, DAE/ASALE as the dictionary layer. No private
users, no login scraping, no personal data; platform terms bind.
Adapters shipped in v7 (`tools/adapters/`, see `ADAPTERS.md`): text,
RSS/Atom, CEREAL, and transcript adapters, plus a first bounded real
headline run feeding ingestion and quorum.

### Honest limits (v4)
- Counts known terms only; discovering new candidate forms from
  frequency contrast across places is designed, not built.
- No learned ML model and no running scheduled ingestion yet; this is
  careful statistics a human triggers. Scheduling + adapters are next.
- Accent-insensitive matching folds ñ→n, so rare collisions are possible.
- Small samples give noisy per-10k frequencies; confidence and token
  denominators are recorded so nobody has to guess.

## Cross-reference quorum — approval by use

A form is approved by the system when enough people in the place demonstrably
use it. No single reviewer, dictionary, or source decides. The system checks
all reference points — corpora, public local media, radio, dictionaries,
native reviewers — and approves when evidence reaches quorum:

- at least 3 independent sources showing use in the place,
- across at least 2 observation periods (language moves; one moment is not a norm),
- at least 20 authenticity-weighted occurrences (informal, no-pressure local
  communication weighs most; formal sources weigh for register).

Below quorum: candidate, more local evidence needed. No evidence: unmeasured,
never invented. Cultural-risk and source conflicts always go to a human.
`tools/quorum.py` applies this judgment to entry evidence. Thresholds are
tunable; the principle is not: use by enough locals is the justification.

Place proof scope (Arturo, 2026-12-22): city is the smallest required scope. Neighborhood fields/signals are optional bonus only with exact evidence, never required or a gate; without exact evidence, neighborhood coverage is insufficient and no claim is made.
