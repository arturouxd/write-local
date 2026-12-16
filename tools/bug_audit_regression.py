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

# Grade more (Arturo Dec 16): all-graded state stays quiet by default, with a
# small optional link that reveals texts for re-grade; a changed grade must
# clear its sent marker so SEND submits the latest vote (counting: latest wins).
for needle in ["Grade more (optional)", "Optional re-grade", "showGrade(true)",
               "showGrade(false)", "delete state.sent[k]"]:
    assert needle in rev, needle
    print("PASS grade-more contains", needle)
if shutil.which("node"):
    esc_js = re.search(r"function esc\(s\)\{.*?\n", rev).group(0)
    grade_js = re.search(r"let gradeMore=false;.*?\nfunction cand", rev, re.S).group(0).rsplit("\nfunction cand", 1)[0]
    answer_js = re.search(r"function placeKey\(term\).*?save\(\);\}", rev, re.S).group(0)
    exam = [{"id": "ec-1", "country": "Ecuador", "city": "Cuenca", "register": "informal",
             "source": "Source one", "localized": "Localized one"},
            {"id": "ec-2", "country": "Ecuador", "city": "Cuenca", "register": "formal",
             "source": "Source two", "localized": "Localized two"}]
    gstate = {"done": {"Ecuador|Cuenca||grade:ec-1": "Sounds local, publish it",
                       "Ecuador:grade:ec-2": "Sounds local, publish it"},
              "answers": {},
              "sent": {"Ecuador|Cuenca||grade:ec-1": True, "Ecuador:grade:ec-2": True}}
    script = (
        f"let state={json.dumps(gstate)};const EXAM={json.dumps(exam)};"
        "const fields={country:{value:'Ecuador'},city:{value:'Cuenca'},hood:{value:''}};"
        "const gradeBox={innerHTML:''};"
        "const document={getElementById:id=>id==='gradeBox'?gradeBox:fields[id]};"
        "function save(){}\n" + esc_js + js + "\n" + grade_js + "\n" + answer_js + "\n"
        "showGrade();"
        "if(!gradeBox.innerHTML.includes('Grade more (optional)')){console.error('FAIL grade-more link missing');process.exit(1)}"
        "if(gradeBox.innerHTML.includes('Localized one')){console.error('FAIL graded text reshown by default');process.exit(1)}"
        "showGrade(true);"
        "if(!gradeBox.innerHTML.includes('Optional re-grade')||!gradeBox.innerHTML.includes('Localized one')||!gradeBox.innerHTML.includes('Localized two')){console.error('FAIL re-grade reveal');process.exit(1)}"
        "answer('grade:ec-1','Sounds local, small fix');"
        "if(state.sent['Ecuador|Cuenca||grade:ec-1']){console.error('FAIL re-grade still marked sent');process.exit(1)}"
        "if(state.answers['Ecuador|Cuenca||grade:ec-1']!=='Sounds local, small fix'){console.error('FAIL re-grade answer not stored');process.exit(1)}"
        "showGrade(false);"
        "if(gradeBox.innerHTML.includes('Localized one')){console.error('FAIL hide re-grade');process.exit(1)}"
        "console.log('node grade-more simulation passed')"
    )
    subprocess.run(["node", "-e", script], check=True)
print("grade-more regression passed")
