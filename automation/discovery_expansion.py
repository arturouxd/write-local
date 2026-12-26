#!/usr/bin/env python3
"""Discovery expansion (v106): podcast/radio, local feeds, curiosity,
source-graph crawl, reviewer intake, ASR status, plain channel metrics.

Free first, $0, automatic spending disabled. No signup/key. Metadata
only: titles, feed URLs, transcript-tag URLs, guest/author names from
feed metadata, domains. No transcript/episode text stored. Every fetch
is rights/robots/blind/family gated; uncleared candidates are staged
in the graph with zero requests. Reviewer intake strips personal data
unless explicit public consent. ASR is status-only until authorized
media + local model exist. YouTube stays adapter-ready for a free key.
"""
import hashlib, json, os, re
from collections import Counter
from urllib.parse import urlparse

from policy import blind_reserved, contains_expression, family_key, norm

PLATFORM_DOMAINS = {
    "open.spotify.com": "spotify_platform_no_public_feed",
    "creators.spotify.com": "spotify_platform_no_public_feed",
    "ivoox.com": "ivoox_platform_feed_rights_unverified",
    "castbox.fm": "castbox_platform_feed_rights_unverified",
    "pocketcasts.com": "pocketcasts_platform_no_public_feed",
    "podcastrepublic.net": "aggregator_not_origin",
    "podcastdex.com": "aggregator_not_origin",
}
FEED_PATTERNS = ("/feed", "/feed/", "/rss", "/rss.xml", "/podcast/feed",
                 "/feed/podcast", "/sitemap.xml")
LOCAL_KIND_WORDS = {
    "municipal": ("municipal", "municipalidad", "gobierno", "gobierno autonomo",
                  "ciudad", "cuencaendatos", "datos.", "transparencia"),
    "school_university": ("universidad", "university", "colegio", "escuela",
                          "school", "uazuay", "ucacue", "uncuyo", "umaza"),
    "sports": ("deporte", "deportes", "futbol", "fútbol", "club", "liga",
               "sports", "estadio"),
    "local_business": ("comercio", "mercado", "tienda", "business", "ads",
                       "publicidad", "camara de comercio", "cámara"),
}
_STOP = set("de la el los las un una unos unas en y o a del al con por para que es se su sus como más mas "
            "cuenca mendoza ecuador argentina the of and in to for with on radio podcast episodio "
            "entrevista programa noticias nuevo nueva".split())


def _domain(url):
    return urlparse(url or "").netloc.replace("www.", "").lower()


def _candidate(url, kind, via, city=None, country=None, blocked=None):
    domain = _domain(url)
    fam = family_key(via or "", url) if url else "unknown"
    if not blocked and (blind_reserved(fam) or blind_reserved(family_key("", url))):
        blocked = "blind_family_reserved_not_fetched"
    return {"url": url, "kind": kind, "via": via, "domain": domain,
            "city": city, "country": country, "family": fam,
            "status": "staged_source_candidate", "canonical": False,
            "gate": "robots+rights+blind+family before fetch",
            "blocked_reason": blocked,
            "requests_made": 0}


def podcast_radio_candidates(sources=None):
    """Registered radio/podcast sources -> staged feed candidates.
    Apple IDs get an iTunes lookup candidate (feedUrl discovery);
    platform pages are honest blocked nodes; own domains get standard
    feed-pattern candidates. Zero requests here: staging only."""
    if sources is None:
        from source_channels import load_registry
        sources = load_registry()
    rows = [s for s in sources if s.get("type") == "living-radio-podcast"
            or "podcast" in str(s.get("format") or "")
            or "radio" in str(s.get("format") or "")]
    candidates, blocked = [], Counter()
    for s in rows:
        url = s.get("url") or ""
        domain = _domain(url)
        place = s.get("place") or {}
        city, country = place.get("city"), place.get("country")
        via = s.get("name")
        m = re.search(r"/id(\d{6,})", url)
        if "podcasts.apple.com" in domain and m:
            candidates.append(_candidate(
                f"https://itunes.apple.com/lookup?id={m.group(1)}",
                "apple_podcast_lookup_feed_discovery", via, city, country))
        elif domain in PLATFORM_DOMAINS:
            blocked[PLATFORM_DOMAINS[domain]] += 1
            candidates.append(_candidate(url, "podcast_platform_page", via,
                                         city, country,
                                         blocked=PLATFORM_DOMAINS[domain]))
        elif domain:
            for pat in FEED_PATTERNS[:4]:
                candidates.append(_candidate(f"https://{domain}{pat}",
                                             "podcast_radio_feed_pattern",
                                             via, city, country))
        else:
            blocked["no_url"] += 1
    # dedupe by url, pilot cities first
    seen, uniq = set(), []
    for c in sorted(candidates,
                    key=lambda c: (c["city"] not in ("Cuenca", "Mendoza"),
                                   c["url"])):
        if c["url"] in seen:
            continue
        seen.add(c["url"]); uniq.append(c)
    return {"registered_radio_podcast": len(rows),
            "candidates": uniq[:200], "candidate_count": len(uniq),
            "blocked_reasons": dict(blocked),
            "note": "staged only; fetch after robots/rights/blind/family gate; "
                    "transcript tags metadata only"}


def scan_feed_transcript_tags(routes, selected, seen, fetch_fn=None,
                              max_feeds=3):
    """Cleared RSS/podcast routes: episode titles + podcast:transcript
    tag URLs + guest/author metadata. Extends v103 scanner (which
    required kind=podcast_rss, none cleared) to any rights-cleared
    feed route. Metadata only; transcript text never fetched here."""
    from discovery_search import _candidate as obs_candidate, _finish, \
        _new_stats, _vet_candidate
    from fetch_routes import parse_feed, robots_allows
    stats = _new_stats("podcast_radio_transcript_tags")
    stats["titles"] = []
    staged, edges, guests = [], [], Counter()
    cleared = [r for r in routes or []
               if r.get("kind") in ("rss", "podcast_rss", "podcast_feed")
               and (r.get("rights_decision") or {}).get("status")
               == "cleared_for_inspection"]
    stats["cleared_feeds"] = len(cleared)
    if not cleared:
        stats["errors"]["no_cleared_feed_route"] = 1
        return staged, _finish(stats), {"edges": edges, "guests": {}}
    exprs = [(i["expression"], i["city"], i.get("country"))
             for i in selected or []]
    for route in cleared[:max_feeds]:
        if blind_reserved(family_key(route.get("creator_family", ""),
                                     route.get("url", ""))):
            stats["rejected"]["blind_reserved"] += 1
            continue
        allowed, _why = robots_allows(route["url"], fetch_fn=fetch_fn)
        if not allowed:
            stats["errors"]["robots_disallow"] += 1
            continue
        stats["searched"] += 1
        stats["queries"].append(route["id"])
        try:
            from fetch_routes import _fetch
            body = _fetch(route["url"], fetch_fn=fetch_fn)
        except Exception as e:
            stats["errors"][type(e).__name__] += 1
            continue
        items = parse_feed(body)
        tags = re.findall(r'<podcast:transcript[^>]+url="([^"]+)"', body or "")
        stats["found"] += len(items)
        stats["transcript_tags_found"] = stats.get("transcript_tags_found", 0) + len(tags)
        for it in items[:60]:
            if it.get("title"):
                stats["titles"].append(it["title"])
            if it.get("author"):
                guests[it["author"]] += 1
                edges.append({"from": route["id"], "to": it["author"],
                              "kind": "guest_or_author"})
            link_domain = _domain(it.get("link") or "")
            if link_domain and link_domain != _domain(route["url"]):
                edges.append({"from": route["id"], "to": link_domain,
                              "kind": "linked_media"})
        for expr, city, country in exprs:
            if city != route.get("city"):
                continue
            for it in items[:60]:
                if not contains_expression(it.get("title") or "", expr):
                    continue
                url = it.get("link") or route["url"]
                if not url.startswith("https://"):
                    stats["rejected"]["url_not_https"] += 1
                    continue
                stats["matched"] += 1
                cand = obs_candidate(
                    "podcast_radio_transcript_tags", expr, city, country,
                    url, route.get("creator_family"), it.get("date"),
                    "feed_episode_title_metadata", "mention_or_list",
                    route["rights_decision"],
                    {"transcript_tag_urls": tags[:3],
                     "guest_author": it.get("author") or None})
                stats["item_ids"].append(cand["id"])
                if _vet_candidate(cand, seen, stats):
                    staged.append(cand); stats["staged"] += 1
    return staged, _finish(stats), {"edges": edges[:100],
                                    "guests": dict(guests.most_common(20))}


def local_feed_candidates(sources=None, routes=None):
    """Municipal / school-university / sports / local-business feed
    candidates staged from registered sources + configured routes.
    Pilot cities first. Staging only, gate before any fetch."""
    if sources is None:
        from source_channels import load_registry
        sources = load_registry()
    out, by_kind = [], Counter()
    seen = set()
    def add(url, kind, via, city, country):
        if not url or url in seen:
            return
        seen.add(url)
        out.append(_candidate(url, kind + "_feed_candidate", via, city, country))
        by_kind[kind] += 1
    for s in sources:
        place = s.get("place") or {}
        city = place.get("city")
        hay = norm((s.get("name") or "") + " " + (s.get("url") or "") + " "
                   + (s.get("type") or ""))
        kind = next((k for k, words in LOCAL_KIND_WORDS.items()
                     if any(w in hay for w in words)), None)
        if s.get("type") == "living-ads":
            kind = "local_business"
        if not kind:
            continue
        domain = _domain(s.get("url") or "")
        if not domain or domain in PLATFORM_DOMAINS:
            continue
        for pat in ("/feed/", "/sitemap.xml"):
            add(f"https://{domain}{pat}", kind, s.get("name"), city,
                place.get("country"))
    for r in routes or []:
        hay = norm((r.get("creator_family") or "") + " " + (r.get("url") or ""))
        kind = next((k for k, words in LOCAL_KIND_WORDS.items()
                     if any(w in hay for w in words)), None)
        if kind:
            add(r["url"], kind, r.get("id"), r.get("city"), r.get("country"))
    out.sort(key=lambda c: (c["city"] not in ("Cuenca", "Mendoza"), c["url"]))
    return {"candidates": out[:200], "candidate_count": len(out),
            "by_kind": dict(by_kind),
            "note": "permitted-feed candidates staged; robots/rights/blind/"
                    "family gate before fetch; metadata only"}


def unknown_phrase_mining(titles, known, limit=25):
    """Curiosity v2: unknown unigrams + bigrams + trigrams + quoted
    phrases from titles/metadata. Leads only, never claimed."""
    known_words, known_phrases = set(), set()
    for e in known or []:
        w = re.findall(r"[a-záéíóúñü]+", str(e).casefold())
        known_words.update(w)
        known_phrases.add(" ".join(w))
    counts, quoted = Counter(), Counter()
    for t in titles or []:
        for q in re.findall(r"[\"«“]([^\"»”]{3,40})[\"»”]", str(t)):
            qn = norm(q)
            if qn and qn not in known_phrases:
                quoted[qn] += 1
        words = [w for w in re.findall(r"[a-záéíóúñü]{3,}", str(t).casefold())
                 if w not in _STOP]
        for n in (1, 2, 3):
            for i in range(len(words) - n + 1):
                gram = " ".join(words[i:i + n])
                if gram in known_phrases:
                    continue
                if n == 1 and (words[i] in known_words or len(words[i]) < 4):
                    continue
                counts[gram] += 1
    leads = [{"phrase": p, "title_hits": n, "kind": "quoted_phrase",
              "status": "unknown_lead_not_claimed"}
             for p, n in quoted.most_common(limit)]
    leads += [{"phrase": p, "title_hits": n,
               "kind": f"{len(p.split())}-gram",
               "status": "unknown_lead_not_claimed"}
              for p, n in counts.most_common(limit * 2) if n >= 2]
    # prefer longer phrases at equal hits: more specific curiosity
    leads.sort(key=lambda x: (-x["title_hits"], -len(x["phrase"].split())))
    return leads[:limit]


def source_graph_crawl(podcast_candidates, local_candidates, feed_edges=None,
                       inspected=None, limit=60):
    """Radio -> podcast feed / guests / linked media; local source ->
    feed/sitemap. Staged nodes only, inspected remembered, blind nodes
    marked not fetched."""
    inspected = set(inspected or [])
    nodes, edges = {}, list(feed_edges or [])
    def add(c, edge_kind):
        key = c["url"]
        if key in inspected:
            return
        node = nodes.setdefault(key, {**c, "relevance": 0})
        node["relevance"] += 1
        edges.append({"from": c.get("via"), "to": c["url"], "kind": edge_kind})
    for c in (podcast_candidates or {}).get("candidates", []):
        add(c, "radio_to_podcast_feed")
    for c in (local_candidates or {}).get("candidates", []):
        add(c, "local_source_to_feed")
    ranked = sorted(nodes.values(),
                    key=lambda x: (x["city"] not in ("Cuenca", "Mendoza"),
                                   -x["relevance"], x["url"]))[:limit]
    return {"staged_nodes": ranked, "node_count": len(nodes),
            "edges": edges[:150],
            "inspected_remembered": sorted(inspected)[-100:],
            "canonical": False,
            "note": "graph expansion staged only; gate before fetch; "
                    "never canonical without release"}


def reviewer_intake(submissions, known_expressions=None):
    """Reviewer-submitted links/new words -> discovery queue entries.
    Privacy: name/age/neighborhood/free text kept only with explicit
    public consent; otherwise stripped. https links only, dedupe by
    hash, blind domains marked not fetched. Staged, never claimed."""
    known = {norm(e) for e in known_expressions or []}
    queue, rejected, seen = [], Counter(), set()
    for sub in submissions or []:
        if not isinstance(sub, dict):
            rejected["not_a_record"] += 1
            continue
        consent = sub.get("public_consent") is True
        city = str(sub.get("city") or "").strip()
        country = str(sub.get("country") or "").strip() or None
        if not city:
            rejected["missing_city"] += 1
            continue
        links = []
        raw_links = sub.get("sources") or sub.get("links") or []
        if isinstance(raw_links, str):
            raw_links = raw_links.splitlines()
        for link in raw_links:
            link = str(link).strip()
            if not link:
                continue
            if not link.startswith("https://"):
                rejected["link_not_https"] += 1
                continue
            links.append(link)
        words = []
        raw_words = sub.get("new_words") or sub.get("extra") or ""
        if isinstance(raw_words, list):
            raw_words = "\n".join(str(x) for x in raw_words)
        for line in str(raw_words).splitlines():
            w = line.strip(" -•\t")
            if w and len(w) <= 80:
                words.append(w)
        if not links and not words:
            rejected["empty_submission"] += 1
            continue
        for link in links:
            fam = family_key("", link)
            key = hashlib.sha256(f"link|{link}|{norm(city)}".encode()).hexdigest()[:16]
            if key in seen:
                rejected["duplicate"] += 1
                continue
            seen.add(key)
            queue.append({"id": key, "kind": "reviewer_link", "url": link,
                          "city": city, "country": country, "family": fam,
                          "status": "staged_discovery_queue",
                          "blocked_reason": ("blind_family_reserved_not_fetched"
                                             if blind_reserved(fam) else None),
                          "reviewer_name": sub.get("name") if consent else None,
                          "production_use": False})
        for w in words:
            key = hashlib.sha256(f"word|{norm(w)}|{norm(city)}".encode()).hexdigest()[:16]
            if key in seen:
                rejected["duplicate"] += 1
                continue
            seen.add(key)
            queue.append({"id": key, "kind": "reviewer_new_word",
                          "expression": w, "city": city, "country": country,
                          "already_known": norm(w) in known,
                          "status": "staged_discovery_queue",
                          "reviewer_name": sub.get("name") if consent else None,
                          "production_use": False})
    return {"queue": queue[:200], "queued": len(queue),
            "rejected": dict(rejected),
            "privacy": "name kept only with explicit public consent; "
                       "free text beyond word lines never stored here"}


def asr_status(env=None):
    """Open-source ASR: status only. No model run, no media touched,
    until authorized media + local model path are configured."""
    env = os.environ if env is None else env
    missing = [e for e in ("ASR_MODEL_PATH", "ASR_AUTHORIZED_MEDIA_DIR")
               if not env.get(e)]
    return {"id": "open_source_asr",
            "status": "adapter_ready_waiting_authorized_media" if missing
                      else "configured_status_only_no_run_yet",
            "missing_env": missing, "requests_made": 0, "cost": 0,
            "note": "authorized audio/video only; hash/locator metadata; "
                    "no transcript storage; YouTube adapter ready for "
                    "free YOUTUBE_API_KEY later"}


def plain_channel_metrics(disc_stats, adapter_health):
    """Dashboard/state plain rows: what ran, what it found, what
    blocked it, in words a non-engineer can read. Cost always $0."""
    rows = []
    for s in disc_stats or []:
        errors = s.get("errors") or {}
        if s.get("searched"):
            status = "ran"
        elif any("missing_credential" in k for k in errors):
            status = "waiting_for_key_or_permission"
        elif any("cooldown" in k for k in errors):
            status = "cooling_down_after_throttle"
        elif errors:
            status = "blocked"
        else:
            status = "idle"
        rows.append({"channel": s["route"], "status": status,
                     "searched": s.get("searched", 0),
                     "found": s.get("found", 0),
                     "matched": s.get("matched", 0),
                     "staged": s.get("staged", 0),
                     "failures": sum(errors.values()),
                     "failure_reasons": errors,
                     "rejected": s.get("rejected", {}),
                     "cost_usd": 0})
    rows.sort(key=lambda r: (-r["staged"], -r["found"], r["channel"]))
    return {"channels": rows,
            "totals": {"searched": sum(r["searched"] for r in rows),
                       "found": sum(r["found"] for r in rows),
                       "staged": sum(r["staged"] for r in rows),
                       "failures": sum(r["failures"] for r in rows),
                       "cost_usd": 0},
            "automatic_spending": False,
            "plain_note": "staged = new candidates waiting digestion; "
                          "waiting_for_key = adapter ready, zero requests"}
