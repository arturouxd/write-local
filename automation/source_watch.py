"""Parallel URL-only discovery. No content fetch, geographic inference or promotion."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
import json, re
from policy import family_key, blind_reserved, contains_expression, rights_decision_ok

ROOT = Path(__file__).resolve().parent
PROVIDERS = {"youtube_data_api", "tavily_search", "exa_search"}


def public_url(url):
    # Keep stable article paths only. Drop credentials, user IDs in query
    # strings and fragments. YouTube's public video ID is the only exception.
    try:
        p = urlsplit(url)
        host = (p.hostname or "").lower()
        if (p.scheme != "https" or p.username is not None or p.port is not None
                or not re.fullmatch(r"[a-z0-9.-]+[.][a-z]{2,}",host)
                or len(url)>1500 or any(c.isspace() for c in url)):
            return ""
        if host in {"www.youtube.com","youtube.com"}:
            match = re.search(r"(?:^|&)v=([a-zA-Z0-9_-]{11})(?:&|$)",p.query)
            return "https://www.youtube.com/watch?v="+match[1] if match and p.path=="/watch" else ""
        if p.query or not p.path.strip("/") or not re.search(r"[A-Za-z0-9]",p.path):
            return ""
        return "https://" + host + p.path.rstrip("/")
    except (ValueError, TypeError, AttributeError):
        return ""


def collect(stats, route, row, url, title, rights):
    if route not in PROVIDERS or row.get("holdout") or row.get("split","research")!="research":
        return
    if row.get("city") not in ("Cuenca","Mendoza"):
        return
    if not rights_decision_ok({"rights_decision":rights})[0]:
        return
    link = public_url(url)
    if not link or blind_reserved(family_key("",link)):
        return
    # A query is not proof of location. Prioritize local publishers or
    # conversation formats, even when an expression is absent from the title.
    city = row["city"]
    host = urlsplit(link).hostname
    local = {"Cuenca": ("elmercurio.com.ec","cuenca.gob.ec"),
             "Mendoza": ("ciudaddemendoza.gob.ar","losandes.com.ar","diariouno.com.ar")}
    if not (any(host == h or host.endswith("."+h) for h in local[city]) or
            contains_expression(title,city) or
            any(contains_expression(title,t) for t in ("entrevista","conversación","testimonio","historia oral"))):
        return
    stats.setdefault("_links",[]).append({"url":link, "target_city":row["city"],
        "target":row["expression"], "provider":route})


def update(state, stats, run_id, seeds=None, registered=None):
    # Keep URL-only leads apart from observations, language claims and accepted sources.
    entries = state.setdefault("source_watch",{})
    if seeds is None:
        seeds = json.loads((ROOT/"source-watch.json").read_text())
    if registered is None:
        registered = json.loads((ROOT.parent/"data/sources-registry.json").read_text())["sources"]
    known = {public_url(x.get("url","")) for x in registered + state.get("observations",[])}
    added = Counter()
    families = {v["family"] for v in entries.values()}
    pre = len(families)
    rows = list(seeds)
    for st in stats:
        rows.extend(st.pop("_links",[]))
    for item in rows:
        url = public_url(item["url"])
        if not url or url in known:
            continue
        fam = family_key("",url)
        if blind_reserved(fam) or (item.get("publisher") and blind_reserved(family_key(item["publisher"],url))):
            continue
        uid = sha256(url.encode()).hexdigest()[:24]
        if uid in entries:
            continue
        entries[uid] = dict(item, url=url, family=fam, first_run=run_id,
                            status="pending_rights_and_location",production_use=False)
        families.add(fam)
        added[item["provider"]] += 1
    for item in entries.values():
        if item["url"] in known:
            item["status"] = "already_recorded"
    pending = [v for v in entries.values() if v["status"] == "pending_rights_and_location"]
    return {"new_urls":sum(added.values()),"new_by_provider":dict(added),
            "pending_urls":len(pending),"new_domain_families":len(families)-pre,
            "pending_by_search_city":dict(Counter(v["target_city"] for v in pending)),
            "production_use":False}


def steer_unresolved(rows, state):
    """Use existing slots to look for context. Never fetch a lead URL."""
    gaps = {(v["target_city"], v["target"]) for v in state.get("source_watch",{}).values()
            if v.get("status") == "pending_rights_and_location"}
    return [dict(r, research_goal="seek_authorized_context")
            if not r.get("research_goal") and (r["city"],r["expression"]) in gaps
            else r for r in rows]
