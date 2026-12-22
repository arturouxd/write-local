# Write Local — contract v1 (frozen 2026-12-14)

Doors first, engine second. This is the promise every door makes.
Improve the data, rules, and models behind it freely. **Never rename,
remove, or change the meaning of anything below. Only add.** A breaking
change needs a new contract version, served beside v1, not instead of it.

## The check — every door, same shape

In: `text` (string), `country` (ISO code of the audience, e.g. `MX`),
`register` (`formal` or `informal`).

Out:

```json
{
  "country": "EC",
  "register": "informal",
  "ok": true,
  "flags": [],
  "conserved_local_forms": [
    {"term": "veci", "meaning": "...", "place": {"country": "EC",
     "region": "Sierra", "city": null, "neighborhood": null},
     "status": "reviewed — approved as written"}
  ]
}
```

- `ok` is true only when `flags` is empty.
- Each flag names the term, its classification, severity, and reason.
- Classifications, fixed: `PASS` / `STYLE` (optional) / `LOCALE` /
  `REGISTER` / `CULTURAL RISK`. Correct ≠ locally natural ≠ socially
  appropriate; the three are judged independently.
- `conserved_local_forms` are local forms to **keep**, never corrected
  away. Conserved at home, foreign away: another country's local form
  on the wrong audience flags.
- The tool flags; it does not rewrite. A human (or the calling AI)
  decides the fix.
- Add-only (v75 preview, 2026-12-20): check output may also carry
  `capture` — context / cultural_nuance / idiomatic_expressions /
  specific_terminology, each {state: captured|flagged|
  insufficient_coverage, evidence, note} — and conserved forms may carry
  kind/register/contrast_term/source. Existing fields unchanged.

## The three AI tools (MCP local, MCP remote, HTTP — identical)

1. `check_writing` — `{text, country, register}` → the check above.
2. `lookup_local_form` — `{term, country}` →
   `{term, country, found, entries, note}`. `found: 0` means no sourced
   entry; the note says do not invent a regional norm. Entries carry
   meaning, place, register, example, contrast, source, status,
   confidence.
3. `list_local_forms` — `{country, region?, limit?}` →
   `{country, region, total, returned, entries}`.

## Doors serving this contract

| Door | Endpoint |
|---|---|
| Web app | https://arturouxd.github.io/write-local/ |
| Static read API | `GET /api/index.json`, `/api/forms/<cc>.json`, `/api/lookup/<term>.json` on GitHub Pages |
| Hosted HTTP API | `POST /check`, `GET /lookup`, `GET /forms`, `GET /health` (`server.py`) |
| Remote MCP | `POST /mcp` on the same host (stateless JSON-RPC) |
| Local MCP | `python3 mcp_server.py` (stdio) |
| Named access | `/write-local [country] [formal\|informal] [message]` |
| Skill / manifest / CLI | `skills/write-local/SKILL.md`, `tool.json`, `checker.py` |

Check/localize text is never stored; it is checked and discarded.
One added door stores by design (2026-12-15): `POST /reviewer` on the
hosted server takes reviewer answers `{country, city, neighborhood?,
name?, answers, extra?, sources?}` and stores them as a GitHub issue —
the evidence trail for quorum. Reviewers need no account. Answers are
never auto-approved; quorum and human exceptions still gate every word.

## What may change behind the contract

More countries and entries, quorum-approved forms, morphology, trend
and confidence updates, ML when the data earns it — all flow through
every door at once, because every door reads the same `data/` source
of truth and the same checker. New output fields may be added; old
ones stay.


- v79 preview: confidence response shape unchanged; tier/strand/natural values derive from inspection-aware qualification. Benchmark gate closed, review/consent contract unchanged.

- v86 preview add-only: place/confidence outputs may carry
  `required_scope: "city"`, `neighborhood_required: false`, and
  neighborhood status/claim fields. Neighborhood input remains optional;
  without exact evidence the claim is `insufficient_coverage_no_claim`.
  Existing fields and meanings unchanged.
