"""Permission-scoped RSS monitoring. All signals are research prompts only."""
from datetime import datetime, timezone, timedelta, date
from email.utils import parsedate_to_datetime
from functools import lru_cache
from hashlib import sha256
import json, os, re, subprocess, time, urllib.request
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from fetch_routes import robots_allows, UA, HOST_DELAY_S
from speech_context import NoRedirect
from policy import (vet, classify_context, norm, contains_expression, family_key,
                    country_id, blind_reserved, rights_decision_ok)
from research_feedback import binding, key, authorize
from evidence_loop import gate_observations
from transcript import parse_cues
import conversation_learning as cl

CONFIG = Path(__file__).with_name("listening.json")
NS = "{https://podcastindex.org/namespace/1.0}transcript"
LIMIT = 2_000_000


def allowed(t):
    d = t.get("rights_decision") or {}
    return (t.get("city") in ("Cuenca", "Mendoza") and t.get("creator_family")
            and t.get("id") and not any(t.get(k) for k in
                ("synthetic", "ai_generated", "ai_output", "blind_reserved"))
            and t.get("origin_type") == "human_conversation"
            and vet(t, set())[0] and vet(dict(t, creator_family=""), set())[0]
            and isinstance(d, dict) and all(d.get(k) is True for k in
                ("recurring_feed", "participants_cleared", "transcript_inspection",
                 "public_aggregate_metadata"))
            and not d.get("restrictions") and safe(t["url"], t))


def safe(url, t):
    # Only pre-reviewed public publisher hosts and fixed asset directories.
    p = urlsplit(url)
    return (p.scheme == "https" and p.netloc == urlsplit(t["url"]).netloc
            and re.fullmatch(r"[a-z0-9.-]+[.][a-z]{2,}", p.netloc)
            and re.fullmatch(r"/[A-Za-z0-9_./-]+", p.path)
            and ".." not in p.path and not p.query and not p.fragment
            and (url == t["url"] or any(x.startswith("/") and x.endswith("/")
                and len(x)>1 and p.path.startswith(x) for x in t["asset_paths"])))


def download(url, limit):
    time.sleep(HOST_DELAY_S)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=10) as r:
        data = r.read(limit+1)
    if len(data) > limit:
        raise ValueError("size")
    return data


def checked(url, t, read, limit=LIMIT):
    if not safe(url, t) or not robots_allows(url, lambda u: read(u, LIMIT).decode())[0]:
        raise PermissionError()
    return read(url, limit)


@lru_cache(maxsize=1)
def model(path):
    if not Path(path).is_absolute() or not Path(path).is_file():
        raise FileNotFoundError("local model required")
    import whisper
    return whisper.load_model(path, device="cpu")


def transcribe(audio):
    # In-memory, MP3 only. Never download a model or pass a URL to ffmpeg.
    engine = model(os.environ.get("ASR_MODEL_PATH", ""))
    import numpy as np
    pcm = subprocess.run(["ffmpeg","-v","error","-protocol_whitelist","pipe",
        "-f","mp3","-i","pipe:0","-t","120","-ac","1","-ar","16000",
        "-f","s16le","pipe:1"], input=audio, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, check=True, timeout=25).stdout
    if not pcm:
        raise ValueError("empty audio")
    result = engine.transcribe(np.frombuffer(pcm, dtype="<i2").astype("float32")/32768,
                               language="es", fp16=False, verbose=None)
    return [(s["start"], s["text"]) for s in result["segments"]]


def transcribe_with_duration(audio):
    """(cues, actual_processed_seconds). Processing is capped at the
    first 120s by ffmpeg; duration is the last ASR segment end inside
    that window, measured once per clip, never per observation."""
    engine = model(os.environ.get("ASR_MODEL_PATH", ""))
    import numpy as np
    pcm = subprocess.run(["ffmpeg","-v","error","-protocol_whitelist","pipe",
        "-f","mp3","-i","pipe:0","-t","120","-ac","1","-ar","16000",
        "-f","s16le","pipe:1"], input=audio, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, check=True, timeout=25).stdout
    if not pcm:
        raise ValueError("empty audio")
    result = engine.transcribe(np.frombuffer(pcm, dtype="<i2").astype("float32")/32768,
                               language="es", fp16=False, verbose=None)
    segments = result.get("segments") or []
    cues = [(s["start"], s["text"]) for s in segments]
    ends = [float(s["end"]) for s in segments if s.get("end") is not None]
    duration = min(120.0, max(ends)) if ends else None
    return cues, duration


def inspect(item, t, read, asr):
    for tag in item.findall(NS):
        if tag.get("type") in ("text/vtt","application/x-subrip") and safe(tag.get("url",""),t):
            raw = checked(tag.get("url"), t, read).decode("utf-8-sig")
            cues = parse_cues(raw)
            if cues:
                return "publisher", cues
    if t["rights_decision"].get("audio_transcription") is True:
        for tag in item.findall("enclosure"):
            if tag.get("type") == "audio/mpeg" and safe(tag.get("url",""),t):
                if asr is transcribe and not Path(os.environ.get("ASR_MODEL_PATH","")).is_file():
                    raise FileNotFoundError()
                cues = asr(checked(tag.get("url"), t, read, 12_000_000))
                if cues:
                    return "asr_first_120s", cues
    raise ValueError("no eligible cues")


# --- First autonomous conversation bridge (READY FOR REVIEW, not live) ---
# A registered conversation source is a single publisher transcript item
# (journal interview, oral-history transcript) or a cleared feed whose
# items inherit the source clearance and are re-checked item by item.
# It becomes saved research evidence only when the single eligibility
# decision in conversation_learning passes: enabled by a reviewer,
# unambiguous city+country with evidence, current non-revoked rights
# explicitly allowing transcript inspection for noncommercial aggregate
# research, human conversation, not holdout / blind-reserved / synthetic
# / restricted / unpaid / waiting / withdrawn / expired. Ineligible
# sources make zero requests, including robots checks. Raw transcript
# text is never stored: only locator, context class, hashes and metadata
# reach state. Observations are research candidates only
# (qualifying_strand/production_use False); assess() in
# research_feedback decides candidates and the next search. Simulated
# sources run only when the config explicitly allows them and their
# observations stay separate from real evidence.
CITY_COUNTRY = cl.CITY_COUNTRY
ALLOWED_RESTRICTIONS = cl.ALLOWED_RESTRICTIONS

def _retry_active(state, source, now):
    """Cooldown under the stable key. A material change to the source
    (fingerprint differs from when the cooldown was set, e.g. audio
    transcription newly cleared) invalidates the cooldown."""
    retry = state.setdefault("listening_retry", {})
    stamps = state.setdefault("listening_retry_fingerprint", {})
    stamp = cl.stable_key(source)
    until = retry.get(stamp) or retry.get(binding(source), "")
    if not until:
        return False
    fp = cl.fingerprint(source, cl.classify_status(source))
    if stamps.get(stamp) and stamps[stamp] != fp:
        retry.pop(stamp, None); retry.pop(binding(source), None)
        stamps.pop(stamp, None)
        return False
    if until > now.isoformat():
        return True
    retry.pop(stamp, None); retry.pop(binding(source), None)
    stamps.pop(stamp, None)
    return False

def _set_retry(state, source, now):
    stamp = cl.stable_key(source)
    state.setdefault("listening_retry", {})[stamp] = \
        (now + timedelta(hours=6)).isoformat()
    state.setdefault("listening_retry_fingerprint", {})[stamp] = \
        cl.fingerprint(source, cl.classify_status(source))

def conversation_reason(source, allow_simulated=False, retry_after=""):
    """(ok, reason) for fetching/inspecting a conversation source now.
    Delegates to the one eligibility decision the registry also uses."""
    decision = cl.eligibility(source, retry_after=retry_after,
                              allow_simulated=allow_simulated)
    if not decision["eligible"]:
        return False, decision["reason"]
    if not safe(source.get("url", ""), source):
        return False, "url_not_pre_reviewed_https"
    return True, decision["reason"]

_BLOCKING_FLAGS = ("restricted", "waiting_permission", "awaiting_permission",
                   "requires_payment", "payment_required", "paywall",
                   "unpaid", "withdrawn", "permission_withdrawn",
                   "synthetic", "ai_generated", "ai_output",
                   "blind_reserved", "holdout", "simulated")

def derived_target(source, record, item=None):
    """Assess-compatible per-expression target derived from a source
    (and feed item, when present). Sense comes from the canonical
    record, never from the transcript. Blocking flags travel with the
    target so assess()/authorize() re-check the same eligibility."""
    item = item or {}
    slug = re.sub(r"[^a-z0-9]+", "-", norm(record["expression"])).strip("-")
    if item.get("item_id"):
        item_slug = re.sub(r"[^a-z0-9]+", "-",
                           norm(str(item["item_id"]))).strip("-")
        slug = f"{item_slug}:{slug}"
    merged = dict(source, **{k: v for k, v in item.items()
                             if k in _BLOCKING_FLAGS or k in
                             ("rights_status", "permission_status",
                              "payment_status", "status")})
    target = dict(id=f"{source['id']}:{slug}", source_id=source["id"],
        item_id=item.get("item_id"),
        expression=record["expression"], city=source["city"],
        country=source["country"], creator_family=source["creator_family"],
        url=item.get("url") or source["url"],
        caption_url=item.get("url") or source["url"],
        date=item.get("item_date") or source.get("item_date"),
        sense=record.get("sense"),
        origin_id=item.get("origin_id") or source.get("origin_id"),
        origin_checked=source.get("origin_checked"),
        city_evidence_ref=source.get("city_evidence_ref"),
        register=source.get("register", "unknown"),
        speech_mode=source.get("speech_mode", "interview"),
        formal_edited=bool(source.get("formal_edited")),
        rights="aggregate-only", split="research",
        participants_cleared=(source.get("rights_decision") or {}).get("participants_cleared"),
        geography_status=source.get("geography_status"),
        source_status=cl.classify_status(merged),
        rights_decision=source.get("rights_decision"))
    for flag in _BLOCKING_FLAGS:
        target[flag] = bool(merged.get(flag))
    return target

def conversation_targets(records, observations=None, config=None):
    """Derived targets for expressions already observed from a source.
    Disabled sources still re-derive so prior evidence is re-checked
    every cycle; expired/withdrawn/restricted rights then fail
    authorize()/vet() and assess() drops the candidate. No observation,
    no target."""
    cfg = json.loads(CONFIG.read_text()) if config is None else config
    sources = {s.get("id"): s for s in cfg.get("conversation_sources", [])}
    out, seen = [], set()
    for o in observations or []:
        source = sources.get(o.get("source_id"))
        if not source:
            continue
        item = {"item_id": o.get("item_id"), "url": o.get("url"),
                "item_date": o.get("date"), "origin_id": o.get("origin_id")}
        for r in records or []:
            if (r.get("place", {}).get("city") == source.get("city")
                    and norm(r["expression"]) == norm(o.get("expression"))
                    and not r.get("holdout")
                    and r.get("split", "research") == "research"):
                t = derived_target(source, r, item)
                # One target per source+expression+item url: feed items
                # from the same source keep separate bindings.
                key = (t["id"], t["url"], t["date"])
                if key not in seen:
                    seen.add(key); out.append(t)
    return out

def parse_conversation_blocks(text):
    """[(locator, block)] from [p.NNN] / [hh:mm:ss] markers or paragraphs.
    Locator is a page/timestamp/block reference, never transcript text."""
    plain = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", text or "")
    plain = re.sub(r"(?i)</(p|li|div|article|section|h[1-6])>", "\n\n", plain)
    plain = re.sub(r"<[^>]+>", " ", plain)
    import html as _html
    plain = _html.unescape(plain)
    parts = re.split(r"\[(p\.\s*\d+|(?:\d{1,2}:)?\d{2}:\d{2})\]\s*", plain)
    blocks = []
    if len(parts) > 2:
        for i in range(1, len(parts) - 1, 2):
            body = " ".join(parts[i + 1].split())
            if body:
                blocks.append((parts[i].replace(" ", ""), body))
        return blocks
    for i, para in enumerate(re.split(r"\n\s*\n", plain)):
        body = " ".join(para.split())
        if len(body) >= 20:
            blocks.append((f"block:{i}", body))
    return blocks

def inspect_conversation(source, records, text, run, item=None):
    """Direct inspection -> staged research observations (hashes only).

    Meaning is a hypothesis: only a block that evidences the intended
    sense in spontaneous use becomes possible-natural. Quotation,
    advertising, teaching, fiction and names are mention-class;
    ambiguous or other-sense use is its own class. Neither can become
    a research candidate or corroboration downstream. Reception is
    inferred only when the next block is a verified response from a
    different labelled participant."""
    item = item or {}
    fam = family_key(source["creator_family"], source["url"])
    rows = [r for r in records or []
            if r.get("place", {}).get("city") == source["city"]
            and not r.get("holdout") and r.get("split", "research") == "research"]
    out = []
    blocks = parse_conversation_blocks(text)
    speakers = [cl.speaker_of(body) for _, body in blocks]
    for idx, (locator, block) in enumerate(blocks):
        speaker_id, _ = speakers[idx]
        next_block = blocks[idx + 1][1] if idx + 1 < len(blocks) else ""
        next_speaker_id = speakers[idx + 1][0] if idx + 1 < len(blocks) else None
        # Verified response: both blocks labelled, different participants.
        response_verified = bool(speaker_id and next_speaker_id
                                 and speaker_id != next_speaker_id)
        for r in rows:
            if not contains_expression(block, r["expression"]):
                continue
            target = derived_target(source, r, item)
            ctx = classify_context(block, r["expression"])
            dims = cl.dimensions(
                dict(source, item_date=item.get("item_date")
                     or source.get("item_date")),
                r, block, next_block, ctx,
                reception_verified=response_verified,
                speaker_id=speaker_id, next_speaker_id=next_speaker_id)
            if ctx == "counter_evidence":
                pass
            elif dims["speech_mode_detail"] in cl.NON_NATURAL_MODES:
                ctx = "mention_or_list"
            elif dims["meaning_status"] != "supported":
                ctx = "ambiguous_sense"
            else:
                ctx = "possible_natural_use_needs_review"
            excerpt = sha256(norm(block).encode()).hexdigest()
            out.append(dict(
                id=sha256(f"{target['id']}|{target['url']}|{locator}|{excerpt}".encode()).hexdigest()[:16],
                run_id=run, expression=r["expression"], city=source["city"],
                country=source["country"], family=fam,
                creator_family=source["creator_family"], url=target["url"],
                source_id=source["id"], item_id=item.get("item_id"),
                transcript_target_id=target["id"],
                target_binding=binding(target), inspection_basis="direct",
                locator=locator, context=ctx, date=target["date"],
                register=source.get("register", "unknown"),
                speech_mode=source.get("speech_mode", "interview"),
                formal_edited=bool(source.get("formal_edited")),
                explicit_natural=ctx == "possible_natural_use_needs_review",
                natural_use=False, qualifying_strand=False,
                qualifying_for_tier=False, production_use=False,
                rights="aggregate-only", split="research",
                rights_decision=source.get("rights_decision"),
                origin_id=target["origin_id"],
                origin_checked=source.get("origin_checked"),
                speaker_id=speaker_id,
                simulated=bool(source.get("simulated")),
                excerpt_hash=excerpt[:16], status="staged_research_only",
                dimensions=dims, reception=dims["reception"]))
    return out

def parse_feed_items(raw, source):
    """Items from a cleared RSS/JSON feed. Each item inherits the source
    clearance; item-level blocking flags (JSON _write_local block) are
    carried through and re-checked before that item is fetched."""
    text = raw.decode("utf-8-sig")
    items = []
    if text.lstrip().startswith("{"):
        data = json.loads(text)
        for it in data.get("items", []):
            extra = it.get("_write_local") or {}
            items.append(dict(
                item_id=str(it.get("id") or it.get("url") or ""),
                url=it.get("url") or it.get("external_url") or "",
                item_date=str(it.get("date_published") or "")[:10] or None,
                origin_id=extra.get("origin_id"),
                **{k: extra[k] for k in _BLOCKING_FLAGS if k in extra}))
        return [i for i in items if i["item_id"] and i["url"]]
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise ValueError("doctype")
    root = ET.fromstring(text)
    for node in root.findall("./channel/item"):
        guid = (node.findtext("guid") or "").strip()
        link = (node.findtext("link") or "").strip()
        if not guid or not link:
            continue
        published = node.findtext("pubDate")
        item_date = None
        if published:
            try:
                item_date = parsedate_to_datetime(published).date().isoformat()
            except Exception:
                item_date = None
        items.append(dict(item_id=guid, url=link, item_date=item_date,
                          origin_id=None))
    return items

def _inspect_text(source, records, text, run, item, stats, state, goals,
                  history, digests, audio_seconds=None,
                  audio_basis=None):
    """Shared staging path for a single item or one feed item."""
    uid = source.get("id", "unknown")
    digest = sha256(json.dumps(
        [norm(b) for _, b in parse_conversation_blocks(text)]).encode()).hexdigest()
    stamp = cl.stable_key(source) + ":" + sha256(
        f"{(item or {}).get('item_id') or source['url']}|{digest}".encode()
    ).hexdigest()[:16]
    if digest in digests:
        history[stamp] = dict(run=run, source_id=uid,
                              item_id=(item or {}).get("item_id"),
                              duplicate=True,
                              simulated=bool(source.get("simulated")),
                              production_use=False)
        return "duplicate_content_syndication", 0
    candidates = inspect_conversation(source, records, text, run, item)
    rows = {norm(r["expression"]): r for r in records
            if r.get("place", {}).get("city") == source["city"]}
    candidates = [o for o in candidates
                  if authorize(derived_target(
                      source, rows[norm(o["expression"])], item))]
    accepted, rejected = gate_observations(candidates,
                                           state.get("observations", []))
    state.setdefault("observations", []).extend(accepted)
    for k2, v in rejected.items():
        stats["conversation_rejected"][k2] = \
            stats["conversation_rejected"].get(k2, 0) + v
    if accepted:
        state.setdefault("knowledge_history", []).append(dict(
            run=run, source_id=uid, before="research_candidates_unchanged",
            after=f"staged_{len(accepted)}_research_observations",
            simulated=bool(source.get("simulated")),
            production_use=False))
    history[stamp] = dict(
        run=run, source_id=uid, item_id=(item or {}).get("item_id"),
        content_digest=digest,
        observations=[o["id"] for o in accepted],
        audio_seconds_processed=audio_seconds,
        audio_duration_basis=audio_basis,
        clip_id=stamp if audio_basis else None,
        simulated=bool(source.get("simulated")), production_use=False)
    digests.add(digest)
    for o in accepted:
        k = (norm(o["city"]), norm(o["expression"]))
        if o["context"] == "counter_evidence":
            goals[k] = "resolve_conflict"
        elif o["context"] == "possible_natural_use_needs_review":
            goals.setdefault(k, "seek_independent_origin")
        elif o["context"] == "ambiguous_sense":
            goals.setdefault(k, "investigate_meaning")
    return f"inspected_{len(accepted)}", len(accepted)

def _fetch_item_text(source, url, read):
    """(text, audio_seconds, audio_basis) for one eligible item URL."""
    raw = checked(url, source, read, 12_000_000)
    fmt = source.get("format", "")
    if raw[:4] == b"%PDF" or fmt == "pdf":
        return cl.pdf_text(raw), None, None  # fail-closed if no text
    if fmt in ("vtt", "srt", "subtitles", "captions"):
        text_raw = raw.decode("utf-8-sig")
        cues = parse_cues(text_raw)
        if not cues:
            raise ValueError("no_cues")
        text = "\n\n".join(
            f"[{int(sec)//3600:02d}:{int(sec)%3600//60:02d}:{int(sec)%60:02d}] {t}"
            for sec, t in cues)
        span = cl.cue_span_seconds(text_raw)
        return text, span, ("cue_end" if span is not None else "unavailable")
    if fmt == "audio":
        if source["rights_decision"].get("audio_transcription") is not True:
            raise PermissionError("audio_transcription_not_cleared")
        cues, duration = transcribe_with_duration(raw)
        if not cues:
            raise ValueError("no_asr_cues")
        text = "\n\n".join(
            f"[{int(sec)//3600:02d}:{int(sec)%3600//60:02d}:{int(sec)%60:02d}] {t}"
            for sec, t in cues)
        return text, duration, ("asr_segment_end" if duration is not None
                                else "unavailable")
    return raw.decode("utf-8-sig"), None, None

def conversation_cycle(state, records, run, cfg, read, goals, stats):
    """Inspect eligible conversation sources; blocked ones fall back to
    cooldown and never block other sources or general discovery. A
    blocked source makes zero requests and leaves eligible ones running."""
    sources = cfg.get("conversation_sources", [])
    allow_simulated = cfg.get("allow_simulated") is True
    stats["conversation_sources"] = len(sources)
    stats["conversation_enabled"] = sum(s.get("enabled") is True for s in sources)
    stats["conversation_items"] = 0
    stats["conversation_observations"] = 0
    stats["conversation_rejected"] = {}
    stats["conversation_status"] = {}
    history = state.setdefault("conversation_history", {})
    retry = state.setdefault("listening_retry", {})
    now = datetime.now(timezone.utc)
    digests = {v.get("content_digest") for v in history.values()
               if isinstance(v, dict)}
    seen_items = {(v.get("source_id"), v.get("item_id"))
                  for v in history.values() if isinstance(v, dict)
                  and v.get("item_id")}
    for source in sources:
        uid = source.get("id", "unknown")
        ok, reason = conversation_reason(source,
                                         allow_simulated=allow_simulated)
        if not ok:
            stats["conversation_status"][uid] = reason
            continue
        # Prior signals steer only while rights/geography still pass.
        for o in state.get("observations", []):
            if o.get("source_id") == uid:
                k = (norm(o["city"]), norm(o["expression"]))
                if o.get("context") == "counter_evidence":
                    goals[k] = "resolve_conflict"
                elif o.get("context") == "possible_natural_use_needs_review":
                    goals.setdefault(k, "seek_independent_origin")
                elif o.get("context") == "ambiguous_sense":
                    goals.setdefault(k, "investigate_meaning")
        # One stable key for retry and registry lookup.
        stamp = cl.stable_key(source)
        legacy_stamp = binding(source)
        if source.get("format") not in ("feed", "rss", "json_feed") and \
                (legacy_stamp in history or
                 any(isinstance(v, dict) and v.get("source_id") == uid
                     and not v.get("item_id") and not v.get("blocked")
                     for v in history.values())):
            stats["conversation_status"][uid] = "repeat_no_new"
            continue
        if _retry_active(state, source, now):
            stats["conversation_status"][uid] = "cooldown"
            continue
        try:
            if source.get("format") in ("feed", "rss", "json_feed"):
                raw = checked(source["url"], source, read, 12_000_000)
                items = parse_feed_items(raw, source)
                new_items = [i for i in items
                             if (uid, i["item_id"]) not in seen_items]
                if not new_items:
                    stats["conversation_status"][uid] = "repeat_no_new"
                    continue
                statuses = []
                for item in new_items:
                    merged = dict(source, url=item["url"],
                                  item_date=item.get("item_date")
                                  or source.get("item_date"),
                                  origin_id=item.get("origin_id")
                                  or f"{source.get('origin_id')}:{item['item_id']}")
                    for flag in _BLOCKING_FLAGS:
                        if flag in item:
                            merged[flag] = item[flag]
                    item_ok, item_reason = conversation_reason(
                        merged, allow_simulated=allow_simulated)
                    if not item_ok or not safe(item["url"], source):
                        # Blocked item: zero requests for it, others run.
                        statuses.append("item_blocked_" + item_reason)
                        history[stamp + ":blocked:" + sha256(
                            item["item_id"].encode()).hexdigest()[:12]] = dict(
                            run=run, source_id=uid, item_id=item["item_id"],
                            blocked=item_reason,
                            simulated=bool(source.get("simulated")),
                            production_use=False)
                        seen_items.add((uid, item["item_id"]))
                        continue
                    text, audio_s, audio_basis = _fetch_item_text(
                        source, item["url"], read)
                    item = dict(item, origin_id=merged["origin_id"])
                    status, n = _inspect_text(
                        source, records, text, run, item, stats, state,
                        goals, history, digests, audio_s, audio_basis)
                    statuses.append(status)
                    seen_items.add((uid, item["item_id"]))
                    if status.startswith("inspected_"):
                        stats["conversation_items"] += 1
                        stats["conversation_observations"] += n
                stats["conversation_status"][uid] = ",".join(statuses) \
                    or "repeat_no_new"
            else:
                text, audio_s, audio_basis = _fetch_item_text(
                    source, source["url"], read)
                status, n = _inspect_text(
                    source, records, text, run, None, stats, state, goals,
                    history, digests, audio_s, audio_basis)
                stats["conversation_status"][uid] = status
                if status.startswith("inspected_"):
                    stats["conversation_items"] += 1
                    stats["conversation_observations"] += n
        except Exception as exc:
            _set_retry(state, source, now)
            stats["conversation_status"][uid] = "blocked_" + type(exc).__name__
    stats["source_status_counts"] = cl.registry_update(
        state, sources + cfg.get("opportunities", []), run)
    cl.curiosity_enqueue(state, cl.findings_from(
        [o for o in state.get("observations", []) if o.get("run_id") == run],
        []), run)
    stats["conversation_targets"] = conversation_targets(
        records, state.get("observations", []), cfg)
    return stats, goals

def cycle(state, records, run, config=None, read=download, asr=transcribe):
    cfg = json.loads(CONFIG.read_text()) if config is None else config
    ledger = state.setdefault("listening_history", {})
    stats = dict(opportunities=len(cfg["opportunities"]), feeds={}, new_episodes=0,
                 new_signals=0, production_use=False)
    stats["verify_open_terms"] = sum(x.get("queue") == "verify_open_terms" for x in cfg["opportunities"])
    stats["waiting_access"] = stats["opportunities"] - stats["verify_open_terms"]
    goals = {}
    stats, goals = conversation_cycle(state, records, run, cfg, read, goals, stats)
    if not cfg["approved_feeds"]:
        return stats, goals
    retry = state.setdefault("listening_retry", {})
    now = datetime.now(timezone.utc)
    # Known working feeds before retries. No permission-dependent item is fetched.
    for t in sorted(cfg["approved_feeds"],
                    key=lambda x: cl.stable_key(x) in retry):
        uid = t.get("id","unknown")
        try:
            # Explicit blockers (restricted/unpaid/waiting/withdrawn/
            # expired/blind/synthetic) make zero requests, robots too.
            if cl.blocking_reason(t) or not allowed(t):
                stats["feeds"][uid] = "restricted"
                continue
            saved = ledger.setdefault(binding(t), {})
            expressions = {r["expression"] for r in records if r["place"].get("city")==t["city"]
                           and not r.get("holdout") and r.get("split","research")=="research"}
            if not expressions:
                stats["feeds"][uid] = "no_research_targets"
                continue
            for entry in saved.values():
                for expression in entry["signals"]:
                    if expression in expressions:
                        k = norm(t["city"]), norm(expression)
                        if entry["signals"][expression]["cue"] == "counter_evidence":
                            goals[k] = "resolve_conflict"
                        else:
                            goals.setdefault(k, "seek_local_conversation")
            if _retry_active(state, t, now):
                stats["feeds"][uid] = "cooldown"
                continue
            raw = checked(t["url"], t, read).decode("utf-8-sig")
            if "<!DOCTYPE" in raw or "<!ENTITY" in raw:
                raise ValueError("doctype")
            items = ET.fromstring(raw).findall("./channel/item")
            if not items:
                raise ValueError("empty feed")
            stats["feeds"][uid] = "no_new_episode"
            # Rotate after failure so a broken latest episode cannot block the feed.
            cursor = state.setdefault("listening_cursor", {}).get(uid,0) % len(items)
            for i in range(len(items)):
                index = (cursor+i)%len(items)
                item = items[index]
                guid = (item.findtext("guid") or "").strip()
                if not guid:
                    continue
                eid = sha256(guid.encode()).hexdigest()
                if eid in saved:
                    continue
                state["listening_cursor"][uid] = index+1
                published = parsedate_to_datetime(item.findtext("pubDate"))
                if not published.tzinfo or published > datetime.now(timezone.utc):
                    raise ValueError("date")
                try:
                    mode, cues = inspect(item, t, read, asr)
                except Exception:
                    # Try the next episode on the following cycle. If there is
                    # no alternative, back off before checking this feed again.
                    if len(items) > 1:
                        stats["feeds"][uid] = "rotate_episode"
                        break
                    raise
                # Syndication or a changed GUID must not inflate the research delta.
                digest = sha256(json.dumps([norm(text) for _, text in cues]).encode()).hexdigest()
                if any(old.get("content_digest") == digest for old in saved.values()):
                    saved[eid] = dict(run=run, duplicate=True, signals={}, production_use=False)
                    stats["feeds"][uid] = "duplicate_content"
                    break
                signals = {}
                for seconds, text in cues:
                    for expr in expressions:
                        ctx = classify_context(text, expr)
                        if ctx == "no_match" or (expr in signals and ctx != "counter_evidence"):
                            continue
                        signals[expr] = dict(seconds=int(seconds), cue=ctx,
                            digest=sha256(norm(text).encode()).hexdigest())
                saved[eid] = dict(run=run, content_digest=digest, published=published.isoformat(), mode=mode,
                    signals=signals, city_verified=False, production_use=False)
                state["listening_cursor"][uid] = 0
                stats["new_episodes"] += 1
                stats["new_signals"] += len(signals)
                stats["feeds"][uid] = mode
                break
        except Exception as exc:
            _set_retry(state, t, now)
            stats["feeds"][uid] = "blocked_"+type(exc).__name__
    return stats, goals


def steer(rows, goals):
    return [dict(r, research_goal=goals[key(r)]) if key(r) in goals and
            r.get("research_goal") in (None,"seek_authorized_context") else r for r in rows]


def prioritize_open(rows):
    """Prefer reusable discovery without overriding conflict or corroboration goals."""
    return [dict(r, research_goal="verify_open_terms")
            if r.get("research_goal") in (None,"seek_authorized_context") else r for r in rows]
