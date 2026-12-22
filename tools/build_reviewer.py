# Approved visual source of truth: reviewer-visual-v47.html (ChatGPT V47, Arturo approved).
# Presentation separate from functionality; do not overwrite with generated markup.
import shutil, pathlib as _pl
_src=_pl.Path(__file__).resolve().parent.parent/"reviewer-visual-v47.html"
if _src.exists():
    shutil.copy(_src, _src.parent/"reviewer.html")
    print("reviewer.html from approved visual reviewer-visual-v47.html")
    raise SystemExit(0)
raise SystemExit("approved reviewer visual missing; legacy fallback disabled (consent/city-scope unsafe)")
#!/usr/bin/env python3
"""Generate reviewer.html — Become a Reviewer, own page/tab."""
import json, os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load(name):
    return json.load(open(os.path.join(ROOT,"data",name),encoding="utf-8"))
import json as _j
exam=_j.load(open(os.path.join(ROOT,"data","grade-exam.json"),encoding="utf-8"))["items"]
cand={"Ecuador":[e for e in load("cuenca-morlaco-candidates.json")["entries"] if e["status"]=="candidate"],
      "Mexico":[{"term":e["term"],"meaning":e["meaning"],"example":e["example"]} for e in load("mexico-seed.json") if e["classification_if_mismatched"]!="CULTURAL RISK"],
      "Argentina":[{"term":e["term"],"meaning":e["meaning"],"example":e["example"]} for e in load("argentina-seed.json") if e["classification_if_mismatched"]!="CULTURAL RISK"],
      "Australia":[{"term":e["term"],"meaning":e["meaning"],"example":e["example"]} for e in load("australia-seed.json") if e["classification_if_mismatched"]!="CULTURAL RISK"]}
html=r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Become a Reviewer — Write Local</title>
<style>
:root{--ink:#172b25;--paper:#f7f5ef;--accent:#176b58;--card:#fff;--muted:#5c6b62;--line:#dcddd5}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,sans-serif;background:var(--paper);color:var(--ink)}
main{max-width:1150px;margin:0 auto;padding:0 28px 64px}h1{font-size:36px;margin:0}
.sub{color:var(--muted)}label{display:block;font-weight:bold;margin:16px 0 6px}
input,textarea,select{width:100%;padding:12px;font-size:17px;border:1px solid #c9c2b4;border-radius:10px;background:var(--card);font-family:inherit}
.row{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px}@media(max-width:540px){.row{grid-template-columns:1fr}}
button{margin-top:18px;width:100%;padding:15px;font-size:18px;font-weight:bold;color:#fff;background:var(--accent);border:0;border-radius:10px;cursor:pointer}
button.ghost{background:#fff;color:var(--accent);border:2px solid var(--accent)}
.word{background:var(--card);border-left:6px solid #2e9e6b;border-radius:10px;padding:14px 16px;margin:12px 0}
.word label{display:flex;align-items:center;gap:10px;font-weight:500;margin:0;padding:12px;background:#fff;border:1px solid var(--line);border-radius:8px;white-space:normal;cursor:pointer}.word label:has(input:checked){border-color:var(--accent);background:#eaf3ee}
.word input[type=radio]{width:auto;padding:0;margin:0}
.opts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:16px}
.review-hero{display:grid;grid-template-columns:2fr 1fr;align-items:center;gap:40px;padding:56px 0 40px;border-bottom:1px solid var(--line)}
.review-hero h1{font-size:clamp(36px,5vw,64px);line-height:1.04;letter-spacing:-.055em;margin:14px 0 20px}.review-hero em{color:var(--accent);font-style:normal}
.review-layout{display:grid;grid-template-columns:230px minmax(0,1fr);align-items:start;gap:32px;padding-top:32px}
.review-sidebar{position:sticky;top:24px}.review-sidebar a{display:block;padding:10px 0;color:var(--ink);text-decoration:none;font-size:14px}
.review-sidebar a:hover{color:var(--accent);text-decoration:underline}
.review-flow{display:grid;gap:24px;min-width:0}
.review-section{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:28px;scroll-margin-top:24px}
.review-section h2{font-size:28px;line-height:1.2;letter-spacing:-.035em;margin:8px 0 12px}
.academic-section{background:var(--ink);color:#fff;border-radius:16px;padding:32px;margin-top:32px}.academic-section .sub{color:#d6e0d9}
.eyebrow{color:var(--accent);font-size:11px;font-weight:700;letter-spacing:.14em;text-transform:uppercase}
@media(max-width:760px){main{padding:0 16px 40px}.review-hero,.review-layout,.opts{grid-template-columns:1fr}.review-sidebar{position:static}.review-hero{padding-top:32px;gap:16px}.review-section{padding:20px}.academic-section{padding:20px}}

.progress{color:var(--accent);font-weight:bold}
</style></head><body><main>
<div class="review-hero"><div><div class="eyebrow">Write Local / Community</div><h1>Nobody knows your home <em>like you do.</em></h1><p class="sub">Give your community a voice. You know how people really speak where you live. Reviewers judge only their own place, and get credit by name if they want it.</p></div><svg viewBox="0 0 330 225" role="img" aria-label="Decorative abstract neighborhood map"><g fill="none" stroke="#cbd5cd"><path d="M0 29L130 45 330 15M0 120L185 112 330 96M31 0L28 225M184 0L185 112 190 225"/><circle cx="185" cy="112" r="19" fill="#176b58" fill-opacity=".09" stroke="#176b58"/><circle cx="185" cy="112" r="6" fill="#176b58"/></g></svg></div>
<div class="review-layout"><nav class="review-sidebar"><a href="#s1">01 Your community</a><a href="#s2">02 Test our language</a><a href="#s3">03 Validate our knowledge</a><a href="#s4">04 Teach us something new</a><a href="#s5">05 Share your sources</a><a href="#academic">Academic contributions</a></nav><div class="review-flow">
<section class="review-section" id="s1"><div class="eyebrow">01</div><h2 style="margin:6px 0 4px;font-size:28px;letter-spacing:-.8px">Your community</h2><p class="sub">Where you live and who you are — reviewers judge only their own place.</p><div class="row">
<div><label>Country</label><select id="country" onchange="save();showBatch();showGrade()"><option>Ecuador</option><option>Mexico</option><option>Argentina</option><option>Australia</option><option>Other</option></select></div>
<div><label>City</label><input id="city" placeholder="Cuenca"></div>
<div><label>Neighborhood (optional)</label><input id="hood" placeholder="Centro"></div>
</div>
<div class="row" style="grid-template-columns:1fr 1fr">
<div><label>Age group</label><select id="age"><option value="">Prefer not to say</option><option>Under 18</option><option>18-24</option><option>25-34</option><option>35-44</option><option>45-54</option><option>55-64</option><option>65+</option></select></div>
<div><label>Your name for credit (optional)</label>
<input id="name" placeholder="How should we credit you?"></div></div>
</section><section class="review-section" id="s2"><div class="eyebrow">02</div><h2 style="margin:6px 0 4px;font-size:28px;letter-spacing:-.8px">Test our language</h2><p class="sub">Grade this text. Our tool localized this for your place — does it sound like home? Would you publish it?</p>
<div id="gradeBox"></div>
</section><section class="review-section" id="s3"><div class="eyebrow">03</div><h2 style="margin:6px 0 4px;font-size:28px;letter-spacing:-.8px">Validate our knowledge</h2><p class="sub">Confirm words from your place.</p>
<p>Words for <b id="placeLabel">Ecuador</b>. Do people still say these? <span class="progress" id="progress"></span></p>
<div id="batch"></div>
<button class="ghost" onclick="nextBatch()">Next five</button>
</section><section class="review-section" id="s4"><div class="eyebrow">04</div><h2 style="margin:6px 0 4px;font-size:28px;letter-spacing:-.8px">Teach us something new</h2><p class="sub">Words or phrases people use there, and what they mean.</p><label>New words / phrases</label>
<p class="sub">Any word or phrase you have not seen above — the ones only locals know.</p>
<textarea id="extra" rows="3" placeholder="word — what it means, example if you can"></textarea>
</section><section class="review-section" id="s5"><div class="eyebrow">05</div><h2 style="margin:6px 0 4px;font-size:28px;letter-spacing:-.8px">Share your sources</h2><p class="sub">Do you know any sources or videos we would benefit from?</p><label>Source / video links</label>
<p class="sub">Reels, TikTok, Facebook, radio, dictionaries — paste links here.</p>
<div id="sourceList"><input class="sourceLink" placeholder="https://..." style="margin-bottom:8px"></div>
<button class="ghost" type="button" onclick="addSource()" style="width:auto;padding:8px 18px;font-size:20px;margin-top:4px">+ Add another link</button>
</section><section class="academic-section" id="academic"><div style="font-size:11px;letter-spacing:2px;font-weight:700;color:#176b58;text-transform:uppercase">Universities &amp; institutions</div><h3 style="margin:6px 0">Academic and institutional contributions</h3><p class="sub">Papers, dictionaries, linguistic studies, datasets: paste the link above in Share your sources, with institution name in Teach us something new. Submissions are evidence to cross-reference — never auto-validated. PDF upload is planned, not live yet.</p></section>
<input id="website" style="display:none" tabindex="-1" autocomplete="off">
<button id="sendBtn" onclick="send()">SEND MY ANSWERS</button>
<p class="sub">No account needed. Your answers are stored as evidence for your place — nothing is approved automatically, and you get credit by name if you gave one.</p>
<div id="note" style="display:none;margin-top:20px;padding:22px;border-radius:12px;background:#e3f2ec;border:2px solid var(--accent);font-size:22px;font-weight:bold;text-align:center"></div>
</div></div></main><script>
const PLACES=__CAND__;const EXAM=__EXAM__;
const KEY="write-local-reviewer";
let state=JSON.parse(localStorage.getItem(KEY)||"{}");
state.done=state.done||{}; state.answers=state.answers||{}; state.sent=state.sent||{};
// migrate old unprefixed keys (pre per-country) to Ecuador
for(const k of Object.keys(state.done)) if(!k.includes(":")) state.done["Ecuador:"+k]=state.done[k];
for(const k of Object.keys(state.sent)) if(!k.includes(":")) state.sent["Ecuador:"+k]=true;
for(const id of ["country","city","hood","name","age"]) document.getElementById(id).value=state[id]||(id==="country"?"Ecuador":"");
if(!document.getElementById("country").value) document.getElementById("country").value="Ecuador";
function save(){for(const id of ["country","city","hood","name","age"])state[id]=document.getElementById(id).value;localStorage.setItem(KEY,JSON.stringify(state));}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));}
function showGrade(){const c=document.getElementById("country").value;
 const all=EXAM.filter(e=>e.country===c);
 const items=all.filter(e=>!state.done[c+":grade:"+e.id]);
 document.getElementById("gradeBox").innerHTML=items.length?items.map(e=>
  '<div class="word"><i>'+esc(e.source)+'</i><br><b>'+esc(e.localized)+'</b><br><span class="sub">'+esc(e.city)+' · '+esc(e.register)+'</span><div class="opts">'+
  ["Sounds local, publish it","Sounds local, small fix","Does not sound local","Offensive / risky"].map(a=>
   '<label><input type="radio" name="g-'+e.id+'" value="'+a+'" onchange="answer(\'grade:'+e.id+'\',this.value);document.getElementById(\'gc-'+e.id+'\').style.display=\'block\'"> '+a+'</label>').join("")+
  '</div><div id="gc-'+e.id+'" style="display:none;margin-top:10px"><textarea rows="2" placeholder="Your fix or comment (optional) — e.g. what would you change, or why is it risky?" onchange="answer(\'grade-comment:'+e.id+'\',this.value)"></textarea></div></div>').join("")
  :(all.length?"<p class=\"sub\">All texts graded for your place. Thank you — we never show you the same text twice.</p>":"<p class=\"sub\">No grading text for your place yet.</p>");}
function cand(){return PLACES[document.getElementById("country").value]||[];}
function remaining(){return cand().filter(e=>!state.done[document.getElementById("country").value+":"+e.term]);}
function showBatch(){
  const left=remaining(), b=left.slice(0,5);
  const c=document.getElementById("country").value;document.getElementById("placeLabel").textContent=c;
  const doneN=cand().filter(e=>state.done[c+":"+e.term]).length;
  document.getElementById("progress").textContent=cand().length?doneN+" of "+cand().length+" reviewed — we never show you the same word twice.":"No batch for your place yet — add your words and sources below, you start this place.";
  document.getElementById("batch").innerHTML=b.length?b.map(e=>
   '<div class="word"><b>'+esc(e.term)+'</b> — '+esc(e.meaning)+'<br><i>'+esc(e.example)+'</i><br>'+
   '<div class="opts">'+["Yes, we say it","No","Old people","Young people","Offensive"].map(a=>
    '<label><input type="radio" name="r-'+esc(e.term)+'" value="'+a+'" onchange="answer(\''+esc(e.term)+'\',this.value)"> '+a+'</label>').join("")+'</div>').join("")
   :"<p>All words reviewed. Thank you — you built this place.</p>";
}
function addSource(){const i=document.createElement("input");i.className="sourceLink";i.placeholder="https://...";i.style.marginBottom="8px";document.getElementById("sourceList").appendChild(i);i.focus();}
function sourceText(){return [...document.querySelectorAll(".sourceLink")].map(i=>i.value.trim()).filter(Boolean).join("\n");}
function answer(term,val){state.answers[document.getElementById("country").value+":"+term]=val;save();}
function nextBatch(){
  for(const t in state.answers) state.done[t]=state.answers[t];
  save();showBatch();showGrade();
}
function showNote(msg){const note=document.getElementById("note");note.style.display="block";note.textContent=msg;}
async function send(){
  save();
  const note=document.getElementById("note"), btn=document.getElementById("sendBtn");
  const place=[state.country,state.city,state.hood].filter(Boolean).join(", ");
  if(!state.country||!state.city){showNote("Add your country and city first — your answers are saved here.");return;}
  nextBatch();
  const fresh=Object.entries(state.done).filter(([t])=>!state.sent[t]);
  const extra=document.getElementById("extra").value, sources=sourceText();
  if(!fresh.length&&!extra.trim()&&!sources.trim()){showNote("Answer at least one word or grade one text first — then SEND.");return;}
  btn.disabled=true;btn.textContent="Sending… (first send can take up to a minute while the server wakes)";
  try{
    const r=await fetch("https://write-local.onrender.com/reviewer",{method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({country:state.country,city:state.city,neighborhood:state.hood,
        name:state.name,age:state.age,answers:Object.fromEntries(fresh.map(([t,a])=>[t.split(":").slice(1).join(":"),a])),extra:extra,sources:sources,
        website:document.getElementById("website").value})});
    const data=await r.json().catch(()=>({}));
    if(r.ok){
      // Mark sent ONLY after the server confirms storage — never before.
      fresh.forEach(([t])=>state.sent[t]=true);save();
      document.getElementById("extra").value="";document.querySelectorAll(".sourceLink").forEach(i=>i.value="");
      showNote("✓ Thank you! "+fresh.length+" answer(s) stored for "+place+". You built this place.");showBatch();showGrade();note.scrollIntoView({behavior:"smooth"});
      btn.textContent="SEND MY ANSWERS";btn.disabled=false;return;
    }
    throw new Error(data.error||("server "+r.status));
  }catch(e){
    // Fallback: GitHub page, answers NOT marked sent, so nothing is lost
    // if that tab is closed. Worst case a duplicate, never a loss.
    const lines=fresh.map(([t,a])=>t+": "+a).join("\n");
    const body="Place: "+place+"\nReviewer credit name: "+(state.name||"(anonymous)")+
     "\n\nWord answers:\n"+(lines||"(none yet)")+
     "\n\nNew words/phrases:\n"+extra+"\n\nSources/videos:\n"+sources;
    showNote("Direct send is not ready yet, so GitHub opened with your answers filled in — press the green Submit button there to finish. Your answers stay saved here until then.");
    btn.textContent="SEND MY ANSWERS";btn.disabled=false;
    window.open("https://github.com/arturouxd/write-local/issues/new?title="+encodeURIComponent("Word review: "+place)+"&body="+encodeURIComponent(body),"_blank");
  }
}
showBatch();showGrade();
</script></body></html>"""
out=html.replace("__CAND__",json.dumps(cand,ensure_ascii=False)).replace("__EXAM__",json.dumps(exam,ensure_ascii=False))
open(os.path.join(ROOT,"reviewer.html"),"w",encoding="utf-8").write(out)
print("reviewer.html",{k:len(v) for k,v in cand.items()},len(out),"bytes")
