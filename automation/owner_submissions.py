#!/usr/bin/env python3
"""Direct content-owner submission route (mission D/E). YT01-YT08 fixes.

YT01 PRIVACY: this repo AND the automation-state branch are PUBLIC.
Transcripts, audio, owner contact details and sensitive info must
NEVER be committed here or written into public state. Real entries
live only in a private manifest outside the repo, pointed to by
WRITE_LOCAL_PRIVATE_SUBMISSIONS (absolute path). The repo manifest
automation/owner-submissions.json may hold only non-sensitive index
entries (city/country/source_ref hash); any entry carrying
transcript_text, audio_path, owner_name or owner_contact_ref that did
not come from the private manifest is rejected
(sensitive_in_public_repo). Staged observations in public state carry
only a content hash + locator + private_ref, never raw context.
Simulated entries (simulated: true) are test fixtures, never evidence.

Withdrawal/expiry (YT02): previously staged observations are
downgraded to withdrawn/expired, production_ready=False,
research_only=True. Consent (YT04): scope required, dates must be
valid ISO, granted_on not in the future, expires_on >= granted_on.
"""
import datetime, hashlib, json, os

CITIES = {("Cuenca", "Ecuador"), ("Mendoza", "Argentina")}
SENSITIVE = ("transcript_text", "audio_path", "owner_name",
             "owner_contact_ref")
ALLOWED_SCOPES = {"commercial_linguistic_use",
                  "commercial_linguistic_knowledge",
                  "research_and_commercial_linguistic_use"}

def _date(s):
    try: return datetime.date.fromisoformat(str(s))
    except Exception: return None

def validate(entry, today, private=False):
    errs = []
    if entry.get("withdrawn_on"): errs.append("withdrawn")
    if not private and entry.get("simulated") is not True and \
            any(entry.get(f) for f in SENSITIVE):
        errs.append("sensitive_in_public_repo")
    if (entry.get("city"), entry.get("country")) not in CITIES:
        errs.append("city_country_not_pilot")
    for f in ("owner_name", "owner_contact_ref", "source_ref"):
        if not str(entry.get(f) or "").strip(): errs.append("missing_" + f)
    c = entry.get("consent") or {}
    if c.get("commercial_linguistic_use") is not True:
        errs.append("no_commercial_consent")
    if c.get("speakers_consented") is not True:
        errs.append("no_speaker_consent")
    scope = str(c.get("scope") or "").strip()
    if not scope: errs.append("missing_consent_scope")
    elif scope not in ALLOWED_SCOPES: errs.append("consent_scope_not_allowed")
    granted, expires = _date(c.get("granted_on")), _date(c.get("expires_on"))
    if c.get("granted_on") and granted is None: errs.append("invalid_granted_on")
    if not c.get("granted_on"): errs.append("no_granted_on")
    if granted and granted.isoformat() > today: errs.append("granted_on_in_future")
    if c.get("expires_on") and expires is None: errs.append("invalid_expires_on")
    if granted and expires and expires < granted:
        errs.append("expires_before_granted")
    if expires and expires.isoformat() < today: errs.append("consent_expired")
    if entry.get("withdrawn_on") and _date(entry["withdrawn_on"]) is None:
        errs.append("invalid_withdrawn_on")
    if not (entry.get("transcript_text") or entry.get("audio_path")):
        errs.append("no_transcript_or_audio")
    return errs

def _sid(e):
    return "owner-" + hashlib.sha256(json.dumps(
        [e.get("owner_contact_ref"), e.get("source_ref")],
        sort_keys=True).encode()).hexdigest()[:16]

def _downgrade(state, sid, status, today):
    n = 0
    for o in state.get("observations", []):
        if o.get("source_family") == sid and \
                o.get("rights_status") == "fully_authorized":
            o.update(rights_status=status, production_ready=False,
                     research_only=True, downgraded_on=today)
            o.pop("context", None)  # YT01: no raw text in public state
            n += 1
    return n

def ingest(state, entries, today, transcribe_fn=None, private=False):
    """Stage authorized owner material. Returns stats; mutates state.
    private=True only when entries came from the private manifest."""
    reg = state.setdefault("owner_submissions", {})
    obs = state.setdefault("observations", [])
    stats = {"received": 0, "processed": 0, "rejected": 0,
             "observations_staged": 0, "observations_downgraded": 0,
             "errors": {}}
    for e in entries or []:
        stats["received"] += 1
        sid = _sid(e)
        # YT02: withdrawal/expiry downgrades already-staged evidence.
        c = e.get("consent") or {}
        if e.get("withdrawn_on") or (c.get("expires_on") and
                                     str(c["expires_on"]) < today):
            status = "withdrawn" if e.get("withdrawn_on") else "consent_expired"
            stats["observations_downgraded"] += _downgrade(
                state, sid, status, today)
            reg[sid] = {"status": status, "city": e.get("city"),
                        "checked_on": today}
            stats["rejected"] += 1
            stats["errors"][status] = stats["errors"].get(status, 0) + 1
            continue
        errs = validate(e, today, private=private)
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
            if transcribe_fn is None:  # YT08: honest waiting state
                stats["errors"]["asr_unavailable"] = \
                    stats["errors"].get("asr_unavailable", 0) + 1
                reg[sid] = {"status": "waiting_asr", "city": e["city"],
                            "checked_on": today}
                continue
            try:
                text = transcribe_fn(e["audio_path"]) or ""
            except Exception as ex:
                stats["errors"]["asr_" + type(ex).__name__] = \
                    stats["errors"].get("asr_" + type(ex).__name__, 0) + 1
                reg[sid] = {"status": "waiting_asr", "city": e["city"],
                            "checked_on": today}
                continue
        blocks = [b.strip() for b in str(text).split("\n") if b.strip()]
        simulated = e.get("simulated") is True
        for i, b in enumerate(blocks):
            # YT01: public state gets hash/locator only, never raw text
            # (simulated fixtures excepted: they are invented test data).
            o = {"id": f"{sid}-{i}", "source_family": sid,
                 "city": e["city"], "country": e["country"],
                 "locator": f"line:{i+1}",
                 "context_sha256": hashlib.sha256(b.encode()).hexdigest(),
                 "context_chars": len(b),
                 "private_ref": sid if not simulated else None,
                 "kind": "owner_authorized_conversation",
                 "rights_status": "fully_authorized",
                 "production_ready": False,
                 "simulated": simulated, "research_only": simulated}
            if simulated: o["context"] = b[:1000]
            obs.append(o)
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

def load_manifest():
    """Returns (entries, private). Private manifest outside repo wins;
    repo manifest is a non-sensitive index only (YT01)."""
    priv = os.environ.get("WRITE_LOCAL_PRIVATE_SUBMISSIONS", "")
    if priv and os.path.isabs(priv) and os.path.isfile(priv):
        try:
            with open(priv) as f: return json.load(f), True
        except Exception:
            return [], True
    path = os.path.join(os.path.dirname(__file__), "owner-submissions.json")
    try:
        with open(path) as f: return json.load(f), False
    except Exception:
        return [], False
