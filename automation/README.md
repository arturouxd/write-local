# Write Local independent automation engine

Principle (Arturo, 2026-12-21): "Write Local must possess the ability to
operate, learn and evolve independently of the individuals, AI assistants
and development platforms that created it."

## Architecture
- `engine.py` — stdlib-only Python, no AI, no secrets, no platform SDK.
  Runs on GitHub Actions, Render cron, any server, or a laptop.
- `policy.py` — blind-family reserve (before discovery), creator-family
  alias/syndication dedupe, rights aggregate-only, context classification
  (mention/list vs possible natural use vs counter-evidence).
- `targets.json` — staged investigation targets (Cuenca+Mendoza first).
- `.github/workflows/write-local-automation.yml` — TEMPORARY hourly (momentum, Arturo 2026-12-23; revert to 6-hourly when he says proof is enough) + push to main touching automation/learning/workflow + manual.
  Durable state lives on the `automation-state` branch (one JSON file),
  restored before each cycle and force-pushed after. No database, no card.
- Idempotent: observation IDs are content hashes; replay adds nothing.
  Blocked sources retry after 24h. Logs carry run IDs. Staged only:
  `production_use: false`, zero promotions, canonical data untouched.

## Activation (after Arturo pushes)
1. GitHub repo → Actions tab → enable workflows if prompted.
2. Run "Write Local automation (shadow)" manually once (workflow_dispatch).
3. Verify `automation-state` branch appears with `state.json`, run log clean.
4. Schedule then fires hourly temporarily (UTC; GitHub may delay under load); revert cron to "17 */6 * * *" when Arturo says momentum/proof is enough.

## Rollback
Disable the workflow in the Actions tab, or delete the YAML. State branch
can be deleted; canonical data was never touched.

## Free-tier limits, honest
GitHub Actions free minutes for public repos are generous; one cycle is
seconds. Scheduled workflows pause after 60 days of repo inactivity on
forks and can be delayed/dropped under load — this is best-effort, not a
guaranteed clock. Discovery is target-list driven, not open-web crawling;
context classification is heuristic and needs graded precision before any
promotion path opens. Benchmark gate still closed: usable production 0.

## Independence gaps
- Scheduler host is still a platform (GitHub) — but the engine is portable:
  same command runs under cron/Render/systemd unchanged.
- Target discovery still needs humans/AI to add targets; engine investigates,
  it does not yet discover new sources alone.
- Meaning/context judgment is heuristic; semantic layer not connected.
- Constitution amendment for the independence principle needs Arturo's
  explicit approval separately; this README records it, North is unchanged.


## Transcript pipeline (v82 preview)
Public captions/transcripts only (WebVTT/SRT/YouTube timedtext XML/podcast
transcript HTML). Exact `t=hh:mm:ss` locator, date/creator-family/place/
register/speech-mode, explicit natural flag. Mention/list/counter-evidence
never qualify. No transcript text stored (hash only), rights aggregate-only,
blind reserve + family dedupe before inspection. Targets without a public
`caption_url` log an access gap — no login, no circumvention, platform TOS
bind. Discovery queries: variants + hashtags per city. Neighborhood is optional bonus only with exact record evidence (v86 city-scope decision).
Staged only, production_use false, usable 0 until benchmark.

## Discovery/access expansion (v83 preview)
`automation/discovery.py` (v83 historical parameters; superseded by v86
city scope below): parameters for all 438 records — 41 cities, 36 hashtags,
14 source types, 10 access routes. Current v86: 19 city-scoped query
templates, 15,067 generated queries; 77-neighborhood catalogue is optional
bonus context only, not coverage or required targets. Cuenca+Mendoza
depth first, then MX/AR/EC/AU worklist. Each 6h cycle stages a rotating
plan of 24 expressions (queries are plans, not evidence; no fetch, no
promotion). Access registry derived from 335 registered sources by type/
domain. Staged integration criteria: gates + direct inspection + explicit
natural + independent family + conflict check; registry count rises only
by accepted batch sources, never staged. Arturo release before merge.

## City proof scope (v86 preview, 2026-12-22)
City is the smallest required scope. Default discovery queries are
city-scoped; the neighborhood catalogue no longer creates required
targets. A neighborhood query is generated only as bonus when the record
itself carries real neighborhood evidence. Plan items carry
`required_scope: "city"`, `neighborhood_required: false`, and honest
neighborhood status. Missing neighborhood never gates city proof.

## Learning audit (v87, 2026-12-22)
Minga's `learning_audit/` research code is integrated after independent
review and Arturo approval: shared-origin flags, city comparison, research
priority queue, weekly snapshot delta, speaker/origin lineage, rights/
consent/holdout intake gate, phrase-mining fixtures, abstaining decision
cards and 30/60/90-day recheck forecasts. Offline/read-only, no scheduler
run, no site link, no canonical/tier/benchmark change, `production_use:
false`, usable 0. Generated reports/private snapshots stay in Drive, not
the public repo. Workflow runs learning-audit tests only.

## Evidence loop connector (v98, 2026-12-23)
Arturo: improvements must be connected/working/deployed live end-to-end,
not built/tested/offline. `automation/evidence_loop.py` now runs inside
every 6-hour cycle: research priority queue selects 24 targets (12 Cuenca
+ 12 Mendoza, rotating) that routes actually inspect; every staged
candidate passes independence + speaker-lineage gate (blind/rights/
duplicate/syndication/lineage/AI rejected with counts) before acceptance;
city comparisons, speaker tracing and cultural assessment run on real
canonical+staged data and write state output; weekly snapshot stored in
automation-state with honest delta status; per-cycle scanned/blocked/
AV-gap/candidate/accepted/rejected/new counts in Actions summary.
Routes: 3 licence-cleared UCACUE Cuenca feeds (CC BY-NC-SA 4.0, same
family, noncommercial, out of user product). Mendoza cleared route still
blocked: UNCuyo blind-reserved (not evaded), UMAZA bot wall (not
circumvented), RIDUM no feed, city open-data feed mixed licences.
Audiovisual: 4 transcript targets, 0 public caption URLs, access gaps
counted every cycle. Staged only, promotions 0, usable 0 until benchmark.
Local dry run 2026-12-23 (not scheduled proof): scanned 67, blocked 16,
AV gaps 4, candidates 0, new 0, replay no duplicates. Deployed-live proof
requires Arturo push + manual/scheduled Actions run.

## v100 pipeline health + intake
Every cycle runs `pipeline_health.py`: whole-pipeline traffic lights,
earliest RED first, downstream progress not counted past it, snapshot
history in automation-state, health table in Actions summary. Canary
(7 days) needs >=1 new source accepted + >=1 observation integrated +
>=1 tier/dashboard delta + 0 duplicates, else FAIL plainly.
Integration batches (`integration.py` + `data/integration-ledger.json`)
move registry/queue/tier/dashboard numbers only by accepted counts.

## v102 discovery fix (2026-12-25)
Step 1 Discover executes for real. Every cycle searches the
queue-selected 24 Cuenca/Mendoza expressions through two no-key APIs:
GDELT DOC 2.0 ArtList (rolling ~3 months; 4 chunked OR queries max,
6s spacing, stop route on 429; citation to the GDELT Project required)
and the Common Crawl CDX index (URL-slug captures on known local-press
domains, 8 queries max, 2s spacing, stop after 2 index failures;
Terms of Use apply). Metadata only: no article/page text fetched or
stored, aggregate research use, blind families skipped before query,
every candidate through policy.vet + independence gate, failures
recorded in state/Actions summary, never fatal. Kill switch:
WRITE_LOCAL_DISABLE_DISCOVERY=1 (used by workflow tests).
Seen-item ledger (`seen_ledger.py`): per-route item hashes persist in
automation-state; counts report unique/new/repeat so rescans stop
inflating scanned totals. Yield alarm after 3 zero-new cycles.
Schedule hardening: two cron entries (:07/:37, GitHub dropped most
single hourly slots, 7h17 gap observed) + engine min-interval guard
(duplicate scheduled run <25min skips) + health alarm on gap >2h.
Proof bar after push: scheduled run alone searched>0 and stages >=1
new candidate (staged 5 -> 6+), duplicates 0, next-run readback.

## v103 free-routes yield fix (2026-12-25)
User declined search-API signup: free routes only, no key/spend.
Pacing: GDELT 2 queries/cycle 12s spacing, Common Crawl 3 queries 8s,
1 failure stops CC, primary route rotates by cycle, throttle
429/503/504 persists cooldown 2h doubling to 24h in automation-state,
cooled route skipped while others run. Municipal CKAN everyday routes:
Cuenca en Datos + Ciudad de Mendoza package_search exact expression
(+plural/feminine variants), metadata only, Mendoza per-dataset open
licence checked (cc-by/cc-by-4.0 etc), blind skipped. Podcast
transcript-tag scanner runs only rights-cleared podcast_rss routes;
none cleared yet = honest gap, zero requests to uncleared feeds.
Yield learning (`route_yield.py`): score by staged/matched/found minus
rejected/errors, EMA persisted, next-cycle allocation best +1 worst -1
exploration floor 1, zero-yield alarm 3 cycles. Real bounded proof
2026-12-25: CKAN searched 4 found 1; after variant+licence fix acequia
Mendoza searched 1 found 1 matched 1 staged 1 (cc-by-4.0 dataset);
GDELT searched 1 http_429; CC searched 1 http_404. Local proof only;
scheduled staged 5->6+ after push is the milestone.

## Development principle: Free first. Prove the system. Then invest. (2026-12-26)
Phase 1: free channels, automate, adaptive, connect product. Phase 2: demonstrate discovery/learning/quality/recovery/limitations. Phase 3: paid only for a demonstrated limitation, expected improvement, measured return. Paid slots designed in, no rebuild. Money accelerates a working system; it never disguises a non-working one. Applies all 12 pipeline stages starting Discovery. Automatic spending disabled; free/paid budgets $0 until Arturo approves.

## v104 discovery engine (2026-12-26)
Common provider standard (`automation/providers.py`): every provider declares channel, auth (none/free-key/paid/partnership), rights/TOS, rate/cooldown, query types (known-expression + unknown-curiosity), health/yield/cost. Free active: GDELT, Common Crawl, municipal CKAN, cleared RSS/sitemap, podcast transcript tags, OpenAlex, Internet Archive metadata, Wiktionary, open corpora/institutional/permitted websites slots. Disabled slots with unblock reason: Tavily/Exa, YouTube Data API, Instagram/TikTok/Facebook, Reddit, licensed movies/TV, restricted corpora, open-source ASR (authorized media only). Adaptive: failure recorded, cooldown, switch provider same cycle, return later, yield allocation. Gap model + unknown-phrase mining + contrast cities. Metrics: searches, new independent sources, unseen material, passed digestion, cost/useful ($0 free), failures/recoveries. Self-expanding source graph stages promising sources (radio -> podcast/interviews/guests/local media), never canonical without gate/release; inspected remembered. Spending: free $0, paid $0, automatic spending disabled.

## v105 connect all sources (2026-12-26)
All 339 registered sources classified by channel/connection
(`source_channels.py`), unconnected 0; staged RSS/sitemap/podcast
candidates fetch only after robots/rights/blind/family gate. New free
active: Apple Podcasts search, Crossref, Wikipedia. Credential
adapters (`adapters.py`): YouTube Data API, Tavily, Exa, Instagram,
Facebook, TikTok, Reddit, movies/TV licensed, restricted corpora,
ASR — real request code, missing secret/permission = blocked stats,
zero requests, exact env names in adapter health. Paid budget $0
guard, automatic spending disabled. Channel metrics in state.

## v106 discovery expansion (2026-12-26)
Arturo: move on, no proof gate. `automation/discovery_expansion.py`
wired into every cycle: podcast/radio RSS candidates from 30 registered
radio/podcast sources (Apple lookup feed discovery, platform pages
honest blocked, own-domain feed patterns staged, zero requests until
robots/rights/blind/family gate); cleared-feed transcript-tag scan
(episode titles, podcast:transcript URLs, guest/author metadata);
municipal/school-university/sports/local-business permitted-feed
candidates staged; unknown-phrase mining v2 (uni/bi/trigrams + quoted
phrases from titles, leads never claimed); source-graph crawl
radio -> feed/guests/linked media + local source -> feed, staged nodes
only; reviewer-submitted links/new words intake into discovery queue
(state `reviewer_submissions` or `automation/reviewer-intake.json`,
privacy stripped without explicit public consent); ASR status-only
until authorized media + local model; plain channel yield/failure
metrics in state + Actions summary. YouTube adapter ready for free
YOUTUBE_API_KEY later. Free first, $0, automatic spending disabled.
Live bounded 2026-12-26: podcast candidates 72, local candidates 82,
cleared feeds scanned 3 found 67 titles, transcript tags 0, staged 0,
Apple lookup 1 result with feedUrl. Scheduled proof pending push.
