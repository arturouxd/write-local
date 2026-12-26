#!/usr/bin/env python3
"""Connect all 339 registered sources (v105).

Every registered source gets a channel + connection status:
active metadata route, feed/sitemap/podcast/YouTube-RSS candidate
(staged graph, rights gate before fetch), or adapter waiting on
credential/permission. Nothing is silently unconnected; blocked
reason is explicit per source. Metadata aggregate only.
"""
import json, re
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
SOCIAL = {"youtube.com": "youtube", "instagram.com": "instagram_graph",
          "facebook.com": "facebook_graph", "tiktok.com": "tiktok_api",
          "reddit.com": "reddit_api"}
PODCAST_DOMAINS = {"ivoox.com", "podcasts.apple.com", "creators.spotify.com",
                   "castbox.fm", "open.spotify.com"}

def load_registry(path=None):
    p = Path(path) if path else ROOT / "data" / "sources-registry.json"
    data = json.loads(p.read_text())
    return data.get("sources", data)

def _domain(url):
    return urlparse(url or "").netloc.replace("www.", "").lower()

def classify(source):
    url = source.get("url") or ""
    domain = _domain(url)
    typ = source.get("type") or ""
    fmt = source.get("format") or ""
    base = {"name": source.get("name"), "type": typ, "domain": domain,
            "city": (source.get("place") or {}).get("city"),
            "country": (source.get("place") or {}).get("country"),
            "evidence_state": source.get("evidence_state"), "url": url}
    if domain in SOCIAL:
        ch = SOCIAL[domain]
        extra = {}
        if domain == "youtube.com":
            m = re.search(r"/channel/(UC[\w-]+)", url)
            extra = {"youtube_channel_rss": (
                f"https://www.youtube.com/feeds/videos.xml?channel_id={m.group(1)}"
                if m else None),
                "blocked_reason": None if m else
                "video_url_only_no_channel_id_youtube_data_api_adapter"}
        return {**base, "channel": ch, "connection": "adapter_ready_waiting_credential",
                "adapter": ch, **extra}
    if domain in PODCAST_DOMAINS or "podcast" in fmt or "radio" in typ:
        return {**base, "channel": "podcasts_radio",
                "connection": "podcast_rss_candidate_staged",
                "candidate": f"https://{domain}/feed" if domain else None,
                "blocked_reason": "rights_gate_before_fetch_transcript_tags_only"}
    if "corpus" in typ or "corpus" in fmt:
        return {**base, "channel": "linguistic_corpora",
                "connection": "adapter_ready_waiting_credential",
                "adapter": "corpora_restricted",
                "blocked_reason": "corpus_terms_no_public_bulk_api"}
    if typ in ("university-repository", "university", "university-newspaper",
               "oral-archive", "living-oral-history"):
        return {**base, "channel": "institutional_repositories",
                "connection": "sitemap_rss_candidate_staged",
                "candidate": f"https://{domain}/sitemap.xml" if domain else None,
                "blocked_reason": "rights_gate_before_fetch"}
    if typ in ("newspaper", "living", "living-ads", "forum", "literature",
               "reference"):
        return {**base, "channel": "permitted_public_websites",
                "connection": "rss_sitemap_candidate_staged",
                "candidate": f"https://{domain}/feed/" if domain else None,
                "sitemap_candidate": f"https://{domain}/sitemap.xml" if domain else None,
                "blocked_reason": "robots_rights_gate_before_fetch"}
    return {**base, "channel": "permitted_public_websites",
            "connection": "rss_sitemap_candidate_staged",
            "candidate": f"https://{domain}/feed/" if domain else None,
            "blocked_reason": "robots_rights_gate_before_fetch"}

def connection_map(sources=None):
    rows = [classify(s) for s in (sources if sources is not None else load_registry())]
    by_channel = Counter(r["channel"] for r in rows)
    by_connection = Counter(r["connection"] for r in rows)
    by_domain = Counter(r["domain"] for r in rows if r["domain"])
    candidates, seen = [], set()
    for r in rows:
        for key in ("candidate", "sitemap_candidate", "youtube_channel_rss"):
            u = r.get(key)
            if u and u not in seen:
                seen.add(u)
                candidates.append({"url": u, "kind": key, "domain": r["domain"],
                                   "city": r["city"], "status": "staged_source_candidate",
                                   "canonical": False,
                                   "gate": "robots+rights+blind+family before fetch"})
    return {"registered_sources": len(rows), "domains": len(by_domain),
            "by_channel": dict(by_channel), "by_connection": dict(by_connection),
            "top_domains": by_domain.most_common(15),
            "staged_feed_candidates": candidates[:200],
            "staged_feed_candidate_count": len(candidates),
            "unconnected": 0,
            "note": "every source classified; fetch only after robots/rights/blind/family gate; "
                    "social/corpus via credential adapters, zero requests without credential",
            "rows": rows}

def channel_metrics(disc_stats, adapter_health, conn=None):
    conn = conn or connection_map()
    stats = {s["route"]: s for s in disc_stats or []}
    channels = {}
    for ch, n in conn["by_channel"].items():
        channels[ch] = {"registered_sources": n, "searched": 0, "found": 0,
                        "staged": 0, "cost": 0, "status": "candidate_staged"}
    for route, s in stats.items():
        row = channels.setdefault(route, {"registered_sources": 0, "cost": 0})
        row.update({"searched": s.get("searched", 0), "found": s.get("found", 0),
                    "staged": s.get("staged", 0), "cost": s.get("cost", 0),
                    "errors": s.get("errors", {}),
                    "status": "active" if s.get("searched") else "blocked"})
    for a in adapter_health or []:
        row = channels.setdefault(a["id"], {"registered_sources": 0, "cost": 0})
        row.update({"status": a["status"], "blocked_reason": a["blocked_reason"],
                    "missing_env": a["missing_env"], "activation": a["activation"]})
    return {"channels": channels, "registered_sources": conn["registered_sources"],
            "domains": conn["domains"], "unconnected": conn["unconnected"],
            "staged_feed_candidate_count": conn["staged_feed_candidate_count"],
            "cost_total": 0, "automatic_spending": False}
