# Write Local

**AI writing that sounds like home, not like a translation.**

Created by **Arturo Gárate**, December 2026 —
https://github.com/arturouxd/write-local · Code: Apache-2.0 ·
Data/docs: CC BY 4.0 (credit required, see License & credit below).

**Capture, checkably.** Generic translation tools warn they may not
capture context, cultural nuances, idiomatic expressions, or specific
terminologies (UNESCO tool disclaimer, provided by Arturo 2026-12-20).
Write Local is built to capture exactly those four — and every result
shows the evidence per dimension, or says insufficient coverage honestly.
No invented scores. Idioms kept when natural, never stuffed.

Global mission, local proof: conserve cultural lingo at country, region, and city level, instead of flattening languages into platform boxes. City is the smallest required proof scope; neighborhood is optional bonus only with exact evidence, never a gate. First collection: Spanish, Ecuador first (Suena a Casa).

A checker for customer-facing Spanish. Built Dec 2026.

**The problem.** AI writes grammatically correct Spanish with the wrong
social judgment: informal *tú* to a formal client, Spain words (*vale,
ordenador, coger*) to Latin American customers, *tú* where the country
says *vos*. Grammar checks pass. Trust still breaks.

**What this is.**
- `checker.py` — a small rule-based checker. Give it a draft, the audience
  country, and formal/informal. It flags register, regional, and Spanglish
  problems and explains each one. It does not rewrite; a human decides.
- `SKILL.md` — the same judgment packaged as a Claude Skill, so Claude
  reviews Spanish drafts the same way every time, for a whole team.
- `evals/` — a 30-case evaluation set drawn from real failure types, with
  a runnable scorer (`run_eval.py`). Cases are synthetic, based on failure
  types — no confidential text.
- `RUBRIC.md` — how a native speaker scores raw Claude vs Claude with
  this skill, so the before/after number is honest.
- `data/` — the Ecuador pilot: 50 seed entries plus 24 candidates found
  in public local media (crónica roja headlines, public local posts,
  local radio). Validated entry-by-entry against DAE/ASALE/Academia
  sources on 2026-12-14: 37 validated, 30 still draft, 7 conflicts —
  see `data/VALIDATION-REPORT.md`. The 12 highest-priority entries
  (5 cultural-risk warnings, 7 medium-confidence) were reviewed by a
  native Ecuadorian speaker on 2026-12-14. Local forms are marked **CONSERVED** — keep
  them, do not correct them away. See `SOURCES-DESIGN.md`: the
  Diccionario académico de ecuatorianismos is descriptive, not
  prescriptive — it documents how Ecuadorians actually speak.
- `VISION.md` — where this goes: conserve cultural lingo at country,
  region, and city level, not Spain-vs-Latin-America boxes.
  Neighborhood detail is optional bonus only with exact evidence.

**Run it.**
```bash
python3 checker.py --country MX --register formal --text "Hola, ¿tienes un minuto? Vale, te llamo luego."
python3 checker.py --country EC --register informal --text "Ya llegué, ñaña. ¿Me das una yapa, veci?"
python3 evals/run_eval.py
```

## MCP server — AI platforms call Write Local directly

`mcp_server.py` is a dependency-free MCP server (stdio, JSON-RPC).
An AI assistant connects once and can then call three tools
mid-conversation, no human pasting:

- `check_writing` — text + country + register → flags with reasons,
  plus conserved local forms to keep.
- `lookup_local_form` — term + country → sourced entries with
  meaning, place, example, source, status, confidence.
- `list_local_forms` — country (+ optional region) → local forms.

Claude Desktop / Claude Code config snippet (adjust the path):

```json
{
  "mcpServers": {
    "write-local": {
      "command": "python3",
      "args": ["/absolute/path/to/write-local/mcp_server.py"]
    }
  }
}
```

## Dynamic data — the source of truth evolves

Language moves; the database moves with it. Design in
`DYNAMIC-DATA.md`: ingestion from public sources only (corpora,
crónica roja / local media public pages, local radio, dictionaries),
per-entry `first_seen` / `last_seen` / `frequency` / `trend`
(schema v2, `data/schema-v2.md`, migration in
`tools/migrate_schema.py`), confidence that decays without fresh
evidence, and drift detection for rising and fading forms. The
reference is what locals actually use, in the moment, in the time,
in the place — natural, no-pressure communication weighted for
authenticity, formal sources weighted for register. Machine learning
today is honest statistics (frequency comparison across places);
learned models come later, only if they beat the baseline on a
native-scored eval. Humans validate exceptions and cultural risk,
not every entry.

## Ingestion — dynamic data measures (v4)

`tools/ingest.py` counts known local forms in dated, placed samples
(JSONL: text, country, region, date, source, register) and updates
each entry's `frequency` (per 10k tokens), `first_seen`/`last_seen`,
`trend`, and confidence decay. Evidence is aggregate only — raw text
is counted and discarded, never stored. Informal local sources carry
authenticity weight; formal sources carry register weight.
`tools/trend_report.py` reports rising/fading/stable forms, stale
entries, and the human exception queue (cultural-risk, low
confidence, conflicts).

```bash
# synthetic demo: invented samples, proves mechanics, real data untouched
python3 tools/ingest.py data/samples/demo-ecuador-samples.jsonl \
    --out-dir data/samples/demo-output --report
python3 tools/trend_report.py --demo
# one real sample, dry-run
python3 tools/ingest.py --text "Ya llegué, ñaña, ¿me das una yapa veci?" \
    --country EC --date 2026-12-14 --source "manual sample" \
    --register informal --dry-run
```

Demo evidence is marked `synthetic_demo: true` with zero weight and
can be stripped with `--reset-demo`; it never masquerades as real
frequency.

## Source adapters — real evidence flows in (v7)

`tools/adapters/` converts public sources to ingest JSONL:
`from_text.py` (text/markdown), `from_rss.py` (public RSS/Atom,
robots.txt checked, one request per feed), `from_cereal.py` (CEREAL
country slices, aggregate counts only), `from_transcript.py` (radio/
podcast transcripts). Shared cleaning strips HTML and personal data;
metadata is validated and duplicates dropped. Full rules, TOS/privacy
limits, and the quorum connection are in `ADAPTERS.md`; tests:
`python3 tools/adapters/test_adapters.py`.

First real run, 2026-12-14: 14 public Ecuador headlines (Diario Extra
front page, Ecuador 360 index), 182 tokens, aggregate evidence only in
`data/samples/real-output/`. `retirar` and `la Yoni` moved from
unmeasured to candidate under cross-reference quorum; nothing approved
on a sample that small — candidate evidence, not approval.

**Honest limits.** v1 rules catch known failure types, not everything.
The eval measures the checker against its own case set; the rubric
measures Claude with/without the skill, scored by a native speaker.
Measured 2026-12-13, scored by a native speaker on the 30 cases:
raw Claude 53/60, Claude with this skill 58/60. One run, synthetic cases,
rubric designed by the scorer — see evals/results-2026-12-13.md for
misses and limits. Ecuador validation 2026-12-14: 37 of 74 entries
primary-validated (DAE online excerpt / ASALE / Academia), 30 still
draft, 7 conflicts; the print DAE and CORPES XXI frequency queries
remain unchecked — see `data/VALIDATION-REPORT.md`. Local-media
candidates show existence, not frequency.

## Classification
PASS · STYLE (low) · LOCALE (medium) · REGISTER (high) · CULTURAL RISK
(critical). Principle: correct Spanish ≠ locally natural Spanish ≠
socially appropriate Spanish. Judge all three independently.

## Use it as /write-local

Inside Claude Code, install the slash command so the tool is one name away:

```bash
mkdir -p ~/.claude/commands
cp .claude/commands/write-local.md ~/.claude/commands/
```

Then, in Claude Code:

```text
/write-local MX formal Hola, ¿tienes un minuto? Vale, te llamo luego.
/write-local EC informal Ya llegué, ñaña, ¿me das una yapa veci?
```

The command loads the same Write Local rules (`skills/write-local/SKILL.md`, mirrored from root `SKILL.md`) and checks the message for that audience.


## Web app — three countries

`index.html` is a single-file web app (no build, no external dependencies):
paste a message, pick country (Ecuador, Mexico, Argentina, plus others the
checker supports) and formal/informal, get PASS or flags with reasons and
CONSERVED local forms. Regenerate after data changes:
`python3 tools/build_web.py` (data JSON stays the source of truth).

Publish it with GitHub Pages: repo **Settings > Pages > Build and deployment
> Deploy from a branch > main / (root) > Save**. The app then lives at
`https://arturouxd.github.io/write-local/`.

Collections: Ecuador 76 entries (part-validated), Mexico 36 and Argentina 32
(sourced drafts from ASALE/DLE/Academia Mexicana/Academia Argentina and
reputable references; native review and cross-reference quorum pending, same
honest path Ecuador took).

## Every door

Web for users; MCP, `/write-local`, Skill, manifest, and API spec for AIs. Full map with honest status per door: [DOORS.md](DOORS.md).

## Static API + deploy-ready server (v9)

Read-only JSON API on GitHub Pages — any AI/system can GET local forms
with sources, no account: `https://arturouxd.github.io/write-local/api/index.json`
(forms per country under `api/forms/`, per-term under `api/lookup/`).
Regenerate with `python3 tools/build_api.py`.

`POST /check` needs a running server: `server.py` is dependency-free,
mirrors the MCP tools (`POST /check`, `GET /lookup`, `GET /forms`,
CORS, nothing stored), and is ready to deploy anywhere Python runs.
Hosting needs an owner-approved account; free paths and the full door
map are in [DOORS.md](DOORS.md). Install pack:
`dist/write-local-install.zip`.


Hosted door live: https://write-local.onrender.com (POST /check, POST /mcp, GET /health). Free tier sleeps when idle.

## Discovery accounts & free-quota guards (v108)

Accounts/access ledger (no secret values): [ACCOUNTS.md](ACCOUNTS.md).
Free first, automatic spending disabled, cost $0: YouTube cap 8,000
units/day; Tavily basic search self-cap 900 credits/month (free tier
1,000, no card, no Pay as you go); Exa lite search self-cap $9/month
equivalent = 2,250 searches/month (free $10/month, no card, no
auto-recharge). Guards persist in automation-state route_health; cap
reached = zero further requests that period. Reddit new public API
requests closed 2026-10-31: approval/blocked, no workaround. Meta/
TikTok/ASR approval next; paid/license waits for budget.

## License & credit

Write Local by **Arturo Gárate** — https://github.com/arturouxd/write-local

- **Code:** Apache License 2.0 (`LICENSE`). Use it, including
  commercially; redistribution must include the license, retain
  attribution notices, mark changed files, and include `NOTICE`.
- **Data & documentation:** Creative Commons Attribution 4.0, CC BY 4.0
  (`LICENSE-DATA.md`). Share/adapt with credit:
  "Write Local by Arturo Gárate — https://github.com/arturouxd/write-local".
- **Cite it:** `CITATION.cff` (GitHub "Cite this repository").
- Credit protection and future watch list: `CREDIT-AND-FUTURE-WATCH.md`.
