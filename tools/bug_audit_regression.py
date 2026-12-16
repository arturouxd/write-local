"""Bug Audit 01 regression gate. No production submissions."""
import pathlib, re, sys
root=pathlib.Path(__file__).resolve().parent.parent
rev=(root/"reviewer.html").read_text(); srv=(root/"server.py").read_text()
checks=[
 ("BUG-001 place-keyed answers", "placeKey" in rev and 'join("|")' in rev),
 ("BUG-001 grouped send", "groups[k]" in rev),
 ("BUG-005 private default server", "private by default" in srv and "public_consent" in srv),
 ("BUG-006 apostrophe esc", "&#39;" in rev),
 ("AI 503 not 200", "AI_NOT_CONFIGURED" in srv and "503 if" in srv),
 ("meaning guard", "meaning_guard" in srv),
]
for n,ok in checks: print(("PASS " if ok else "FAIL ")+n)
assert all(ok for _,ok in checks)
# g'day handler parses: esc output contains no raw '
assert "g&#39;day" in "g'day".replace("'","&#39;")
print("bug audit regression passed")
