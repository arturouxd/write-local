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
import hashlib, json
from datetime import datetime, timezone
from pathlib import Path

REQUIRED_OBSERVATION = ("expression", "city", "country", "creator_family",
                        "locator", "date", "url")
REQUIRED_SOURCE = ("name", "url", "city", "country", "creator_family",
                   "licence", "rights_ref", "checked_on")

def _norm(v):
    return " ".join(str(v or "").casefold().split())

def observation_key(o):
    raw = "|".join(_norm(o.get(k)) for k in
                   ("expression", "city", "creator_family", "locator", "url"))
    return hashlib.sha256(raw.encode()).hexdigest()[:16]

def validate_observation(o, existing_keys=()):
    """Return (ok, reason). Explicit natural use is mandatory."""
    if not isinstance(o, dict): return False, "not_a_record"
    for k in REQUIRED_OBSERVATION:
        if not o.get(k): return False, f"missing_{k}"
    if o.get("inspection_basis") != "direct":
        return False, "not_direct_inspection"
    if o.get("natural_use") is not True:
        return False, "natural_use_not_explicit_true"
    if o.get("context") in ("mention", "list", "explanation", "teaching",
                            "quotation", "fiction", "advertising", "lyrics",
                            "counter_evidence"):
        return False, "context_not_natural_use"
    if o.get("blind_reserved") or o.get("holdout"):
        return False, "blind_reserved"
    if o.get("ai_generated") or o.get("synthetic"):
        return False, "ai_output_not_evidence"
    rights = o.get("rights_decision") or {}
    if rights.get("status") not in ("cleared_for_inspection", "cleared"):
        return False, "rights_not_cleared"
    if rights.get("revoked"): return False, "rights_revoked"
    if observation_key(o) in set(existing_keys):
        return False, "duplicate"
    return True, "accepted"

def validate_source(s, existing_urls=()):
    if not isinstance(s, dict): return False, "not_a_record"
    for k in REQUIRED_SOURCE:
        if not s.get(k): return False, f"missing_{k}"
    if s.get("blind_reserved") or s.get("holdout"):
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
        "tier_or_dashboard_delta": int(batch.get("tier_or_dashboard_delta", 0))
                                   if (accepted_obs or accepted_src) else 0,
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
