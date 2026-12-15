#!/usr/bin/env python3
"""Generate reviewer.html — Become a Reviewer, own page/tab."""
import json, os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cand=json.load(open(os.path.join(ROOT,"data","cuenca-morlaco-candidates.json"),encoding="utf-8"))["entries"]
cand=[e for e in cand if e["status"]=="candidate"]
html=r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Become a Reviewer — Write Local</title>
<style>
:root{--ink:#1c2321;--paper:#faf7f2;--accent:#0e6e5c;--card:#fff;--muted:#5c6660}
*{box-sizing:border-box}body{margin:0;font-family:Georgia,serif;background:var(--paper);color:var(--ink)}
main{max-width:720px;margin:0 auto;padding:32px 20px 48px}h1{font-size:36px;margin:0}
.sub{color:var(--muted)}label{display:block;font-weight:bold;margin:16px 0 6px}
input,textarea{width:100%;padding:12px;font-size:17px;border:1px solid #c9c2b4;border-radius:10px;background:var(--card);font-family:inherit}
.row{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px}@media(max-width:540px){.row{grid-template-columns:1fr}}
button{margin-top:18px;width:100%;padding:15px;font-size:18px;font-weight:bold;color:#fff;background:var(--accent);border:0;border-radius:10px;cursor:pointer}
button.ghost{background:#fff;color:var(--accent);border:2px solid var(--accent)}
.word{background:var(--card);border-left:6px solid #2e9e6b;border-radius:10px;padding:14px 16px;margin:12px 0}
.word label{display:inline;font-weight:normal;margin-right:12px}
.progress{color:var(--accent);font-weight:bold}
</style></head><body><main>
<h1>Become a Reviewer</h1>
<p class="sub">You know how people really speak where you live. Help Write Local learn it.
Reviewers judge only their own place, and get credit by name if they want it.</p>
<div class="row">
<div><label>Country</label><input id="country" placeholder="Ecuador"></div>
<div><label>City</label><input id="city" placeholder="Cuenca"></div>
<div><label>Neighborhood</label><input id="hood" placeholder="Centro"></div>
</div>
<label>Your name for credit (optional)</label>
<input id="name" placeholder="How should we credit you?">
<h2>Confirm words from your place</h2>
<p>Do people still say these? <span class="progress" id="progress"></span></p>
<div id="batch"></div>
<button class="ghost" onclick="nextBatch()">Next five</button>
<label>Words or phrases people use there, and what they mean</label>
<p class="sub">Any word or phrase you have not seen above — the ones only locals know.</p>
<textarea id="extra" rows="3" placeholder="word — what it means, example if you can"></textarea>
<label>Do you know any sources or videos we would benefit from?</label>
<p class="sub">Reels, TikTok, Facebook, radio, dictionaries — paste links here.</p>
<textarea id="sources" rows="2" placeholder="https://..."></textarea>
<button onclick="send()">SEND MY ANSWERS</button>
<p id="note"></p>
</main><script>
const CAND=__CAND__;
const KEY="write-local-reviewer";
let state=JSON.parse(localStorage.getItem(KEY)||"{}");
state.done=state.done||{}; state.answers=state.answers||{};
for(const id of ["country","city","hood","name"]) document.getElementById(id).value=state[id]||"";
function save(){for(const id of ["country","city","hood","name"])state[id]=document.getElementById(id).value;localStorage.setItem(KEY,JSON.stringify(state));}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));}
function remaining(){return CAND.filter(e=>!state.done[e.term]);}
function showBatch(){
  const left=remaining(), b=left.slice(0,5);
  document.getElementById("progress").textContent=Object.keys(state.done).length+" of "+CAND.length+" reviewed — we never show you the same word twice.";
  document.getElementById("batch").innerHTML=b.length?b.map(e=>
   '<div class="word"><b>'+esc(e.term)+'</b> — '+esc(e.meaning)+'<br><i>'+esc(e.example)+'</i><br>'+
   ["Yes, we say it","No","Old people","Young people","Offensive"].map(a=>
    '<label><input type="radio" name="r-'+esc(e.term)+'" value="'+a+'" onchange="answer(\''+esc(e.term)+'\',this.value)"> '+a+'</label>').join("")+'</div>').join("")
   :"<p>All words reviewed. Thank you — you built this place.</p>";
}
function answer(term,val){state.answers[term]=val;save();}
function nextBatch(){
  for(const t in state.answers) state.done[t]=state.answers[t];
  save();showBatch();
}
function send(){
  save();nextBatch();
  const place=[state.country,state.city,state.hood].filter(Boolean).join(", ");
  if(!state.country||!state.city){document.getElementById("note").textContent="Add your country and city first.";return;}
  const lines=Object.entries(state.done).map(([t,a])=>t+": "+a).join("\n");
  const body="Place: "+place+"\nReviewer credit name: "+(state.name||"(anonymous)")+
   "\n\nWord answers:\n"+(lines||"(none yet)")+
   "\n\nNew words/phrases:\n"+document.getElementById("extra").value+
   "\n\nSources/videos:\n"+document.getElementById("sources").value;
  window.open("https://github.com/arturouxd/write-local/issues/new?title="+encodeURIComponent("Word review: "+place)+"&body="+encodeURIComponent(body),"_blank");
}
showBatch();
</script></body></html>"""
out=html.replace("__CAND__",json.dumps(cand,ensure_ascii=False))
open(os.path.join(ROOT,"reviewer.html"),"w",encoding="utf-8").write(out)
print("reviewer.html",len(cand),"candidates",len(out),"bytes")
