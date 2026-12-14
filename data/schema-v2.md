# Entry schema v2 — dynamic fields

v1 entries (term, meaning, place, register, who_uses_it, example,
contrast, classification_if_mismatched, source, reviewer, status,
confidence) stay valid. v2 adds a `dynamic` object. Nothing is removed
or renamed, so checker.py and mcp_server.py keep working unchanged.

```json
"dynamic": {
  "first_seen": "2026-12-14",
  "last_seen": "2026-12-14",
  "frequency": null,
  "trend": "unknown",
  "evidence": [
    {"source": "Diccionario académico de ecuatorianismos (DAE)",
     "date": "2026-12-14", "place": "EC", "count": null}
  ]
}
```

- `first_seen` / `last_seen`: ISO dates of earliest/latest evidence.
  Migration defaults both to the entry's source date.
- `frequency`: occurrences per 10k tokens in the latest measured
  period (`frequency_unit: "per_10k_tokens"`, set by
  `tools/ingest.py`). `null` until measured — never guessed.
- `trend`: `rising` | `stable` | `fading` | `unknown`. Default
  `unknown` until at least two periods are measured.
- `evidence`: dated observations. Ingestion appends; nothing is
  overwritten, so drift stays auditable.
- Confidence decay: if `last_seen` ages past the freshness window
  (default 24 months) with no new evidence, confidence steps down
  (high → medium → low) and the entry is queued for re-check.
  The entry is never deleted; fading forms are historical record.

Migration: `python3 tools/migrate_schema.py data/ecuador-seed.json`
writes `data/ecuador-seed.v2.json` beside the original. Originals are
not modified. See DYNAMIC-DATA.md for the full design.
