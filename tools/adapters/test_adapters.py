#!/usr/bin/env python3
"""Adapter tests on synthetic fixtures. Run: python3 tools/adapters/test_adapters.py"""
import json, os, subprocess, sys, tempfile
HERE=os.path.dirname(os.path.abspath(__file__)); FIX=os.path.join(HERE,"fixtures")
def run(script, *args):
    with tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False) as t: out=t.name
    r=subprocess.run([sys.executable, os.path.join(HERE,script), *args, "--out", out],
                     capture_output=True, text=True)
    assert r.returncode==0, (script, r.stderr)
    rows=[json.loads(l) for l in open(out) if l.strip()]; os.unlink(out); return rows

rows=run("from_text.py", f"{FIX}/sample.md","--country","EC","--region","Sierra",
         "--date","2026-12-14","--source","fixture","--register","informal")
assert len(rows)==3, rows  # heading + 2 unique, duplicate deduped
assert "@" not in rows[1]["text"] and "example.com" not in rows[1]["text"]
assert rows[2]["text"]=="El pelado estaba pilas en la esquina."

rows=run("from_rss.py","--file",f"{FIX}/feed.xml","--country","EC","--region","Costa",
         "--source","fixture RSS","--source-type","cronica_roja")
assert len(rows)==2 and rows[0]["date"]=="2026-12-14" and "pelados" in rows[0]["text"]
assert "example.ec" not in json.dumps(rows)

rows=run("from_cereal.py",f"{FIX}/cereal-synthetic.jsonl","--country","EC",
         "--date","2026-12-14","--source","CEREAL synthetic fixture")
assert len(rows)==2 and all(r["region"] is None for r in rows)
rows=run("from_cereal.py",f"{FIX}/cereal-synthetic.jsonl","--country","EC",
         "--date","2026-12-14","--source","CEREAL synthetic fixture","--cctld-only")
assert len(rows)==1

rows=run("from_transcript.py",f"{FIX}/transcript.srt","--country","EC","--region","Costa",
         "--city","Guayaquil","--date","2026-12-14","--source","fixture radio")
assert len(rows)==1 and "LOCUTOR" not in rows[0]["text"] and "bacán" in rows[0]["text"]
print("adapter tests: all passed")
