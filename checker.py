#!/usr/bin/env python3
"""Write Local — v1 rule-based Spanish customer-communication checker.

Flags register (tú/vos/usted), Peninsular defaults, regional risks,
and careless Spanglish in customer-facing Spanish. It does NOT rewrite:
a human (or Claude, using SKILL.md) decides the fix. Every flag explains why.

Usage:
  python3 checker.py --country MX --register formal --text "Hola, ¿tienes un minuto?"
  python3 checker.py --country AR --register informal --file draft.txt
  echo "Vale, te llamo luego." | python3 checker.py --country CO --register informal
"""
import argparse, json, os, re, sys

COUNTRY_FILES = {"EC": ["ecuador-seed.json", "ecuador-candidates-local-media.json"],
                 "MX": ["mexico-seed.json"], "AR": ["argentina-seed.json"]}

def load_local_entries(country):
    entries = []
    for name in COUNTRY_FILES.get(country, []):
        path = os.path.join(os.path.dirname(__file__), 'data', name)
        if os.path.exists(path):
            entries += [e for e in json.load(open(path, encoding='utf-8'))
                        if e['place']['country'] == country]
    return entries

PENINSULAR = {
    "vale": "Spain filler. In Latin America it reads foreign; use 'de acuerdo' / 'perfecto'.",
    "ordenador": "Spain word for computer. Latin America: 'computadora' / 'computador'.",
    "móvil": "Spain word for cell phone. Latin America: 'celular'.",
    "coger": "DANGER: in much of Latin America this is vulgar. Use 'tomar' / 'agarrar'.",
    "vosotros": "Spain plural 'you'. Latin America uses 'ustedes'.",
    "conducir": "Spain-leaning for driving a car in customer copy; LatAm often 'manejar'. Check context.",
    "piso": "If you mean apartment: Spain 'piso', LatAm 'departamento'/'apartamento'. Check context.",
    "zumo": "Spain word for juice. Latin America: 'jugo'.",
    "patata": "Spain word for potato. Latin America: 'papa'.",
    "coche": "Spain-leaning; much of LatAm: 'carro' / 'auto'. Check country.",
    "tío": "Spain slang for guy/dude. Do not use with LatAm customers.",
    "guay": "Spain slang for cool. Do not use with LatAm customers.",
    "mola": "Spain slang. Do not use with LatAm customers.",
    "currar": "Spain slang for work. Do not use with LatAm customers.",
    "aparcar": "Spain for parking; LatAm often 'estacionar' / 'parquear'.",
}
LATAM_RISK_IN_SPAIN = {
    "carro": "In Spain this can sound LatAm; Spain customer copy usually 'coche'.",
    "celular": "In Spain: 'móvil'.",
    "computadora": "In Spain: 'ordenador'.",
    "jugo": "In Spain: 'zumo'.",
    "papa": "If you mean potato, Spain: 'patata' ('papa' = dad/Pope). Check context.",
    "manejar": "If you mean drive, Spain customer copy: 'conducir'. Check context.",
}
# informal tú verb forms that clash with formal usted address
TU_FORMS = ["tienes", "quieres", "puedes", "necesitas", "sabes", "vienes",
            "dime", "mira", "escucha", "espera", "perdona", "gracias por tu",
            "tu cuenta", "tu pedido", "tu correo", "tu mensaje", "¿tú", " tú "]
USTED_FORMS = ["usted", "tiene usted", "quiere usted", "puede usted",
               "su cuenta", "su pedido", "dígame", "perdone", "disculpe"]
VOS_COUNTRIES = {"AR", "UY", "PY", "GT", "SV", "HN", "NI", "CR"}
VOS_FORMS = ["tenés", "querés", "podés", "sabés", "vení", "mirá", "decime", "vos "]
SPANGLISH_CARELESS = {
    "checkear": "Spanglish. Formal copy: 'revisar' / 'verificar'.",
    "chequear": "Spanglish-leaning. Formal copy: 'revisar' / 'verificar'.",
    "printear": "Spanglish. Use 'imprimir'.",
    "textear": "Spanglish. Use 'enviar un mensaje de texto'.",
    "googlear": "Spanglish. Formal copy: 'buscar en Google'.",
    "forwardear": "Spanglish. Use 'reenviar'.",
    "schedulear": "Spanglish. Use 'programar' / 'agendar'.",
    "aplicar para": "Acceptable (FundéuRAE recognizes this sense), but formal copy prefers 'postularse a' / 'solicitar'. Optional improvement, not an error.",
    "llamar para atrás": "Calque of 'call back'. Use 'devolver la llamada'.",
    "hacer sentido": "Calque of 'make sense'. Use 'tener sentido'.",
    "hace sentido": "Calque of 'make sense'. Use 'tiene sentido'.",
    "llamo para atrás": "Calque of 'call back'. Use 'le devuelvo la llamada'.",
    "llama para atrás": "Calque of 'call back'. Use 'devuelve la llamada'.",
    "estar supuesto a": "Calque of 'supposed to'. Use 'deber' / 'se supone que'.",
    "soporte técnico": None,  # fine, placeholder removed below
}
SPANGLISH_CARELESS.pop("soporte técnico")
FORMAL_GREETING_MISSING = ["hola!", "hola,", "hey", "qué onda", "qué tal"]

def find(text_low, phrase):
    return re.search(r"(?<![a-záéíóúñ])" + re.escape(phrase) + r"(?![a-záéíóúñ])", text_low) is not None

def check(text, country="MX", register="formal"):
    country = country.upper(); t = " " + text.lower() + " "; flags = []
    CLASS = {"register_tu_in_formal": ("REGISTER","high"), "register_vos_in_formal": ("REGISTER","high"),
             "register_mixed": ("REGISTER","high"), "tone_too_casual": ("REGISTER","high"),
             "register_tu_in_vos_country": ("LOCALE","medium"),  # tú/vos both informal: regional
             "register_usted_in_informal": ("REGISTER","medium"),
             "regional_peninsular": ("LOCALE","medium"), "regional_latam_in_spain": ("LOCALE","medium"),
             "spanglish_formal": ("STYLE","low"), "style_naturalness": ("STYLE","low"),
             "local_form_wrong_country": ("LOCALE","medium"),
             "english_text": ("LOCALE","high")}
    def add(cat, term, why, severity=None, secondary=None):
        cls, sev = CLASS.get(cat, ("STYLE","low"))
        if severity == "danger": cls, sev = "CULTURAL RISK", "critical"
        # STYLE = acceptable language, optional improvement. Others = incorrect, fix required.
        flags.append({"category": cat, "classification": cls, "term": term.strip(),
                      "why": why, "severity": sev,
                      "action": "optional" if cls == "STYLE" else "required",
                      "secondary": secondary})
    # English text is not Spanish for this audience (Arturo caught the web
    # PASS 14 Dec 2026; same rule here so CLI/MCP/API doors agree with web).
    english = [w for w in [" the ", " that ", " sounds ", " writing ",
                           " your ", " with ", " for ", " and "] if w in t]
    if len(english) >= 2:
        add("english_text", "English text",
            f"This is English, not Spanish for {country}. Localize it first, then check.")
    if country != "ES":
        for term, why in PENINSULAR.items():
            if find(t, term):
                if term in ("vosotros",) and register == "formal":
                    add("regional_peninsular", term, why + " Also informal in Spain: wrong register for a formal audience.",
                        secondary="REGISTER")
                    flags[-1]["severity"] = "high"
                else:
                    add("regional_peninsular", term, why,
                        "danger" if term == "coger" else None)
    if country == "ES":
        for term, why in LATAM_RISK_IN_SPAIN.items():
            if find(t, term): add("regional_latam_in_spain", term, why, "check")
    if register == "formal":
        for f in TU_FORMS:
            if f in t: add("register_tu_in_formal", f, "Informal tú form, but audience needs usted.")
        for f in VOS_FORMS:
            if f in t: add("register_vos_in_formal", f, "Informal vos form, but audience needs usted.")
        for g in ["hey", "qué onda"]:
            if find(t, g): add("tone_too_casual", g, "Too casual for a formal customer message.")
        for term, why in SPANGLISH_CARELESS.items():
            if find(t, term): add("spanglish_formal", term, why)
    if register == "informal":
        for f in USTED_FORMS:
            if f in t: add("register_usted_in_informal", f,
                           "Formal usted form, but audience is informal. May read cold/distant.", "check")
        if country in VOS_COUNTRIES:
            for f in TU_FORMS:
                if f in t:
                    if country == "UY":  # Uruguay mixes tuteo/voseo legitimately
                        add("style_naturalness", f, "Uruguay uses both tuteo and voseo, even mixed. Acceptable; vos may sound more local. Optional.")
                    else:
                        add("register_tu_in_vos_country", f,
                            f"In {country} informal address is usually vos, not tú.")
    if register == "formal" and country in VOS_COUNTRIES:
        pass  # usted is correct formal in vos countries too
    STYLE_RULES = {("MX", "le viene bien"): "Correct, but 'le queda bien' sounds more naturally Mexican.",
                   ("EC", "recoger"): "Correct, but 'retirar' sounds more naturally Ecuadorian here."}
    for (cc, phrase), why in STYLE_RULES.items():
        if country == cc and phrase in t: add("style_naturalness", phrase, why)
    # mixed register: both tú and usted markers
    has_tu = any(f in t for f in TU_FORMS); has_usted = any(f in t for f in USTED_FORMS)
    if has_tu and has_usted:
        add("register_mixed", "tú + usted", "Message mixes tú and usted. Pick one and stay with it.", "danger")
    # Local forms are identity to conserve: recognize them, never flag them.
    conserved=[]
    def variants(term):
        out=[]
        for v in [x.strip().lower() for x in term.split("/")]:
            v=v.split("(")[0].strip()
            if v: out += [v, v+"s", v+"es"]
        return out
    for e in load_local_entries(country):
        for variant in variants(e["term"]):
            if find(t, variant):
                conserved.append({"term": variant, "meaning": e["meaning"],
                                  "place": e["place"], "status": e["status"]})
                break
    # A local form from another country is a LOCALE flag for this audience:
    # conserved at home, foreign away. (Arturo caught ñaños -> Spain formal PASS.)
    for other in COUNTRY_FILES:
        if other == country: continue
        for e in load_local_entries(other):
            if e.get("classification_if_mismatched") == "STYLE": continue
            for variant in variants(e["term"]):
                if variant in {"usted","vos","podés","tenés","querés","sos","tú"}: continue
                if find(t, variant):
                    why = f"'{variant}' is a local form of {other} ({e['meaning']}), not of {country}. Conserved at home, foreign here."
                    if register == "formal" and "informal" in str(e.get("register","")):
                        add("local_form_wrong_country", variant, why + " Also informal for a formal audience.", secondary="REGISTER")
                        flags[-1]["severity"] = "high"
                    else:
                        add("local_form_wrong_country", variant, why)
                    break
    return {"country": country, "register": register, "ok": len(flags) == 0,
            "flags": flags, "conserved_local_forms": conserved}

def main():
    p = argparse.ArgumentParser(description="Write Local Spanish checker v1")
    p.add_argument("--country", default="MX", help="ISO country of audience, e.g. MX CO AR ES EC US")
    p.add_argument("--register", choices=["formal", "informal"], default="formal")
    p.add_argument("--text"); p.add_argument("--file"); p.add_argument("--json", action="store_true")
    a = p.parse_args()
    text = a.text or (open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read())
    r = check(text, a.country, a.register)
    if a.json: print(json.dumps(r, ensure_ascii=False, indent=2)); return
    print(f"Audience: {r['country']} / {r['register']}")
    for c in r.get("conserved_local_forms",[]):
        print(f"[CONSERVED] '{c['term']}' — local form ({c['meaning']}). Keep it.")
    if r["ok"]: print("PASS — natural and appropriate. No flags."); return
    for f in r["flags"]:
        sec = f" + {f['secondary']}" if f.get("secondary") else ""
        print(f"[{f['classification']}{sec} / {f['severity']}] '{f['term']}' — {f['why']}")
    print(f"\n{len(r['flags'])} thing(s) to check. You decide the fix — the tool flags, it does not rewrite.")

if __name__ == "__main__": main()
