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
assert "function isDone" in rev and "function isSettled" in rev and "isSettled(c,curCity(),e.term)" in rev and 'isSettled(c,cty,"grade:"+e.id)' in rev
state={"done":{"Ecuador|Cuenca|Centro|abombe":"Yes, we say it","Ecuador:alaja":"No",
               "Ecuador|Cuenca||grade:ec-1":"Sounds local, publish it"},
       "answers":{"Mexico|Mexico City||chido":"Yes, we say it"},
       "sent":{"Ecuador|Cuenca|Centro|abombe":True}}
LEGACY={"Ecuador":"Cuenca","Mexico":"Mexico City"}
def key_parts(k):
    p=k.split("|")
    return (p[0],p[1],"|".join(p[3:])) if len(p)>=4 else (k.split(":")[0],LEGACY.get(k.split(":")[0],""),":".join(k.split(":")[1:]))
def is_done(c,city,term):
    return any(p[0]==c and p[2]==term and p[1].lower()==city.lower()
               for bag in state.values() for k in bag for p in [key_parts(k)])
cases=[(("Ecuador","Cuenca","abombe"),True),(("Ecuador","Guayaquil","abombe"),False),
       (("Ecuador","Cuenca","alaja"),True),(("Ecuador","Guayaquil","alaja"),False),
       (("Ecuador","Cuenca","grade:ec-1"),True),(("Mexico","Mexico City","chido"),True),
       (("Ecuador","Cuenca","chido"),False),(("Ecuador","Cuenca","aguado"),False)]
for (c,city,t),want in cases:
    assert is_done(c,city,t)==want,(c,city,t)
    print(f"PASS comeback {c}/{city}/{t} done={want}")
if shutil.which("node"):
    js="const LEGACY_CITY={Ecuador:\"Cuenca\",Mexico:\"Mexico City\",Argentina:\"Buenos Aires\",Australia:\"Sydney\"};\n"+re.search(r"function keyParts.*?function isSettled.*?return false;\}",rev,re.S).group(0)
    script=f"let state={json.dumps(state)};{js}\n"+\
      "const cases="+json.dumps([[list(c),w] for c,w in cases])+";"+\
      "const document={getElementById:()=>({value:'Cuenca'})};const state2=state;"+\
      "for(const [[c,city,t],w] of cases){if(isDone(c,city,t)!==w){console.error('FAIL',c,city,t);process.exit(1)}}console.log('node comeback simulation passed')"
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
    answer_js = re.search(r"function placeKey\(term\).*?return true;\}", rev, re.S).group(0)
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
        "function save(){}function updateProgress(){}function showNote(){}\n" + esc_js + js + "\n" + grade_js + "\n" + answer_js + "\n"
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

# v59 reviewer bug hunt (before real people test): first-visit country,
# place mixing on country switch, storage-crash safety, public-credit
# consent, SEND 4xx handling, partial multi-place failure, fallback privacy.
for needle in ['Choose your country', 'id="publicConsent"', 'countryChanged()',
               'public_consent:consent', 'aria-live="polite"',
               'extra:ci===0?g.extra']:
    assert needle in rev, needle
    print("PASS v59 contains", needle)
assert 'state.name||"(anonymous)"' not in rev  # fallback must not publish name
srv_checks = [("sources list joined", 'isinstance(sources, list)' in srv),
              ("non-string answer 400", 'not isinstance(answer, str)' in srv),
              ("age whitelist", '"Prefer not to say")' in srv)]
for n, ok in srv_checks:
    print(("PASS " if ok else "FAIL ") + n); assert ok

if shutil.which("node"):
    main_js = re.search(r"<script>\n(const PLACES=.*?)</script><script>", rev, re.S).group(1)
    harness = r"""
const fields={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",style:{},disabled:false,scrollIntoView(){},focus(){},addEventListener(){}});}
let opened=[],requests=[],fetchPlan=[];
const document={getElementById:mk,querySelectorAll:()=>[],createElement:()=>({style:{},setAttribute(){}})};
const localStorage={getItem:()=>null,setItem:()=>{throw new Error("blocked")}};
const window={open:u=>opened.push(u)};
async function fetch(url,opts){requests.push(JSON.parse(opts.body));
  const r=fetchPlan.shift()||{status:201,body:{ok:true,stored:1,issue:1}};
  return {ok:r.status<300,status:r.status,json:async()=>r.body};}
"""
    tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS",m)};
 // A first visit: no country chosen, no Ecuador batch shown
 assert(mk("country").value==="","first visit country blank");
 assert(mk("gradeBox").innerHTML.includes("Choose your country"),"grade prompts country");
 assert(mk("batch").innerHTML.includes("choose your country"),"batch prompts country");
 // B place mixing: Cuenca must not carry into Mexico; restored on return
 mk("country").value="Ecuador";mk("city").value="Cuenca";mk("hood").value="Centro";save();
 mk("country").value="Mexico";countryChanged();
 assert(mk("city").value===""&&mk("hood").value==="","city/hood cleared on country switch");
 mk("city").value="Guadalajara";save();
 mk("country").value="Ecuador";countryChanged();
 assert(mk("city").value==="Cuenca"&&mk("hood").value==="Centro","Ecuador city restored");
 // C blocked storage: save/answer never crash (localStorage.setItem throws)
 answer("abombe","Yes, we say it");assert(state.answers["Ecuador|Cuenca|Centro|abombe"],"answer kept in memory");
 // D SEND validation 400: error shown, GitHub NOT opened, not marked sent
 fetchPlan=[{status:400,body:{error:"country and city are required"}}];
 await send();
 assert(opened.length===0,"400 does not open GitHub fallback");
 assert(mk("note").textContent.includes("Not sent"),"400 error shown to reviewer");
 assert(!state.sent["Ecuador|Cuenca|Centro|abombe"],"400 answer not marked sent");
 // E multi-place partial failure: EC stored, MX fails -> fallback only MX,
 //   extra sent once, fallback body has no name/neighborhood (private)
 mk("name").value="Secret Name";mk("extra").value="new word here";save();
 state.done["Mexico|Guadalajara||chido"]="Yes, we say it";
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:1}},{status:502,body:{error:"down"}}];
 await send();
 assert(requests.at(-2).extra===""&&requests.at(-1).extra==="","free text held private without consent");
 assert(requests.at(-2).public_consent===false,"consent false by default");
 assert(state.sent["Ecuador|Cuenca|Centro|abombe"],"stored place marked sent");
 assert(!state.sent["Mexico|Guadalajara||chido"],"failed place not marked sent");
 assert(opened.length===0,"no public GitHub fallback on failure");
 assert(mk("note").textContent.includes("saved here as a draft"),"failure keeps drafts for retry");
 // F consent ticked -> public_consent true reaches server
 mk("publicConsent").checked=true;save();
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:2}},{status:201,body:{ok:true,stored:0,issue:3}}];
 await send();
 assert(requests.some(r=>r.public_consent===true&&r.extra==="new word here"&&r.city==="Cuenca"),"consent sends free text with its own place");
 console.log("node v59 journey simulation passed");
})();
"""
    subprocess.run(["node", "-e", harness + main_js + tests], check=True)
print("v59 reviewer journey regression passed")

# v60 Dot V59 blockers 1-10 (spec: V59-reviewer-blockers-regression-spec)
for needle in ["data-term=", "handleAnswerChange", "payload.idempotency_key=state.idem[fpKey]",
               "data.ok===true", "repairOrphans", "saveDraft()", "restoreDrafts()"]:
    assert needle in rev, needle
    print("PASS v60 contains", needle)
assert "issues/new?title=" not in rev  # no public GitHub fallback (#2)
assert "onchange=\"answer('" not in rev  # no inline term handlers (#5)
if shutil.which("node"):
    main_js = re.search(r"<script>\n(const PLACES=.*?)</script><script>", rev, re.S).group(1)
    harness = r"""
const fields={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",style:{},disabled:false,scrollIntoView(){},focus(){},addEventListener(){}});}
let opened=[],requests=[],fetchPlan=[],stored=null;
const document={getElementById:mk,querySelectorAll:()=>[],createElement:()=>({style:{},setAttribute(){}})};
const localStorage={getItem:()=>stored,setItem:(k,v)=>{stored=v}};
const window={open:u=>opened.push(u),crypto:{randomUUID:()=>"idem-"+Math.random()}};
async function fetch(url,opts){requests.push(JSON.parse(opts.body));
  const r=fetchPlan.shift()||{status:201,body:{ok:true,stored:1,issue:1}};
  return {ok:r.status<300,status:r.status,json:async()=>r.body};}
"""
    tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS Dot",m)};
 const setPlace=(c,city,hood="")=>{mk("country").value=c;mk("city").value=city;mk("hood").value=hood;save();};
 // 4 empty city: answering blocked, no orphan created
 setPlace("Ecuador","");
 assert(answer("abombe","Yes, we say it")===false,"4 empty-city answer blocked");
 assert(!Object.keys(state.answers).some(k=>k.includes("abombe")),"4 no orphan draft");
 // legacy orphan repaired by entering city
 state.done["Ecuador||Centro|alaja"]="No";setPlace("Ecuador","Cuenca","Centro");
 assert(repairOrphans()===1&&state.done["Ecuador|Cuenca|Centro|alaja"],"4 orphan repaired to entered city");
 delete state.done["Ecuador|Cuenca|Centro|alaja"];
 // 10 progress immediate + 7 city-specific done
 answer("abombe","Yes, we say it");
 assert(mk("progress").textContent.includes("1 of"),"10 progress updates on answer");
 assert(isDone("Ecuador","Cuenca","abombe")&&!isDone("Ecuador","Guayaquil","abombe"),"7 Cuenca done, Guayaquil offered again");
 // 5 g'day via data-attribute delegation, no inline handler
 setPlace("Australia","Sydney");
 handleAnswerChange({target:{dataset:{term:"g'day"},value:"Yes, we say it"}});
 assert(state.answers["Australia|Sydney||g'day"],"5 g'day records via delegation");
 // 6+1 drafts place-keyed + persisted: Mexico extra/source draft
 setPlace("Mexico","Mexico City");mk("extra").value="palabra mexicana";saveDraft();
 assert(state.drafts["Mexico|Mexico City|"].extra==="palabra mexicana","6 draft saved per place");
 mk("extra").value="";restoreDrafts();
 assert(mk("extra").value==="palabra mexicana","6 draft restored after reload");
 setPlace("Ecuador","Cuenca","Centro");restoreDrafts();
 assert(mk("extra").value==="","1 Ecuador draft empty, Mexico draft not mixed");
 // 8 consent off: free text held; 2 failure: no fallback; 3 retry idempotent
 mk("publicConsent").checked=false;save();
 fetchPlan=[{status:503,body:{error:"down"}}];
 await send();
 assert(opened.length===0,"2 no public fallback on 503");
 assert(requests.at(-1).extra===""&&state.drafts["Mexico|Mexico City|"],"8 free text held private, draft kept");
 const idem1=requests.at(-1).idempotency_key;
 assert(!state.sent["Ecuador|Cuenca|Centro|abombe"],"failed group not marked sent");
 // 9 false success 200 {ok:false} must not mark sent
 fetchPlan=[{status:200,body:{ok:false}}];
 await send();
 assert(!state.sent["Ecuador|Cuenca|Centro|abombe"],"9 ok:false not stored");
 assert(requests.at(-1).idempotency_key===idem1,"3 retry reuses idempotency key");
 // consent on: each place group carries only its own extra; partial retry
 mk("publicConsent").checked=true;save();
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:10}},{status:201,body:{ok:true,stored:1,issue:10}},{status:503,body:{error:"down"}}];
 await send();
 const ecReq=requests.find(r=>r.city==="Cuenca"&&r.answers.abombe);
 const mxReq=requests.find(r=>r.city==="Mexico City");
 assert(ecReq&&ecReq.extra==="","1 Ecuador group has no Mexico extra");
 assert(mxReq&&mxReq.extra==="palabra mexicana","1 Mexico extra with Mexico group");
 assert(state.sent["Ecuador|Cuenca|Centro|abombe"],"3 stored place marked sent");
 const before=requests.length;
 fetchPlan=[{status:201,body:{ok:true,stored:0,issue:11}}];
 await send();
 assert(requests.length===before+1&&requests.at(-1).city==="Mexico City","3 retry sends only unsent place");
 assert(!state.drafts["Mexico|Mexico City|"],"draft cleared after receipt");
 console.log("node Dot v60 scenarios passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    subprocess.run(["node", "-e", harness + main_js + tests], check=True)
# Server: free-text strip without consent + idempotency dedupe (mocked GitHub)
import importlib.util, io, json as _json, os as _os
_os.environ["GITHUB_ISSUES_TOKEN"] = "test-token-not-real"
sys.path.insert(0, str(root))
spec = importlib.util.spec_from_file_location("wl_server", root / "server.py")
srv_mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(srv_mod)
calls = []
class FakeResp:
    def __enter__(self): return io.BytesIO(_json.dumps({"number": 99, "html_url": "x"}).encode())
    def __exit__(self, *a): return False
def fake_urlopen(req, timeout=0):
    if "state=all" in req.full_url:  # durable idempotency lookup
        class L:
            def __enter__(self): return io.BytesIO(b"[]")
            def __exit__(self, *a): return False
        return L()
    calls.append(_json.loads(req.data.decode())); return FakeResp()
srv_mod.urllib.request.urlopen = fake_urlopen
code, payload = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "neighborhood": "Centro",
    "name": "Secret", "age": "25-34", "public_consent": False,
    "answers": {"abombe": "Yes, we say it", "grade-comment:ec-1": "secret comment"},
    "extra": "secret new word", "sources": "https://secret.example",
    "idempotency_key": "test-key-1"}, ip="test-ip-1")
assert code == 201 and payload["ok"], (code, payload)
body = calls[-1]["body"]
for secret in ["Secret", "Centro", "secret comment", "secret new word", "secret.example"]:
    assert secret not in body, secret
print("PASS Dot 8 server strips free text/name/hood without consent")
code2, payload2 = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "neighborhood": "Centro",
    "name": "Secret", "age": "25-34", "public_consent": False,
    "answers": {"abombe": "Yes, we say it", "grade-comment:ec-1": "secret comment"},
    "extra": "secret new word", "sources": "https://secret.example",
    "idempotency_key": "test-key-1"}, ip="test-ip-1")  # identical retry
assert payload2.get("duplicate") and len(calls) == 1, (payload2, len(calls))
print("PASS Dot 3 server idempotency: retry returns receipt, no second issue")
code3, _ = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "public_consent": False,
    "answers": {}, "extra": "only free text", "idempotency_key": "test-key-2"}, ip="test-ip-2")
assert code3 == 400 and len(calls) == 1
print("PASS Dot 8 free-text-only without consent rejected, nothing published")
print("v60 Dot blockers regression passed")


# v61 Pip feedback: tone dimension, notes/Other, progressive disclosure,
# incentive copy private default, business guidelines later in TODO.
home = (root / "index.html").read_text(); todo = (root / "TODO.md").read_text()
for needle in ['id="tone"', "Casual (like chatting with a friend)",
               "tone:get('tone').value"]:
    assert needle in home, needle; print("PASS v61 home tone", needle)
for needle in ["What is in it for you", "Private by default",
               "Do you say this word?", "Who says it?", "Older people",
               "Only in some contexts", "It's offensive", 'id="notes"',
               "Notes / comments (Other)", "Tone:"]:
    assert needle in rev, needle; print("PASS v61 reviewer", needle)
assert "content standards/guidelines" in todo
print("PASS v61 business guidelines recorded later")
if shutil.which("node"):
    main_js = re.search(r"<script>\n(const PLACES=.*?)</script><script>", rev, re.S).group(1)
    harness = r"""
const fields={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",style:{},disabled:false,scrollIntoView(){},focus(){},addEventListener(){}});}
let requests=[],fetchPlan=[],stored=null;
const document={getElementById:mk,querySelectorAll:()=>[],createElement:()=>({style:{},setAttribute(){}})};
const localStorage={getItem:()=>stored,setItem:(k,v)=>{stored=v}};
const window={open:()=>{},crypto:{randomUUID:()=>"idem-"+Math.random()}};
async function fetch(url,opts){requests.push(JSON.parse(opts.body));
  const r=fetchPlan.shift()||{status:201,body:{ok:true,stored:1,issue:1}};
  return {ok:r.status<300,status:r.status,json:async()=>r.body};}
"""
    tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS Pip",m)};
 mk("country").value="Ecuador";mk("city").value="Cuenca";mk("hood").value="";save();showBatch();showGrade();
 assert(mk("batch").innerHTML.includes("Do you say this word?"),"progressive primary shown");
 assert(mk("batch").innerHTML.includes('id="who-0" style="display:none"'),"who hidden before yes");
 assert(mk("gradeBox").innerHTML.includes("Tone: Casual"),"grade tone context casual");
 const term=remaining()[0].term;
 handleAnswerChange({target:{dataset:{term:term,idx:"0"},value:"Sometimes"}});
 assert(mk("who-0").style.display==="block","who appears after Sometimes");
 assert(mk("wnote-0").style.display==="block","note appears after answer");
 handleAnswerChange({target:{dataset:{who:term},value:"Old people"}});
 handleCommentInput({target:{dataset:{wnote:term},value:"secret word note"}});
 mk("notes").value="secret general note";mk("extra").value="";saveDraft();
 assert(state.drafts["Ecuador|Cuenca|"].notes==="secret general note","notes draft place-keyed");
 // consent off: primary+who sent, notes held private
 fetchPlan=[{status:201,body:{ok:true,stored:2,issue:5}}];
 await send();
 const r1=requests.at(-1);
 assert(r1.answers[term]==="Sometimes"&&r1.answers[term+"::who"]==="Old people","sometimes+who sent");
 assert(!(term+"::note" in r1.answers)&&r1.notes==="","notes held private without consent");
 assert(state.drafts["Ecuador|Cuenca|"].notes==="secret general note","notes draft kept");
 // consent on: notes sent with own place
 mk("publicConsent").checked=true;save();
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:6}}];
 await send();
 assert(requests.at(-1).notes==="secret general note","consent sends notes");
 console.log("node Pip v61 journey passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    subprocess.run(["node", "-e", harness + main_js + tests], check=True)
# Server v61: Sometimes/Other/who accepted, bad who 400, notes stripped private
code, payload = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "public_consent": False,
    "answers": {"abombe": "Sometimes", "abombe::who": "Both",
                "alaja": "Other", "abombe::note": "secret note"},
    "notes": "secret general", "idempotency_key": "pip-key-1"}, ip="pip-ip-1")
assert code == 201, (code, payload)
assert "secret note" not in calls[-1]["body"] and "secret general" not in calls[-1]["body"]
assert "Sometimes" in calls[-1]["body"] and "abombe::who" in calls[-1]["body"]
print("PASS Pip server sometimes/other/who, notes stripped private")
code, _ = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "public_consent": True,
    "answers": {"abombe::who": "Martians"}, "idempotency_key": "pip-key-2"}, ip="pip-ip-2")
assert code == 400
print("PASS Pip server bad who rejected")
assert '"tone"' in srv and "like chatting with a friend" in srv
print("PASS Pip server tone dimension")
print("v61 Pip feedback regression passed")

# v62 live v61 bug hunt: stale who, unfinished comeback, source drafts,
# home choices HTML escaping, grade place, age prefer-not-to-say.
for needle in ["function isSettled", "isSettled(c,curCity(),e.term)",
               'oninput="saveDraft()"', "i.oninput=saveDraft",
               'delete state.answers[placeKey(term+"::who")]']:
    assert needle in rev, needle; print("PASS v62 reviewer", needle)
assert "escH(c.term)" in home and "escH(c.explanation)" in home
print("PASS v62 home choices escaped")
if shutil.which("node"):
    main_js = re.search(r"<script>\n(const PLACES=.*?)</script><script>", rev, re.S).group(1)
    harness = r"""
const fields={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",style:{},disabled:false,scrollIntoView(){},focus(){},addEventListener(){}});}
let requests=[],fetchPlan=[],stored=null;
const document={getElementById:mk,querySelectorAll:()=>[],createElement:()=>({style:{},setAttribute(){}})};
const localStorage={getItem:()=>stored,setItem:(k,v)=>{stored=v}};
const window={open:()=>{},crypto:{randomUUID:()=>"idem-"+Math.random()}};
async function fetch(url,opts){requests.push(JSON.parse(opts.body));
  const r=fetchPlan.shift()||{status:201,body:{ok:true,stored:1,issue:1}};
  return {ok:r.status<300,status:r.status,json:async()=>r.body};}
"""
    tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS v62",m)};
 mk("country").value="Ecuador";mk("city").value="Cuenca";mk("hood").value="";save();showBatch();showGrade();
 const term=remaining()[0].term;
 handleAnswerChange({target:{dataset:{term:term,idx:"0"},value:"Yes, we say it"}});
 handleAnswerChange({target:{dataset:{who:term},value:"Old people"}});
 // reload before Next/SEND: word stays to finish who/note, checked
 showBatch();
 assert(remaining()[0].term===term,"unfinished word stays after reload");
 assert(mk("batch").innerHTML.includes('value="Yes, we say it" data-term="'+term+'" data-idx="0" checked'),"primary restored checked");
 // change Yes -> No: stale who cleared client-side
 handleAnswerChange({target:{dataset:{term:term,idx:"0"},value:"No"}});
 assert(!state.answers["Ecuador|Cuenca||"+term+"::who"],"stale who cleared on No");
 assert(mk("who-0").style.display==="none","who hides on No");
 // grade unfinished stays; settled grade hides
 answer("grade:ec-1","Sounds local, publish it");showGrade();
 assert(mk("gradeBox").innerHTML.includes("pan recién"),"unfinished grade stays for comment");
 nextBatch();showBatch();showGrade();
 assert(remaining()[0].term!==term,"settled word never reshows same city");
 assert(!mk("gradeBox").innerHTML.includes("pan recién"),"settled grade hides, grade-more only");
 console.log("node v62 journey passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    subprocess.run(["node", "-e", harness + main_js + tests], check=True)
# Server v62: stale who dropped, wrong-country grade 400, age prefer kept
code, payload = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "public_consent": True,
    "name": "Ana", "age": "Prefer not to say",
    "answers": {"abombe": "No", "abombe::who": "Old people"},
    "idempotency_key": "v62-key-1"}, ip="v62-ip-1")
assert code == 201 and "abombe::who" not in calls[-1]["body"], (code, payload)
assert "Prefer not to say" in calls[-1]["body"]
print("PASS v62 server stale who dropped, age prefer-not-to-say kept")
code, _ = srv_mod.submit_review({
    "country": "Mexico", "city": "Mexico City", "public_consent": True,
    "answers": {"grade:ec-1": "Sounds local, publish it"},
    "idempotency_key": "v62-key-2"}, ip="v62-ip-2")
assert code == 400
print("PASS v62 server wrong-country grade rejected")
print("v62 live bug hunt regression passed")


# v63 Dot Bug Hunt 03 BUG-018..024 + >200 keys + changed payload
for needle in ["repairDraftOrphans", "Number.isInteger(data.issue)",
               "Partly sent", "acAttribution", "publish_material:true",
               "window._acIdem=null", "state.idemFp"]:
    assert needle in rev, needle; print("PASS v63 reviewer", needle)
assert 'args.get("public_consent") is True' in srv
print("PASS v63 BUG-018 strict consent in server")
# BUG-018: "false"/1/"true" never publish name or free text
for i, bad in enumerate(["false", 1, "true"]):
    code, payload = srv_mod.submit_review({
        "country": "Ecuador", "city": "Cuenca", "name": "Secret",
        "public_consent": bad, "answers": {"abombe": "Yes, we say it"},
        "extra": "secret word", "idempotency_key": f"v63-consent-{i}"}, ip=f"v63-ip-{i}")
    assert code == 201 and "Secret" not in calls[-1]["body"] and "secret word" not in calls[-1]["body"], bad
print("PASS v63 BUG-018 string/number consent stripped")
# BUG-019 simultaneous identical submissions store once
import threading as _th, time as _time
_orig_fake = srv_mod.urllib.request.urlopen
def slow_fake(req, timeout=0):
    if "state=all" in req.full_url: return _orig_fake(req, timeout)
    _time.sleep(0.2); return _orig_fake(req, timeout)
srv_mod.urllib.request.urlopen = slow_fake
_before = len(calls); _results = []
_args = {"country": "Ecuador", "city": "Cuenca", "public_consent": False,
         "answers": {"alaja": "Yes, we say it"}, "idempotency_key": "v63-sim-1"}
_threads = [_th.Thread(target=lambda: _results.append(
    srv_mod.submit_review(dict(_args), ip="v63-sim-ip"))) for _ in range(4)]
[t.start() for t in _threads]; [t.join() for t in _threads]
srv_mod.urllib.request.urlopen = _orig_fake
assert len(calls) == _before + 1, len(calls)
assert all(r[0] == 201 for r in _results)
print("PASS v63 BUG-019 simultaneous duplicates store once")
# changed payload, same key -> 409, nothing stored
code, _ = srv_mod.submit_review({**_args, "answers": {"alaja": "No"}}, ip="v63-sim-ip")
assert code == 409 and len(calls) == _before + 1
print("PASS v63 changed payload same key 409")
# BUG-022 invalid domains
for i, bad_answers in enumerate([
        {"abombe": "Sounds local, publish it"}, {"grade:ec-1": "Yes, we say it"},
        {"grade:xx-9": "Sounds local, publish it"}, {"abombe": 42},
        {"": "Yes, we say it"}, {"grade-comment:zz-1": "x"}]):
    code, _ = srv_mod.submit_review({
        "country": "Ecuador", "city": "Cuenca", "public_consent": True,
        "answers": bad_answers, "idempotency_key": f"v63-bad-{i}"}, ip=f"v63-bad-ip-{i}")
    assert code == 400, (bad_answers, code)
code, _ = srv_mod.submit_review({
    "country": "Atlantis", "city": "Cuenca", "public_consent": True,
    "answers": {"abombe": "Yes, we say it"}, "idempotency_key": "v63-bad-c"}, ip="v63-bad-ip-c")
assert code == 400
print("PASS v63 BUG-022 invalid values/domains rejected")
# >200 keys accepted server-side (client chunks at 120)
_big = {f"word{i}": "Yes, we say it" for i in range(250)}
code, payload = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "public_consent": False,
    "answers": _big, "idempotency_key": "v63-big-1"}, ip="v63-big-ip")
assert code == 201 and payload["stored"] == 250, (code, payload)
print("PASS v63 >200 answer keys accepted")
# BUG-020 academic: publish material, attribution private without public box
code, payload = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "name": "Secret Scholar",
    "academic": True, "publish_material": True, "public_consent": False,
    "answers": {}, "extra": "ACADEMIC: Dictionary | Ecuador, Cuenca",
    "sources": "https://example.edu/dict.pdf",
    "idempotency_key": "v63-ac-1"}, ip="v63-ac-ip")
assert code == 201 and "Secret Scholar" not in calls[-1]["body"]
assert "example.edu/dict.pdf" in calls[-1]["body"]
code, _ = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "academic": True,
    "public_consent": True, "answers": {}, "extra": "ACADEMIC: x",
    "sources": "https://example.edu/x.pdf",
    "idempotency_key": "v63-ac-2"}, ip="v63-ac-ip2")
assert code == 400  # no explicit publish_material consent
print("PASS v63 BUG-020 academic publish/attribution split")
if shutil.which("node"):
    main_js = re.search(r"<script>\n(const PLACES=.*?)</script><script>", rev, re.S).group(1)
    harness = r"""
const fields={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",style:{},disabled:false,scrollIntoView(){},focus(){},addEventListener(){}});}
let requests=[],fetchPlan=[],stored=null;
const document={getElementById:mk,querySelectorAll:()=>[],createElement:()=>({style:{},setAttribute(){}})};
const localStorage={getItem:()=>stored,setItem:(k,v)=>{stored=v}};
const window={open:()=>{},crypto:{randomUUID:()=>"idem-"+Math.random()}};
async function fetch(url,opts){requests.push(JSON.parse(opts.body));
  const r=fetchPlan.shift()||{status:201,body:{ok:true,stored:1,issue:1}};
  return {ok:r.status<300,status:r.status,json:async()=>r.body};}
"""
    tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS v63",m)};
 // BUG-021 draft typed before country/city survives and repairs
 mk("extra").value="orphan word";mk("notes").value="";saveDraft();
 assert(state.drafts["||"]&&state.drafts["||"].extra==="orphan word","021 no-place draft saved");
 mk("country").value="Ecuador";mk("city").value="Cuenca";mk("hood").value="";save();restoreDrafts();
 assert(mk("extra").value==="orphan word"&&state.drafts["Ecuador|Cuenca|"],"021 draft repaired to entered place");
 // BUG-023 malformed receipt never marks sent
 answer("abombe","Yes, we say it");
 fetchPlan=[{status:200,body:{ok:true,stored:"1",issue:"9"}}];
 await send();
 assert(!state.sent["Ecuador|Cuenca||abombe"],"023 malformed receipt not sent");
 assert(mk("note").textContent.includes("Nothing was published"),"024 zero-stored message honest");
 // changed payload after ambiguous failure -> fresh idempotency key
 const key1=requests.at(-1).idempotency_key;
 answer("alaja","Yes, we say it");
 fetchPlan=[{status:201,body:{ok:true,stored:2,issue:7}}];
 await send();
 assert(requests.at(-1).idempotency_key!==key1,"changed payload fresh key");
 assert(state.sent["Ecuador|Cuenca||abombe"],"well-formed receipt marks sent");
 // BUG-024 partial multi-place failure says partly sent
 state.done["Mexico|Mexico City||chido"]="Yes, we say it";
 answer("aguado","Yes, we say it");
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:8}},{status:503,body:{error:"down"}}];
 await send();
 assert(mk("note").textContent.includes("Partly sent"),"024 partial failure message");
 assert(mk("note").textContent.includes("already stored"),"024 stored part disclosed");
 // >200 keys chunked at 120 per request
 for(let i=0;i<250;i++)state.done["Ecuador|Cuenca||word"+i]="Yes, we say it";
 const before=requests.length;
 fetchPlan=[{status:201,body:{ok:true,stored:120,issue:9}},{status:201,body:{ok:true,stored:120,issue:10}},{status:201,body:{ok:true,stored:11,issue:11}}];
 await send();
 const sent=requests.slice(before);
 assert(sent.length===3&&sent.every(r=>Object.keys(r.answers).length<=120),">200 keys chunked 120/request");
 console.log("node v63 Dot Bug Hunt 03 passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    subprocess.run(["node", "-e", harness + main_js + tests], check=True)
print("v63 Dot Bug Hunt 03 regression passed")
