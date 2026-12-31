#!/usr/bin/env python3
"""Direct content-owner submission route (mission D/E).

Independent of YouTube delivery: a creator/owner submits their own
original audio or transcript directly to Write Local with explicit
commercial linguistic-use consent. This is the only route that can set
fully_authorized today. No YouTube downloading, ever.

Manifest entries live in automation/owner-submissions.json (list).
Each requires: owner_name, owner_contact_ref, city (Cuenca|Mendoza),
country, consent {commercial_linguistic_use: true, speakers_consented:
true, scope, granted_on, expires_on|null}, source_ref (owner's own
reference/URL), and either transcript_text or audio_path (local file
the owner provided). Withdrawal: set withdrawn_on -> processing stops
and staged observations are flagged withdrawn.

Ingestion stages research observations only; production promotion
still requires existing qualification gates. Synthetic entries
(simulated: true) never enter real evidence.
"""
import hashlib, json, os

CITIES = {("Cuenca", "Ecuador"), ("Mendoza", "Argentina")}

def validate(entry, today):
    errs = []
    if entry.get("withdrawn_on"): errs.append("withdrawn")
    if (entry.get("city"), entry.get("country")) not in CITIES:
        errs.append("city_country_not_pilot")
    for f in ("owner_name", "owner_contact_ref", "source_ref"):
        if not str(entry.get(f) or "").strip(): errs.append("missing_" + f)
    c = entry.get("consent") or {}
    if c.get("commercial_linguistic_use") is not True: errs.append("no_commercial_consent")
    if c.get("speakers_consented") is not True: errs.append("no_speaker_consent")
    if not c.get("granted_on"): errs.append("no_granted_on")
    if c.get("expires_on") and c["expires_on"] < today: errs.append("consent_expired")
    if not (entry.get("transcript_text") or entry.get("audio_path")):
        errs.append("no_transcript_or_audio")
    return errs

def ingest(state, entries, today, transcribe_fn=None):
    """Stage authorized owner material. Returns stats; mutates state."""
    reg = state.setdefault("owner_submissions", {})
    obs = state.setdefault("observations", [])
    stats = {"received": 0, "processed": 0, "rejected": 0,
             "observations_staged": 0, "errors": {}}
    for e in entries or []:
        stats["received"] += 1
        sid = "owner-" + hashlib.sha256(json.dumps(
            [e.get("owner_contact_ref"), e.get("source_ref")],
            sort_keys=True).encode()).hexdigest()[:16]
        errs = validate(e, today)
        if errs:
            stats["rejected"] += 1
            for x in errs: stats["errors"][x] = stats["errors"].get(x, 0) + 1
            reg[sid] = {"status": "rejected", "errors": errs,
                        "city": e.get("city"), "checked_on": today}
            continue
        if sid in reg and reg[sid].get("status") == "processed":
            continue  # replay: no duplicates
        text = e.get("transcript_text") or ""
        if not text and e.get("audio_path"):
            if transcribe_fn is None:
                stats["errors"]["asr_unavailable"] = stats["errors"].get("asr_unavailable", 0) + 1
                reg[sid] = {"status": "waiting_asr", "city": e["city"],
                            "checked_on": today}
                continue
            text = transcribe_fn(e["audio_path"]) or ""
        blocks = [b.strip() for b in str(text).split("\n") if b.strip()]
        simulated = e.get("simulated") is True
        for i, b in enumerate(blocks):
            obs.append({"id": f"{sid}-{i}", "source_family": sid,
                        "city": e["city"], "country": e["country"],
                        "context": b[:1000], "locator": f"line:{i+1}",
                        "kind": "owner_authorized_conversation",
                        "rights_status": "fully_authorized",
                        "production_ready": False,
                        "simulated": simulated,
                        "research_only": simulated})
            stats["observations_staged"] += 1
        reg[sid] = {"status": "processed", "city": e["city"],
                    "permission": "fully_authorized",
                    "blocks": len(blocks), "checked_on": today,
                    "simulated": simulated}
        stats["processed"] += 1
    yt = state.setdefault("youtube_ops", {})
    yt["authorized_received"] = sum(
        1 for r in reg.values() if r.get("status") == "processed"
        and not r.get("simulated"))
    yt["processed"] = yt["authorized_received"]
    return stats

def load_manifest(path=None):
    path = path or os.path.join(os.path.dirname(__file__),
                                "owner-submissions.json")
    try:
        with open(path) as f: return json.load(f)
    except Exception:
        return []
