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
- `.github/workflows/write-local-automation.yml` — every 6 hours + manual.
  Durable state lives on the `automation-state` branch (one JSON file),
  restored before each cycle and force-pushed after. No database, no card.
- Idempotent: observation IDs are content hashes; replay adds nothing.
  Blocked sources retry after 24h. Logs carry run IDs. Staged only:
  `production_use: false`, zero promotions, canonical data untouched.

## Activation (after Arturo pushes)
1. GitHub repo → Actions tab → enable workflows if prompted.
2. Run "Write Local automation (shadow)" manually once (workflow_dispatch).
3. Verify `automation-state` branch appears with `state.json`, run log clean.
4. Schedule then fires every 6 hours (UTC; GitHub may delay under load).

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
bind. Discovery queries: variants + neighborhoods + hashtags per city.
Staged only, production_use false, usable 0 until benchmark.
