"""Write Local shadow automation policy layer. Staged only, never production.

Discovery candidates must pass: blind-family reserve (hash bucket, reserved
before discovery), creator-family alias/syndication dedupe, rights
aggregate-only, context classification (mention/list vs natural use).
Nothing here promotes claims or writes canonical data.
"""
import hashlib, json, re, unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALIASES = {
    "el nueve": "elnueve", "elnueve.com": "elnueve", "canal 9 mendoza": "elnueve",
    "notimercio": "notimercio", "ecuador travel": "ecuador-travel",
    "turismo mendoza": "turismo-mendoza", "marcelo ginart": "ginart",
    "q'gara": "qgara", "qgara": "qgara", "matador network": "matador",
    "el comercio": "el-comercio", "grupo el comercio": "el-comercio",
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
    if n in ALIASES: return ALIASES[n]
    host = re.sub(r"^www\.", "", (url.split("/")[2] if "://" in url else ""))
    if host in ALIASES: return ALIASES[host]
    return re.sub(r"[^a-z0-9]+", "-", n).strip("-") or host or "unknown"

def blind_reserved(family):
    """Deterministic ~20% reserve, decided before discovery sees content."""
    return int(hashlib.sha256(("blind-v1:" + family).encode()).hexdigest(), 16) % 5 == 0

def classify_context(text, expression):
    t, e = norm(text), norm(expression)
    if e not in t: return "no_match"
    if any(c in t for c in COUNTER_CUES): return "counter_evidence"
    if any(c in t for c in MENTION_CUES): return "mention_or_list"
    return "possible_natural_use_needs_review"

def vet(candidate, seen_families):
    """Return (accepted, reason). candidate: dict with expression, city,
    creator_family, url, rights, split."""
    fam = family_key(candidate.get("creator_family", ""), candidate.get("url", ""))
    if candidate.get("rights") != "aggregate-only":
        return False, "rights_not_aggregate_only"
    if candidate.get("split") != "research":
        return False, "not_research_split"
    if blind_reserved(fam):
        return False, "blind_family_reserved:" + fam
    key = (norm(candidate.get("expression")), norm(candidate.get("city")), fam)
    if key in seen_families:
        return False, "family_duplicate:" + fam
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
