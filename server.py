#!/usr/bin/env python3
"""Write Local hosted server — dependency-free HTTP, ready to deploy.

Mirrors the MCP tools over HTTP (see openapi.yaml and CONTRACT.md):
  POST /check    {text, country, register} -> flags + conserved forms
  POST /mcp      remote MCP (stateless JSON-RPC: initialize, ping,
                 tools/list, tools/call — same three tools as stdio)
  POST /reviewer reviewer answers -> GitHub issue (source of truth);
                 token from GITHUB_ISSUES_TOKEN env only, never in code
  GET  /lookup?term=veci&country=EC        -> sourced entries
  GET  /forms?country=MX&region=&limit=50  -> local forms
  GET  /health                             -> {"ok": true, ...}
  GET  /tiktok/login                       -> TikTok Login Kit redirect
  GET  /tiktok/callback                    -> authorized metadata counts
  GET  /                                   -> door map (JSON)

CORS open (read/check only, no state, no accounts). Run locally:
  python3 server.py            # http://127.0.0.1:8765
  PORT=8080 python3 server.py  # hosts inject PORT
Deploy anywhere that runs Python (Fly, Render, Railway, a VPS) with
start command `python3 server.py`. Check/localize text is discarded.
Reviewer answers are the one exception: pressing SEND stores them as a
GitHub issue, by design, as evidence for the database.
"""
import hashlib, html, json, os, secrets, threading, time, urllib.request, urllib.error
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, urlencode

from checker import check
from place_identity import canonical_place
from mcp_server import handle as mcp_handle
from mcp_server import tool_lookup_local_form, tool_list_local_forms

DOORS = {"tool": "write-local",
         "tagline": "AI writing that sounds like home, not like a translation.",
         "contract": "v1 (CONTRACT.md) — add-only, never rename or remove",
         "endpoints": ["POST /check", "POST /localize", "POST /reviewer",
                       "POST /mcp (remote MCP)",
                       "GET /lookup?term=&country=",
                       "GET /forms?country=&region=&limit=", "GET /health",
                       "GET /tiktok/login", "GET /tiktok/callback"],
         "static_api": "https://arturouxd.github.io/write-local/api/index.json",
         "web": "https://arturouxd.github.io/write-local/",
         "repo": "https://github.com/arturouxd/write-local"}


# --- TikTok Login Kit (v111, v114 disable_auto_auth) -------------------
# Authorized-account only. Client key/secret live only in Render env
# (TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET); values are never rendered,
# logged, or stored. No posting scope is requested or used.
TIKTOK_REDIRECT_URI = "https://write-local.onrender.com/tiktok/callback"
TIKTOK_SCOPES = "user.info.basic,video.list"
TIKTOK_AUTHORIZE_URL = "https://www.tiktok.com/v2/auth/authorize/"
TIKTOK_TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
TIKTOK_USER_URL = ("https://open.tiktokapis.com/v2/user/info/"
                   "?fields=open_id,union_id,avatar_url,display_name")
TIKTOK_VIDEO_URL = ("https://open.tiktokapis.com/v2/video/list/"
                    "?fields=id,title,video_description,duration,create_time,share_url")
TIKTOK_STATE_COOKIE = "write_local_tiktok_state"


def _tiktok_page(title, message):
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{html.escape(title)} — Write Local</title>"
            "<style>body{margin:0;background:#f7f5ef;color:#172b25;"
            "font:16px/1.55 system-ui,-apple-system,sans-serif}"
            "main{max-width:680px;margin:12vh auto;padding:28px}"
            "h1{letter-spacing:-.03em}.card{background:#fff;border:1px solid #dcddd5;"
            "border-radius:16px;padding:28px}a{color:#176b58}</style></head>"
            f"<body><main><div class=\"card\"><h1>{html.escape(title)}</h1>"
            f"<p>{message}</p>"
            "<p><a href=\"https://arturouxd.github.io/write-local/\">Return to Write Local homepage</a></p>"
            "</div></main></body></html>")


def tiktok_login_url(state):
    client_key = os.environ.get("TIKTOK_CLIENT_KEY")
    if not client_key:
        return None
    # v114: disable_auto_auth=1 forces TikTok's permission screen on
    # every login, even for an already-authorized account, so the
    # reviewer demo shows the complete OAuth flow end to end.
    query = urlencode({"client_key": client_key,
                       "response_type": "code",
                       "scope": TIKTOK_SCOPES,
                       "redirect_uri": TIKTOK_REDIRECT_URI,
                       "state": state,
                       "disable_auto_auth": 1})
    return f"{TIKTOK_AUTHORIZE_URL}?{query}"


def _tiktok_json(request):
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read() or b"{}")


def tiktok_callback(query, cookie_state):
    """Return (status, html). Token/code/secret never enter the page."""
    if query.get("error"):
        return 400, _tiktok_page(
            "TikTok connection not completed",
            "TikTok did not complete authorization. Nothing was connected.")
    state = query.get("state") or ""
    if not state or not cookie_state or not secrets.compare_digest(state, cookie_state):
        return 400, _tiktok_page(
            "TikTok connection not completed",
            "The security check did not match. Please start again from Write Local.")
    code = query.get("code") or ""
    if not code:
        return 400, _tiktok_page(
            "TikTok connection not completed",
            "TikTok did not return an authorization code. Nothing was connected.")
    client_key = os.environ.get("TIKTOK_CLIENT_KEY")
    client_secret = os.environ.get("TIKTOK_CLIENT_SECRET")
    if not client_key or not client_secret:
        return 503, _tiktok_page(
            "TikTok is not configured yet",
            "Write Local still needs its TikTok server settings. Nothing was connected.")
    try:
        token_data = _tiktok_json(urllib.request.Request(
            TIKTOK_TOKEN_URL,
            data=urlencode({"client_key": client_key,
                            "client_secret": client_secret,
                            "code": code,
                            "grant_type": "authorization_code",
                            "redirect_uri": TIKTOK_REDIRECT_URI}).encode(),
            headers={"Content-Type": "application/x-www-form-urlencoded",
                     "User-Agent": "WriteLocal/1.0"}))
        access_token = token_data.get("access_token")
        if not access_token:
            raise ValueError("missing access token")
        auth = {"Authorization": f"Bearer {access_token}",
                "User-Agent": "WriteLocal/1.0"}
        user_data = _tiktok_json(urllib.request.Request(TIKTOK_USER_URL, headers=auth))
        video_data = _tiktok_json(urllib.request.Request(
            TIKTOK_VIDEO_URL,
            data=json.dumps({"max_count": 20}).encode(),
            headers={**auth, "Content-Type": "application/json"}))
    except Exception:
        return 502, _tiktok_page(
            "TikTok connection failed",
            "TikTok could not complete the connection. Nothing was posted or stored.")
    user = ((user_data.get("data") or {}).get("user") or {})
    videos = ((video_data.get("data") or {}).get("videos") or [])
    if not isinstance(videos, list):
        videos = []
    videos = [v for v in videos if isinstance(v, dict)]
    name = html.escape(str(user.get("display_name") or "your TikTok account"))
    # v113: show, inside the product UI, exactly what each approved
    # scope returned — account (user.info.basic) and video metadata
    # (video.list) — so the end-to-end demo is self-evident.
    items = []
    for video in videos[:5]:
        title = html.escape(str(video.get("title")
                                or video.get("video_description")
                                or "Untitled video"))
        detail = []
        if video.get("duration") is not None:
            detail.append(f"{html.escape(str(video['duration']))}s")
        share = str(video.get("share_url") or "")
        if share.startswith("https://"):
            detail.append(f'<a href="{html.escape(share, quote=True)}" '
                          'target="_blank" rel="noopener noreferrer">'
                          "View on TikTok</a>")
        suffix = f" ({' · '.join(detail)})" if detail else ""
        items.append(f"<li>{title}{suffix}</li>")
    video_block = (f"<ul>{''.join(items)}</ul>" if items else
                   "<p>No recent videos were returned for this account.</p>")
    return 200, _tiktok_page(
        "TikTok connected",
        "<p><strong>user.info.basic</strong> — connected account: "
        f"<strong>{name}</strong>.</p>"
        "<p><strong>video.list</strong> — video metadata returned: "
        f"<strong>{len(videos)}</strong> recent video(s).</p>"
        f"{video_block}"
        "<p>Write Local uses this authorized profile and video metadata "
        "only to understand local expressions and cultural context with "
        "the creator's permission. Nothing was posted, edited, or "
        "deleted, and no token is shown or stored on this page.</p>"
        "")



def _anchor_choices(result):
    """BUG-047: an explanation may only claim words that are actually in
    the displayed localized text. AI choices whose term does not appear
    in `localized` (accent/case-folded) are dropped, never rendered as
    local evidence; explanations quoting absent phrases are replaced
    with an honest anchored note. Alternatives are not evidence."""
    import re as _re, unicodedata as _ud
    def fold(t):
        t=_ud.normalize("NFKD",str(t or "")).encode("ascii","ignore").decode()
        return _re.sub(r"\s+"," ",_re.sub(r"[^a-z0-9]+"," ",t.lower())).strip()
    localized=result.get("localized","") if isinstance(result,dict) else ""
    hay=" "+fold(localized)+" "
    kept=[]
    for c in (result.get("choices") or []) if isinstance(result,dict) else []:
        if isinstance(c,str):
            term,expl=c,""
        elif isinstance(c,dict):
            term,expl=str(c.get("term") or ""),str(c.get("explanation") or "")
        else:
            continue
        ft=fold(term)
        if not ft or (" "+ft+" ") not in hay:
            continue
        # Quoted phrases in the explanation must also appear in the text.
        quoted=_re.findall(r"[\"\u201c\u2018']([^\"\u201d\u2019']{2,60})[\"\u201d\u2019']",expl)
        if any(fold(q) and (" "+fold(q)+" ") not in hay for q in quoted):
            expl="This word appears in the localized text above. The AI explanation mentioned wording that is not in the result, so it is not shown as evidence."
        kept.append({"term":term,"explanation":expl})
    if isinstance(result,dict):
        result["choices"]=kept
    return result


def _recurrence_preserved(source, localized):
    """One named day must not become every such day, or the reverse.
    Deterministic weekday check only (EN source -> ES localized, plus
    ES->ES). No weekday on either side = nothing to contradict."""
    import re as _re, unicodedata as _ud
    def fold(t):
        return _ud.normalize("NFKD", str(t or "").lower()).encode("ascii", "ignore").decode()
    days = [("monday", "lunes", "lunes"), ("tuesday", "martes", "martes"),
            ("wednesday", "miercoles", "miercoles"), ("thursday", "jueves", "jueves"),
            ("friday", "viernes", "viernes"), ("saturday", "sabado", "sabados"),
            ("sunday", "domingo", "domingos")]
    src, loc = fold(source), fold(localized)
    for en, es_s, es_p in days:
        src_rec = bool(_re.search(r"\b(every|each)\s+" + en + r"\b", src)
                       or _re.search(r"\b" + en + r"s\b", src)
                       or _re.search(r"\b(cada|todos los|todas las)\s+" + es_s + r"\b", src)
                       or _re.search(r"\blos\s+" + es_p + r"\b", src))
        src_one = bool(_re.search(r"\b(on|this|next)\s+" + en + r"\b", src)
                       or _re.search(r"\b(el|este|esta|proximo|proxima)\s+" + es_s + r"\b", src)) and not src_rec
        loc_rec = bool(_re.search(r"\b(cada|todos los|todas las)\s+" + es_s + r"\b", loc)
                       or _re.search(r"\b(los|las)\s+" + es_p + r"\b", loc)
                       or _re.search(r"\b(every|each)\s+" + en + r"\b", loc))
        loc_one = bool(_re.search(r"\b(el|este|esta|proximo|proxima)\s+" + es_s + r"\b", loc)
                       or _re.search(r"\b(on|this|next)\s+" + en + r"\b", loc)) and not loc_rec
        if src_one and loc_rec:
            return False
        if src_rec and loc_one:
            return False
    return True


def _meaning_guard(source, localized):
    """B03 (Minga audit): deterministic meaning checks that actually
    fail on weekday swap, reversed amounts, and negation moved to a
    different day/amount. Guard only; not independent verification."""
    import re as _re, unicodedata as _ud
    def fold(t):
        return _ud.normalize("NFKD", str(t or "").lower()).encode("ascii", "ignore").decode()
    src, loc = fold(source), fold(localized)
    day_map = {"monday":"lunes","tuesday":"martes","wednesday":"miercoles",
               "thursday":"jueves","friday":"viernes","saturday":"sabado",
               "sunday":"domingo"}
    def days(t, en):
        out = set()
        for e, es in day_map.items():
            if _re.search(r"\b" + (e if en else es) + r"s?\b", t):
                out.add(e)
        return out
    weekday_ok = days(src, True) == days(loc, False) or (
        not days(src, True) and days(src, False) == days(loc, False))
    nums = lambda t: _re.findall(r"\d+(?:[.,]\d+)?", t)
    numbers_ok = nums(src) == nums(loc)  # order matters: reversed amounts fail
    neg_re = r"\b(no|not|never|nunca|jamas|sin)\b"
    def neg_anchors(t, en):
        anchors = set()
        toks = _re.findall(r"[a-z]+|\d+(?:[.,]\d+)?", t)
        inv = {v: k for k, v in day_map.items()}
        for i, tok in enumerate(toks):
            if _re.fullmatch(r"no|not|never|nunca|jamas|sin", tok):
                for nxt in toks[i+1:i+5]:
                    if nxt in day_map: anchors.add(day_map[nxt] if en else nxt)
                    elif nxt in inv: anchors.add(nxt)
                    elif _re.fullmatch(r"\d+(?:[.,]\d+)?", nxt): anchors.add("num:"+nxt)
        return anchors
    neg_src = bool(_re.search(neg_re, src)); neg_loc = bool(_re.search(neg_re, loc))
    negation_ok = (neg_src == neg_loc
                   and neg_anchors(src, True) == neg_anchors(loc, False))
    recurrence_ok = _recurrence_preserved(source, localized)
    return {"numbers_preserved": numbers_ok,
            "weekday_preserved": weekday_ok,
            "negation_source": neg_src, "negation_localized": neg_loc,
            "negation_preserved": negation_ok,
            "recurrence_preserved": recurrence_ok,
            "ok": bool(numbers_ok and weekday_ok and negation_ok and recurrence_ok),
            "note": "deterministic guard only; meaning preview is same-AI back-translation, not independent verification"}


def _qualified_local_forms(country, city, budget=3000):
    """B01/B04 (Minga audit 2026-12-31): only production-qualified
    evidence may enter the localize prompt. A record qualifies only
    when usable_in_production is True AND the benchmark gate has
    passed AND it is not draft/warning/conflicting. Today usable=0,
    so this honestly returns []. Whole compact records only, never a
    sliced JSON fragment; count returned = records actually included.
    """
    try:
        conf = json.load(open(os.path.join(os.path.dirname(__file__),
                                           "data", "confidence.json"),
                              encoding="utf-8"))
    except Exception:
        return [], 0
    if str(conf.get("benchmark_gate", "")).lower() not in ("passed", "pass"):
        return [], int(conf.get("total_records") or 0)
    included, used = [], 0
    for r in conf.get("records") or []:
        if r.get("usable_in_production") is not True:
            continue
        if r.get("conflict_gate") or r.get("tier") == "conflicting":
            continue
        place = r.get("place") or {}
        if place.get("country") != country:
            continue
        if city and place.get("city") not in (city, None):
            continue
        compact = {"term": r.get("expression"), "sense": r.get("sense"),
                   "city": place.get("city"), "tier": r.get("tier")}
        blob = json.dumps(compact, ensure_ascii=False)
        if used + len(blob) + 2 > budget:
            continue
        included.append(compact); used += len(blob) + 2
    # Exact-city evidence first.
    included.sort(key=lambda x: 0 if x.get("city") == city else 1)
    return included, int(conf.get("total_records") or 0)



def localize(args):
    """AI localize via Groq free tier. Key from env only, never in code."""
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("AI_NOT_CONFIGURED: AI not configured")
    text, country = args["text"], args["country"]
    city, register = args.get("city") or "", args.get("register") or "formal"
    # BUG-045: known city aliases localize as the canonical place; the
    # entered spelling is preserved in the result, never rewritten away.
    _country_names = {"EC": "Ecuador", "MX": "Mexico", "AR": "Argentina",
                      "AU": "Australia"}
    _place = canonical_place(_country_names.get(country, country), city)
    city_original, city = city, _place["city"]
    hood, purpose = args.get("neighborhood") or "", args.get("purpose") or ""
    tone = args.get("tone") if args.get("tone") in ("casual", "formal") else "casual"
    forms_included, forms_total = _qualified_local_forms(country, city)
    prompt = (f"Localize this text for {country} {city}, audience register {register}, tone {tone} "
              f"City is the smallest required proof scope. "
              + (f"Optional neighborhood context given by the user: {hood}. Treat it as context only; do not claim neighborhood-specific wording or evidence. " if hood else "No neighborhood is required. ")
              + f"({'like chatting with a friend' if tone == 'casual' else 'formal content standards'}), writing type {purpose}. "
              f"Sound from the place, not translated. Capture context, cultural nuance, idiomatic expressions and specific local terminology where they naturally belong; never force slang or stuff idioms to sound local. "
              f"Qualified local evidence (production-ready only): {json.dumps(forms_included, ensure_ascii=False)} " + ("No qualified local evidence exists yet; use neutral natural wording and do not force local slang. " if not forms_included else "")
              + "Preserve recurrence exactly: one named day (on Saturday) is not every such day (los sabados), and the reverse. " "Return JSON only with keys localized, choices, meaning_preview. choices explain ONLY local words that appear exactly in localized; each choice term must be copied from localized, and its explanation must not claim or quote any phrase that is not in localized. Never attribute wording to local ads, reviewers or sources unless that wording is in localized. If no local word was used, return choices as an empty list. meaning_preview is a faithful back-translation of localized into the original language of the text, so a non-speaker can verify meaning. Text: " + text)
    req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps({"model": os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b"),
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"}}).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}", "User-Agent": "WriteLocal/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            out = json.loads(r.read())["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Groq {e.code}: {e.read().decode()[:250]}")
    result = _anchor_choices(json.loads(out))
    result["check"] = check(result.get("localized", ""), country, register, city=city or None, neighborhood=hood or None)
    result["confidence"] = result["check"].get("confidence")
    # v75 capture: enrich the context dimension with the full request
    # context (place/audience/tone/purpose). Other dimensions come from
    # checker evidence only -- never from AI self-report.
    _cap = result["check"].get("capture") or {}
    if isinstance(_cap.get("context"), dict):
        _cap["context"] = {
            "state": "captured",
            "evidence": [x for x in [
                f"place {country}" + (f" / {city}" if city else ""),
                f"optional neighborhood context {hood} (not neighborhood proof)" if hood else "",
                f"audience register {register}", f"tone {tone}",
                f"purpose {purpose}" if purpose else ""] if x],
            "note": ("Localized for this city, audience, tone and purpose. " if city else "Localized at country scope only; city proof is insufficient. ") + "Neighborhood, if given, is optional context only; without exact evidence, neighborhood coverage is insufficient and no neighborhood claim is made."}
        result["check"]["capture"] = _cap
    result["meaning_guard"] = _meaning_guard(text, result.get("localized", ""))
    result["place"] = {"country": country, "city": city, "city_original": city_original,
                       "place_id": _place["id"], "neighborhood": hood,
                       "required_scope": "city",
                       "evidence_scope": "city" if city else "country",
                       "city_claim": "city_context" if city else "insufficient_coverage_no_claim",
                       "neighborhood_required": False,
                       "neighborhood_status": ("optional_context_insufficient_evidence_no_claim" if hood else "optional_not_provided"),
                       "purpose": purpose, "tone": tone, "register": register}
    result["evidence"] = {"local_forms_considered": len(forms_included), "local_forms_total": forms_total, "qualified_included": len(forms_included), "source": "production-qualified records only (usable_in_production + benchmark passed); draft/unqualified records never enter the prompt"}
    return result


REVIEW_ANSWERS = {"Yes, we say it", "Sometimes", "No", "Old people", "Young people", "Offensive", "Other",
                  "Sounds local, publish it", "Sounds local, small fix",
                  "Does not sound local", "Offensive / risky"}
_review_hits = defaultdict(deque)  # ip -> submission times (spam guard)
_idem_receipts = {}  # key -> (status, payload, payload_hash)
_idem_pending = {}  # key -> Event; simultaneous identical submissions wait
_idem_lock = threading.Lock()
REVIEW_COUNTRIES = {"Ecuador", "Mexico", "Argentina", "Australia", "Other", "Academic"}
# BUG-037: legacy "Old/Young people" are ::who values, never a primary
# word answer. New votes must use the current five primary options.
WORD_ANSWERS = {"Yes, we say it", "Sometimes", "No", "Offensive", "Other"}
FIELD_LIMITS = {"extra": 4000, "notes": 2000, "sources": 2000,
                "country": 60, "city": 60, "neighborhood": 60, "name": 80,
                "city_original": 60, "country_original": 60, "place_id": 120}

def _valid_source_url(line):
    """BUG-038: a source is a link, not free text. http(s) + real host."""
    from urllib.parse import urlparse as _up
    try:
        u = _up(line.strip())
    except Exception:
        return False
    return u.scheme in ("http", "https") and bool(u.netloc) and "." in u.netloc \
        and not any(c.isspace() for c in line.strip())
GRADE_ANSWERS = {"Sounds local, publish it", "Sounds local, small fix",
                 "Does not sound local", "Offensive / risky"}

def _load_inventory():
    """Canonical reviewer inventory (BUG-030): the exact terms/grade ids
    the reviewer page offers, from the same data files build_reviewer
    uses. Unknown ids are rejected, never stored as votes."""
    import pathlib as _pl
    base = _pl.Path(__file__).resolve().parent / "data"
    terms, grades, term_cities = {}, {}, {}
    def _add(country, term, city):
        terms.setdefault(country, set()).add(term)
        term_cities.setdefault(country, {}).setdefault(term, set()).add(city or None)
    try:
        morlaco = json.loads((base / "cuenca-morlaco-candidates.json").read_text(encoding="utf-8"))
        for e in morlaco["entries"]:
            if e.get("status") == "candidate":
                _add("Ecuador", e["term"], (e.get("place") or {}).get("city"))
        for country, fname in (("Mexico", "mexico-seed.json"),
                               ("Argentina", "argentina-seed.json"),
                               ("Australia", "australia-seed.json")):
            seed = json.loads((base / fname).read_text(encoding="utf-8"))
            for e in seed:
                if e.get("classification_if_mismatched") != "CULTURAL RISK":
                    _add(country, e["term"], (e.get("place") or {}).get("city"))
        queue = json.loads((base / "candidate-queue.json").read_text(encoding="utf-8"))
        _names = {"EC": "Ecuador", "MX": "Mexico", "AR": "Argentina", "AU": "Australia"}
        for e in queue.get("candidates", []):
            _add(_names[e["place"]["country"]], e["term"], e["place"].get("city"))
        exam = json.loads((base / "grade-exam.json").read_text(encoding="utf-8"))
        grades = {e["id"]: {"country": e["country"], "city": e.get("city","")} for e in exam["items"]}
    except Exception:
        terms, grades, term_cities = {}, {}, {}
    return terms, grades, term_cities

REVIEW_TERMS, REVIEW_GRADES, REVIEW_TERM_CITIES = _load_inventory()


def _clean(value, limit):
    text = str(value or "").replace("WRITE-LOCAL-REVIEWER-JSON", "")
    return text.strip()[:limit]


def _payload_hash(args):
    canon = {k: args.get(k) for k in ("country","city","neighborhood","name","age",
             "public_consent","consent_withdrawn","reviewer_id","academic",
             "publish_material","answers","extra","notes","sources")}
    for _k in ("city_original", "city_originals", "country_original", "place_id"):
        if _k in args:
            canon[_k] = args.get(_k)
    return hashlib.sha256(json.dumps(canon, sort_keys=True, ensure_ascii=False,
                                     default=str).encode()).hexdigest()

def _consent_withdrawn_ok(args):
    """BUG-039: a retry after consent was withdrawn may differ from the
    original payload only by redaction — no name, no free text (academic:
    attribution redacted, material link unchanged by the client)."""
    if args.get("consent_withdrawn") is not True:
        return False
    if args.get("public_consent") is True or _clean(args.get("name"), 80):
        return False
    if args.get("academic") is True:
        return True
    return not (_clean(args.get("extra"), 4000) or _clean(args.get("notes"), 2000)
                or _clean(args.get("sources"), 2000)
                or any(t.endswith("::note") or t.startswith("grade-comment:")
                       for t in (args.get("answers") or {})))


def _filtered_receipt(payload, args):
    want = set((args.get("answers") or {}).keys())
    acc = sorted(t for t in payload.get("accepted_ids", []) if t in want)
    return {**payload, "stored": len(acc), "accepted_ids": acc,
            "free_text_stored": bool(args.get("extra") or args.get("sources")
                                     or args.get("notes")),
            "duplicate": True, "consent_withdrawn": True}


def submit_review(args, ip="unknown"):
    # BUG-019/changed-payload: reserve the idempotency key atomically.
    # Simultaneous identical submissions: one stores, the rest wait and
    # return the same receipt. Same key + changed payload = 409, never a
    # silent duplicate or a silently dropped edit.
    if not isinstance(args, dict):
        return 400, {"error": "submission must be an object"}
    # Privacy (Minga v84): without public consent, identity/free-text
    # never enter hash, record, or receipts — normalize before anything.
    if args.get("public_consent") is not True:
        args = dict(args)
        args["name"] = ""; args["age"] = ""; args["neighborhood"] = ""
        if not (args.get("academic") is True and args.get("publish_material") is True):
            args["extra"] = ""; args["notes"] = ""; args["sources"] = ""
            if isinstance(args.get("answers"), dict):
                args["answers"] = {t: a for t, a in args["answers"].items()
                    if not (str(t).endswith("::note") or str(t).startswith("grade-comment:"))}
    idem = _clean(args.get("idempotency_key"), 120)
    if not idem:
        # BUG-031: no key = no dedupe possible; retries would duplicate
        # evidence. Reviewer/academic pages always send one.
        return 400, {"error": "idempotency_key required — reload the page and send again"}
    phash = _payload_hash(args)
    while True:
        with _idem_lock:
            if idem in _idem_receipts:
                status, payload, old_hash = _idem_receipts[idem]
                if old_hash != phash:
                    if _consent_withdrawn_ok(args) and set(args.get("answers") or {}) <= set(payload.get("accepted_ids", [])):
                        return status, _filtered_receipt(payload, args)
                    return 409, {"error": "idempotency key reused with changed answers — reload and send again"}
                return status, {**payload, "duplicate": True}
            event = _idem_pending.get(idem)
            if event is None:
                event = threading.Event(); _idem_pending[idem] = event; break
        event.wait(timeout=35)
    try:
        status, payload = _submit_review_inner(args, ip, phash)
        if status == 201:
            with _idem_lock:
                _idem_receipts[idem] = (status, payload, phash)
        return status, payload
    finally:
        with _idem_lock:
            _idem_pending.pop(idem, None)
        event.set()

def _submit_review_inner(args, ip="unknown", phash=None):
    """Store reviewer answers as a GitHub issue — the durable source of
    truth. Reviewer needs no account; the server's token (env only,
    issues-write on this repo only) creates the issue. Nothing is
    auto-approved: answers feed quorum + human exceptions later.
    Returns (http_status, payload)."""
    if args.get("website"):  # honeypot: humans never fill this
        return 400, {"error": "invalid submission"}
    idem = _clean(args.get("idempotency_key"), 120)
    now = time.time()
    hits = _review_hits[ip]
    while hits and hits[0] < now - 3600:
        hits.popleft()
    if len(hits) >= 10:
        return 429, {"error": "too many submissions this hour — try later"}
    for _f in ("country","city","neighborhood","name","age","extra","notes",
               "city_original","country_original","place_id"):
        if args.get(_f) is not None and not isinstance(args.get(_f), str):
            return 400, {"error": f"{_f} must be text"}
    # BUG-034: oversized fields are rejected field-specifically, never
    # silently truncated behind a success receipt (URLs included).
    for _f, _lim in FIELD_LIMITS.items():
        _v = args.get(_f)
        if isinstance(_v, str) and len(_v.strip()) > _lim:
            return 400, {"error": f"{_f} is too long (max {_lim} characters) — shorten it and send again; nothing was stored"}
    if isinstance(args.get("sources"), list) and \
            len("\n".join(x for x in args["sources"] if isinstance(x, str))) > FIELD_LIMITS["sources"]:
        return 400, {"error": "sources is too long (max 2000 characters) — shorten it and send again; nothing was stored"}
    country, city = _clean(args.get("country"), 60), _clean(args.get("city"), 60)
    if not country or not city:
        return 400, {"error": "country and city are required"}
    # BUG-045: stored place identity is canonical (known aliases, country-
    # scoped) and recomputed here — a client-sent place_id is never trusted.
    # The entered spelling(s) are preserved alongside it.
    _originals_in = args.get("city_originals")
    if _originals_in is not None and (not isinstance(_originals_in, list)
            or len(_originals_in) > 10
            or not all(isinstance(x, str) and len(x.strip()) <= 60
                       for x in _originals_in)):
        return 400, {"error": "city_originals must be a short list of place spellings"}
    city_original = _clean(args.get("city_original"), 60) or city
    city_originals = []
    for _o in [city_original] + [_clean(x, 60) for x in (_originals_in or [])]:
        if _o and _o not in city_originals:
            city_originals.append(_o)
    _canonical = canonical_place(country, city_original)
    country_original, city_entered = country, city
    country, city = _canonical["country"], _canonical["city"]
    # BUG-036/048: academic material may cover any place in the world.
    # A reviewer from an "Other" country sends their actual country name
    # (e.g. France, Paris) — never inferred from the city, never stored
    # as a bare "Other". Word/grade answers stay bounded by the canonical
    # inventory below: an unknown place has no batch and no grade texts,
    # so only new words/sources/comments (public consent) can be stored
    # for it, exactly as "Other" allowed before, now honestly labelled.
    if args.get("academic") is not True and country == "Other":
        _other = _clean(args.get("country_original"), 60)
        if _other and _other != "Other":
            country_original, country = _other, _other
            _canonical = canonical_place(country, city_original)
            city = _canonical["city"]
    answers = args.get("answers") or {}
    # 133 Ecuador words x (answer+who+note) alone exceeds 200 keys; the
    # client chunks at 120, the server accepts a full place in one go.
    if not isinstance(answers, dict) or len(answers) > 1000:
        return 400, {"error": "answers must be an object of at most 1000 entries"}
    clean_answers = {}
    import re as _re2
    for term, answer in answers.items():
        if not isinstance(term, str) or not term.strip() or len(term) > 80 or any(ord(c) < 32 for c in term):
            return 400, {"error": "invalid answer key"}
        if term.startswith("grade-comment:") or term.endswith("::note"):
            if term.startswith("grade-comment:") and not _re2.fullmatch(r"grade-comment:(ec|mx|ar|au)-\d+", term):
                return 400, {"error": "invalid grade comment key"}
            if not isinstance(answer, str):
                return 400, {"error": "comment must be text"}
            if len(answer.strip()) > 1000:  # BUG-034, never truncate
                return 400, {"error": f"note for {_clean(term, 60)} is too long (max 1000 characters) — shorten it and send again; nothing was stored"}
            clean_answers[_clean(term, 80)] = _clean(answer, 1000); continue
        if term.startswith("grade:"):
            if not _re2.fullmatch(r"grade:(ec|mx|ar|au)-\d+", term) or answer not in GRADE_ANSWERS:
                return 400, {"error": f"unknown grade answer for {_clean(term, 60)}"}
            clean_answers[_clean(term, 80)] = answer; continue
        if term.endswith("::who"):
            if answer not in ("Old people", "Young people", "Both", "Only in some contexts"):
                return 400, {"error": f"unknown who answer for {_clean(term, 60)}"}
            clean_answers[_clean(term, 80)] = answer; continue
        if not isinstance(answer, str) or answer not in WORD_ANSWERS:
            return 400, {"error": f"unknown answer for {_clean(term, 60)}"}
        clean_answers[_clean(term, 80)] = answer
    # Who belongs only to Yes/Sometimes; drop stale who from a changed
    # primary answer. Grade texts belong to their own country.
    # BUG-030: validate canonical ids against the versioned inventory —
    # unknown words/grades/comments are rejected, not stored as votes.
    # Dependent fields (::who/::note/grade-comment) need their parent in
    # the same record (BUG-028 chunking keeps records whole).
    _known = REVIEW_TERMS.get(country, set())
    def _term_city_ok(term):
        cities = (REVIEW_TERM_CITIES.get(country) or {}).get(term, set())
        if not cities or None in cities:
            return True  # explicitly country-scope inventory entry
        return any(c and canonical_place(country, c)["id"] == canonical_place(country, city)["id"]
                   for c in cities)
    for _t in list(clean_answers):
        _base = _t[:-5] if _t.endswith("::who") else _t[:-6] if _t.endswith("::note") else _t
        if not _t.startswith("grade") and _base in _known and not _term_city_ok(_base):
            return 400, {"error": f"word is for another city, not {city} — reviewers judge only their own city; nothing was stored"}
    for _t in list(clean_answers):
        if _t.endswith("::who"):
            if _t[:-5] not in _known:
                return 400, {"error": f"unknown word for {_clean(_t, 60)}"}
            if _t[:-5] not in clean_answers:
                return 400, {"error": "who answer without its word — send the whole record"}
            if clean_answers.get(_t[:-5]) not in ("Yes, we say it", "Sometimes"):
                del clean_answers[_t]
        elif _t.endswith("::note"):
            if _t[:-6] not in _known:
                return 400, {"error": f"unknown word for {_clean(_t, 60)}"}
            if _t[:-6] not in clean_answers:  # BUG-037 detached note
                return 400, {"error": "word note without its word — send the whole record"}
        elif _t.startswith("grade-comment:"):
            _gid = _t.split(":", 1)[1]
            _g = REVIEW_GRADES.get(_gid) or {}
            # BUG-046: reviewers grade only texts localized for their own
            # place — country AND city (canonical identity), never a
            # neighbouring city's sample under their place.
            if _g.get("country") != country or canonical_place(country, city)["id"] != canonical_place(_g.get("country",""), _g.get("city",""))["id"]:
                return 400, {"error": f"grade text is for {_g.get('city') or _g.get('country') or 'another place'}, not your place — reviewers grade only their own place; nothing was stored"}
            if "grade:" + _gid not in clean_answers:  # BUG-037 detached
                return 400, {"error": "grade comment without its grade — send the whole record"}
        elif _t.startswith("grade:"):
            _g = REVIEW_GRADES.get(_t[6:]) or {}
            if _g.get("country") != country or canonical_place(country, city)["id"] != canonical_place(_g.get("country",""), _g.get("city",""))["id"]:
                return 400, {"error": f"grade text is for {_g.get('city') or _g.get('country') or 'another place'}, not your place — reviewers grade only their own place; nothing was stored"}
        elif _t not in _known:
            return 400, {"error": f"unknown word for {_clean(_t, 60)}"}
    sources = args.get("sources")
    if isinstance(sources, list):  # academic form / API clients may send a list
        if not all(isinstance(x, str) for x in sources):
            return 400, {"error": "sources must be text links"}
        sources = "\n".join(sources)
    elif sources is not None and not isinstance(sources, str):
        return 400, {"error": "sources must be text links"}
    # BUG-038: every source line must be a real http(s) link. Notes belong
    # in notes/new-words, never disguised as sources.
    if sources:
        for _line in sources.splitlines():
            if _line.strip() and not _valid_source_url(_line):
                return 400, {"error": "sources must be links starting with https:// (one per line) — fix the link or move the text to notes; nothing was stored"}
    age = _clean(args.get("age"), 20)
    if age not in ("Under 18", "18-24", "25-34", "35-44", "45-54",
                   "55-64", "65+", "Prefer not to say"):
        age = None  # unknown age labels are dropped, never stored as data
    if args.get("academic") is True:
        # Academic schema boundary (Dot hunt04): academic submissions carry
        # material metadata + source link only — ordinary reviewer
        # answers/notes/new-words can never ride the publish consent.
        if clean_answers or _clean(args.get("notes"), 2000):
            return 400, {"error": "academic submissions cannot carry reviewer answers or notes"}
        if not _clean(args.get("extra"), 4000).startswith("ACADEMIC:"):
            return 400, {"error": "academic extra must be ACADEMIC material metadata"}
        _src = _clean(sources, 2000)
        if not _src or not all(l.startswith(("https://", "http://"))
                                for l in _src.splitlines() if l.strip()):
            return 400, {"error": "academic source link required"}
    # BUG-040: stable pseudonymous per-place device id (not a name), so
    # counting treats a later held-note send as the same anonymous
    # reviewer. Malformed ids are dropped, never stored as identity.
    _rid = _clean(args.get("reviewer_id"), 60)
    import re as _re3
    if not _re3.fullmatch(r"wl-anon-[a-z0-9-]{6,40}", _rid or ""):
        _rid = None
    record = {
        "reviewer_id": _rid,
        "place": {"country": country, "country_original": country_original,
                  "city": city, "city_original": city_original,
                  "city_originals": city_originals,
                  "place_id": _canonical["id"],
                  "neighborhood": _clean(args.get("neighborhood"), 60)},
        "credit_name": _clean(args.get("name"), 80) or None,
        "age_group": age,
        "answers": clean_answers,
        "new_words": _clean(args.get("extra"), 4000),
        "notes": _clean(args.get("notes"), 2000),
        "sources": _clean(sources, 2000),
        "submitted_via": "reviewer page (server)", "idempotency_key": idem or None,
        "payload_hash": phash,
    }
    if not clean_answers and not record["new_words"] and not record["sources"] and not record["notes"]:
        return 400, {"error": "nothing to send yet — answer a word first"}
    token = os.environ.get("GITHUB_ISSUES_TOKEN")
    if not token:
        return 503, {"error": "reviewer inbox not configured yet",
                     "fallback": "github"}
    # BUG-018: only a real JSON true is consent. "false", 1, "true" are not.
    public = args.get("public_consent") is True
    academic = args.get("academic") is True
    if academic and args.get("publish_material") is not True:
        return 400, {"error": "academic material needs explicit publish consent"}
    if academic and not public:
        # Material link publishes (explicit publish_material consent);
        # attribution (name/institution) stays private without public box.
        record = {**record, "credit_name": None, "age_group": None,
                  "place": {**record["place"], "neighborhood": None},
                  "attribution": "academic material published, attribution private"}
    elif not public:
        # Private by default covers free text too (Dot V59 #8): new words,
        # sources and grade comments never enter the public issue without
        # explicit public consent. Word answers/grades stay, anonymously.
        record = {**record, "credit_name": None, "age_group": None,
                  "new_words": "", "sources": "", "notes": "",
                  "answers": {t: a for t, a in clean_answers.items()
                              if not t.startswith("grade-comment:")
                              and not t.endswith("::note")},
                  "place": {**record["place"], "neighborhood": None},
                  "attribution": "private by default"}
        clean_answers = record["answers"]
        if not clean_answers:
            return 400, {"error": "nothing public to send — tick the public box to share new words/sources, or answer a word"}
    if idem:
        # Durable dedupe (BUG-019): the key+hash live in the stored issue
        # record, so a retry after a server restart still finds its receipt.
        try:
            for _page in (1, 2, 3):
                _req = urllib.request.Request(
                    f"https://api.github.com/repos/arturouxd/write-local/issues?state=all&per_page=100&page={_page}",
                    headers={"Authorization": f"Bearer {token}",
                             "Accept": "application/vnd.github+json",
                             "User-Agent": "WriteLocal/1.0"})
                with urllib.request.urlopen(_req, timeout=15) as _r:
                    _issues = json.loads(_r.read())
                if not isinstance(_issues, list) or not _issues:
                    break
                for _iss in _issues:
                    _body = _iss.get("body") or ""
                    if idem not in _body:
                        continue
                    _m = _body.split("WRITE-LOCAL-REVIEWER-JSON-BEGIN -->")
                    _rec = {}
                    if len(_m) > 1:
                        try: _rec = json.loads(_m[1].split("<!--")[0])
                        except Exception: _rec = {}
                    if _rec.get("idempotency_key") != idem:
                        continue
                    _acc = sorted((_rec.get("answers") or {}).keys())
                    _receipt = {"ok": True, "stored": len(_acc),
                                 "accepted_ids": _acc,
                                 "free_text_stored": bool(_rec.get("new_words") or _rec.get("sources") or _rec.get("notes")),
                                 "issue": _iss.get("number"),
                                 "issue_url": _iss.get("html_url"), "duplicate": True}
                    if phash and _rec.get("payload_hash") and _rec["payload_hash"] != phash:
                        if _consent_withdrawn_ok(args) and set(args.get("answers") or {}) <= set(_acc):
                            return 201, _filtered_receipt(_receipt, args)
                        return 409, {"error": "idempotency key reused with changed answers — reload and send again"}
                    return 201, _receipt
                if len(_issues) < 100:
                    break
        except Exception:
            # BUG-031: dedupe lookup unavailable -> fail safely, never
            # create a possible duplicate. Client keeps drafts, retries.
            return 503, {"error": "could not verify this send was not already stored — press SEND again to retry"}
    place = ", ".join(p for p in (country, city, record["place"]["neighborhood"]) if p)
    if city_original != city:
        place += f" (entered as {city_original})"
    lines = "\n".join(f"- {t}: {a}" for t, a in clean_answers.items())
    body = (f"Place: {place}\n"
            f"Reviewer credit name: {record['credit_name'] or '(anonymous)'}\nAge group: {record.get('age_group') or '(not given)'}\n\n"
            f"Word answers:\n{lines or '(none yet)'}\n\n"
            f"New words/phrases:\n{record['new_words']}\n\n"
            f"Notes/comments:\n{record.get('notes','')}\n\n"
            f"Sources/videos:\n{record['sources']}\n\n"
            "<!-- WRITE-LOCAL-REVIEWER-JSON-BEGIN -->\n"
            + json.dumps(record, ensure_ascii=False, indent=1)
            + "\n<!-- WRITE-LOCAL-REVIEWER-JSON-END -->")
    req = urllib.request.Request(
        "https://api.github.com/repos/arturouxd/write-local/issues",
        data=json.dumps({"title": f"Word review: {place}"[:120],
                         "body": body}).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {token}",
                 "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28",
                 "User-Agent": "WriteLocal/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            issue = json.loads(r.read())
    except urllib.error.HTTPError as e:
        return 502, {"error": "could not store answers", "github_status": e.code,
                     "fallback": "github"}
    hits.append(now)
    # BUG-027: exact acknowledgement — accepted ids + free-text flag, so
    # the client can verify cardinality instead of trusting a count.
    payload = {"ok": True, "stored": len(clean_answers),
               "accepted_ids": sorted(clean_answers.keys()),
               "free_text_stored": bool(record["new_words"] or record["sources"] or record.get("notes")),
               "issue": issue.get("number"), "issue_url": issue.get("html_url")}
    return 201, payload


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers",
                         "Content-Type, Accept, MCP-Protocol-Version, Mcp-Session-Id")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, code, page, clear_tiktok_state=False):
        body = page.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        if clear_tiktok_state:
            self.send_header("Set-Cookie",
                             f"{TIKTOK_STATE_COOKIE}=; Path=/tiktok; Max-Age=0; "
                             "HttpOnly; Secure; SameSite=Lax")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _cookie(self, name):
        for part in (self.headers.get("Cookie") or "").split(";"):
            key, sep, value = part.strip().partition("=")
            if sep and key == name:
                return value
        return None

    def do_OPTIONS(self):
        self._send(204, {})

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/tiktok/login":
                state = secrets.token_urlsafe(32)
                url = tiktok_login_url(state)
                if not url:
                    self._send_html(503, _tiktok_page(
                        "TikTok is not configured yet",
                        "Write Local still needs its TikTok server settings."))
                else:
                    self.send_response(302)
                    self.send_header("Location", url)
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Set-Cookie",
                                     f"{TIKTOK_STATE_COOKIE}={state}; Path=/tiktok; "
                                     "Max-Age=600; HttpOnly; Secure; SameSite=Lax")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
            elif u.path == "/tiktok/callback":
                code, page = tiktok_callback(q, self._cookie(TIKTOK_STATE_COOKIE))
                self._send_html(code, page, clear_tiktok_state=True)
            elif u.path in ("/", "/health"):
                self._send(200, {"ok": True, **DOORS} if u.path == "/health" else DOORS)
            elif u.path == "/lookup":
                self._send(200, tool_lookup_local_form(
                    {"term": q["term"], "country": q["country"]}))
            elif u.path == "/forms":
                self._send(200, tool_list_local_forms(
                    {"country": q["country"], "region": q.get("region"),
                     "limit": int(q.get("limit") or 50)}))
            else:
                self._send(404, {"error": "not found", "doors": DOORS["endpoints"]})
        except KeyError as exc:
            self._send(400, {"error": f"missing parameter: {exc}"})
        except Exception as exc:  # noqa: BLE001 - report, never crash the door
            self._send(500, {"error": str(exc)})

    def do_POST(self):
        u = urlparse(self.path)
        if u.path not in ("/check", "/mcp", "/localize", "/reviewer"):
            self._send(404, {"error": "not found", "doors": DOORS["endpoints"]})
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 65536:
                self._send(413, {"error": "submission too large"}); return
            args = json.loads(self.rfile.read(n) or b"{}")
            if u.path == "/reviewer":
                ip = (self.headers.get("X-Forwarded-For") or
                      self.client_address[0]).split(",")[0].strip()
                code, payload = submit_review(args, ip)
                self._send(code, payload); return
            if u.path == "/mcp":
                # Remote MCP, stateless: one JSON-RPC message in, one out.
                # Notifications (no id) get 202 and no body, per MCP HTTP.
                resp = mcp_handle(args)
                if resp is None:
                    self.send_response(202)
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                else:
                    self._send(200, resp)
                return
            if u.path == "/localize":
                try:
                    self._send(200, localize(args))
                except RuntimeError as exc:
                    code = 503 if str(exc).startswith("AI_NOT_CONFIGURED") else 502
                    self._send(code, {"error": str(exc)})
                return
            if args.get("register") not in ("formal", "informal"):
                raise ValueError("register must be formal or informal")
            self._send(200, check(args["text"], args["country"], args["register"], city=args.get("city"), neighborhood=args.get("neighborhood")))
        except (KeyError, ValueError) as exc:
            self._send(400, {"error": str(exc)})
        except Exception as exc:
            self._send(502, {"error": "localize failed", "detail": str(exc)[:300]})

    def log_message(self, fmt, *args):  # quiet; hosts capture stderr anyway
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
