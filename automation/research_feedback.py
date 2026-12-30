"""Shadow learning. Only trusted, separately cleared transcript targets
authorize inspection. Discovery URLs are never fetched by this module."""
import hashlib, json
from collections import Counter, defaultdict
from datetime import date
from policy import norm, country_id, vet, family_key
from integration import review_backlog
from conversation_learning import blocking_reason, NON_NATURAL_MODES

PROBES = {"youtube_data_api": ("entrevista", "conversación", "radio local"),
          "tavily_search": ("transcripción", "historia oral", "entrevista"),
          "exa_search": ("archivo oral", "transcripción", "testimonio")}


def key(row):
    return (norm(row.get("city")), norm(row.get("expression")))


def authorize(target):
    """Both the original and caption must pass existing policy."""
    decision = target.get("rights_decision") or {}
    if any(target.get(k) for k in ("ai_output","ai_generated","synthetic","blind_reserved")):
        return False
    if target.get("origin_type") in ("ai_output","ai-generated","synthetic_speech"):
        return False
    if not isinstance(decision, dict) or decision.get("transcript_inspection") is not True:
        return False
    if not target.get("id") or not target.get("creator_family"):
        return False
    if "aggregate_metadata_only" in (decision.get("restrictions") or []):
        return False
    if target.get("participants_cleared") is False:
        return False
    if target.get("geography_status") not in (None, "unambiguous"):
        return False
    # Same eligibility decision as registry/retrieval: any explicit
    # blocker, or a non-READY source status, fails authorization.
    if blocking_reason(target):
        return False
    if target.get("source_status") not in (None, "READY"):
        return False
    return all(vet(dict(target, url=url), set())[0] for url in
               (target.get("url"), target.get("caption_url")))


def binding(target):
    # Recheck the exact scope on every cycle, including changes to caption URL or origin.
    return hashlib.sha256(json.dumps(target, sort_keys=True).encode()).hexdigest()


def annotate(target, observations):
    # The parser suggests possibilities. Never set natural_use from its heuristic.
    # Conflicting cues must survive family/lineage deduplication.
    observations.sort(key=lambda o: {"counter_evidence":0,
                      "possible_natural_use_needs_review":1}.get(o.get("context"),2))
    for o in observations:
        o.update({"target_binding": binding(target), "transcript_target_id": target["id"], "inspection_basis": "direct",
                  "creator_family": target["creator_family"], "country": target.get("country"),
                  "qualifying_strand": False, "production_use": False})


def assess(observations, targets, records, run_id):
    """Real and simulated evidence are assessed separately: simulated
    outcomes never enter real candidate/inspection counts."""
    real = [o for o in observations or [] if not o.get("simulated")]
    simulated = [o for o in observations or [] if o.get("simulated")]
    result, backlog = _assess(real, targets, records, run_id)
    result["staged"] = len(observations or [])
    result["simulated_candidates"] = 0
    result["simulated_direct_inspections"] = 0
    if simulated:
        sim_result, _ = _assess(simulated, targets, records, run_id)
        for d in sim_result["decisions"]:
            d["simulated"] = True
        result["decisions"] = result["decisions"] + sim_result["decisions"]
        result["simulated_candidates"] = sim_result["research_candidates"]
        result["simulated_direct_inspections"] = \
            sim_result["direct_inspections"]
    return result, backlog


def _assess(observations, targets, records, run_id):
    backlog = review_backlog(observations)
    permitted = set(backlog["pending_ids"] + backlog["precheck_ids"] + backlog["inspected_research_ids"])
    ids = Counter(t.get("id") for t in targets)
    by_target = {t["id"]: t for t in targets if ids[t.get("id")] == 1 and authorize(t)}
    records_by_key = defaultdict(list)
    for r in records:
        if not r.get("holdout") and r.get("split","research") == "research":
            records_by_key[(norm(r["place"].get("city")),norm(r["expression"]))].append(r)
    signals = defaultdict(Counter)
    leads = defaultdict(list)
    direct, origins, families, excerpts = [], set(), set(), set()
    blocked = Counter(backlog["blocked"])
    for o in observations:
        if o.get("id") not in permitted:
            continue
        permitted.remove(o["id"])
        k = key(o)
        if not o.get("transcript_target_id"):
            leads[k].append(o)
            signals[k]["leads"] += 1
            continue
        t = by_target.get(o["transcript_target_id"])
        if (not t or o.get("target_binding") != binding(t) or key(t) != k or o.get("url") != t.get("url")
                or o.get("family") != family_key(t["creator_family"],t["url"])
                or o.get("date") != t.get("date")
                or o.get("rights_decision") != t.get("rights_decision")
                or o.get("independence_gate") != "accepted_staged"):
            blocked["target_changed_or_withdrawn"] += 1
            continue
        signals[k]["inspected"] += 1
        if o.get("context") == "counter_evidence":
            signals[k]["conflicts"] += 1
            continue
        if o.get("context") != "possible_natural_use_needs_review":
            if o.get("context") == "ambiguous_sense":
                signals[k]["ambiguous"] += 1
            else:
                signals[k]["mentions"] += 1
            continue
        # Meaning before evidence, defence in depth: quotation,
        # advertising, teaching, fiction, names and unevidenced sense
        # never become candidates, whatever the context label says.
        dims = o.get("dimensions") or {}
        if dims.get("speech_mode_detail") in NON_NATURAL_MODES:
            signals[k]["mentions"] += 1
            continue
        if dims.get("meaning_status") not in (None, "supported"):
            signals[k]["ambiguous"] += 1
            continue
        try:
            if date.fromisoformat(str(t.get("date"))) > date.today():
                raise ValueError()
        except ValueError:
            blocked["date_unverified"] += 1
            continue
        matches = records_by_key[k]
        if len(matches) != 1 or matches[0].get("conflict_gate") or matches[0].get("tier") == "conflicting":
            signals[k]["conflicts"] += 1
            continue
        r = matches[0]
        if (not t.get("city_evidence_ref") or not t.get("country")
                or country_id(t["country"]) != country_id(r["place"].get("country"))
                or not r.get("sense") or t.get("sense") != r["sense"]
                or t.get("origin_checked") is not True or not t.get("origin_id")
                or not o.get("excerpt_hash") or not o.get("locator")
                or o.get("inspection_basis") != "direct"):
            blocked["missing_provenance_or_sense"] += 1
            continue
        # Independent research leads only. Never count reused scripts or audio twice.
        a, b, c = (k,t["origin_id"]), (k,o["family"]), (k,o["excerpt_hash"])
        if a in origins or b in families or c in excerpts:
            blocked["repeat_origin"] += 1
            continue
        origins.add(a); families.add(b); excerpts.add(c)
        direct.append((k,o))
    linked = set()
    for k,o in direct:
        if not signals[k]["conflicts"]:
            signals[k]["candidates"] += 1
            linked.update(x["id"] for x in leads[k] if x.get("url") == o["url"])
    decisions = []
    for (city, expression), s in sorted(signals.items()):
        action = ("resolve_conflict" if s["conflicts"] else
                  "check_context" if s["candidates"] >= 2 else
                  "seek_independent_origin" if s["candidates"] else
                  "investigate_meaning" if s["ambiguous"] else
                  "seek_authorized_context")
        decisions.append(dict(city=city,expression=expression,action=action,**s))
    return {"run_id":run_id, "staged":len(observations), "decisions":decisions,
            "linked_leads":len(linked), "authorized_targets":len(by_target),
            "direct_inspections":sum(d["inspected"] for d in signals.values()),
            "research_candidates":sum(d["candidates"] for d in signals.values()),
            "independent_pairs":sum(d["candidates"] >= 2 for d in signals.values()),
            "blocked":dict(blocked), "production_use":False}, backlog


def steer(rows, feedback):
    """Retain queue scope and order. Adapt searches for documented gaps."""
    actions = {key(d):d["action"] for d in (feedback or {}).get("decisions",[])}
    return [dict(r, research_goal=actions.get(key(r))) for r in rows]


def probe(route, row, attempts):
    if route not in PROBES or not row.get("research_goal"):
        return ""
    # Periodic unmodified searches preserve exploration.
    goal = row["research_goal"]
    if goal == "verify_open_terms":
        return ('entrevista "CC BY"', 'transcripción "CC0"', 'radio "licencia abierta"', "")[attempts % 4]
    if goal == "seek_irrigation_context":
        return ("riego vecinos", "barrio limpieza", "")[attempts % 3]
    if goal == "seek_local_conversation":
        return ("radio barrial", "charla con vecinos", "")[attempts % 3]
    if goal == "resolve_conflict":
        return ("significado regional", "uso actual", "")[attempts % 3]
    if goal == "seek_independent_origin":
        return ("testimonio", "radio comunitaria", "")[attempts % 3]
    if goal == "check_context":
        return ("conversación cotidiana", "registro informal", "")[attempts % 3]
    terms = PROBES[route] + ("",)
    return terms[attempts % len(terms)]
