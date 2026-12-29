"""Permission-scoped RSS monitoring. All signals are research prompts only."""
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from functools import lru_cache
from hashlib import sha256
import json, os, re, subprocess, time, urllib.request
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from fetch_routes import robots_allows, UA, HOST_DELAY_S
from speech_context import NoRedirect
from policy import vet, classify_context, norm
from research_feedback import binding, key
from transcript import parse_cues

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


def cycle(state, records, run, config=None, read=download, asr=transcribe):
    cfg = json.loads(CONFIG.read_text()) if config is None else config
    ledger = state.setdefault("listening_history", {})
    stats = dict(opportunities=len(cfg["opportunities"]), feeds={}, new_episodes=0,
                 new_signals=0, production_use=False)
    stats["verify_open_terms"] = sum(x.get("queue") == "verify_open_terms" for x in cfg["opportunities"])
    stats["waiting_access"] = stats["opportunities"] - stats["verify_open_terms"]
    goals = {}
    if not cfg["approved_feeds"]:
        return stats, goals
    retry = state.setdefault("listening_retry", {})
    now = datetime.now(timezone.utc)
    # Known working feeds before retries. No permission-dependent item is fetched.
    for t in sorted(cfg["approved_feeds"], key=lambda x: binding(x) in retry):
        uid = t.get("id","unknown")
        try:
            if t.get("requires_payment") or t.get("waiting_permission") or not allowed(t):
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
            stamp = binding(t)
            if retry.get(stamp, "") > now.isoformat():
                stats["feeds"][uid] = "cooldown"
                continue
            retry.pop(stamp, None)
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
            retry[binding(t)] = (now + timedelta(hours=6)).isoformat()
            stats["feeds"][uid] = "blocked_"+type(exc).__name__
    return stats, goals


def steer(rows, goals):
    return [dict(r, research_goal=goals[key(r)]) if key(r) in goals and
            r.get("research_goal") in (None,"seek_authorized_context") else r for r in rows]


def prioritize_open(rows):
    """Prefer reusable discovery without overriding conflict or corroboration goals."""
    return [dict(r, research_goal="verify_open_terms")
            if r.get("research_goal") in (None,"seek_authorized_context") else r for r in rows]
