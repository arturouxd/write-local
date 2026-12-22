#!/usr/bin/env python3
"""Generate index.html (single-file web app) from country data JSON.
Data stays the source of truth; run after any data change:
  python3 tools/build_web.py
"""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = {"EC": ["ecuador-seed.json", "ecuador-candidates-local-media.json"],
         "MX": ["mexico-seed.json"], "AR": ["argentina-seed.json"]}
data = {}
for cc, names in FILES.items():
    entries = []
    for n in names:
        p = os.path.join(ROOT, "data", n)
        if os.path.exists(p):
            entries += [{"term": e["term"], "meaning": e["meaning"], "classification": e.get("classification_if_mismatched",""),
                         "place": e["place"], "status": e["status"]}
                        for e in json.load(open(p, encoding="utf-8"))]
    data[cc] = entries

# APPROVED DESIGN: design-prototype.html is visual source of truth (Arturo 2026-12-16).
# City is smallest required proof scope; neighborhood optional context only.
# index.html is generated from preview.html (prototype + real engine). Do not
# reintroduce simplified markup here; edit preview.html/design, keep engine wiring.
import shutil as _sh
_sh.copy(os.path.join(ROOT,"preview.html"), os.path.join(ROOT,"index.html"))
print("index.html from approved prototype preview.html")
raise SystemExit(0)
html = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Write Local — AI writing that sounds like home</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f7f5ef;color:#172b25;font:15px/1.55 system-ui,-apple-system,sans-serif}
main{max-width:1150px;margin:auto;padding:0 28px 48px}
header{border-bottom:1px solid #dcddd5;padding:20px 5vw;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:16px}
.logo{font-weight:800;font-size:28px;letter-spacing:-1.8px}nav a{color:#172b25;text-decoration:none;font-size:13px;margin-left:18px}
.hero{padding:54px 0 32px}.eyebrow{font-size:11px;letter-spacing:2px;font-weight:700;color:#176b58;text-transform:uppercase}
h1{font-size:clamp(42px,6.2vw,78px);line-height:.99;letter-spacing:-.065em;margin:14px 0 18px}h1 em{font-style:normal;color:#176b58}
.tag{font-size:18px;color:#5c6b62;max-width:560px}.sub{color:#5c6b62}
.workspace{background:#fff;border:1px solid #dcddd5;border-radius:16px;padding:26px;box-shadow:0 16px 55px #172b2509}
label{display:block;font-size:12px;font-weight:650;margin:16px 0 5px}
textarea,select{width:100%;padding:13px;border:1px solid #dcddd5;border-radius:9px;background:#faf9f6;font:inherit;color:#172b25}
.row{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px}@media(max-width:750px){.row{grid-template-columns:1fr}main{padding:0 16px 32px}}
button{margin-top:18px;width:100%;padding:14px 20px;font-weight:650;color:#fff;background:#176b58;border:0;border-radius:8px;cursor:pointer;font:inherit}
button:hover{background:#172b25}.examples{font-size:13px;color:#5c6b62}.examples a{color:#176b58;cursor:pointer;text-decoration:underline}
#result{margin-top:24px}.pass{background:#edf4ef;border:1px solid #176b58;padding:16px;border-radius:10px}
.flag,.cons{padding:13px 15px;border-radius:10px;margin:10px 0;background:#fff;border-left:6px solid #999}
.cons{border-color:#176b58}.STYLE{border-color:#d9a441}.LOCALE{border-color:#b65c3a}
.REGISTER{border-color:#c94f4f}.CULTURAL{border-color:#8e1f1f;background:#f7eee8}
.badge{font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase}
.trust{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;border-bottom:1px solid #dcddd5;padding:24px 0;font-size:13px}
@media(max-width:750px){.trust{grid-template-columns:1fr}}
details{border-top:1px solid #dcddd5;padding:14px 0}summary{cursor:pointer;font-weight:650}
footer{border-top:1px solid #dcddd5;padding:18px 5vw;color:#5c6b62;font-size:12px}
</style></head><body><header><span class="logo">write local.</span><nav><a href="#workspace">Write</a><a href="reviewer.html" target="_blank" rel="noopener">Contribute</a><a href="https://github.com/arturouxd/write-local" target="_blank" rel="noopener">Developers</a></nav></header>
<main><section class="hero"><div class="eyebrow">Language is global. Meaning is local.</div>
<h1>The right words.<br><em>For the right place.</em></h1>
<p class="tag">AI writing that sounds like home, not like a translation. Correct &ne; locally natural &ne; socially appropriate — we judge all three. Local forms are identity to conserve, not errors to fix.</p></section>
<div class="workspace" id="workspace">
<label for="msg">Write or paste any text — we will localize it</label>
<textarea id="msg" rows="4" placeholder="Write in English or Spanish...">Neighbor, come try our fresh bread today, friend!</textarea>
<div class="row">
<div><label for="country">Audience country</label>
<select id="country">
<option value="MX">Mexico</option><option value="EC">Ecuador</option>
<option value="AR">Argentina</option><option value="CO">Colombia</option>
<option value="ES">Spain</option><option value="UY">Uruguay</option>
<option value="US">United States</option></select></div>
<div><label for="city">City (optional)</label>
<select id="city"><option value="">Whole country</option><option>Cuenca</option>
<option>Quito</option><option>Guayaquil</option><option>Mexico City</option>
<option>Monterrey</option><option>Buenos Aires</option><option>Córdoba</option></select></div>
<div><label for="audience">Who is this for?</label>
<select id="audience"><option value="formal">Customers / clients</option>
<option value="formal">Official / business</option>
<option value="informal">Community / social</option>
<option value="informal">Friends / family</option></select></div>
</div>
<button onclick="localize()">Make it local &nbsp; →</button></div>
<div class="trust"><div>◎ Sourced language</div><div>◇ Local contributors</div><div>✓ Transparent evidence</div></div>
<p class="examples">Try:
<a onclick="ex('MX','formal','Hola, ¿tienes un minuto? Vale, te llamo luego.')">Mexico, formal</a> ·
<a onclick="ex('EC','informal','Ya llegué, ñaña, ¿me das una yapa veci?')">Ecuador, informal</a> ·
<a onclick="ex('AR','informal','Che, ¿tenés un minuto? Dale, te llamo.')">Argentina, informal</a></p>
<div id="result" aria-live="polite"></div>
<details><summary><b>How we check your writing</b></summary>
<p>Write Local checks three things separately: is it correct, does it sound
from the place, and is it right for the relationship. Local words are
conserved, never corrected away. A word from another country is flagged as
foreign there. Rules are built from dictionaries, local media, and real local
use — cross-checked across sources before the system approves them. The system
is designed to run 90–98% on its own; people review only new words, conflicts,
and cultural risk — not your message every time.</p></details>
<a href="reviewer.html" target="_blank" rel="noopener" style="display:block;margin-top:24px;padding:18px;font-size:20px;font-weight:bold;text-align:center;color:#fff;background:#172b25;border-radius:10px;text-decoration:none">Nobody knows your home like you do — Become a Reviewer</a>
<p style="color:var(--muted)">Know how people really speak where you live? Confirm words from your place, five at a time. Reviewers get credit.</p>
<footer>Three collections live: Ecuador, Mexico, Argentina. Ecuador entries are
part-validated; Mexico and Argentina are sourced drafts pending native review
and cross-reference quorum. Rules catch known failure types, not everything.
You decide the fix — the tool flags, it does not rewrite. Open source:
<a href="https://github.com/arturouxd/write-local">github.com/arturouxd/write-local</a></footer>
</main>
<script>
const DATA = __DATA__;
const PENINSULAR = {"vale":"Spain filler. In Latin America it reads foreign; use 'de acuerdo' / 'perfecto'.",
"ordenador":"Spain word for computer. Latin America: 'computadora'.",
"móvil":"Spain word for cell phone. Latin America: 'celular'.",
"coger":"DANGER: in much of Latin America this is vulgar. Use 'tomar' / 'agarrar'.",
"vosotros":"Spain plural 'you'. Latin America uses 'ustedes'.",
"zumo":"Spain word for juice. Latin America: 'jugo'.",
"patata":"Spain word for potato. Latin America: 'papa'.",
"tío":"Spain slang for guy. Do not use with LatAm customers.",
"guay":"Spain slang for cool. Do not use with LatAm customers."};
const TU = ["tienes","quieres","puedes","necesitas","sabes","vienes","dime","mira","escucha","espera","perdona","tu cuenta","tu pedido"];
const VOS = ["tenés","querés","podés","sabés","vení","mirá","decime"];
const USTED = ["usted","su cuenta","su pedido","dígame","perdone","disculpe"];
const VOS_COUNTRIES = ["AR","UY","PY","GT","SV","HN","NI","CR"];
const SPANGLISH = {"checkear":"Spanglish. Formal copy: 'revisar'.","chequear":"Spanglish-leaning. Formal copy: 'revisar'.",
"printear":"Spanglish. Use 'imprimir'.","textear":"Spanglish. Use 'enviar un mensaje de texto'.",
"aplicar para":"Acceptable, but formal copy prefers 'postularse a'. Optional, not an error.",
"hacer sentido":"Calque of 'make sense'. Use 'tener sentido'."};
function find(t, phrase){
  const esc = phrase.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp("(?<![a-záéíóúñ])" + esc + "(?![a-záéíóúñ])").test(t);
}
function check(text, country, register){
  const t = " " + text.toLowerCase() + " "; const flags = [];
  const english = [" the "," that "," sounds "," writing "," your "," with "," for "," and "].filter(w=>t.includes(w)).length;
  if (english >= 2) flags.push({cls:"LOCALE",sev:"high",term:"English text",why:"This is English, not Spanish for "+country+". Localize it first, then check."});
  const add = (cls, sev, term, why) => flags.push({cls, sev, term, why});
  if (country !== "ES") for (const [term, why] of Object.entries(PENINSULAR))
    if (find(t, term)) add(term === "coger" ? "CULTURAL RISK" : "LOCALE",
      term === "coger" ? "critical" : "medium", term, why);
  if (register === "formal"){
    for (const f of TU) if (t.includes(f)) add("REGISTER","high",f,"Informal tú form, but audience needs usted.");
    for (const f of VOS) if (t.includes(f)) add("REGISTER","high",f,"Informal vos form, but audience needs usted.");
    for (const g of ["hey","qué onda"]) if (find(t,g)) add("REGISTER","high",g,"Too casual for a formal customer message.");
    for (const [term, why] of Object.entries(SPANGLISH)) if (find(t,term)) add("STYLE","low",term,why);
  }
  if (register === "informal"){
    for (const f of USTED) if (t.includes(f)) add("REGISTER","medium",f,"Formal usted form; may read cold to an informal audience.");
    if (VOS_COUNTRIES.includes(country)) for (const f of TU) if (t.includes(f))
      add(country === "UY" ? "STYLE" : "LOCALE", country === "UY" ? "low" : "medium", f,
        country === "UY" ? "Uruguay mixes tuteo/voseo legitimately. Optional."
                         : "In " + country + " informal address is usually vos, not tú.");
  }
  if (country === "MX" && t.includes("le viene bien"))
    add("STYLE","low","le viene bien","Correct, but 'le queda bien' sounds more naturally Mexican.");
  if (country === "EC" && find(t,"recoger"))
    add("STYLE","low","recoger","Correct, but 'retirar' sounds more naturally Ecuadorian here.");
  const conserved = [];
  const variants = term => term.split("/").flatMap(x => { const v=x.trim().toLowerCase().split("(")[0].trim(); return v ? [v, v+"s", v+"es"] : []; });
  for (const e of (DATA[country] || []))
    for (const v of variants(e.term))
      if (find(t, v)){ conserved.push({term:v, meaning:e.meaning}); break; }
  for (const other of Object.keys(DATA)) {
    if (other === country) continue;
    for (const e of DATA[other]) {
      if (e.classification === "STYLE") continue;
      for (const v of variants(e.term)) {
        if (["usted","vos","podés","tenés","querés","sos","tú"].includes(v)) continue;
        if (find(t, v)) { add("LOCALE","medium",v,"Local form of "+other+" ("+e.meaning+"), not of "+country+". Conserved at home, foreign here."); break; }
      }
    }
  }
  return {ok: flags.length === 0, flags, conserved};
}
function esc(s){return s.replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));}
function run(){
  const r = check(document.getElementById("msg").value,
                  document.getElementById("country").value,
                  document.getElementById("audience").value);
  let h = "";
  for (const c of r.conserved)
    h += '<div class="cons"><span class="badge">Conserved</span> <b>' + esc(c.term) +
         '</b> — local form (' + esc(c.meaning) + '). Keep it.</div>';
  if (r.ok) h += '<div class="pass"><b>PASS</b> — natural and appropriate. No flags.</div>';
  for (const f of r.flags)
    h += '<div class="flag ' + f.cls.split(" ")[0] + '"><span class="badge">' +
         esc(f.cls) + ' / ' + esc(f.sev) + '</span> <b>' + esc(f.term) + '</b> — ' + esc(f.why) + '</div>';
  if (!r.ok) h += "<p>" + r.flags.length + " thing(s) to check. You decide the fix — the tool flags, it does not rewrite.</p>";
  document.getElementById("result").innerHTML = h;
}
function ex(c, r, m){
  document.getElementById("country").value = c;
  document.getElementById("audience").value = r;
  document.getElementById("msg").value = m; run();
}
const BASE = {"ai writing":"escritura con IA","that sounds like home":"que suena a casa","not like a translation":"no como una traducción","welcome":"bienvenidos","thank you":"gracias","please":"por favor","new":"nuevo","best":"mejor","free":"gratis","offer":"oferta","discount":"descuento","visit us":"visítanos","open":"abierto","now":"ahora","here":"aquí","your":"tu","our":"nuestro","come":"ven","try":"prueba","fresh":"fresco","bread":"pan","coffee":"café","food":"comida","home":"casa","family":"familia","friends":"amigos","neighbor":"vecino","friend":"amigo","today":"hoy","tomorrow":"mañana","morning":"mañana","good":"bueno","great":"genial","love":"amor","made":"hecho","with":"con","for":"para","and":"y","the":"el","is":"es","are":"son","you":"tú","we":"nosotros"};
const LOCALIZE = {
 EC:{neighbor:["veci","warm Cuenca/Ecuador way to address a neighbor"],friend:["ñaño","brother/sister; warm vocative for a close friend in Ecuador"],today:["hoy mismo","today, with local urgency"],"come try":["ven a probar","come and try, informal community register"],"fresh bread":["pan recién horneado","fresh-baked bread"]},
 MX:{neighbor:["vecino","neighbor"],friend:["amigo","friend; güey only with close friends, never customers"],today:["hoy mismo","today"],"come try":["ven a probar","come and try"],"fresh bread":["pan recién horneado","fresh-baked bread"]},
 AR:{neighbor:["vecino","neighbor"],friend:["che","warm vocative in Argentina; informal only"],today:["hoy mismo","today"],"come try":["vení a probar","come and try, voseo form for Argentina"],"fresh bread":["pan recién horneado","fresh-baked bread"]}};
async function localize(){
  const country=document.getElementById("country").value;
  const res=document.getElementById("result");
  res.innerHTML='<div class="pass"><b>Localizing…</b> First request after a quiet period wakes the AI server — can take up to a minute. Your text is safe, please wait.</div>';
  try{
    const resp=await fetch("https://write-local.onrender.com/localize",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({text:document.getElementById("msg").value,country,city:document.getElementById("city").value,register:document.getElementById("audience").value})});
    const ai=await resp.json();
    if(ai.localized){
      let h="<p><b>"+esc(ai.localized)+"</b></p><p>Localized by AI for "+country+". Choices: "+(ai.choices||[]).map(esc).join("; ")+"</p>";
      if(ai.check&&ai.check.ok)h+='<div class="pass"><b>Checked inside</b> — natural and appropriate for this place.</div>';
      document.getElementById("result").innerHTML=h;return;
    }
  }catch(e){}
  const city=document.getElementById("city").value;
  let text=document.getElementById("msg").value; const notes=[];
  const map=LOCALIZE[country]||LOCALIZE.EC;
  for(const [en,es] of Object.entries(BASE).sort((a,b)=>b[0].length-a[0].length)){
    text=text.replace(new RegExp("\\b"+en+"\\b","gi"),es);
  }
  for(const [en,[es,why]] of Object.entries(map)){
    const re=new RegExp(en,"gi");
    if(re.test(text)){text=text.replace(re,es);notes.push("<b>"+es+"</b> — "+why);}
  }
  const audience=document.getElementById("audience").value;
  const r=check(text,country,audience);
  let h="<p><b>"+esc(text)+"</b></p><p>Localized for "+country+(city?", "+city:"")+
    ". Local choices: "+(notes.join("; ")||"none matched yet — growing with reviewer and quorum data")+".</p>";
  for(const c of r.conserved) h+='<div class="cons"><span class="badge">Conserved</span> <b>'+esc(c.term)+'</b> — local form ('+esc(c.meaning)+'). Keep it.</div>';
  if(r.ok) h+='<div class="pass"><b>Checked inside</b> — natural and appropriate for this place.</div>';
  for(const f of r.flags) h+='<div class="flag"><span class="badge">'+esc(f.cls)+' / '+esc(f.sev)+'</span> <b>'+esc(f.term)+'</b> — '+esc(f.why)+'</div>';
  document.getElementById("result").innerHTML=h;
}
function reviewer(){
  const place=document.getElementById("rev-place").value.trim();
  const words=document.getElementById("rev-words").value.trim();
  if(!place||!words){document.getElementById("rev-note").textContent="Add your place and at least one word.";return;}
  const title=encodeURIComponent("Reviewer: "+place);
  const body=encodeURIComponent("Place: "+place+"\n\nWords/phrases and meanings:\n"+words+"\n\nI confirm these are used where I live.");
  window.open("https://github.com/arturouxd/write-local/issues/new?title="+title+"&body="+body,"_blank");
}
const CAND=__CAND__;let batchAt=0;const answers={};
function showBatch(){
  const b=CAND.slice(batchAt,batchAt+5);
  document.getElementById("batch").innerHTML=b.map(e=>
   '<div class="cons"><b>'+esc(e.term)+'</b> — '+esc(e.meaning)+'<br><i>'+esc(e.example)+'</i><br>'+
   ["Yes, we say it","No","Old people","Young people","Offensive"].map(a=>
    '<label style="display:inline;font-weight:normal;margin-right:10px"><input type="radio" name="r-'+esc(e.term)+'" value="'+a+'" onchange="answers[\''+esc(e.term)+'\']=this.value"> '+a+'</label>').join("")+'</div>').join("");
}
function nextBatch(){batchAt=(batchAt+5)%CAND.length;showBatch();}
function sendBatch(){
  const place=document.getElementById("rev-place").value.trim();
  if(!place){document.getElementById("rev-note").textContent="First: where are you from?";return;}
  const lines=Object.entries(answers).map(([t,a])=>t+": "+a).join("\n");
  if(!lines){document.getElementById("rev-note").textContent="Answer at least one word.";return;}
  window.open("https://github.com/arturouxd/write-local/issues/new?title="+encodeURIComponent("Word review: "+place)+"&body="+encodeURIComponent("Place: "+place+"\n\n"+lines),"_blank");
}
showBatch();
localize();
</script></body></html>
"""
cand = json.load(open(os.path.join(ROOT,"data","cuenca-morlaco-candidates.json"),encoding="utf-8"))["entries"]
cand = [e for e in cand if e["status"]=="candidate"]
out = html.replace("__DATA__", json.dumps(data, ensure_ascii=False)).replace("__CAND__", json.dumps(cand, ensure_ascii=False))
open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(out)
print({k: len(v) for k, v in data.items()}, "index.html", len(out), "bytes")
