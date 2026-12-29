"""Untimed speech comparisons. Never count these as city observations."""
from datetime import date, timedelta
from hashlib import sha256
from html.parser import HTMLParser
import re
import time
import urllib.request
from fetch_routes import HOST_DELAY_S, MAX_BYTES, UA, robots_allows
from policy import vet, norm
from research_feedback import authorize, binding, key

ROOT = "https://www.casarosada.gob.ar"
LICENSE = "https://creativecommons.org/licenses/by/2.5/ar/"
RIGHTS = dict(status="cleared_for_inspection", revoked=False,
              checked_by="Minga", checked_on="2026-12-29", review_on="2027-03-29",
              consent_basis="Casa Rosada CC BY 2.5 Argentina, aggregate comparisons only",
              rights_ref=LICENSE, aggregate_research_use=True, transcript_inspection=True)


def source(slug, expression, published, venue, marker):
    url = ROOT + "/informacion/archivo/" + slug
    return dict(id="casa-" + slug.split("-")[0], url=url, caption_url=url,
                creator_family="Casa Rosada", speaker="Cristina Fernández de Kirchner",
                city="Mendoza", country="AR", expression=expression, date=published,
                venue=venue, marker=marker, split="research", rights="aggregate-only",
                rights_decision=RIGHTS, register="public_speech")


SOURCES = [
    source("25419-acto-de-inauguracion-del-nuevo-tramo-de-la-linea-comahue-cuyo-palabras-de-la-presidenta-de-la-nacion",
           "pibes", "2011-09-26", "Mendoza province", "comahue"),
    source("28739-acto-de-inauguracion-de-centro-de-diagnostico-intensivo-en-mendoza-palabras-de-la-presidenta-de-la-nacion",
           "acequia", "2015-06-03", "Maipú, Mendoza province", "maipú"),
]


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.blocks = []
        self.current = None
        self.licensed = False

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href") or ""
            if href.replace("http://", "https://", 1).rstrip("/") == LICENSE.rstrip("/"):
                self.licensed = True
        if tag == "p":
            self.current = []
        if tag == "br" and self.current is not None:
            self.current.append(" ")

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == "p" and self.current is not None:
            self.blocks.append(" ".join("".join(self.current).split()))
            self.current = None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read(url):
    time.sleep(HOST_DELAY_S)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=10) as r:
        body = r.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("oversize")
        return body.decode("utf-8-sig")


def extract(t, html):
    page = Page()
    page.feed(html)
    page.close()
    if not page.licensed:
        return "license_unconfirmed", []
    start = next((i for i, p in enumerate(page.blocks)
                  if all(x in norm(p) for x in ("palabras de la presidenta",
                       "mendoza", t["marker"], norm(t["speaker"])))), None)
    if start is None:
        return "venue_or_speaker_unconfirmed", []
    hits = []
    for i, p in enumerate(page.blocks[start+1:], start+2):
        # A later phrase in the same paragraph can identify a quoted name.
        named = bool(re.search(r'\bcanal(?: público)?\s*[“«"]' +
                               re.escape(t["expression"]) + r'[”»"]', p, re.I))
        for match in re.finditer(r"\b" + re.escape(t["expression"]) + r"\b", p, re.I):
            left = p[:match.start()].casefold()
            if named and left.endswith(("“", "«", '"')) and p[match.end():].startswith(("”", "»", '"')):
                cue = "channel_name"
            elif left.count("“") > left.count("”") or left.count("«") > left.count("»") or left.count('"') % 2:
                cue = "inside_quotation"
            else:
                cue = "unresolved_usage"
            hits.append(dict(locator=f"p[{i}] offset {match.start()}", cue=cue,
                             paragraph_hash=sha256(p.encode()).hexdigest()))
    return ("matched" if hits else "no_match"), hits


def refresh(state, run_id, fetch=read, targets=None):
    history = state.setdefault("speech_comparisons", {})
    active, statuses = {}, {}
    today = date.today()
    for t in SOURCES if targets is None else targets:
        uid = t["id"]
        if (not authorize(t) or not vet(dict(t, creator_family=""), set())[0] or t["url"] != t["caption_url"]
                or not t["url"].startswith(ROOT + "/informacion/archivo/")
                or t["rights_decision"]["rights_ref"] != LICENSE
                or not any(t["url"] == src["url"] for src in SOURCES)):
            statuses[uid] = "restricted"
            continue
        stamp = binding(t)
        entry = history.get(stamp)
        if not entry or entry["retry_on"] <= today.isoformat():
            try:
                if robots_allows(t["url"], fetch)[0]:
                    status, hits = extract(t, fetch(t["url"]))
                else:
                    status, hits = "robots_blocked", []
            except Exception as exc:
                status, hits = "blocked_" + type(exc).__name__, []
            entry = history.setdefault(stamp, dict(source=t, versions=[]))
            if hits and (not entry["versions"] or entry["versions"][-1]["hits"] != hits):
                entry["versions"].append(dict(run_id=run_id, hits=hits, production_use=False))
            entry.update(status=status, checked_run=run_id,
                         retry_on=(today + timedelta(days=7 if hits else 1)).isoformat())
        statuses[uid] = entry["status"]
        if entry["status"] == "matched":
            active[key(t)] = entry["versions"][-1]["hits"]
    return active, dict(status=statuses, matched_documents=len(active),
                        occurrences=sum(map(len, active.values())), production_use=False)


def steer(rows, active):
    result = []
    for row in rows:
        hits = active.get(key(row))
        if hits and row.get("research_goal") in (None, "seek_authorized_context"):
            goal = "seek_irrigation_context" if all(h["cue"] == "channel_name" for h in hits) else "seek_local_conversation"
            row = dict(row, research_goal=goal)
        result.append(row)
    return result
