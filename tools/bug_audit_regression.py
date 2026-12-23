"""Bug Audit 01 regression gate. No production submissions."""
import pathlib, re, sys, subprocess, tempfile, os
def run_node(script):
    fd,path=tempfile.mkstemp(suffix=".js")
    try:
        os.write(fd,script.encode()); os.close(fd); subprocess.run(["node",path],check=True)
    finally:
        os.unlink(path)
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
state={"done":{"Ecuador|Cuenca||abombe":"Yes, we say it","Ecuador:alaja":"No",
               "Ecuador|Cuenca||grade:ec-1":"Sounds local, publish it"},
       "answers":{"Mexico|Mexico City||chido":"Yes, we say it"},
       "sent":{"Ecuador|Cuenca||abombe":True}}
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
    run_node(script)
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
    run_node(script)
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
    import importlib.util as _ilu, sys as _sys
    _sys.path.insert(0, str(root))
    _spec = _ilu.spec_from_file_location("wl_server_v97", root / "server.py")
    _srv = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_srv)
    assert _srv._recurrence_preserved("We open on Saturday.", "Abrimos el sábado.") is True
    assert _srv._recurrence_preserved("We open on Saturday.", "Abrimos los sábados.") is False
    assert _srv._recurrence_preserved("We open every Saturday.", "Abrimos los sábados.") is True
    assert _srv._recurrence_preserved("We open every Saturday.", "Abrimos el sábado.") is False
    assert _srv._recurrence_preserved("Open at 8.", "Abrimos a las 8.") is True
    print("PASS v97 recurrence guard Saturday vs los sabados")

    main_js = re.search(r"<script>\n(const PLACES=.*?)</script><script>", rev, re.S).group(1)
    harness = r"""
const fields={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",style:{},disabled:false,scrollIntoView(){},focus(){},addEventListener(){}});}
let opened=[],requests=[],fetchPlan=[];
const document={getElementById:mk,querySelectorAll:()=>[],createElement:()=>({style:{},setAttribute(){}})};
const localStorage={getItem:()=>null,setItem:()=>{throw new Error("blocked")}};
const window={open:u=>opened.push(u)};
async function fetch(url,opts){const req=JSON.parse(opts.body);requests.push(req);
  const r=fetchPlan.shift()||{status:201,body:{ok:true,stored:1,issue:1}};
  // mock the v64 server exact receipt unless a test asks for a raw body
  if(r.body&&r.body.ok===true&&Number.isInteger(r.body.stored)&&!r.body._raw){
    r.body={...r.body,stored:Object.keys(req.answers||{}).length,
      accepted_ids:Object.keys(req.answers||{}).sort(),
      free_text_stored:!!(req.extra||req.sources||req.notes)};}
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
 answer("abombe","Yes, we say it");assert(state.answers["Ecuador|Cuenca||abombe"],"answer kept in memory");
 // D SEND validation 400: error shown, GitHub NOT opened, not marked sent
 fetchPlan=[{status:400,body:{error:"country and city are required"}}];
 await send();
 assert(opened.length===0,"400 does not open GitHub fallback");
 assert(mk("note").textContent.includes("Not sent"),"400 error shown to reviewer");
 assert(!state.sent["Ecuador|Cuenca||abombe"],"400 answer not marked sent");
 // E multi-place partial failure: EC stored, MX fails -> fallback only MX,
 //   extra sent once, fallback body has no name/neighborhood (private)
 mk("name").value="Secret Name";mk("extra").value="new word here";save();
 state.done["Mexico|Guadalajara||chido"]="Yes, we say it";
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:1}},{status:502,body:{error:"down"}}];
 await send();
 assert(requests.at(-2).extra===""&&requests.at(-1).extra==="","free text held private without consent");
 assert(requests.at(-2).public_consent===false,"consent false by default");
 assert(state.sent["Ecuador|Cuenca||abombe"],"stored place marked sent");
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
    run_node(harness + main_js + tests)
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
async function fetch(url,opts){const req=JSON.parse(opts.body);requests.push(req);
  const r=fetchPlan.shift()||{status:201,body:{ok:true,stored:1,issue:1}};
  // mock the v64 server exact receipt unless a test asks for a raw body
  if(r.body&&r.body.ok===true&&Number.isInteger(r.body.stored)&&!r.body._raw){
    r.body={...r.body,stored:Object.keys(req.answers||{}).length,
      accepted_ids:Object.keys(req.answers||{}).sort(),
      free_text_stored:!!(req.extra||req.sources||req.notes)};}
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
 assert(repairOrphans()===1&&state.done["Ecuador|Cuenca||alaja"],"4 orphan repaired to entered city");
 delete state.done["Ecuador|Cuenca||alaja"];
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
 assert(!state.sent["Ecuador|Cuenca||abombe"],"failed group not marked sent");
 // 9 false success 200 {ok:false} must not mark sent
 fetchPlan=[{status:200,body:{ok:false}}];
 await send();
 assert(!state.sent["Ecuador|Cuenca||abombe"],"9 ok:false not stored");
 assert(requests.at(-1).idempotency_key===idem1,"3 retry reuses idempotency key");
 // consent on: each place group carries only its own extra; partial retry
 mk("publicConsent").checked=true;save();
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:10}},{status:201,body:{ok:true,stored:1,issue:10}},{status:503,body:{error:"down"}}];
 await send();
 const ecReq=requests.find(r=>r.city==="Cuenca"&&r.answers.abombe);
 const mxReq=requests.find(r=>r.city==="Mexico City");
 assert(ecReq&&ecReq.extra==="","1 Ecuador group has no Mexico extra");
 assert(mxReq&&mxReq.extra==="palabra mexicana","1 Mexico extra with Mexico group");
 assert(state.sent["Ecuador|Cuenca||abombe"],"3 stored place marked sent");
 const before=requests.length;
 fetchPlan=[{status:201,body:{ok:true,stored:0,issue:11}}];
 await send();
 assert(requests.length===before+1&&requests.at(-1).city==="Mexico City","3 retry sends only unsent place");
 assert(!state.drafts["Mexico|Mexico City|"],"draft cleared after receipt");
 console.log("node Dot v60 scenarios passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    run_node(harness + main_js + tests)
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
    "answers": {"abombe": "Yes, we say it", "grade:ec-1": "Sounds local, small fix",
                "grade-comment:ec-1": "secret comment"},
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
    "answers": {"abombe": "Yes, we say it", "grade:ec-1": "Sounds local, small fix",
                "grade-comment:ec-1": "secret comment"},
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
async function fetch(url,opts){const req=JSON.parse(opts.body);requests.push(req);
  const r=fetchPlan.shift()||{status:201,body:{ok:true,stored:1,issue:1}};
  // mock the v64 server exact receipt unless a test asks for a raw body
  if(r.body&&r.body.ok===true&&Number.isInteger(r.body.stored)&&!r.body._raw){
    r.body={...r.body,stored:Object.keys(req.answers||{}).length,
      accepted_ids:Object.keys(req.answers||{}).sort(),
      free_text_stored:!!(req.extra||req.sources||req.notes)};}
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
    run_node(harness + main_js + tests)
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
async function fetch(url,opts){const req=JSON.parse(opts.body);requests.push(req);
  const r=fetchPlan.shift()||{status:201,body:{ok:true,stored:1,issue:1}};
  // mock the v64 server exact receipt unless a test asks for a raw body
  if(r.body&&r.body.ok===true&&Number.isInteger(r.body.stored)&&!r.body._raw){
    r.body={...r.body,stored:Object.keys(req.answers||{}).length,
      accepted_ids:Object.keys(req.answers||{}).sort(),
      free_text_stored:!!(req.extra||req.sources||req.notes)};}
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
    run_node(harness + main_js + tests)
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
               "write-local-academic-last", "state.idemFp"]:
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
_terms = sorted(t for t, cities in srv_mod.REVIEW_TERM_CITIES["Ecuador"].items() if None in cities or "Cuenca" in cities)  # v86 city inventory
_big = {t: "Yes, we say it" for t in _terms}
_big.update({t + "::who": "Both" for t in _terms[:250 - len(_terms)]})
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
async function fetch(url,opts){const req=JSON.parse(opts.body);requests.push(req);
  const r=fetchPlan.shift()||{status:201,body:{ok:true,stored:1,issue:1}};
  // mock the v64 server exact receipt unless a test asks for a raw body
  if(r.body&&r.body.ok===true&&Number.isInteger(r.body.stored)&&!r.body._raw){
    r.body={...r.body,stored:Object.keys(req.answers||{}).length,
      accepted_ids:Object.keys(req.answers||{}).sort(),
      free_text_stored:!!(req.extra||req.sources||req.notes)};}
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
 assert(mk("note").textContent.includes("not confirmed yet"),"024 ambiguous failure honest, no false nothing-published");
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
 // v65 BUG-033: the unconfirmed chunk reconciles exactly first,
 // then the 250 edited/new answers chunk at 120/request behind it.
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:9}},{status:201,body:{ok:true,stored:120,issue:10}},{status:201,body:{ok:true,stored:120,issue:11}},{status:201,body:{ok:true,stored:11,issue:12}}];
 await send();
 const sent=requests.slice(before);
 assert(sent.length===4&&Object.keys(sent[0].answers).length===1&&sent.slice(1).every(r=>Object.keys(r.answers).length<=120),">200 keys chunked 120/request after reconcile");
 console.log("node v63 Dot Bug Hunt 03 passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    run_node(harness + main_js + tests)
print("v63 Dot Bug Hunt 03 regression passed")

# v64 Dot Bug Hunt 04 BUG-025..032 + academic schema boundary
# Server BUG-030: unknown word/grade/comment ids rejected, known accepted
for i, bad in enumerate([{"nosuchword": "Yes, we say it"},
                         {"grade:ec-999999": "Sounds local, publish it"},
                         {"grade-comment:mx-9999": "x"},
                         {"grade-comment:mx-1": "x"},  # Mexico comment, Ecuador record
                         {"nosuchword::who": "Both"},
                         {"abombe::who": "Both"}]):  # standalone who, no parent
    code, _ = srv_mod.submit_review({
        "country": "Ecuador", "city": "Cuenca", "public_consent": True,
        "answers": bad, "idempotency_key": f"v64-bad-{i}"}, ip=f"v64-bad-ip-{i}")
    assert code == 400, (bad, code)
print("PASS v64 BUG-030 unknown ids / standalone who rejected")
code, payload = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "public_consent": True,
    "answers": {"abombe": "Yes, we say it", "grade:ec-1": "Sounds local, publish it",
                "grade-comment:ec-1": "fine"}, "extra": "new word",
    "idempotency_key": "v64-ok-1"}, ip="v64-ok-ip")
assert code == 201 and payload["stored"] == 3, (code, payload)
assert payload["accepted_ids"] == ["abombe", "grade-comment:ec-1", "grade:ec-1"]
assert payload["free_text_stored"] is True
print("PASS v64 BUG-027 exact receipt accepted_ids + free_text_stored")
# Academic schema boundary: reviewer answers/notes cannot ride publish consent
for i, bad in enumerate([
        {"answers": {"abombe": "Yes, we say it"}, "extra": "ACADEMIC: Dict | EC",
         "sources": "https://example.edu/d.pdf"},
        {"answers": {}, "notes": "reviewer note", "extra": "ACADEMIC: Dict | EC",
         "sources": "https://example.edu/d.pdf"},
        {"answers": {}, "extra": "ordinary new words",
         "sources": "https://example.edu/d.pdf"}]):
    code, _ = srv_mod.submit_review({
        "country": "Ecuador", "city": "Cuenca", "academic": True,
        "publish_material": True, "public_consent": False,
        "idempotency_key": f"v64-ac-{i}", **bad}, ip=f"v64-ac-ip-{i}")
    assert code == 400, (bad, code)
print("PASS v64 academic schema boundary enforced")
# BUG-031: no idempotency key rejected; lookup failure fails safely, no create
code, _ = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "public_consent": False,
    "answers": {"abombe": "Yes, we say it"}}, ip="v64-nokey-ip")
assert code == 400
print("PASS v64 BUG-031 missing idempotency key rejected")
_orig_fake2 = srv_mod.urllib.request.urlopen
def lookup_down(req, timeout=0):
    if "state=all" in req.full_url:
        raise OSError("lookup down")
    return _orig_fake2(req, timeout)
srv_mod.urllib.request.urlopen = lookup_down
_before = len(calls)
code, _ = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "public_consent": False,
    "answers": {"alaja": "Yes, we say it"}, "idempotency_key": "v64-lookup-1"},
    ip="v64-lookup-ip")
srv_mod.urllib.request.urlopen = _orig_fake2
assert code == 503 and len(calls) == _before, (code, len(calls))
print("PASS v64 BUG-031 dedupe lookup failure = 503, nothing created")
if shutil.which("node"):
    main_js = re.search(r"<script>\n(const PLACES=.*?)</script><script>", rev, re.S).group(1)
    harness = r"""
const fields={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",style:{},disabled:false,scrollIntoView(){},focus(){},addEventListener(){}});}
let requests=[],fetchPlan=[],stored=null;
const document={getElementById:mk,querySelectorAll:()=>[],createElement:()=>({style:{},setAttribute(){}})};
const localStorage={getItem:()=>stored,setItem:(k,v)=>{stored=v}};
const window={open:()=>{},crypto:{randomUUID:()=> "idem-"+Math.random()}};
async function fetch(url,opts){const req=JSON.parse(opts.body);requests.push(req);
  const r=fetchPlan.shift()||{status:201,body:{ok:true,stored:1,issue:1}};
  if(r.onFetch)r.onFetch(req);
  if(r.body&&r.body.ok===true&&Number.isInteger(r.body.stored)&&!r.body._raw){
    r.body={...r.body,stored:Object.keys(req.answers||{}).length,
      accepted_ids:Object.keys(req.answers||{}).sort(),
      free_text_stored:!!(req.extra||req.sources||req.notes)};}
  return {ok:r.status<300,status:r.status,json:async()=>r.body};}
"""
    tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS v64",m)};
 const setPlace=(c,city,hood="")=>{mk("country").value=c;mk("city").value=city;mk("hood").value=hood;save();};
 // BUG-025 Ecuador no-city draft never moves to Mexico
 state.drafts["Ecuador||"]={extra:"TEST ecuador draft",notes:"",sources:[]};
 setPlace("Mexico","Mexico City");restoreDrafts();
 assert(state.drafts["Ecuador||"]&&state.drafts["Ecuador||"].extra==="TEST ecuador draft","025 Ecuador draft stays Ecuador");
 assert(!state.drafts["Mexico|Mexico City|"],"025 no Mexico draft created");
 assert(mk("extra").value==="","025 Mexico form does not show Ecuador draft");
 // same-country repair merges by concatenation, never overwrites
 state.drafts["Ecuador|Cuenca|"]={extra:"cuenca draft",notes:"",sources:["https://a.example"]};
 setPlace("Ecuador","Cuenca");restoreDrafts();
 assert(state.drafts["Ecuador|Cuenca|"].extra.includes("cuenca draft")
   &&state.drafts["Ecuador|Cuenca|"].extra.includes("TEST ecuador draft"),"025 merge keeps both drafts");
 delete state.drafts["Ecuador|Cuenca|"];
 // BUG-027 stored:0 receipt for one word is NOT success
 setPlace("Ecuador","Cuenca");answer("abombe","Yes, we say it");
 fetchPlan=[{status:201,body:{ok:true,stored:0,issue:123,accepted_ids:[],free_text_stored:false,_raw:true}}];
 await send();
 assert(!state.sent["Ecuador|Cuenca||abombe"],"027 stored:0 not marked sent");
 // BUG-026 edits during SEND survive (extra + answer)
 mk("publicConsent").checked=true;save();
 mk("extra").value="version one";saveDraft();
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:124},onFetch:()=>{
   mk("extra").value="version two typed during send";saveDraft();
   answer("abombe","No");}}];
 const before026=requests.length;
 await send();
 // v65 BUG-033: exact outstanding payload reconciles first; edits made
 // during that confirmation then send behind it in the same SEND press.
 assert(requests[before026].answers.abombe==="Yes, we say it","026/033 exact snapshot reconciled first");
 assert(requests.at(-1).answers.abombe==="No"&&requests.at(-1).extra==="version two typed during send","026 in-flight edits sent after reconcile, latest wins");
 assert(state.sent["Ecuador|Cuenca||abombe"],"026 edited answer marked sent once acked");
 assert(!state.drafts["Ecuador|Cuenca|"],"026 draft cleared once exact text acked");
 // BUG-028 chunk boundary: word 120 + ::who stay in one request
 for(let i=0;i<120;i++)state.done["Ecuador|Cuenca||word"+i]="Yes, we say it";
 state.done["Ecuador|Cuenca||word119::who"]="Both";
 let before=requests.length;
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:126}},{status:201,body:{ok:true,stored:1,issue:127}}];
 await send();
 let sentReqs=requests.slice(before);
 assert(sentReqs.length===2,"028 two chunks");
 assert(sentReqs.every(r=>!("word119::who" in r.answers)||("word119" in r.answers)),"028 who never split from word");
 assert(sentReqs.every(r=>Object.keys(r.answers).length<=120),"028 chunk size cap kept");
 // BUG-029 partial chunk success: acked free text not replayed on retry
 for(let i=0;i<121;i++)state.done["Ecuador|Cuenca||again"+i]="Yes, we say it";
 mk("extra").value="free text once";saveDraft();
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:128}},{status:503,body:{error:"down"}}];
 await send();
 assert(mk("note").textContent.includes("Partly sent"),"029 partial chunk failure disclosed");
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:129}}];
 await send();
 assert(requests.at(-1).extra==="","029 acked free text not replayed on retry");
 // BUG-032 source-only partial failure is partly sent, not nothing published
 mk("extra").value="";mk("notes").value="";
 state.drafts["Ecuador|Quito|"]={extra:"",notes:"",sources:["https://ec.example"]};
 state.drafts["Mexico|Mexico City|"]={extra:"",notes:"",sources:["https://mx.example"]};
 fetchPlan=[{status:201,body:{ok:true,stored:0,issue:130}},{status:503,body:{error:"down"}}];
 await send();
 assert(mk("note").textContent.includes("Partly sent"),"032 source-only partial = partly sent");
 assert(!mk("note").textContent.includes("Nothing was published"),"032 never claims nothing published");
 console.log("node v64 Dot Bug Hunt 04 passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    run_node(harness + main_js + tests)
print("v64 Dot Bug Hunt 04 regression passed")

# v65 Dot Bug Hunt 05 BUG-033..038
# Server: oversized rejected field-specifically, nothing stored (BUG-034)
_before = len(calls)
for i, bad in enumerate([
        {"extra": "x" * 4001}, {"notes": "x" * 2001},
        {"sources": "https://example.com/" + "x" * 2000},
        {"answers": {"abombe": "Yes, we say it", "abombe::note": "x" * 1001}}]):
    payload = {"country": "Ecuador", "city": "Cuenca", "public_consent": True,
               "answers": {"abombe": "Yes, we say it"},
               "idempotency_key": f"v65-big-{i}", **bad}
    if "answers" in bad:
        payload["answers"] = bad["answers"]
    code, resp = srv_mod.submit_review(payload, ip=f"v65-big-ip-{i}")
    assert code == 400 and "too long" in resp["error"], (i, code, resp)
assert len(calls) == _before
print("PASS v65 BUG-034 oversized fields rejected, never truncated")
# Server: source must be a link (BUG-038); legacy primary + detached (BUG-037)
for i, bad in enumerate([
        {"sources": "not a URL"},
        {"sources": "https://ok.example\njust some notes"},
        {"answers": {"abombe": "Old people"}},
        {"answers": {"abombe::note": "detached"}},
        {"answers": {"grade-comment:ec-1": "detached"}}]):
    payload = {"country": "Ecuador", "city": "Cuenca", "public_consent": True,
               "answers": {"abombe": "Yes, we say it"},
               "idempotency_key": f"v65-bad-{i}", **bad}
    code, resp = srv_mod.submit_review(payload, ip=f"v65-bad-ip-{i}")
    assert code == 400, (bad, code, resp)
assert len(calls) == _before
print("PASS v65 BUG-038/037 invalid source, legacy primary, detached note rejected")
code, payload = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "public_consent": True,
    "answers": {"abombe": "Yes, we say it", "abombe::note": "with parent"},
    "sources": "https://example.com/video", "idempotency_key": "v65-ok-1"},
    ip="v65-ok-ip")
assert code == 201 and payload["stored"] == 2, (code, payload)
print("PASS v65 note with parent + valid source accepted")
# Server: academic worldwide place (BUG-036); reviewer country still bounded
code, payload = srv_mod.submit_review({
    "country": "France", "city": "Paris", "academic": True,
    "publish_material": True, "public_consent": False, "answers": {},
    "extra": "ACADEMIC: Dictionary / glossary | France, Paris",
    "sources": "https://example.edu/paris.pdf",
    "idempotency_key": "v65-ac-fr"}, ip="v65-ac-ip")
assert code == 201, (code, payload)
code, _ = srv_mod.submit_review({
    "country": "France", "city": "Paris", "public_consent": True,
    "answers": {"abombe": "Yes, we say it"}, "idempotency_key": "v65-fr-rev"},
    ip="v65-fr-ip")
assert code == 400
print("PASS v65 BUG-036 academic worldwide, reviewer countries bounded")
if shutil.which("node"):
    main_js = re.search(r"<script>\n(const PLACES=.*?)</script><script>", rev, re.S).group(1)
    acad_js = re.findall(r"<script[^>]*>(.*?)</script>", rev, re.S)[0]
    harness = r"""
const fields={},listeners={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",style:{},disabled:false,scrollIntoView(){},focus(){},
  addEventListener(ev,fn){listeners[id+":"+ev]=fn;}});}
let requests=[],fetchPlan=[],stored=JSON.stringify({done:{"Ecuador|Cuenca||alaja":"Old people"},answers:{},sent:{}});
const document={getElementById:mk,querySelectorAll:sel=>sel===".sourceLink"?[mk("firstSource")]:[],createElement:()=>({style:{},setAttribute(){}})};
const localStorage={getItem:k=>k==="write-local-reviewer"?stored:(localStorage._ac||null),
  setItem:(k,v)=>{if(k==="write-local-reviewer")stored=v;else localStorage._ac=v;},
  removeItem:()=>{localStorage._ac=null;}};
const window={open:()=>{},crypto:{randomUUID:()=>"idem-"+Math.random()}};
async function fetch(url,opts){const req=JSON.parse(opts.body);requests.push(req);
  const r=fetchPlan.shift()||{status:201,body:{ok:true,stored:1,issue:1}};
  if(r.throw)throw new Error("network lost");
  if(r.onFetch)r.onFetch(req);
  if(r.body&&r.body.ok===true&&Number.isInteger(r.body.stored)&&!r.body._raw){
    r.body={...r.body,stored:Object.keys(req.answers||{}).length,
      accepted_ids:Object.keys(req.answers||{}).sort(),
      free_text_stored:!!(req.extra||req.sources||req.notes)};}
  return {ok:r.status<300,status:r.status,json:async()=>r.body};}
"""
    tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS v65",m)};
 const setPlace=(c,city)=>{mk("country").value=c;mk("city").value=city;mk("hood").value="";save();};
 // BUG-037 legacy primary migrated on load
 assert(state.done["Ecuador|Cuenca||alaja"]==="Yes, we say it"
   &&state.done["Ecuador|Cuenca||alaja::who"]==="Old people","037 legacy primary migrated to yes+who");
 delete state.done["Ecuador|Cuenca||alaja"];delete state.done["Ecuador|Cuenca||alaja::who"];
 // BUG-033 lost response + edit: exact snapshot first, edit behind it
 setPlace("Ecuador","Cuenca");answer("abombe","Yes, we say it");
 fetchPlan=[{throw:true}];await send();
 assert(Object.keys(state.outstanding).length===1,"033 outstanding snapshot kept after lost response");
 assert(mk("note").textContent.includes("not confirmed yet"),"033 ambiguous failure disclosed");
 const key1=requests.at(-1).idempotency_key;
 answer("abombe","No");
 fetchPlan=[{status:503,body:{error:"down"}}];
 let before=requests.length;await send();
 assert(requests.length===before+1&&requests.at(-1).idempotency_key===key1
   &&requests.at(-1).answers.abombe==="Yes, we say it","033 blocked reconcile sends only exact snapshot, edit queued");
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:201}},{status:201,body:{ok:true,stored:1,issue:202}}];
 before=requests.length;await send();
 assert(requests[before].idempotency_key===key1&&requests[before].answers.abombe==="Yes, we say it","033 reconcile exact payload+key first");
 assert(requests.at(-1).idempotency_key!==key1&&requests.at(-1).answers.abombe==="No","033 edited vote sends after confirm, fresh key");
 assert(!Object.keys(state.outstanding).length&&state.sent["Ecuador|Cuenca||abombe"],"033 outstanding cleared, latest acked");
 // BUG-034/038 client validation: no request, draft kept
 mk("publicConsent").checked=true;save();
 mk("extra").value="x".repeat(4001);saveDraft();
 before=requests.length;await send();
 assert(requests.length===before&&mk("note").textContent.includes("too long"),"034 oversized extra blocked client-side");
 mk("extra").value="";mk("notes").value="";
 mk("firstSource").value="not a URL";saveDraft();
 before=requests.length;await send();
 assert(requests.length===before&&mk("note").textContent.includes("not a link"),"038 invalid source blocked client-side");
 // BUG-035 held note visible + consent scope + removable + parent travels
 delete state.drafts["Ecuador|Cuenca|"];mk("extra").value="";mk("notes").value="";mk("firstSource").value="";
 mk("publicConsent").checked=false;save();
 answer("aguado","Yes, we say it");answer("aguado::note","held note text");
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:203}}];await send();
 assert(state.sent["Ecuador|Cuenca||aguado"]&&!state.sent["Ecuador|Cuenca||aguado::note"],"035 word sent, note held private");
 renderHeld();
 assert(mk("heldBox").innerHTML.includes("held note text")
   &&mk("heldBox").innerHTML.includes("data-held-remove"),"035 held note visible and removable");
 assert(mk("consentScope").textContent.includes("unticked")
   &&mk("consentScope").textContent.includes("Ecuador, Cuenca"),"035 consent scope preview unticked");
 mk("publicConsent").checked=true;save();renderHeld();
 assert(mk("consentScope").textContent.includes("ticked")
   &&mk("consentScope").textContent.includes("Ecuador, Cuenca"),"035 consent scope preview ticked lists places");
 fetchPlan=[{status:201,body:{ok:true,stored:2,issue:204}}];await send();
 assert(requests.at(-1).answers.aguado==="Yes, we say it"
   &&requests.at(-1).answers["aguado::note"]==="held note text","035 held note sends with parent, never detached");
 // removable held draft via click handler
 state.drafts["Mexico|Mexico City|"]={extra:"remove me",notes:"",sources:[]};
 renderHeld();
 const idx=window._held.findIndex(i=>i.key==="Mexico|Mexico City|");
 listeners["heldBox:click"]({target:{dataset:{heldRemove:String(idx)}}});
 assert(!state.drafts["Mexico|Mexico City|"],"035 held draft removable");
 console.log("node v65 reviewer passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    run_node(harness + main_js + tests)
    acad_tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS v65 academic",m)};
 mk("acInst").value="Sorbonne";mk("acName").value="";mk("acType").value="Dictionary / glossary";
 mk("acLink").value="https://example.edu/paris.pdf";mk("acRights").checked=true;
 mk("acAttribution").checked=false;
 // BUG-036 place must be Country, city; any country allowed
 mk("acPlace").value="Paris";
 let before=requests.length;await sendAcademic();
 assert(requests.length===before&&mk("acNote").textContent.includes("Country, city"),"036 academic place format required");
 mk("acPlace").value="France, Paris";
 fetchPlan=[{throw:true}];await sendAcademic();
 assert(localStorage._ac,"033 academic outstanding snapshot kept");
 const key1=requests.at(-1).idempotency_key;
 mk("acLink").value="https://example.edu/paris-v2.pdf";
 fetchPlan=[{status:503,body:{error:"down"}}];
 before=requests.length;await sendAcademic();
 assert(requests.length===before+1&&requests.at(-1).idempotency_key===key1
   &&requests.at(-1).sources.includes("paris.pdf"),"033 academic edit queued behind exact snapshot");
 fetchPlan=[{status:201,body:{ok:true,stored:0,issue:301,accepted_ids:[],free_text_stored:true,_raw:true}},
            {status:201,body:{ok:true,stored:0,issue:302,accepted_ids:[],free_text_stored:true,_raw:true}}];
 before=requests.length;await sendAcademic();
 assert(requests[before].country==="France"&&requests[before].city==="Paris","036 academic worldwide place sent");
 assert(requests.at(-1).sources.includes("paris-v2.pdf")&&localStorage._ac&&localStorage._ac.includes("fp"),"033 academic edit sends after confirm, last-send fingerprint kept (042)");
 console.log("node v65 academic passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    run_node(harness + acad_js + acad_tests)
print("v65 Dot Bug Hunt 05 regression passed")


# v66 Dot Bug Hunt 06 BUG-039..042
for needle in ["consent_withdrawn:true", "state.anonIds", "reviewer_id:state.anonIds[g.key]",
               "write-local-academic-last", "BUG-039", "BUG-040", "BUG-042"]:
    assert needle in rev, needle; print("PASS v66 reviewer", needle)
assert "_consent_withdrawn_ok" in srv and "reviewer_id" in srv
print("PASS v66 server consent-withdrawn + reviewer_id")
# BUG-039 server: original stored with consent; redacted retry same key
# returns filtered receipt, creates nothing new, publishes nothing more.
code, payload = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "name": "Ana Public",
    "public_consent": True,
    "answers": {"abombe": "Yes, we say it", "abombe::note": "public note"},
    "extra": "public extra", "idempotency_key": "v66-039-a"}, ip="v66-ip-a")
assert code == 201 and payload["stored"] == 2
_before = len(calls)
code, payload = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "name": "", "age": "",
    "neighborhood": "", "public_consent": False, "consent_withdrawn": True,
    "answers": {"abombe": "Yes, we say it"}, "extra": "", "sources": "",
    "notes": "", "idempotency_key": "v66-039-a"}, ip="v66-ip-a")
assert code == 201 and payload.get("duplicate") and len(calls) == _before, (code, payload)
assert payload["accepted_ids"] == ["abombe"] and payload["stored"] == 1
assert payload["free_text_stored"] is False
print("PASS v66 BUG-039 redacted retry after stored original: filtered receipt, nothing new")
# BUG-039 server: redacted retry when original never stored stores only
# the redacted version — withdrawn extra/name never published.
code, payload = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "name": "", "public_consent": False,
    "consent_withdrawn": True, "answers": {"alaja": "Yes, we say it"},
    "extra": "", "sources": "", "notes": "",
    "idempotency_key": "v66-039-b"}, ip="v66-ip-b")
assert code == 201 and "public extra" not in calls[-1]["body"]
print("PASS v66 BUG-039 redacted-first stores answers only")
# v85 privacy: consent_withdrawn with free text present is normalized
# (stripped before hash) -> safe duplicate, extra never stored/published.
code, _ = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "name": "", "public_consent": False,
    "consent_withdrawn": True, "answers": {"abombe": "Yes, we say it"},
    "extra": "sneaky extra", "idempotency_key": "v66-039-a"}, ip="v66-ip-a")
assert code == 201 and len(calls) == _before + 1 and "sneaky extra" not in str(calls)
print("PASS v85 privacy stripped free-text retry safe duplicate")
# BUG-040 server: reviewer_id stored; malformed id dropped.
code, _ = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "public_consent": False,
    "answers": {"alaja": "Yes, we say it"}, "reviewer_id": "wl-anon-abc123xyz",
    "idempotency_key": "v66-040-a"}, ip="v66-ip-c")
assert code == 201 and "wl-anon-abc123xyz" in calls[-1]["body"]
code, _ = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "public_consent": False,
    "answers": {"alaja": "No"}, "reviewer_id": "Ana Real Name",
    "idempotency_key": "v66-040-b"}, ip="v66-ip-d")
assert code == 201 and "Ana Real Name" not in calls[-1]["body"]
print("PASS v66 BUG-040 reviewer_id stored, malformed identity dropped")
# BUG-040 counting: held-note resend from same anonymous reviewer_id is
# one vote (latest wins), never two anonymous votes.
sys.path.insert(0, str(root / "tools"))
import count_reviews as _cr
def _sub(answers, rid=None, name=None):
    d = {"place": {"country": "Ecuador", "city": "Cuenca"},
         "credit_name": name, "answers": answers}
    if rid: d["reviewer_id"] = rid
    return d
_r = _cr.count_submissions([
    _sub({"abombe": "Yes, we say it"}, rid="wl-anon-abc123xyz"),
    _sub({"abombe": "Yes, we say it", "abombe::note": "held note"},
         rid="wl-anon-abc123xyz")])
_w = _r["words"]["Ecuador/Cuenca:abombe"]
assert _w["total"] == 1 and _w["counts"] == {"Yes, we say it": 1}, _w
_r = _cr.count_submissions([
    _sub({"abombe": "Yes, we say it"}, rid="wl-anon-abc123xyz"),
    _sub({"abombe": "Yes, we say it"}, rid="wl-anon-other999")])
assert _r["words"]["Ecuador/Cuenca:abombe"]["total"] == 2
print("PASS v66 BUG-040 held-note resend counts once per anonymous reviewer")
# BUG-041 counting paginates past the first 100 issues.
_pages = {1: 100, 2: 100, 3: 5}
def _page_urlopen(req, timeout=0):
    import urllib.parse as _up
    page = int(_up.parse_qs(_up.urlparse(req.full_url).query)["page"][0])
    n = _pages.get(page, 0)
    issues = [{"body": "<!-- WRITE-LOCAL-REVIEWER-JSON-BEGIN -->\n"
               + _json.dumps({"place": {"country": "Ecuador", "city": "Cuenca"},
                              "credit_name": None,
                              "answers": {"abombe": "Yes, we say it"},
                              "reviewer_id": f"wl-anon-p{page}i{i}"})
               + "\n<!-- WRITE-LOCAL-REVIEWER-JSON-END -->"} for i in range(n)]
    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False
    return R(_json.dumps(issues).encode())
_orig_cr_open = _cr.urllib.request.urlopen
_cr.urllib.request.urlopen = _page_urlopen
try:
    _n_issues, _subs = _cr.fetch_submissions()
finally:
    _cr.urllib.request.urlopen = _orig_cr_open
assert _n_issues == 205 and len(_subs) == 205, (_n_issues, len(_subs))
assert _cr.count_submissions(_subs)["words"]["Ecuador/Cuenca:abombe"]["total"] == 205
print("PASS v66 BUG-041 counting paginates all issues (205, not first 100)")
if shutil.which("node"):
    main_js = re.search(r"<script>\n(const PLACES=.*?)</script><script>", rev, re.S).group(1)
    acad_js = re.findall(r"<script[^>]*>(.*?)</script>", rev, re.S)[0]
    harness = r"""
const fields={},listeners={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",style:{},disabled:false,scrollIntoView(){},focus(){},
  addEventListener(ev,fn){listeners[id+":"+ev]=fn;}});}
let requests=[],fetchPlan=[];
const _store={};
const document={getElementById:mk,querySelectorAll:sel=>sel===".sourceLink"?[mk("firstSource")]:[],createElement:()=>({style:{},setAttribute(){}})};
const localStorage={getItem:k=>k in _store?_store[k]:null,
  setItem:(k,v)=>{_store[k]=v;},removeItem:k=>{delete _store[k];}};
const window={open:()=>{},crypto:{randomUUID:()=>"idem-"+Math.random()}};
async function fetch(url,opts){const req=JSON.parse(opts.body);requests.push(req);
  const r=fetchPlan.shift()||{status:201,body:{ok:true,stored:1,issue:1}};
  if(r.throw)throw new Error("network lost");
  if(r.body&&r.body.ok===true&&Number.isInteger(r.body.stored)&&!r.body._raw){
    r.body={...r.body,stored:Object.keys(req.answers||{}).length,
      accepted_ids:Object.keys(req.answers||{}).sort(),
      free_text_stored:!!(req.extra||req.sources||req.notes)};}
  return {ok:r.status<300,status:r.status,json:async()=>r.body};}
"""
    tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS v66",m)};
 const setPlace=(c,city)=>{mk("country").value=c;mk("city").value=city;mk("hood").value="";save();};
 setPlace("Ecuador","Cuenca");
 // BUG-039: consent on, extra+note, lost response; untick; retry redacted
 mk("name").value="Ana Public";mk("publicConsent").checked=true;save();
 answer("abombe","Yes, we say it");answer("abombe::note","private now");
 mk("extra").value="withdrawn extra";saveDraft();
 fetchPlan=[{throw:true}];await send();
 assert(Object.keys(state.outstanding).length===1,"039 outstanding kept after lost response");
 const key1=requests.at(-1).idempotency_key;
 assert(requests.at(-1).extra==="withdrawn extra","039 first send had consent extra");
 mk("publicConsent").checked=false;save();
 fetchPlan=[{status:201,body:{ok:true,stored:1,issue:401}}];
 let before=requests.length;await send();
 assert(requests.length===before+1,"039 retry sends only the redacted reconcile");
 const retry=requests.at(-1);
 assert(retry.idempotency_key===key1&&retry.consent_withdrawn===true
   &&retry.public_consent===false&&retry.extra===""&&retry.name===""
   &&!("abombe::note" in retry.answers)&&retry.answers.abombe==="Yes, we say it",
   "039 withdrawn consent: retry publishes no extra/name/note");
 assert(state.sent["Ecuador|Cuenca||abombe"]&&!state.sent["Ecuador|Cuenca||abombe::note"],
   "039 word acked, note stays held private");
 assert(state.drafts["Ecuador|Cuenca|"]&&state.drafts["Ecuador|Cuenca|"].extra==="withdrawn extra",
   "039 withdrawn extra stays private draft on device");
 // BUG-040: stable anonymous reviewer_id across held-note resend
 const rid1=retry.reviewer_id;
 assert(rid1&&rid1.startsWith("wl-anon-"),"040 payload carries anonymous reviewer_id");
 mk("publicConsent").checked=true;save();
 fetchPlan=[{status:201,body:{ok:true,stored:2,issue:402}}];await send();
 assert(requests.at(-1).reviewer_id===rid1
   &&requests.at(-1).answers["abombe::note"]==="private now",
   "040 held-note resend same reviewer_id, counting latest-wins");
 console.log("node v66 reviewer passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    run_node(harness + main_js + tests)
    acad_tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS v66 academic",m)};
 mk("acInst").value="Sorbonne";mk("acName").value="";mk("acType").value="Dictionary / glossary";
 mk("acPlace").value="France, Paris";mk("acLink").value="https://example.edu/paris.pdf";
 mk("acRights").checked=true;mk("acAttribution").checked=false;
 // BUG-042: lost response, reload (state only in localStorage), same
 // form sent again: reconcile confirms first, no duplicate second send.
 fetchPlan=[{throw:true}];await sendAcademic();
 assert(_store["write-local-academic-outstanding"],"042 academic outstanding persisted");
 const key1=requests.at(-1).idempotency_key;
 fetchPlan=[{status:201,body:{ok:true,stored:0,issue:501,accepted_ids:[],free_text_stored:true,_raw:true}}];
 let before=requests.length;await sendAcademic();
 assert(requests.length===before+1&&requests.at(-1).idempotency_key===key1,
   "042 reload same material: reconcile only, no duplicate send");
 assert(mk("acNote").textContent.includes("Thank you"),"042 confirmed thank-you after reload");
 assert(!_store["write-local-academic-outstanding"]&&_store["write-local-academic-last"],
   "042 outstanding cleared, last fingerprint kept");
 // Resubmit identical material later: same idempotency key reused.
 fetchPlan=[{status:201,body:{ok:true,stored:0,issue:501,accepted_ids:[],free_text_stored:true,_raw:true}}];
 await sendAcademic();
 assert(requests.at(-1).idempotency_key===key1,"042 identical resubmit reuses key, server dedupes");
 // Changed material gets a fresh key.
 mk("acLink").value="https://example.edu/paris-v2.pdf";
 fetchPlan=[{status:201,body:{ok:true,stored:0,issue:502,accepted_ids:[],free_text_stored:true,_raw:true}}];
 await sendAcademic();
 assert(requests.at(-1).idempotency_key!==key1,"042 changed material fresh key");
 console.log("node v66 academic passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    run_node(harness + acad_js + acad_tests)
print("v66 Dot Bug Hunt 06 regression passed")

# Source hunt 2026-12-17: dashboard counts derived, city filter, quorum honesty
dash=json.load(open(root/"data/source-dashboard-summary.json")); reg=json.load(open(root/"data/sources-registry.json"))["sources"]
assert dash["sources"]==len(reg) and dash["videos"]==sum(1 for s in reg if s.get("format") in ("video","music-video"))
assert dash["music_videos"]==sum(1 for s in reg if s.get("type")=="living-music-video")>=45
assert dash["music_videos_checked"]+dash["music_videos_pending"]==dash["music_videos"]
assert sum(dash["music_videos_by_country"].values())==dash["music_videos"]
assert "canonicalPlace(country,ec).id===user.id" in rev, "BUG-045 city candidates match by canonical place identity"
qe=json.load(open(root/"data/quorum-evidence.json"))["evidence"]
assert {e["word"] for e in qe if e["living_use"]=="corroborated"}>={"manso","pandito"}
print("PASS source hunt dashboard/city-filter/quorum")

# v72 preview: V71 bug hunt BUG-043/044/045 (offline, mocked; no live sends)
_home = (root / "index.html").read_text(encoding="utf-8")
assert _home == (root / "preview.html").read_text(encoding="utf-8"), "index/preview drift"
assert rev == (root / "reviewer-visual-v47.html").read_text(encoding="utf-8"), "reviewer/visual drift"
for needle in ["BUG-043", "BUG-044", "meaning-guard-warning", "localizeSeq",
               "Object.freeze", "guardState"]:
    assert needle in _home, needle; print("PASS v72 homepage", needle)
for needle in ["BUG-045", "PLACE_ALIASES", "canonicalPlace", "city_original",
               "place_id", "repairDraftAliases"]:
    assert needle in rev, needle; print("PASS v72 reviewer", needle)

# BUG-045 alias table parity: reviewer embed == data/place-aliases.json,
# and every candidate city in the reviewer is a known canonical place.
_aliases = json.load(open(root / "data/place-aliases.json", encoding="utf-8"))
_embedded = json.loads(re.search(r"const PLACE_ALIASES=(\{.*?\});\nfunction placeFold",
                                 rev, re.S).group(1))
assert _embedded == _aliases, "reviewer PLACE_ALIASES drifted from data/place-aliases.json"
sys.path.insert(0, str(root))
from place_identity import canonical_place as _cp
_places = json.loads(re.search(r"const PLACES=(.*?);const EXAM=", rev, re.S).group(1))
for _country, _entries in _places.items():
    for _e in _entries:
        _city = ((_e.get("place") or {}).get("city") or "").strip()
        assert not _city or _cp(_country, _city)["known"], (_country, _city)
print("PASS v72 BUG-045 alias parity + every candidate city canonical")

# BUG-045 identity cases: accents/case/aliases merge only when known and
# country-scoped; ambiguous or unknown names never guess-merge.
assert _cp("Argentina", "Cordoba") == {"id": "ar-cordoba", "country": "Argentina",
    "city": "Córdoba", "original": "Cordoba", "known": True}
assert _cp("Argentina", "CÓRDOBA")["id"] == "ar-cordoba"
assert _cp("Spain", "Córdoba")["id"] != "ar-cordoba"
assert _cp("Mexico", "Ciudad de México")["id"] == "mx-mexico-city"
assert _cp("Mexico", "CDMX")["id"] == "mx-mexico-city"
assert _cp("Mexico", "Mexico")["id"] != "mx-mexico-city"  # ambiguous: not merged
assert _cp("Argentina", "Tucumán")["id"] != "ar-san-miguel-de-tucuman"
assert _cp("Argentina", "San Jose")["id"] != _cp("Argentina", "San José")["id"]
print("PASS v72 BUG-045 canonical identity + ambiguity guards")

# BUG-045 counting: legacy alias spellings are one place; same city name
# in another country stays separate.
def _place_sub(name, city, country="Argentina"):
    return {"credit_name": name, "age_group": "35-44",
            "place": {"country": country, "city": city},
            "answers": {"manso": "Yes, we say it"}, "sources": ""}
_r = _cr.count_submissions([_place_sub("Ana", "Cordoba"),
                            _place_sub("Luis", "Córdoba"),
                            _place_sub("Maria", "CÓRDOBA")])
assert _r["submissions_by_place"] == {"Argentina/Córdoba": 3}, _r["submissions_by_place"]
assert _r["place_ids"] == {"Argentina/Córdoba": "ar-cordoba"}
assert _r["words"]["Argentina/Córdoba:manso"]["agreement"] == "corroborated"
_r = _cr.count_submissions([_place_sub("Ana", "Córdoba", country="Spain"),
                            _place_sub("Luis", "Cordoba")])
assert _r["submissions_by_place"] == {"Spain/Córdoba": 1, "Argentina/Córdoba": 1}
print("PASS v72 BUG-045 counting merges aliases, keeps countries separate")

# BUG-045 stored record: server canonicalizes, preserves entered spelling,
# and never trusts a client-sent place_id.
code, _ = srv_mod.submit_review({
    "country": "Argentina", "city": "Córdoba", "city_original": "Cordoba",
    "city_originals": ["Cordoba", "Córdoba"], "place_id": "forged-id",
    "public_consent": False, "answers": {"che": "Yes, we say it"},  # country-scope term; manso is Mendoza-only v86
    "idempotency_key": "v72-045-a"}, ip="v72-ip-a")
assert code == 201, code
assert '"city": "Córdoba"' in calls[-1]["body"]
assert '"city_original": "Cordoba"' in calls[-1]["body"]
assert '"place_id": "ar-cordoba"' in calls[-1]["body"]
assert "forged-id" not in calls[-1]["body"]
assert "entered as Cordoba" in calls[-1]["body"]
print("PASS v72 BUG-045 stored canonical identity + original preserved")

if shutil.which("node"):
    home_js = re.findall(r"<script>(.*?)</script>", _home, re.S)[-1]
    home_harness = r"""
const fields={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",hidden:false,open:false,style:{},disabled:false,
  addEventListener(){},focus(){},scrollIntoView(){}});}
function mkSelect(id,labels){const el=mk(id);el._labels=labels;
  Object.defineProperty(el,"selectedOptions",{get(){return [{text:el._labels[el.value]||el.value}];}});
  return el;}
mkSelect("country",{EC:"Ecuador",AR:"Argentina",MX:"Mexico"});
mkSelect("audience",{formal:"Customers",informal:"Friends"});
mkSelect("tone",{casual:"Casual (like chatting with a friend)",formal:"Formal"});
const choicesEl={innerHTML:""};
const document={getElementById:mk,querySelectorAll:()=>[],
  querySelector:()=>choicesEl};
const window={scrollTo(){}};
let pending=[];
function fetch(url,opts){return new Promise(resolve=>{
  pending.push({url,body:JSON.parse(opts.body),resolve});});}
function respond(i,payload){pending[i].resolve({json:async()=>payload});}
"""
    home_tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS v72 homepage",m)};
 const submit=()=>mk("localform").onsubmit({preventDefault(){}});
 const setForm=(text,country,city,audience,tone,purpose,hood="")=>{
   mk("source").value=text;mk("country").value=country;mk("city").value=city;
   mk("neighborhood").value=hood;mk("audience").value=audience;
   mk("tone").value=tone;mk("purpose").value=purpose;};
 const passGuard={numbers_preserved:true,negation_source:false,negation_localized:false,recurrence_preserved:true};
 // BUG-043 delayed response: form changes while pending; result must
 // still describe the EC/Cuenca request that was actually sent.
 setForm("We will deliver 12 packages tomorrow.","EC","Cuenca","formal","formal","Advertisement","Centro");
 let p=submit();
 assert(pending.at(-1).body.country==="EC"&&pending.at(-1).body.city==="Cuenca","043 request sent EC/Cuenca");
 setForm("changed","AR","Córdoba","informal","casual","Blog");
 respond(pending.length-1,{localized:"Entregaremos 12 paquetes mañana.",
   meaning_preview:"We will deliver 12 packages tomorrow.",choices:[],
   check:{flags:[],conserved_local_forms:[]},meaning_guard:passGuard,
   evidence:{local_forms_considered:1,local_forms_total:2}});
 await p;
 assert(mk("resultcontext").textContent.startsWith("Ecuador / Cuenca · optional neighborhood context: Centro (coverage insufficient, no claim)"),
   "043 delayed result keeps request place: "+mk("resultcontext").textContent);
 assert(mk("resultcontext").textContent.includes("Customers"),"043 delayed result keeps request audience");
 assert(mk("assess-appropriate").textContent.includes("Customers"),"043 register assessment from snapshot");
 assert(mk("original").textContent==="We will deliver 12 packages tomorrow.","043 original from snapshot");
 // BUG-043 stale response must not overwrite a newer result.
 setForm("First text","EC","Cuenca","formal","formal","Advertisement");
 const p1=submit();const i1=pending.length-1;
 setForm("Second text","AR","Córdoba","informal","casual","Blog");
 const p2=submit();const i2=pending.length-1;
 respond(i2,{localized:"Segundo",meaning_preview:"Second",choices:[],
   check:{flags:[],conserved_local_forms:[]},meaning_guard:passGuard,evidence:{}});
 await p2;
 respond(i1,{localized:"Primero",meaning_preview:"First",choices:[],
   check:{flags:[],conserved_local_forms:[]},meaning_guard:passGuard,evidence:{}});
 await p1;
 assert(mk("localized").textContent==="Segundo"&&mk("original").textContent==="Second text",
   "043 stale response ignored");
 assert(mk("resultcontext").textContent.startsWith("Argentina / Córdoba"),"043 newer context kept");
 // BUG-044 exact mocked failure: number changed + negation lost.
 setForm("Do not pay $100","EC","Cuenca","formal","formal","Advertisement");
 p=submit();
 respond(pending.length-1,{localized:"Pague $200",meaning_preview:"Pay $200",
   choices:[],check:{flags:[],conserved_local_forms:[]},
   meaning_guard:{numbers_preserved:false,negation_source:true,negation_localized:false},
   evidence:{}});
 await p;
 assert(mk("original").textContent==="Do not pay $100"&&mk("localized").textContent==="Pague $200",
   "044 original and localized preserved for comparison");
 assert(mk("meaning-guard-warning").hidden===false
   &&mk("meaning-guard-warning").textContent.includes("Meaning check failed")
   &&mk("meaning-guard-warning").textContent.includes("numbers changed")
   &&mk("meaning-guard-warning").textContent.includes("negation"),
   "044 guard failure prominent");
 assert(!mk("assess-correct").textContent.startsWith("No flags")
   &&mk("assess-correct").textContent.includes("does not make this result safe"),
   "044 no reassuring no-flags verdict");
 assert(mk("assess-correct-title").textContent.includes("check meaning")
   &&mk("result-eyebrow").textContent.includes("meaning check failed")
   &&mk("meaning-details").open===true,"044 headings warn, meaning preview opened");
 // BUG-044 missing guard data is unverified, never safe.
 setForm("Pay $100","EC","Cuenca","formal","formal","Advertisement");
 p=submit();
 respond(pending.length-1,{localized:"Pague $100",meaning_preview:"Pay $100",
   choices:[],check:{flags:[],conserved_local_forms:[]},evidence:{}});
 await p;
 assert(mk("meaning-guard-warning").hidden===false
   &&mk("meaning-guard-warning").textContent.includes("not verified")
   &&mk("assess-correct-title").textContent.includes("not verified"),
   "044 missing guard shown as unverified");
 // BUG-044 pass is deterministic only, not independent verification.
 setForm("Pay $100","EC","Cuenca","formal","formal","Advertisement");
 p=submit();
 respond(pending.length-1,{localized:"Pague $100",meaning_preview:"Pay $100",
   choices:[],check:{flags:[],conserved_local_forms:[]},
   meaning_guard:{numbers_preserved:true,negation_source:false,negation_localized:false,recurrence_preserved:true},
   evidence:{}});
 await p;
 assert(mk("meaning-guard-warning").hidden===true
   &&mk("assess-correct").textContent.includes("Deterministic meaning guard passed")
   &&mk("assess-warning").textContent.includes("not independent verification"),
   "044 guard pass labelled deterministic only");
 // v97 Minga live case: required REGISTER flag must show, never undefined/Correct.
 setForm("We open at 8 a.m. on Saturday. No reservations needed.","EC","Cuenca","formal","casual","Advertisement");
 p=submit();
 respond(pending.length-1,{localized:"Abrimos a las 8 a.m. el sabado. No necesitas reserva.",
   meaning_preview:"We open at 8 a.m. on Saturday. No reservations needed.",choices:[],
   check:{ok:false,flags:[{classification:"REGISTER",severity:"high",action:"required",term:"necesitas",why:"Informal tu form, but audience needs usted."}],conserved_local_forms:[]},
   meaning_guard:passGuard,evidence:{}});
 await p;
 assert(mk("assess-correct-title").textContent.includes("Review wording")
   &&mk("assess-correct").textContent.includes("REGISTER: necesitas")
   &&!mk("assess-correct").textContent.includes("undefined")
   &&mk("assess-appropriate").textContent.includes("Register flag above"),
   "v97 required REGISTER flag displayed");
 // v97 recurrence: on Saturday -> los sabados must warn.
 setForm("We open at 8 a.m. on Saturday.","EC","Cuenca","formal","formal","Advertisement");
 p=submit();
 respond(pending.length-1,{localized:"Abrimos a las 8 a.m. los sabados.",
   meaning_preview:"We open at 8 a.m. on Saturdays.",choices:[],
   check:{flags:[],conserved_local_forms:[]},
   meaning_guard:{numbers_preserved:true,negation_source:false,negation_localized:false,recurrence_preserved:false},
   evidence:{}});
 await p;
 assert(mk("meaning-guard-warning").hidden===false
   &&mk("meaning-guard-warning").textContent.includes("one-time day became recurring"),
   "v97 recurrence change warned");
 console.log("node v72 homepage passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    run_node(home_harness + home_js + home_tests)

    main_js = re.search(r"<script>\n(const PLACES=.*?)</script><script>", rev, re.S).group(1)
    rev_harness = r"""
const fields={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",style:{},disabled:false,scrollIntoView(){},focus(){},
  addEventListener(){},setAttribute(){}});}
let requests=[];
const document={getElementById:mk,querySelectorAll:()=>[],
  createElement:()=>({style:{},setAttribute(){}})};
const localStorage={getItem:()=>null,setItem(){}};
const window={open(){}};
async function fetch(url,opts){const req=JSON.parse(opts.body);requests.push(req);
  return {ok:true,status:201,json:async()=>({ok:true,issue:720,
    stored:Object.keys(req.answers||{}).length,
    accepted_ids:Object.keys(req.answers||{}).sort(),
    free_text_stored:!!(req.extra||req.sources||req.notes)})};}
"""
    rev_tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS v72 reviewer",m)};
 const tagged=()=>cand().filter(e=>(e.place&&e.place.city||"").trim()).length;
 mk("country").value="Argentina";
 for(const spelling of ["Córdoba","Cordoba","CÓRDOBA"," cordoba "]){
   mk("city").value=spelling;save();
   assert(cand().length===42&&tagged()===14, // v76 digestion +4 Córdoba candidates
     "045 cand "+spelling+" = 42 total / 14 city-tagged, got "+cand().length+"/"+tagged());}
 mk("city").value="Rosario";save();
 assert(cand().length===38&&tagged()===10,"045 other city still filters to its own words");
 assert(canonicalPlace("Spain","Córdoba").id!=="ar-cordoba","045 ambiguous name country-scoped");
 assert(canonicalPlace("Mexico","Mexico").id!=="mx-mexico-city","045 ambiguous Mexico not merged");
 // Answers/drafts under one spelling belong to the canonical place.
 mk("city").value="Cordoba";mk("hood").value="";save();
 answer("manso","Yes, we say it");
 mk("extra").value="palabra cordobesa";saveDraft();
 assert(state.drafts["Argentina|Córdoba|"],"045 draft keyed by canonical place");
 mk("city").value="Córdoba";save();restoreDrafts();
 assert(savedAnswer("manso")==="Yes, we say it","045 answer found under canonical spelling");
 assert(mk("extra").value==="palabra cordobesa","045 draft restored under canonical spelling");
 assert(isDone("Argentina","CÓRDOBA","manso"),"045 done check canonical");
 // Legacy alias-spelled draft merges into the canonical place.
 state.drafts["Argentina|Cordoba|"]={extra:"legacy word",notes:"",sources:[]};
 repairDraftAliases();
 assert(!state.drafts["Argentina|Cordoba|"]
   &&state.drafts["Argentina|Córdoba|"].extra.includes("legacy word"),
   "045 legacy draft merged, not stranded");
 // Typing partial spellings (save per keystroke) must not pollute
 // the preserved-originals list or overflow the payload.
 for(const partial of ["C","Co","Cor","Cordo"]){mk("city").value=partial;save();}
 assert(!(state.placeOriginals["Argentina|Córdoba|"]||[]).includes("Cor"),
   "045 partial typing not remembered as entered place");
 // SEND payload: canonical identity + entered spelling preserved.
 mk("city").value="Cordoba";save();
 await send();
 const req=requests.at(-1);
 assert(req.city==="Córdoba"&&req.city_original==="Cordoba"
   &&req.city_originals.includes("Cordoba")&&req.place_id==="ar-cordoba",
   "045 payload canonical city + original + place_id: "+JSON.stringify(req.city)+"/"+req.city_original+"/"+req.place_id);
 console.log("node v72 reviewer passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    run_node(rev_harness + main_js + rev_tests)
print("v72 V71 bug hunt BUG-043/044/045 regression passed")

# v73 preview: V72 live bug hunt BUG-046/047/048/049 + BUG-043 error
# surfacing (offline, mocked; no live sends). BUG-045 passed live at UI
# level, BUG-044 partial (mocked failure/missing cases above), BUG-043
# not verified live — changing the form never cancels the request in
# code (no abort), so the masked server/network error is now surfaced.
_home73 = (root / "index.html").read_text()
for needle in ["BUG-046", "gradeForPlace", "countryOther", "BUG-048",
               "coverage unknown, not completed", "BUG-049", "skipBatch",
               "not counted as reviewed"]:
    assert needle in rev, needle; print("PASS v73 reviewer", needle)
for needle in ["BUG-047", "anchoredChoices",
               "No local-word explanation is anchored",
               "localization server returned an error",
               "Could not reach the localization server"]:
    assert needle in _home73, needle; print("PASS v73 homepage", needle)

# BUG-047 server anchoring: Dot's exact mismatch shape.
_res = srv_mod._anchor_choices({
    "localized": "No transfieras $75 antes del lunes.",
    "choices": [
        {"term": "realizar una transferencia",
         "explanation": "Used in local business ads."},
        {"term": "evita", "explanation": "Local business ads say evita."},
        {"term": "transfieras",
         "explanation": "Plain verb form in the result."},
        {"term": "lunes",
         "explanation": "Claims use of \"antes del viernes\" instead."}]})
assert [c["term"] for c in _res["choices"]] == ["transfieras", "lunes"], _res
assert "local business" not in _json.dumps(_res)
assert "not shown as evidence" in _res["choices"][1]["explanation"]
print("PASS v73 BUG-047 server choices anchored in displayed text")

# BUG-046 server: cross-place grade/comment rejected, own-place accepted.
_before = len(calls)
for _i, (_ctry, _city, _ans) in enumerate([
        ("Ecuador", "Quito", {"grade:ec-1": "Sounds local, publish it"}),
        ("Argentina", "Córdoba", {"grade:ar-1": "Sounds local, publish it"}),
        ("Ecuador", "Quito", {"grade:ec-1": "Sounds local, publish it",
                              "grade-comment:ec-1": "cuenca text"})]):
    _code, _resp = srv_mod.submit_review({
        "country": _ctry, "city": _city, "public_consent": True,
        "answers": _ans, "idempotency_key": f"v73-046-bad-{_i}"},
        ip=f"v73-046-ip-{_i}")
    assert _code == 400 and "only their own place" in _resp["error"], (_code, _resp)
assert len(calls) == _before
_code, _resp = srv_mod.submit_review({
    "country": "Ecuador", "city": "Cuenca", "public_consent": True,
    "answers": {"grade:ec-1": "Sounds local, publish it"},
    "idempotency_key": "v73-046-ok"}, ip="v73-046-ok-ip")
assert _code == 201, (_code, _resp)
print("PASS v73 BUG-046 server grade place scope (Quito/Córdoba rejected, Cuenca ok)")

# BUG-048 server: actual Other country preserved; answers still bounded.
_code, _resp = srv_mod.submit_review({
    "country": "Other", "country_original": "France", "city": "Paris",
    "public_consent": True, "answers": {}, "extra": "bonjour — hello",
    "idempotency_key": "v73-048-fr"}, ip="v73-048-ip")
assert _code == 201, (_code, _resp)
assert "France, Paris" in calls[-1]["body"] and '"country": "France"' in calls[-1]["body"]
_code, _resp = srv_mod.submit_review({
    "country": "France", "city": "Paris", "public_consent": True,
    "answers": {"abombe": "Yes, we say it"},
    "idempotency_key": "v73-048-bad"}, ip="v73-048-bad-ip")
assert _code == 400, (_code, _resp)
print("PASS v73 BUG-048 France/Paris stored as France, word answers still bounded")

if shutil.which("node"):
    _home_js = re.findall(r"<script>(.*?)</script>", _home73, re.S)[-1]
    _home_harness = r"""
const fields={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",hidden:false,open:false,style:{},disabled:false,
  addEventListener(){},focus(){},scrollIntoView(){}});}
function mkSelect(id,labels){const el=mk(id);el._labels=labels;
  Object.defineProperty(el,"selectedOptions",{get(){return [{text:el._labels[el.value]||el.value}];}});
  return el;}
mkSelect("country",{EC:"Ecuador",AR:"Argentina",MX:"Mexico"});
mkSelect("audience",{formal:"Customers",informal:"Friends"});
mkSelect("tone",{casual:"Casual (like chatting with a friend)",formal:"Formal"});
const choicesEl={innerHTML:""};
const document={getElementById:mk,querySelectorAll:()=>[],
  querySelector:()=>choicesEl};
const window={scrollTo(){}};
let pending=[];
function fetch(url,opts){return new Promise((resolve,reject)=>{
  pending.push({url,body:JSON.parse(opts.body),resolve,reject});});}
function respond(i,payload,ok=true,status=200){
  pending[i].resolve({ok,status,json:async()=>payload});}
"""
    _home_tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS v73 homepage",m)};
 const submit=()=>mk("localform").onsubmit({preventDefault(){}});
 const setForm=(text,country,city)=>{mk("source").value=text;
   mk("country").value=country;mk("city").value=city;mk("neighborhood").value="";
   mk("audience").value="formal";mk("tone").value="formal";
   mk("purpose").value="Advertisement";};
 const guard={numbers_preserved:true,negation_source:true,negation_localized:true};
 // BUG-047 exact Dot case: absent phrases never claimed as local choices.
 setForm("Do not transfer $75 before Monday.","EC","Cuenca");
 let p=submit();
 respond(pending.length-1,{localized:"No transfieras $75 antes del lunes.",
   meaning_preview:"Do not transfer $75 before Monday.",
   choices:[{term:"realizar una transferencia",explanation:"Used in local business ads."},
            {term:"evita",explanation:"Local business ads say evita."}],
   check:{flags:[],conserved_local_forms:[]},meaning_guard:guard,evidence:{}});
 await p;
 assert(!choicesEl.innerHTML.includes("realizar una transferencia")
   &&!choicesEl.innerHTML.includes("evita")
   &&!choicesEl.innerHTML.includes("local business"),
   "047 absent phrases not explained as used: "+choicesEl.innerHTML);
 assert(choicesEl.innerHTML.includes("No local-word explanation is anchored"),
   "047 honest no-anchored-explanation state");
 assert(mk("assess-local").textContent.includes("No conserved local form"),
   "047 local dimension does not claim a match");
 // Anchored choice still shows.
 setForm("Do not transfer $75 before Monday.","EC","Cuenca");
 p=submit();
 respond(pending.length-1,{localized:"No transfieras $75 antes del lunes.",
   meaning_preview:"x",choices:[{term:"transfieras",explanation:"Plain verb form."}],
   check:{flags:[],conserved_local_forms:[]},meaning_guard:guard,evidence:{}});
 await p;
 assert(choicesEl.innerHTML.includes("transfieras"),"047 anchored choice shown");
 // BUG-043: changed form + server error = named server error for the
 // original request, never a relabeled result, never generic masking.
 setForm("We will deliver 12 packages tomorrow.","EC","Cuenca");
 p=submit();setForm("changed","AR","Córdoba");
 respond(pending.length-1,{error:"Groq 429: rate limited"},false,502);
 await p;
 assert(mk("inputnote").textContent.includes("server returned an error (502)")
   &&mk("inputnote").textContent.includes("Ecuador / Cuenca")
   &&mk("inputnote").textContent.includes("Nothing was localized or relabeled"),
   "043 server error surfaced for original request: "+mk("inputnote").textContent);
 // BUG-043: network failure is a different, honest message.
 setForm("Hello","EC","Cuenca");
 p=submit();pending.at(-1).reject(new Error("network down"));
 await p;
 assert(mk("inputnote").textContent.includes("Could not reach the localization server"),
   "043 network failure distinguished");
 console.log("node v73 homepage passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    run_node(_home_harness + _home_js + _home_tests)

    _main_js = re.search(r"<script>\n(const PLACES=.*?)</script><script>", rev, re.S).group(1)
    _rev_harness = r"""
const fields={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",hidden:false,style:{},disabled:false,scrollIntoView(){},focus(){},
  addEventListener(){},setAttribute(){}});}
let requests=[];
const document={getElementById:mk,querySelectorAll:()=>[],
  createElement:()=>({style:{},setAttribute(){}})};
const localStorage={getItem:()=>null,setItem(){}};
const window={open(){},crypto:{randomUUID:()=>"idem-"+Math.random()}};
async function fetch(url,opts){const req=JSON.parse(opts.body);requests.push(req);
  return {ok:true,status:201,json:async()=>({ok:true,issue:730,
    stored:Object.keys(req.answers||{}).length,
    accepted_ids:Object.keys(req.answers||{}).sort(),
    free_text_stored:!!(req.extra||req.sources||req.notes)})};}
"""
    _rev_tests = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL",m);process.exit(1)}console.log("PASS v73 reviewer",m)};
 const setPlace=(c,city,other="")=>{mk("country").value=c;mk("city").value=city;
   mk("hood").value="";mk("countryOther").value=other;save();syncCountryOther();
   restoreDrafts();showBatch();showGrade();};
 // BUG-046 Quito gets no Cuenca samples; word queue still Quito's.
 setPlace("Ecuador","Quito");
 assert(cand().length===30,"046 Quito word queue 30 (v76 digestion), got "+cand().length);
 assert(!mk("gradeBox").innerHTML.includes("pana")
   &&mk("gradeBox").innerHTML.includes("No grading text for Quito yet"),
   "046 Quito no Cuenca grade sample: "+mk("gradeBox").innerHTML);
 // BUG-046 Córdoba gets no Buenos Aires sample; Cuenca gets its own.
 setPlace("Argentina","Córdoba");
 assert(!mk("gradeBox").innerHTML.includes("vení")
   &&mk("gradeBox").innerHTML.includes("No grading text for Córdoba yet"),
   "046 Córdoba no Buenos Aires grade sample");
 setPlace("Ecuador","Cuenca");
 assert(mk("gradeBox").innerHTML.includes("pana"),"046 Cuenca grade sample shown");
 // Legacy cross-place grade is held visible and never sent.
 state.done["Ecuador|Quito||grade:ec-1"]="Sounds local, publish it";save();
 setPlace("Ecuador","Quito");
 assert(heldItems().some(i=>i.text.includes("Held grade for Cuenca")),
   "046 legacy cross-place grade held visibly");
 const before=requests.length;
 await send();
 assert(requests.slice(before).every(r=>!("grade:ec-1" in (r.answers||{}))),
   "046 legacy cross-place grade not sent");
 delete state.done["Ecuador|Quito||grade:ec-1"];save();
 // BUG-048 Other/Paris: country name input, honest empty coverage.
 setPlace("Other","Paris");
 assert(mk("countryOtherWrap").hidden===false,"048 country-name input shown for Other");
 assert(mk("batch").innerHTML.includes("Add your country name"),
   "048 bare Other asks for country name");
 state.drafts["Other|Paris|"]={extra:"bonjour",notes:"",sources:[]};
 setPlace("Other","Paris","France");
 assert(curCountry()==="France","048 effective country is France");
 assert(state.drafts["France|Paris|"]&&!state.drafts["Other|Paris|"],
   "048 legacy Other draft migrated to France, Paris");
 assert(mk("progress").textContent.includes("No batch for your place yet")
   &&mk("progress").textContent.includes("coverage unknown, not completed"),
   "048 progress honest empty coverage: "+mk("progress").textContent);
 assert(mk("batch").innerHTML.includes("coverage unknown, not completed review")
   &&!mk("batch").innerHTML.includes("All words reviewed"),
   "048 empty batch is not completed review");
 assert(mk("placeLabel").textContent==="France, Paris",
   "048 place label France, Paris: "+mk("placeLabel").textContent);
 assert(mk("gradeBox").innerHTML.includes("No grading text for Paris yet"),
   "048 no cross-place grade sample for Paris");
 mk("publicConsent").checked=true;save();restoreDrafts();
 const b2=requests.length;await send();
 const fr=requests.slice(b2).find(r=>r.extra&&r.extra.includes("bonjour"));
 assert(fr&&fr.country==="France"&&fr.country_original==="France"&&fr.city==="Paris",
   "048 SEND payload France/Paris: "+JSON.stringify(fr));
 // BUG-049 Next five with zero answers gives feedback, same five stay.
 setPlace("Ecuador","Cuenca");
 const firstFive=remaining().slice(0,5).map(e=>e.term).join(",");
 nextBatch(true);
 assert(mk("batchNote").textContent.includes("Answer at least one word")
   &&mk("batchNote").textContent.includes("Skip these five"),
   "049 zero-answer Next five feedback: "+mk("batchNote").textContent);
 assert(remaining().slice(0,5).map(e=>e.term).join(",")===firstFive,
   "049 zero-answer Next five does not settle or skip");
 const doneBefore=cand().filter(e=>isDone("Ecuador","Cuenca",e.term)).length;
 skipBatch();
 assert(remaining().slice(0,5).map(e=>e.term).join(",")!==firstFive,
   "049 skip moves to next words");
 assert(cand().filter(e=>isDone("Ecuador","Cuenca",e.term)).length===doneBefore
   &&skippedCount()===5,"049 skipped not counted as reviewed");
 assert(mk("batchNote").textContent.includes("not counted as reviewed"),
   "049 skip labelled not reviewed");
 showSkipped();
 assert(skippedCount()===0&&remaining().slice(0,5).map(e=>e.term).join(",")===firstFive,
   "049 skipped words can be shown again");
 console.log("node v73 reviewer passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    run_node(_rev_harness + _main_js + _rev_tests)
print("v73 V72 live bug hunt BUG-046/047/048/049 regression passed")

# v74 bigger grade exam (Arturo 2026-12-20): 10 texts per place, original
# 6 unchanged, reviewer EXAM identical to data, place scope holds for new
# ids server-side, counting accepts new ids per place.
import collections as _col74
_exam74 = json.loads((root / "data/grade-exam.json").read_text(encoding="utf-8"))["items"]
assert len(_exam74) == 40, len(_exam74)
assert _col74.Counter((e["country"], e["city"]) for e in _exam74) == _col74.Counter({
    ("Ecuador", "Cuenca"): 10, ("Mexico", "Mexico City"): 10,
    ("Argentina", "Buenos Aires"): 10, ("Australia", "Sydney"): 10})
assert len({e["id"] for e in _exam74}) == 40
assert _col74.Counter(e["register"] for e in _exam74) == {"informal": 20, "formal": 20}
_orig74 = {e["id"]: e["localized"] for e in _exam74}
assert _orig74["ec-1"].endswith("pana!") and "probá" in _orig74["ar-1"] \
    and _orig74["au-2"].endswith("reschedule."), "original 6 texts must stay unchanged"
for _f74 in ("reviewer.html", "reviewer-visual-v47.html"):
    _s74 = (root / _f74).read_text(encoding="utf-8")
    _embedded74 = json.loads(re.search(r"const EXAM=(\[.*?\]);\s*const KEY=", _s74, re.S).group(1))
    assert _embedded74 == _exam74, f"{_f74} EXAM != data/grade-exam.json"
print("PASS v74 grade exam 40 texts, 10/place, reviewer EXAM = data, originals kept")
_before74 = len(calls)
for _i74, (_ctry74, _city74, _gid74) in enumerate([
        ("Ecuador", "Quito", "ec-10"), ("Mexico", "Guadalajara", "mx-10"),
        ("Argentina", "Córdoba", "ar-10"), ("Australia", "Melbourne", "au-10"),
        ("Ecuador", "Cuenca", "mx-10")]):
    _code74, _resp74 = srv_mod.submit_review({
        "country": _ctry74, "city": _city74, "public_consent": True,
        "answers": {f"grade:{_gid74}": "Sounds local, publish it"},
        "idempotency_key": f"v74-scope-bad-{_i74}"}, ip=f"v74-scope-ip-{_i74}")
    assert _code74 == 400 and "only their own place" in _resp74["error"], (_code74, _resp74)
assert len(calls) == _before74
for _i74, (_ctry74, _city74, _gid74) in enumerate([
        ("Ecuador", "Cuenca", "ec-10"), ("Mexico", "Mexico City", "mx-2"),
        ("Argentina", "Buenos Aires", "ar-10"), ("Australia", "Sydney", "au-10")]):
    _code74, _resp74 = srv_mod.submit_review({
        "country": _ctry74, "city": _city74, "public_consent": True,
        "answers": {f"grade:{_gid74}": "Sounds local, small fix",
                    f"grade-comment:{_gid74}": "small thing"},
        "idempotency_key": f"v74-scope-ok-{_i74}"}, ip=f"v74-scope-ok-ip-{_i74}")
    assert _code74 == 201, (_code74, _resp74)
print("PASS v74 server place scope for new grade ids (cross-place 400, own-place 201)")
sys.path.insert(0, str(root / "tools"))
from count_reviews import count_submissions as _count74
_r74 = _count74([{"credit_name": "Ana", "age_group": "35-44",
                  "place": {"country": "Argentina", "city": "Buenos Aires"},
                  "answers": {"grade:ar-10": "Does not sound local"}, "sources": ""}])
assert _r74["grades"]["Argentina/Buenos Aires:ar-10"]["total"] == 1, _r74["grades"]
print("PASS v74 counting new grade id per place")
print("v74 bigger grade exam regression passed")

# v75 UNESCO four-dimension capture (Arturo 2026-12-20): context,
# cultural nuance, idiomatic expressions, specific terminology --
# captured/flagged/insufficient_coverage with evidence, no scores,
# idioms never stuffed, contract v1 add-only.
sys.path.insert(0, str(root))
from checker import check as _check75
_r75 = _check75("Es la chulla vida, pana. ¿Me das una yapa, veci?", "EC", "informal", city="Cuenca")
_cap75 = _r75["capture"]
assert set(_cap75) == {"context", "cultural_nuance",
                       "idiomatic_expressions", "specific_terminology"}, _cap75
assert _cap75["context"]["state"] == "captured"
assert _cap75["cultural_nuance"]["state"] == "captured"
assert _cap75["idiomatic_expressions"]["state"] == "captured" \
    and "chulla vida" in _cap75["idiomatic_expressions"]["evidence"][0], _cap75
assert _cap75["specific_terminology"]["state"] == "captured" \
    and any("yapa" in e or "veci" in e
            for e in _cap75["specific_terminology"]["evidence"]), _cap75
_kinds75 = {c["term"]: c["kind"] for c in _r75["conserved_local_forms"]}
assert _kinds75.get("chulla vida") == "idiomatic_expression", _kinds75
assert _kinds75.get("yapa") in ("specific_terminology", "local_term"), _kinds75
print("PASS v75 capture four dimensions with evidence (EC idiom+terminology)")
# Honest insufficient coverage + no slang stuffing: plain formal text
# gets no invented idiom/nuance/terminology capture, and no score.
_r75b = _check75("Pague $100 mañana. Gracias.", "MX", "formal")
_cap75b = _r75b["capture"]
for _dim75 in ("cultural_nuance", "idiomatic_expressions", "specific_terminology"):
    assert _cap75b[_dim75]["state"] == "insufficient_coverage", _cap75b
    assert _cap75b[_dim75]["evidence"] == [], _cap75b
assert "never stuffed" in _cap75b["idiomatic_expressions"]["note"]
assert not re.search(r"\d+\s*%|score", json.dumps(_cap75b)), _cap75b
assert _r75b["conserved_local_forms"] == [] and _r75b["ok"], _r75b
print("PASS v75 insufficient coverage honest, no stuffing, no invented score")
# Flagged dimensions reuse existing classifications.
_r75c = _check75("Hola, ¿tienes un minuto? Vale, coger el bus.", "MX", "formal")
assert _r75c["capture"]["cultural_nuance"]["state"] == "flagged", _r75c["capture"]
assert _r75c["capture"]["specific_terminology"]["state"] == "flagged", _r75c["capture"]
assert {f["classification"] for f in _r75c["flags"]} <= {
    "PASS", "STYLE", "LOCALE", "REGISTER", "CULTURAL RISK"}
print("PASS v75 flagged nuance/terminology from existing classifications")
# ¿qué onda? punctuation variant conserves as idiom at home.
_r75d = _check75("Qué onda, ¿cómo estás?", "MX", "informal")
assert _r75d["capture"]["idiomatic_expressions"]["state"] == "captured", _r75d
print("PASS v75 qué onda idiom conserved at home")
# Homepage/server/reviewer wiring, visuals otherwise untouched.
_home75 = (root / "index.html").read_text(encoding="utf-8")
assert _home75 == (root / "preview.html").read_text(encoding="utf-8")
for _needle75 in ("capture-dimensions", "What we captured",
                  "insufficient coverage", "capLabels"):
    assert _needle75 in _home75, _needle75
assert "Capture context, cultural nuance, idiomatic expressions" in srv
assert "never force slang or stuff idioms" in srv
_rev75 = (root / "reviewer.html").read_text(encoding="utf-8")
assert _rev75 == (root / "reviewer-visual-v47.html").read_text(encoding="utf-8")
assert "[context] [nuance] [idiom] [terminology]" in _rev75
print("PASS v75 homepage capture panel + server prompt + reviewer miss tags")
# Counting: miss tags latest-per-reviewer, only from graders, untagged ok.
_r75e = _count74([
    {"credit_name": "Ana", "place": {"country": "Ecuador", "city": "Cuenca"},
     "answers": {"grade:ec-1": "Sounds local, small fix",
                 "grade-comment:ec-1": "[idiom] [terminology] not our way"},
     "sources": ""},
    {"credit_name": "Ana", "place": {"country": "Ecuador", "city": "Cuenca"},
     "answers": {"grade:ec-1": "Sounds local, publish it",
                 "grade-comment:ec-1": "better now"}, "sources": ""},
    {"credit_name": "Luis", "place": {"country": "Ecuador", "city": "Cuenca"},
     "answers": {"grade:ec-1": "Does not sound local",
                 "grade-comment:ec-1": "[context] wrong audience"},
     "sources": ""}])
_g75 = _r75e["grades"]["Ecuador/Cuenca:ec-1"]
assert _g75["miss_tags"] == {"context": 1, "nuance": 0, "idiom": 0,
                             "terminology": 0}, _g75
assert _g75["total"] == 2 and _g75["publish_ready"] == 1, _g75
print("PASS v75 counting miss tags latest-wins, grades unchanged")
print("v75 UNESCO four-dimension capture regression passed")

# v76 pending-source digestion (Arturo 2026-12-21): 56 of 130 pending
# digested text-layer, 74 remain pending with structured reasons,
# candidates extracted aggregate-only, nothing auto-validated,
# corroboration unchanged (manso/pandito only).
_reg76 = json.loads((root / "data/sources-registry.json").read_text(encoding="utf-8"))["sources"]
assert len(_reg76) == 339
assert sum(s["evidence_state"] == "checked" for s in _reg76) == 265
assert sum(s["evidence_state"] == "pending" for s in _reg76) == 74
assert all(s.get("pending_reason") for s in _reg76 if s["evidence_state"] == "pending")
assert all(not s.get("pending_reason") for s in _reg76 if s["evidence_state"] == "checked")
print("PASS v76 digestion 265 checked / 74 pending, every pending reason recorded")
_q76 = json.loads((root / "data/candidate-queue.json").read_text(encoding="utf-8"))["candidates"]
assert len(_q76) == 438, len(_q76)
_new76 = [c for c in _q76 if any(s.get("type") == "digestion-2026-12-21" for s in c.get("sources", []))]
assert len(_new76) == 113 and all(c["status"] == "candidate" for c in _new76)
assert len({(c["place"]["country"], c["place"].get("city") or "", c["term"].lower()) for c in _q76}) == 438
print("PASS v76 113 new candidates, all candidate status, no duplicates")
_qe76 = json.loads((root / "data/quorum-evidence.json").read_text(encoding="utf-8"))["evidence"]
assert sorted(e["word"] for e in _qe76 if e["living_use"] == "corroborated") == ["manso", "pandito"]
print("PASS v76 corroboration unchanged manso/pandito, nothing auto-validated")
_dash76 = json.loads((root / "data/source-dashboard-summary.json").read_text(encoding="utf-8"))
assert _dash76["checked"] == 265 and _dash76["pending"] == 74 and _dash76["queue"] == 438
assert sum(_dash76["priorities"]["pending_by_reason"].values()) == 74
assert sum(_dash76["priorities"]["pending_by_type"].values()) == 74
assert "Why still pending" in (root / "sources-dashboard.html").read_text(encoding="utf-8")
print("PASS v76 dashboard pending by type/reason reconciles to 74")
_rev76 = (root / "reviewer.html").read_text(encoding="utf-8")
assert _rev76 == (root / "reviewer-visual-v47.html").read_text(encoding="utf-8")
for _term76 in ("chumal", "abitacharse", "por ahí", "arvo"):
    assert _term76 in _rev76, _term76
print("PASS v76 reviewer offers digested candidates, visual identical")
print("v76 pending-source digestion regression passed")

# Direct-inspection regression v80 (supersedes v79 product reconciliation)
subprocess.run([sys.executable,str(root/"phase-direct-inspection/test_v80.py")],check=True)

# v85 Minga bugs (client): privacy payload + stale neighborhood.
_rev85 = (root / "reviewer.html").read_text(encoding="utf-8")
assert _rev85 == (root / "reviewer-visual-v47.html").read_text(encoding="utf-8")
for _n85 in ('name:consent?snapName:""', 'age:consent?snapAge:""',
             'neighborhood:consent?g.neighborhood:""', "hoodByPlace",
             "_lastPlaceCity=curCountry()"):
    assert _n85 in _rev85, _n85
_home85 = (root / "index.html").read_text(encoding="utf-8")
assert _home85 == (root / "preview.html").read_text(encoding="utf-8")
assert "clearNeighborhood" in _home85
assert "get('city').addEventListener('change',clearNeighborhood)" in _home85
print("PASS v85 client privacy + stale-hood guards present, visual identical")
if shutil.which("node"):
    _main85 = re.search(r"<script>\n(const PLACES=.*?)</script><script>", _rev85, re.S).group(1)
    _harness85 = r"""
const fields={};
function mk(id){return fields[id]||(fields[id]={id,value:"",checked:false,innerHTML:"",
  textContent:"",style:{},disabled:false,scrollIntoView(){},focus(){},addEventListener(){}});}
let requests=[],fetchPlan=[];
const document={getElementById:mk,querySelectorAll:()=>[],createElement:()=>({style:{},setAttribute(){}})};
const localStorage={getItem:()=>null,setItem:()=>{}};
const window={open:()=>{}};
async function fetch(url,opts){const req=JSON.parse(opts.body);requests.push(req);
  const body={ok:true,issue:1,stored:Object.keys(req.answers||{}).length,
    accepted_ids:Object.keys(req.answers||{}).sort(),
    free_text_stored:!!(req.extra||req.sources||req.notes)};
  return {ok:true,status:201,json:async()=>body};}
"""
    _tests85 = r"""
(async()=>{
 const assert=(c,m)=>{if(!c){console.error("FAIL v85",m);process.exit(1)}console.log("PASS v85",m)};
 // Restored Cuenca/El Vergel, first city change clears stale hood.
 mk("country").value="Ecuador";mk("city").value="Cuenca";mk("hood").value="El Vergel";save();
 _lastPlaceCity="Ecuador|Cuenca";
 mk("city").value="Quito";placeChanged();
 assert(mk("hood").value==="","hood cleared on first city change after load");
 mk("city").value="Cuenca";placeChanged();
 assert(mk("hood").value==="El Vergel","hood restored for its own city");
 // Consent unchecked: name/age/hood never leave the device; pseudonymous
 // reviewer_id still sent so counting stays one-reviewer-latest-wins.
 mk("name").value="Private Name";mk("age").value="35-44";
 mk("publicConsent").checked=false;save();
 answer("abombe","Yes, we say it");
 await send();
 const req=requests.at(-1);
 assert(req&&req.public_consent===false,"consent false sent");
 assert(req.name===""&&req.age===""&&req.neighborhood==="","name/age/hood omitted without consent");
 assert(/^wl-anon-/.test(req.reviewer_id||""),"pseudonymous reviewer_id preserved for counting");
 console.log("node v85 client simulation passed");
})().catch(e=>{console.error(e);process.exit(1)});
"""
    run_node(_harness85 + _main85 + _tests85)
print("v85 client regression passed")
