"""Write Local shadow automation policy layer. Staged only, never production.

Discovery candidates must pass: blind-family reserve (hash bucket, reserved
before discovery), creator-family alias/syndication dedupe, rights
aggregate-only, context classification (mention/list vs natural use).
Nothing here promotes claims or writes canonical data.
"""
import hashlib, json, re, unicodedata
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALIASES = {
    "el nueve": "elnueve", "elnueve.com": "elnueve", "canal 9 mendoza": "elnueve",
    "notimercio": "notimercio", "ecuador travel": "ecuador-travel",
    "turismo mendoza": "turismo-mendoza", "marcelo ginart": "ginart",
    "q'gara": "qgara", "qgara": "qgara", "matador network": "matador",
    "el comercio": "el-comercio", "grupo el comercio": "el-comercio",
    "uncuyo.edu.ar": "universidad-nacional-de-cuyo",
    "uncu.edu.ar": "universidad-nacional-de-cuyo",
    "stream.uncuyo.edu.ar": "universidad-nacional-de-cuyo",
    "radio u uncuyo mendoza podcasts": "universidad-nacional-de-cuyo",
    "uncuyo": "universidad-nacional-de-cuyo",
    "universidad nacional de cuyo": "universidad-nacional-de-cuyo",
    "encuentro educativo uncuyo": "universidad-nacional-de-cuyo",
    "encuentro educativo": "universidad-nacional-de-cuyo",
    "ucuenca.edu.ec": "universidad-de-cuenca",
    "universidad de cuenca": "universidad-de-cuenca",
    "ucuenca": "universidad-de-cuenca",
    "revista pucara universidad de cuenca": "universidad-de-cuenca",
    "revista pucara": "universidad-de-cuenca",
    "pucara": "universidad-de-cuenca",
}
MENTION_CUES = ("significa", "quiere decir", "palabra", "expresión", "expresion",
                "modismo", "diccionario", "vocabulario", "jerga", "slang",
                "se dice", "como dicen", "término", "termino")
COUNTER_CUES = ("nunca", "ya no se usa", "nadie dice", "no se dice", "en desuso",
                "antes se decía", "antes se decia")

def norm(s):
    return " ".join(unicodedata.normalize("NFC", s or "").casefold().split())

def family_key(name, url=""):
    n = norm(name)
    # Journal/imprint names must not evade the university family (blind reserve).
    if "uncuyo" in n or "universidad nacional de cuyo" in n:
        return "universidad-nacional-de-cuyo"
    if "universidad de cuenca" in n or "ucuenca" in n:
        return "universidad-de-cuenca"
    if n in ALIASES: return ALIASES[n]
    host = re.sub(r"^www\.", "", (url.split("/")[2] if "://" in url else ""))
    if host in ALIASES: return ALIASES[host]
    parts = host.split(".")
    for i in range(1, len(parts)):
        suffix = ".".join(parts[i:])
        if suffix in ALIASES: return ALIASES[suffix]
    return re.sub(r"[^a-z0-9]+", "-", n).strip("-") or host or "unknown"

COUNTRY_IDS={"ec":"EC","ecuador":"EC","ar":"AR","argentina":"AR","mx":"MX","mexico":"MX","au":"AU","australia":"AU"}
def country_id(v):
    return COUNTRY_IDS.get(_fold(str(v or "")).strip(), str(v or "").strip().upper() or None)
def rights_decision_ok(candidate):
    d=candidate.get("rights_decision") if isinstance(candidate.get("rights_decision"),dict) else candidate
    if d.get("revoked") is not False: return False,"rights_decision_revoked_or_unstated"
    if str(d.get("status") or d.get("decision") or "").strip().lower() not in ("cleared","cleared_for_inspection"): return False,"rights_decision_missing_or_uncleared"
    if d.get("aggregate_research_use") is not True: return False,"rights_decision_aggregate_not_explicit"
    if not str(d.get("rights_ref") or "").startswith("https://"): return False,"rights_decision_ref_not_https"
    if not d.get("consent_basis") or not d.get("checked_by"): return False,"rights_decision_incomplete"
    try:
        checked=date.fromisoformat(str(d.get("checked_on")))
        expiry=date.fromisoformat(str(d.get("expires_on") or d.get("review_on")))
    except Exception: return False,"rights_decision_dates_missing_or_invalid"
    if checked>date.today(): return False,"rights_decision_checked_in_future"
    if expiry<date.today(): return False,"rights_decision_expired"
    return True,"rights_decision_current"
def blind_reserved(family):
    """Deterministic ~20% reserve, decided before discovery sees content."""
    return int(hashlib.sha256(("blind-v1:" + family).encode()).hexdigest(), 16) % 5 == 0

def _fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", norm(s).replace("-", " ").replace("_", " "))
                   if unicodedata.category(c) != "Mn")

def contains_expression(text, expression):
    """Whole-expression match only: gara must not match garaje/gara_pana.
    Accent/hyphen folded for matching (chendo == chéndo, la plena == la-plena)."""
    t, e = _fold(text), _fold(expression)
    if not e: return False
    return re.search(r"(?<![a-z0-9])" + re.escape(e) + r"(?![a-z0-9])", t) is not None

def classify_context(text, expression):
    if not contains_expression(text, expression): return "no_match"
    # Cues only count in the sentence containing the expression.
    for sent in re.split(r"[.!?;\n]", text or ""):
        if not contains_expression(sent, expression): continue
        if any(contains_expression(sent, c) for c in COUNTER_CUES): return "counter_evidence"
        if any(contains_expression(sent, c) for c in MENTION_CUES): return "mention_or_list"
    return "possible_natural_use_needs_review"

def seen_keys(observations):
    """Family-dedupe keys: only possible-natural observations occupy the
    family slot. A mention/list or counter lead must never suppress a
    later genuine natural use from the same family (BUG-053)."""
    return {(norm(o.get('expression')), norm(o.get('city')), o.get('family'))
            for o in observations or []
            if o.get('context') == 'possible_natural_use_needs_review'}

def vet(candidate, seen_families):
    """Return (accepted, reason). candidate: dict with expression, city,
    creator_family, url, rights, split."""
    fam = family_key(candidate.get("creator_family", ""), candidate.get("url", ""))
    # Restrictions travel with the candidate: holdout / pending-rights /
    # restricted sources are never inspected, whatever the caller staged.
    _n = lambda v: norm(str(v or "")).replace("_", "-").replace(" ", "-")
    if candidate.get("holdout") in (True, 1, "true", "True", "yes") \
            or _n(candidate.get("split")) in ("holdout", "blind", "blind-holdout"):
        return False, "holdout_restricted"
    if _n(candidate.get("rights_status")) in ("pending", "pending-rights", "unknown", "restricted") \
            or _n(candidate.get("rights")) in ("pending", "pending-rights", "unknown", "restricted"):
        return False, "rights_pending_or_restricted"
    if candidate.get("rights") != "aggregate-only":
        return False, "rights_not_aggregate_only"
    if candidate.get("split") != "research":
        return False, "not_research_split"
    if blind_reserved(fam):
        return False, "blind_family_reserved:" + fam
    key = (norm(candidate.get("expression")), norm(candidate.get("city")), fam)
    if key in seen_families:
        return False, "family_duplicate:" + fam
    ok_decision, decision_reason = rights_decision_ok(candidate)
    if not ok_decision:
        return False, decision_reason
    if not str(candidate.get("url", "")).startswith("https://"):
        return False, "url_not_https"
    return True, "accepted:" + fam

def cutover_criteria():
    return [
        "two unattended 6h cycles different targets, replay no duplicate writes",
        "blocked source recovered after retry date, contradiction preserved",
        "family duplicate + blind holdout rejected in live shadow logs",
        "context classifier precision checked on graded sample Cuenca+Mendoza",
        "canonical files unchanged hashes, production usable still gated",
        "Minga independent regression + Arturo release decision",
    ]

if __name__ == "__main__":
    print(json.dumps({"mode": "shadow", "production_use": False,
                      "cutover_criteria": cutover_criteria()}, ensure_ascii=False))
