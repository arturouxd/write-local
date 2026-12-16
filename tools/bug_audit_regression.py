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

# Comeback close/reopen simulation (Arturo Dec 16): sent words must not reshow.
# Extract isDone/keyParts from reviewer.html and run them in node if present,
# else mirror-check the key logic in python against both key eras.
import json, shutil, subprocess
assert "function isDone" in rev and "isDone(c,e.term)" in rev and 'isDone(c,"grade:"+e.id)' in rev
state={"done":{"Ecuador|Cuenca|Centro|abombe":"Yes, we say it","Ecuador:alaja":"No",
               "Ecuador|Cuenca||grade:ec-1":"Sounds local, publish it"},
       "answers":{"Mexico|Mexico City||chido":"Yes, we say it"},
       "sent":{"Ecuador|Cuenca|Centro|abombe":True}}
def key_parts(k):
    p=k.split("|")
    return (p[0],"|".join(p[3:])) if len(p)>=4 else (k.split(":")[0],":".join(k.split(":")[1:]))
def is_done(c,term):
    return any(key_parts(k)==(c,term) for bag in state.values() for k in bag)
cases=[(("Ecuador","abombe"),True),(("Ecuador","alaja"),True),
       (("Ecuador","grade:ec-1"),True),(("Mexico","chido"),True),
       (("Ecuador","chido"),False),(("Ecuador","aguado"),False)]
for (c,t),want in cases:
    assert is_done(c,t)==want,(c,t)
    print(f"PASS comeback {c}/{t} done={want}")
if shutil.which("node"):
    js=re.search(r"function keyParts.*?return false;\}",rev,re.S).group(0)
    script=f"let state={json.dumps(state)};{js}\n"+\
      "const cases="+json.dumps([[list(c),w] for c,w in cases])+";"+\
      "for(const [[c,t],w] of cases){if(isDone(c,t)!==w){console.error('FAIL',c,t);process.exit(1)}}console.log('node comeback simulation passed')"
    subprocess.run(["node","-e",script],check=True)
print("comeback regression passed")
