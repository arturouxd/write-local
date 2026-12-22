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

def _fold_place(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", str(s or "").lower().strip())
                   if not unicodedata.combining(c))

def check(text, country="MX", register="formal", city=None, neighborhood=None):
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
    conserved=[]; other_city_forms=[]
    def variants(term):
        out=[]
        for v in [x.strip().lower() for x in term.split("/")]:
            v=v.split("(")[0].strip().strip("¿?¡!")  # v75: ¿qué onda? must match qué onda
            if v: out += [v, v+"s", v+"es"]
        return out
    for e in load_local_entries(country):
        for variant in variants(e["term"]):
            if find(t, variant):
                # v75 capture kind: distinguish idiomatic expressions from
                # specific local terminology in explanation derivation.
                # Multiword forms and entries described as expressions are
                # idioms; entries with a generic contrast are terminology
                # choices; the rest are local terms. Derivation only --
                # data schema and contract v1 unchanged (add-only fields).
                _meaning = str(e.get("meaning", "")).lower()
                if " " in variant or "expression" in _meaning:
                    _kind = "idiomatic_expression"
                elif e.get("contrast"):
                    _kind = "specific_terminology"
                else:
                    _kind = "local_term"
                _entry_city = (e.get("place") or {}).get("city")
                _item = {"term": variant, "meaning": e["meaning"],
                                  "place": e["place"], "status": e["status"],
                                  "kind": _kind,
                                  "register": e.get("register"),
                                  "contrast_term": (e.get("contrast") or {}).get("term"),
                                  "source": (e.get("source") or {}).get("name"),
                                  "required_scope": "city",
                                  "evidence_scope": "city" if _entry_city else "country",
                                  "city_claim": ("city_evidence_recorded" if city and _entry_city and _fold_place(_entry_city)==_fold_place(city) else "insufficient_coverage_no_claim"),
                                  "neighborhood_required": False,
                                  "neighborhood_claim": "insufficient_coverage_no_claim"}
                if city and _entry_city and _fold_place(_entry_city) != _fold_place(city):
                    other_city_forms.append(_item)  # never city proof for another city
                else:
                    conserved.append(_item)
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
    try:
        from confidence import summary as _conf_summary
        _conf = _conf_summary(text, country, city=city, neighborhood=neighborhood)
    except Exception:
        _conf = {"benchmark_gate": "not passed", "usable_in_production": 0,
                 "matched": [], "note": "confidence data unavailable; abstain"}
    _cap = _capture(country, register, flags, conserved, city=city, neighborhood=neighborhood)
    for _m in _conf.get("matched", []):
        _cap["specific_terminology"]["evidence"].append(
            f"{_m['expression']}: {_m['tier']}"
            f"{' (provisional)' if _m.get('provisional') else ''}, "
            f"{_m['qualifying_strands']} qualifying strand(s), "
            f"provenance {', '.join(_m['strand_keys']) or 'none'}; {_m['policy']}")
    return {"country": country, "city": city or None,
            "neighborhood": neighborhood or None, "register": register,
            "place_scope": {"required_scope": "city",
                            "evidence_scope": "city" if city else "country",
                            "city_claim": "city_context" if city else "insufficient_coverage_no_claim",
                            "neighborhood_required": False,
                            "neighborhood_claim": "insufficient_coverage_no_claim"},
            "ok": len(flags) == 0,
            "flags": flags, "conserved_local_forms": conserved,
            "other_city_local_forms": other_city_forms,
            "confidence": _conf, "capture": _cap}


def _capture(country, register, flags, conserved, city=None, neighborhood=None):
    """v75: four-dimension capture (Arturo, 2026-12-20, UNESCO contrast).

    Generic translation tools warn they may not capture context, cultural
    nuances, idiomatic expressions, or specific terminologies. Write Local
    is built to capture exactly those four -- and to say so checkably:
    each dimension reports captured / flagged / insufficient_coverage with
    the evidence behind it. No scores, no percentages, nothing invented.
    Insufficient coverage means no evidence matched; it never claims the
    dimension is fine, and idioms are never stuffed in to fill the box.
    """
    def dim(state, evidence, note):
        return {"state": state, "evidence": evidence, "note": note}
    nuance_flags = [f for f in flags
                    if f["classification"] in ("REGISTER", "CULTURAL RISK")]
    term_flags = [f for f in flags
                  if f["classification"] in ("LOCALE", "STYLE")]
    idioms = [c for c in conserved if c.get("kind") == "idiomatic_expression"]
    terms = [c for c in conserved if c.get("kind") != "idiomatic_expression"]
    if nuance_flags:
        nuance = dim("flagged",
                     [f"{f['classification']}: {f['term']}" for f in nuance_flags],
                     "Register or cultural-risk flag above; fix before sending.")
    elif conserved:
        nuance = dim("captured",
                     [f"{c['term']} conserved ({c.get('register') or 'register not recorded'}, {c['status']})"
                      for c in conserved],
                     "Local identity conserved, not corrected away.")
    else:
        nuance = dim("insufficient_coverage", [],
                     "No cultural-nuance evidence matched this text. "
                     "That is not proof none exists; coverage is growing.")
    if idioms:
        idiom = dim("captured",
                    [f"{c['term']} — {c['meaning']} ({c['status']})" for c in idioms],
                    "Local idiomatic expression kept because it belongs here.")
    else:
        idiom = dim("insufficient_coverage", [],
                    "No local idiom matched. None was forced in — "
                    "idioms are kept when natural, never stuffed.")
    if term_flags:
        terminology = dim("flagged",
                          [f"{f['classification']}: {f['term']} — {f['why']}" for f in term_flags],
                          "Terminology flag above; local term preferred.")
    elif terms:
        terminology = dim("captured",
                          [f"{c['term']} chosen"
                           + (f" over generic '{c['contrast_term']}'" if c.get("contrast_term") else "")
                           + f" ({c['status']}"
                           + (f", source: {c['source']}" if c.get("source") else "")
                           + ")" for c in terms],
                          "Specific local terminology, traceable to source/trust tier.")
    else:
        terminology = dim("insufficient_coverage", [],
                          "No specific local terminology matched yet; "
                          "generic wording was not dressed up as local.")
    return {
        "context": dim("captured" if city else "insufficient_coverage",
                       [f"audience country {country}"] + ([f"city {city}"] if city else ["city not specified; country scope only, insufficient city proof"]) + [f"register {register}"],
                       "Place and audience register checked. City is the "
                       "smallest required proof scope; neighborhood is "
                       "optional context/bonus only with exact evidence, "
                       "never a gate. Tone and purpose are added by the "
                       "localize door when given."),
        "cultural_nuance": nuance,
        "idiomatic_expressions": idiom,
        "specific_terminology": terminology,
    }

def main():
    p = argparse.ArgumentParser(description="Write Local Spanish checker v1")
    p.add_argument("--country", default="MX", help="ISO country of audience, e.g. MX CO AR ES EC US")
    p.add_argument("--register", choices=["formal", "informal"], default="formal")
    p.add_argument("--city"); p.add_argument("--neighborhood")
    p.add_argument("--text"); p.add_argument("--file"); p.add_argument("--json", action="store_true")
    a = p.parse_args()
    text = a.text or (open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read())
    r = check(text, a.country, a.register, city=a.city, neighborhood=a.neighborhood)
    if a.json: print(json.dumps(r, ensure_ascii=False, indent=2)); return
    print(f"Audience: {r['country']} / {r['register']}")
    for c in r.get("conserved_local_forms",[]):
        print(f"[CONSERVED] '{c['term']}' — local form ({c['meaning']}). Keep it.")
    for _name, _d in (r.get("capture") or {}).items():
        print(f"[CAPTURE {_name}] {_d['state']} — {_d['note']}")
    if r["ok"]: print("PASS — natural and appropriate. No flags."); return
    for f in r["flags"]:
        sec = f" + {f['secondary']}" if f.get("secondary") else ""
        print(f"[{f['classification']}{sec} / {f['severity']}] '{f['term']}' — {f['why']}")
    print(f"\n{len(r['flags'])} thing(s) to check. You decide the fix — the tool flags, it does not rewrite.")

if __name__ == "__main__": main()
