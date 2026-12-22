#!/usr/bin/env python3
"""Write Local independent automation engine. Stdlib only, no AI, no secrets.

Repo-owned: runs anywhere Python 3.10+ runs (GitHub Actions, Render cron,
any server, a laptop). Staged only: never writes canonical data, never
promotes claims. State is one JSON file; every write is idempotent by
content hash, blocked jobs retry after a date, replay adds no duplicates.

Principle (Arturo, 2026-12-21): Write Local must possess the ability to
operate, learn and evolve independently of the individuals, AI assistants
and development platforms that created it.
"""
import argparse, hashlib, html, json, os, re, sys, urllib.request, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from policy import blind_reserved, classify_context, contains_expression, family_key, norm, seen_keys, vet
from transcript import inspect_transcript
from discovery import plan as discovery_plan
from fetch_routes import inspect_route, load_routes

HERE = Path(__file__).resolve().parent
UA = "WriteLocal-Research/1.0 (+https://github.com/arturouxd/write-local)"

def now():
    return datetime.now(timezone.utc).isoformat()

def load(p, default):
    try: return json.loads(Path(p).read_text())
    except FileNotFoundError: return default
    except Exception: return default

def load_state(p):
    """State is never silently reset: a truncated/corrupt state file must
    not overwrite the last good state. Missing file = fresh state;
    corrupt file = raise, leaving the file untouched for recovery."""
    p = Path(p)
    if not p.exists(): return {"jobs": {}, "observations": [], "runs": []}
    data = json.loads(p.read_text())  # raises on truncated/corrupt JSON
    if not isinstance(data, dict) or not data \
            or not isinstance(data.get("observations", []), list) \
            or not isinstance(data.get("jobs", {}), dict) \
            or not isinstance(data.get("runs", []), list):
        raise ValueError("state file malformed: refusing to overwrite")
    data.setdefault("jobs", {}); data.setdefault("observations", []); data.setdefault("runs", [])
    return data

def save(p, data):
    """Atomic save: write temp in same dir, fsync, validate round-trip,
    keep .bak of previous good state, then replace."""
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True)
    json.loads(text)  # validate before touching disk state
    tmp = p.with_suffix(p.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
    os.chmod(tmp, 0o600)
    if p.exists():
        try:
            json.loads(p.read_text())
            bak = p.with_suffix(p.suffix + ".bak")
            bak.write_bytes(p.read_bytes()); os.chmod(bak, 0o600)
        except Exception:
            pass  # previous state already corrupt; do not block recovery save
    tmp.replace(p)

def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(2_000_000).decode("utf-8", "ignore")

def text_blocks(page):
    page = re.sub(r"(?is)<(script|style|nav|footer)[^>]*>.*?</\1>", " ", page)
    blocks = re.split(r"(?i)</(p|li|h[1-6]|div|article|section)>", page)
    out = []
    for b in blocks:
        t = html.unescape(re.sub(r"<[^>]+>", " ", b))
        t = " ".join(t.split())
        if 20 <= len(t) <= 2000: out.append(t)
    return out

def run_cycle(targets, state, fetch_fn=fetch, max_targets=4):
    run_id = uuid.uuid4().hex[:8]
    seen = seen_keys(state.get("observations", []))
    pending, log = [], []
    for t in targets:
        job = state.setdefault("jobs", {}).get(t["id"], {})
        if job.get("status") == "done": continue
        if job.get("retry_after") and job["retry_after"] > now(): continue
        pending.append(t)
    for t in pending[:max_targets]:
        cand = dict(t); cand.setdefault("rights", "aggregate-only"); cand.setdefault("split", "research")
        ok, reason = vet(cand, seen)
        fam = family_key(t.get("creator_family", ""), t.get("url", ""))
        if not ok:
            log.append({"target": t["id"], "result": reason}); continue
        try:
            page = fetch_fn(t["url"])
        except Exception as e:  # blocked: retry in 24h, never crash cycle
            state["jobs"][t["id"]] = {"status": "blocked", "error": type(e).__name__,
                "retry_after": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()}
            log.append({"target": t["id"], "result": "blocked_retry_24h"}); continue
        hits = 0; natural_hits = 0
        for i, block in enumerate(text_blocks(page)):
            if not contains_expression(block, t["expression"]): continue
            ctx = classify_context(block, t["expression"])
            oid = hashlib.sha256(f"{t['id']}|{i}|{norm(block)[:200]}".encode()).hexdigest()[:16]
            if any(o["id"] == oid for o in state["observations"]): continue
            state["observations"].append({
                "id": oid, "run_id": run_id, "expression": t["expression"],
                "city": t["city"], "family": fam, "url": t["url"],
                "locator": f"block:{i}", "context": ctx,
                "status": "context_needed", "production_use": False,
                "rights": "aggregate-only", "observed_at": now(),
                "excerpt_hash": hashlib.sha256(norm(block).encode()).hexdigest()[:16]})
            hits += 1
            if ctx == "possible_natural_use_needs_review": natural_hits += 1
        state["jobs"][t["id"]] = {"status": "done", "hits": hits, "at": now()}
        if natural_hits: seen.add((norm(t["expression"]), norm(t["city"]), fam))
        log.append({"target": t["id"], "result": f"done_hits_{hits}"})
    state.setdefault("runs", []).append({"run_id": run_id, "at": now(), "log": log,
        "promotions": 0, "production_use": False})
    return run_id, log

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", default=str(HERE / "targets.json"))
    ap.add_argument("--state", default=str(HERE / "state" / "state.json"))
    ap.add_argument("--max-targets", type=int, default=4)
    ap.add_argument("--transcript-targets", default=str(HERE / "transcript-targets.json"))
    a = ap.parse_args()
    targets = json.loads(Path(a.targets).read_text()) if Path(a.targets).exists() else []
    state = load_state(a.state)
    run_id, log = run_cycle(targets, state, max_targets=a.max_targets)
    # Transcript pipeline: only public caption_url fetched; access gaps logged staged.
    seen=seen_keys(state.get('observations',[]))
    for t in (json.loads(Path(a.transcript_targets).read_text()) if Path(a.transcript_targets).exists() else []):
        _ok,_why = vet(dict(t, expression=t.get("expression",""), city=t.get("city",""),
                            creator_family=t.get("creator_family",""), url=t.get("caption_url") or t.get("url","https://x"),
                            rights=t.get("rights","aggregate-only"), split=t.get("split","research")), set())
        if not _ok and _why.split(":")[0] in ("holdout_restricted","rights_pending_or_restricted","rights_not_aggregate_only","not_research_split"):
            log.append({"target":t["id"],"result":"restricted:"+_why});continue
        if not t.get("caption_url"):
            log.append({"target":t["id"],"result":"transcript_access_gap:"+str(t.get("access","no_caption_url"))});continue
        try: text=fetch(t["caption_url"])
        except Exception as e:
            log.append({"target":t["id"],"result":"transcript_blocked:"+type(e).__name__});continue
        obs,reason=inspect_transcript(t,text,seen)
        for o in obs:
            if not any(x["id"]==o["id"] for x in state["observations"]):
                o["run_id"]=run_id;state["observations"].append(o)
        log.append({"target":t["id"],"result":reason})
    # Discovery plan rotation (v83): staged queries only, no fetch/promotion.
    dp = discovery_plan(offset=state.get("discovery_offset",0), limit=24)
    state["discovery_offset"]=dp["next_offset"]
    state.setdefault("discovery_plans",[]).append({"run_id":run_id,"offset":dp["offset"],
        "expressions":[i["expression"] for i in dp["items"]],
        "queries":sum(len(i["queries"]) for i in dp["items"]),"production_use":False})
    state["discovery_plans"]=state["discovery_plans"][-50:]
    log.append({"target":"discovery_plan","result":f"staged_{len(dp['items'])}_expressions"})
    # Direct-fetch routes (v84): known local RSS/sitemaps/feeds, robots-respecting,
    # rate-limited, staged candidates only. Expressions from this cycle's plan.
    exprs=dp["items"]  # items carry expression+city+country+neighborhood
    seen=seen_keys(state.get('observations',[]))
    for route in load_routes():
        try:
            obs,reason=inspect_route(route,exprs,seen)
        except Exception as e:
            log.append({"target":route.get("id","?"),"result":"route_error:"+type(e).__name__});continue
        for o in obs:
            if not any(x["id"]==o["id"] for x in state["observations"]):
                o["run_id"]=run_id;state["observations"].append(o)
        log.append({"target":route["id"],"result":reason})
    if state.get("runs"): state["runs"][-1]["log"]=log
    save(a.state, state)
    print(json.dumps({"run_id": run_id, "log": log, "promotions": 0,
                      "production_use": False}, ensure_ascii=False))

if __name__ == "__main__":
    main()
