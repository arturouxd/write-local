"""v94 checklist batch: discover unknown, digest phrase/sense, context.

Offline mechanisms only (tasks 11, 12, 13). Unknown phrases are staged
candidates, never claims; extraction separates natural use from mention;
cultural context stays unknown unless each dimension carries evidence.
City is the smallest proof scope; production_use is always False.
"""
import re
import unicodedata
from collections import defaultdict
from datetime import date


def _norm(text):
    folded = unicodedata.normalize("NFKD", str(text or ""))
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", " ", folded.casefold()).strip()


def _valid_date(value):
    try:
        date.fromisoformat(str(value))
        return True
    except (TypeError, ValueError):
        return False


# ------------------------------------------------- task 11: unknown mining
def mine_unknown_phrases(observations, known_expressions, min_families=2):
    """Stage recurring phrases outside the known list, per city.

    Only rights-cleared, dated, city-scoped observations with a locator
    count. A phrase needs distinct creator families in the SAME city to
    stage; one family is a lead only. Known expressions (accent-folded)
    are excluded. Staged means candidate for cross-reference, not known.
    """
    if min_families < 2:
        raise ValueError("unknown staging needs at least 2 families")
    known = {_norm(k) for k in known_expressions or []}
    groups = defaultdict(list)
    excluded = {"known": 0, "uncleared_or_incomplete": 0}
    for obs in observations or []:
        if not isinstance(obs, dict):
            excluded["uncleared_or_incomplete"] += 1
            continue
        phrase = _norm(obs.get("phrase"))
        if phrase and phrase in known:
            excluded["known"] += 1
            continue
        if (not phrase or not obs.get("city") or not obs.get("country")
                or not obs.get("family") or not obs.get("locator")
                or not _valid_date(obs.get("date"))
                or obs.get("rights_cleared") is not True):
            excluded["uncleared_or_incomplete"] += 1
            continue
        groups[(obs["country"], obs["city"], phrase)].append(obs)
    staged, leads = [], []
    for (country, city, phrase), rows in sorted(groups.items()):
        families = sorted({str(r["family"]).casefold() for r in rows})
        variants = sorted({str(r["phrase"]) for r in rows})
        entry = {"phrase": phrase, "variants": variants,
                 "place": f"{country}/{city}", "families": len(families),
                 "observations": len(rows),
                 "first_seen": min(r["date"] for r in rows),
                 "last_seen": max(r["date"] for r in rows),
                 "production_use": False}
        if len(families) >= min_families:
            entry["status"] = "staged_candidate"
            staged.append(entry)
        else:
            entry["status"] = "lead_single_family"
            leads.append(entry)
    return {"staged": staged, "leads": leads, "excluded": excluded,
            "production_use": False}


# --------------------------------------------- task 12: phrase/sense digest
_KINDS = {"idiom", "terminology", "variant", "expression"}
_PURPOSES = {"inform", "persuade", "greet", "request", "joke", "warn",
             "sell", "apologize", "other"}


def digest_phrase_sense(record):
    """Validate a whole-phrase extraction before cross-reference.

    Ready only with phrase, gloss, kind, purpose, register, city scope,
    family, locator, valid date and explicit natural use. A mention
    (natural_use not True) is supporting-only, however complete.
    Variants must name their parent expression.
    """
    r = record if isinstance(record, dict) else {}
    required = ("phrase", "gloss", "kind", "purpose", "register",
                "country", "city", "family", "locator", "date")
    missing = [k for k in required if not r.get(k)]
    problems = []
    if r.get("kind") and r["kind"] not in _KINDS:
        problems.append("kind_not_recognised")
    if r.get("purpose") and r["purpose"] not in _PURPOSES:
        problems.append("purpose_not_recognised")
    if r.get("date") and not _valid_date(r["date"]):
        problems.append("date_invalid")
    if r.get("kind") == "variant" and not r.get("parent_expression"):
        problems.append("variant_without_parent")
    if missing or problems:
        status = "incomplete"
    elif r.get("natural_use") is not True:
        status = "supporting_only_mention"
    else:
        status = "ready_for_cross_reference"
    return {"phrase": _norm(r.get("phrase")), "status": status,
            "missing": missing, "problems": problems,
            "place": (f"{r['country']}/{r['city']}"
                      if r.get("country") and r.get("city") else None),
            "production_use": False}


# ------------------------------------------- task 13: cultural context
_DIMENSIONS = ("speaker", "audience", "relationship", "tone", "humor",
               "intent", "reception", "risk")


def cultural_context_assessment(record):
    """Each dimension is known only with value + evidence locator.

    Appropriateness is never inferred: it stays unknown unless audience,
    relationship and reception are all evidenced, and a flagged risk
    keeps it unresolved. Unknown is an honest answer, not a gap to fill
    by guessing.
    """
    r = record if isinstance(record, dict) else {}
    known, unknown = {}, []
    for dim in _DIMENSIONS:
        cell = r.get(dim)
        if (isinstance(cell, dict) and cell.get("value")
                and cell.get("locator")):
            known[dim] = cell["value"]
        else:
            unknown.append(dim)
    risk_flagged = str(known.get("risk", "")).casefold() in (
        "high", "flagged", "offensive", "risky")
    if risk_flagged:
        appropriateness = "unresolved_risk_flagged"
    elif all(d in known for d in ("audience", "relationship", "reception")):
        appropriateness = "evidenced_for_this_context_only"
    else:
        appropriateness = "unknown"
    return {"known": known, "unknown": unknown,
            "appropriateness": appropriateness,
            "production_use": False}
