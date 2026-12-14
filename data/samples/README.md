# Samples

`demo-ecuador-samples.jsonl` is **synthetic**: invented text with
controlled term counts across four dated periods (Costa + Sierra), so
the ingestion pipeline's frequency/trend mechanics can be proven and
re-run by anyone. It is not corpus evidence and must never be quoted
as real frequency. Every record carries `"synthetic_demo": true`;
derived evidence records carry `synthetic_demo: true` and zero
authenticity/register weight, and `tools/ingest.py --reset-demo`
strips them back out.

Run the demo (writes copies, real data untouched):

```bash
python3 tools/ingest.py data/samples/demo-ecuador-samples.jsonl \
    --out-dir data/samples/demo-output --report
python3 tools/trend_report.py --demo
```

Real sources plug in as JSONL with the same fields — text, country,
region, city, date, source, source_type, register — from public,
aggregate-only routes: CEREAL country-slice aggregate counts, public
local media / crónica roja pages, public local radio transcripts,
dictionaries (DAE/ASALE). Platform terms and privacy limits in
`DYNAMIC-DATA.md` bind; raw text is counted and discarded, never stored.
