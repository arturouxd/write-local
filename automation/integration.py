#!/usr/bin/env python3
"""Integration batch: staged -> canonical, accepted only (v100).

A candidate integrates only with direct inspection + locator + date +
creator family + city place + explicit natural use (or a verified new
source with documented licence). Mention/list/metadata/AI/undated/
duplicate/blind/uncleared never integrate. Registry/queue/tier/dashboard
numbers move only by accepted counts, recorded in
data/integration-ledger.json for the pipeline canary.

This module validates and records batches; it never invents evidence and
never promotes usable production (benchmark gate stays closed).
"""
import hashlib, json, re
from urllib.parse import urlparse
from datetime import datetime, timezone
from pathlib import Path

REQUIRED_OBSERVATION = ("expression", "city", "country", "creator_family",
                        "locator", "date", "url")
REQUIRED_SOURCE = ("name", "url", "city", "country", "creator_family",
                   "licence", "rights_ref", "checked_on")

def _norm(v):
    return " ".join(str(v or "").casefold().split())

_KNOWN_COUNTRIES = {"ec","ecuador","ar","argentina","mx","mexico","au","australia",
                    "es","spain","espana","co","colombia","pe","peru","cl","chile",
                    "uy","uruguay","bo","bolivia","py","paraguay","ve","venezuela"}
_CITY_COUNTRY = {"cuenca": {"ec","ecuador"}, "mendoza": {"ar","argentina"}}
def _valid_url(u):
    try:
        x = urlparse(str(u or ""))
    except Exception:
        return False
    host = (x.hostname or "")
    return (x.scheme in ("http","https") and "." in host
            and host.rsplit(".",1)[-1].isalpha() and len(host.rsplit(".",1)[-1]) >= 2
            and host not in ("localhost",) and not x.username
            and " " not in str(u) and isinstance(u, str))
def _valid_date(v):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v or "")):
        return None
    from datetime import date
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        return None
def _geography_ok(city, country):
    c, k = _norm(city), _norm(country)
    if not c or c in ("unknown","tbd","none","n/a") or k not in _KNOWN_COUNTRIES:
        return False
    allowed = _CITY_COUNTRY.get(c)
    return allowed is None or k in allowed


def observation_key(o):
    raw = "|".join(_norm(o.get(k)) for k in
                   ("expression", "city", "creator_family", "locator", "url"))
    return hashlib.sha256(raw.encode()).hexdigest()[:16]

def validate_observation(o, existing_keys=()):
    """Return (ok, reason). Explicit natural use is mandatory."""
    if not isinstance(o, dict): return False, "not_a_record"
    for k in REQUIRED_OBSERVATION:
        if not isinstance(o.get(k), str) or not o[k].strip(): return False, f"missing_{k}"
    from policy import blind_reserved, family_key, rights_decision_ok
    if not _valid_url(o["url"]):
        return False, "invalid_url"
    if not _geography_ok(o["city"], o["country"]):
        return False, "unverified_geography"
    observed = _valid_date(o["date"])
    if observed is None:
        return False, "invalid_date"
    if observed > datetime.now(timezone.utc).date():
        return False, "future_date"
    if o.get("split", "research") != "research":
        return False, "holdout_or_not_research"
    if o.get("ai_output") or o.get("origin_type") in ("ai_output", "ai-generated", "synthetic_speech"):
        return False, "ai_output_not_evidence"
    rights = o.get("rights_decision")
    if not isinstance(rights, dict):
        return False, "rights_not_cleared"
    if ("aggregate_metadata_only" in (rights.get("restrictions") or [])
            or "metadata" in _norm(o["locator"])
            or _norm(o.get("context")) in ("mention_or_list", "metadata", "")):
        return False, "metadata_or_missing_context"
    if o.get("inspection_basis") != "direct":
        return False, "not_direct_inspection"
    if o.get("natural_use") is not True:
        return False, "natural_use_not_explicit_true"
    if _norm(o.get("context")) in ("mention", "list", "explanation", "teaching",
                            "quotation", "fiction", "advertising", "lyrics",
                            "counter_evidence"):
        return False, "context_not_natural_use"
    if (o.get("blind_reserved") or o.get("holdout")
            or blind_reserved(family_key(o["creator_family"], o["url"]))
            or (o.get("family") and blind_reserved(o["family"]))):
        return False, "blind_reserved"
    if o.get("ai_generated") or o.get("synthetic"):
        return False, "ai_output_not_evidence"
    ok, reason = rights_decision_ok(o)
    if not ok:
        return False, reason
    if observation_key(o) in set(existing_keys):
        return False, "duplicate"
    return True, "accepted"

def validate_source(s, existing_urls=()):
    if not isinstance(s, dict): return False, "not_a_record"
    for k in REQUIRED_SOURCE:
        if not isinstance(s.get(k), str) or not s[k].strip(): return False, f"missing_{k}"
    if s.get("blind_reserved") or s.get("holdout"):
        return False, "blind_reserved"
    if not _valid_url(s["url"]) or not _valid_url(s["rights_ref"]):
        return False, "invalid_url"
    if not str(s["rights_ref"]).startswith("https://"):
        return False, "rights_ref_not_https"
    if not _geography_ok(s["city"], s["country"]):
        return False, "unverified_geography"
    lic = _norm(s["licence"])
    if lic in ("unknown","unverified","pending","none","tbd","n/a") or "unverified" in lic:
        return False, "licence_unverified"
    checked = _valid_date(s["checked_on"])
    if checked is None:
        return False, "invalid_checked_on"
    if checked > datetime.now(timezone.utc).date():
        return False, "checked_on_future"
    from policy import blind_reserved, family_key
    if blind_reserved(family_key(s["creator_family"], s["url"])):
        return False, "blind_reserved"
    if _norm(s.get("url")).rstrip("/") in {_norm(u).rstrip("/") for u in existing_urls}:
        return False, "duplicate_url"
    return True, "accepted"

def run_batch(batch, existing_keys=(), existing_urls=()):
    """Validate one batch. Returns ledger entry + rejections; no writes."""
    accepted_obs, accepted_src, rejected = [], [], {}
    keys = set(existing_keys)
    for o in batch.get("observations", []):
        ok, reason = validate_observation(o, keys)
        if ok:
            accepted_obs.append({**o, "id": observation_key(o),
                                 "production_use": False})
            keys.add(observation_key(o))
        else:
            rejected[reason] = rejected.get(reason, 0) + 1
    urls = list(existing_urls)
    for s in batch.get("sources", []):
        ok, reason = validate_source(s, urls)
        if ok:
            accepted_src.append(s); urls.append(s["url"])
        else:
            rejected[reason] = rejected.get(reason, 0) + 1
    entry = {
        "batch_id": batch.get("batch_id") or
                    datetime.now(timezone.utc).strftime("batch-%Y%m%dT%H%M%SZ"),
        "date": batch.get("date") or datetime.now(timezone.utc).date().isoformat(),
        "new_sources_accepted": len(accepted_src),
        "observations_integrated": len(accepted_obs),
        # B07: measured here from accepted observations; a caller-
        # supplied delta is never trusted or copied.
        "tier_or_dashboard_delta": len(accepted_obs),
        "duplicates": rejected.get("duplicate", 0) + rejected.get("duplicate_url", 0),
        "rejected_by_reason": rejected,
        "accepted_observation_ids": [o["id"] for o in accepted_obs],
        "accepted_source_urls": [s["url"] for s in accepted_src],
        "production_use": False,
    }
    return entry, accepted_obs, accepted_src

def append_ledger(repo, entry):
    path = Path(repo) / "data/integration-ledger.json"
    ledger = {"batches": []}
    if path.exists():
        ledger = json.loads(path.read_text())
    if any(b.get("batch_id") == entry["batch_id"] for b in ledger["batches"]):
        raise ValueError("duplicate batch_id: refusing to double-count")
    ledger["batches"].append(entry)
    path.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n")
    return ledger


def review_backlog(observations):
    """Rebuild a research-only worklist. No content or URL copied, no writes.
    A lead never authorizes a fetch. Recheck rights on every cycle.
    """
    from collections import Counter
    from policy import blind_reserved, family_key, rights_decision_ok
    reasons, cities = Counter(), Counter()
    pending, passed, seen, inspected = [], [], set(), []
    for row in observations:
        identifier = row.get("id")
        if not isinstance(identifier, str) or not identifier:
            reasons["missing_id"] += 1
            continue
        if identifier in seen:
            reasons["duplicate_id"] += 1
            continue
        seen.add(identifier)
        family = row.get("family") or family_key(row.get("creator_family", ""), row.get("url", ""))
        if (row.get("holdout") or row.get("blind_reserved") or blind_reserved(family)
                or row.get("split", "research") != "research"):
            reasons["reserved"] += 1
            continue
        if (row.get("ai_output") or row.get("ai_generated") or row.get("synthetic")
                or row.get("origin_type") in ("ai_output", "ai-generated", "synthetic_speech")):
            reasons["ai_output_not_evidence"] += 1
            continue
        ok, why = rights_decision_ok(row)
        if not ok:
            reasons[why] += 1
            continue
        ok, why = validate_observation(row)
        if ok:
            passed.append(identifier)
        elif row.get("transcript_target_id") and row.get("inspection_basis") == "direct":
            inspected.append(identifier)
        elif row.get("context") == "mention_or_list" or row.get("inspection_basis") != "direct":
            pending.append(identifier)
            cities[row.get("city") or "unknown"] += 1
        else:
            reasons[why] += 1
    return {"inspected_research_ids": inspected, "needs_direct_review": len(pending), "pending_ids": pending,
            "target_cities": dict(cities), "passed_precheck": len(passed),
            "precheck_ids": passed, "blocked": dict(reasons),
            "production_use": False}
