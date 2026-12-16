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
  GET  /                                   -> door map (JSON)

CORS open (read/check only, no state, no accounts). Run locally:
  python3 server.py            # http://127.0.0.1:8765
  PORT=8080 python3 server.py  # hosts inject PORT
Deploy anywhere that runs Python (Fly, Render, Railway, a VPS) with
start command `python3 server.py`. Check/localize text is discarded.
Reviewer answers are the one exception: pressing SEND stores them as a
GitHub issue, by design, as evidence for the database.
"""
import json, os, time, urllib.request, urllib.error
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from checker import check
from mcp_server import handle as mcp_handle
from mcp_server import tool_lookup_local_form, tool_list_local_forms

DOORS = {"tool": "write-local",
         "tagline": "AI writing that sounds like home, not like a translation.",
         "contract": "v1 (CONTRACT.md) — add-only, never rename or remove",
         "endpoints": ["POST /check", "POST /localize", "POST /reviewer",
                       "POST /mcp (remote MCP)",
                       "GET /lookup?term=&country=",
                       "GET /forms?country=&region=&limit=", "GET /health"],
         "static_api": "https://arturouxd.github.io/write-local/api/index.json",
         "web": "https://arturouxd.github.io/write-local/",
         "repo": "https://github.com/arturouxd/write-local"}


def localize(args):
    """AI localize via Groq free tier. Key from env only, never in code."""
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("AI_NOT_CONFIGURED: AI not configured")
    text, country = args["text"], args["country"]
    city, register = args.get("city") or "", args.get("register") or "formal"
    hood, purpose = args.get("neighborhood") or "", args.get("purpose") or ""
    tone = args.get("tone") if args.get("tone") in ("casual", "formal") else "casual"
    forms = tool_list_local_forms({"country": country, "limit": 30})
    prompt = (f"Localize this text for {country} {city} {hood}, audience register {register}, tone {tone} "
              f"({'like chatting with a friend' if tone == 'casual' else 'formal content standards'}), writing type {purpose}. "
              f"Sound from the place, not translated. Use local forms naturally, never force slang. "
              f"Local forms data: {json.dumps(forms, ensure_ascii=False)[:3000]} "
              "Return JSON only with keys localized, choices, meaning_preview. choices explain local words used. meaning_preview is a faithful back-translation of localized into the original language of the text, so a non-speaker can verify meaning. Text: " + text)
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
    result = json.loads(out)
    result["check"] = check(result.get("localized", ""), country, register)
    import re as _re
    _nums = lambda t: sorted(_re.findall(r"\d+(?:[.,]\d+)?", t or ""))
    _neg = lambda t: bool(_re.search(r"\b(no|not|never|cancel\w*|sin|nunca|jamás)\b", (t or "").lower()))
    result["meaning_guard"] = {
        "numbers_preserved": _nums(text) == _nums(result.get("localized", "")),
        "negation_source": _neg(text), "negation_localized": _neg(result.get("localized", "")),
        "note": "deterministic guard only; meaning preview is same-AI back-translation, not independent verification"}
    result["place"] = {"country": country, "city": city, "neighborhood": hood, "purpose": purpose, "tone": tone, "register": register}
    result["evidence"] = {"local_forms_considered": forms.get("returned", 0) if isinstance(forms, dict) else 0, "local_forms_total": forms.get("total", 0) if isinstance(forms, dict) else 0, "source": "Write Local sourced database, reviewer + quorum counts in data/trust.json"}
    return result


REVIEW_ANSWERS = {"Yes, we say it", "Sometimes", "No", "Old people", "Young people", "Offensive", "Other",
                  "Sounds local, publish it", "Sounds local, small fix",
                  "Does not sound local", "Offensive / risky"}
_review_hits = defaultdict(deque)  # ip -> submission times (spam guard)
_idem_receipts = {}  # idempotency_key -> (status, payload); retry returns same receipt, never a second issue


def _clean(value, limit):
    text = str(value or "").replace("WRITE-LOCAL-REVIEWER-JSON", "")
    return text.strip()[:limit]


def submit_review(args, ip="unknown"):
    """Store reviewer answers as a GitHub issue — the durable source of
    truth. Reviewer needs no account; the server's token (env only,
    issues-write on this repo only) creates the issue. Nothing is
    auto-approved: answers feed quorum + human exceptions later.
    Returns (http_status, payload)."""
    if args.get("website"):  # honeypot: humans never fill this
        return 400, {"error": "invalid submission"}
    idem = _clean(args.get("idempotency_key"), 120)
    if idem and idem in _idem_receipts:
        status, payload = _idem_receipts[idem]
        return status, {**payload, "duplicate": True}
    now = time.time()
    hits = _review_hits[ip]
    while hits and hits[0] < now - 3600:
        hits.popleft()
    if len(hits) >= 10:
        return 429, {"error": "too many submissions this hour — try later"}
    country, city = _clean(args.get("country"), 60), _clean(args.get("city"), 60)
    if not country or not city:
        return 400, {"error": "country and city are required"}
    answers = args.get("answers") or {}
    if not isinstance(answers, dict) or len(answers) > 200:
        return 400, {"error": "answers must be an object of at most 200 words"}
    clean_answers = {}
    for term, answer in answers.items():
        if term.startswith("grade-comment:") or term.endswith("::note"):
            clean_answers[_clean(term, 80)] = _clean(answer, 1000); continue
        if term.endswith("::who"):
            if answer not in ("Old people", "Young people", "Both", "Only in some contexts"):
                return 400, {"error": f"unknown who answer for {_clean(term, 60)}"}
            clean_answers[_clean(term, 80)] = answer; continue
        if not isinstance(answer, str) or answer not in REVIEW_ANSWERS:
            return 400, {"error": f"unknown answer for {_clean(term, 60)}"}
        clean_answers[_clean(term, 80)] = answer
    sources = args.get("sources")
    if isinstance(sources, list):  # academic form / API clients may send a list
        sources = "\n".join(str(x) for x in sources)
    age = _clean(args.get("age"), 20)
    if age not in ("Under 18", "18-24", "25-34", "35-44", "45-54",
                   "55-64", "65+"):
        age = None  # unknown age labels are dropped, never stored as data
    record = {
        "place": {"country": country, "city": city,
                  "neighborhood": _clean(args.get("neighborhood"), 60)},
        "credit_name": _clean(args.get("name"), 80) or None,
        "age_group": age,
        "answers": clean_answers,
        "new_words": _clean(args.get("extra"), 4000),
        "notes": _clean(args.get("notes"), 2000),
        "sources": _clean(sources, 2000),
        "submitted_via": "reviewer page (server)", "idempotency_key": idem or None,
    }
    if not clean_answers and not record["new_words"] and not record["sources"] and not record["notes"]:
        return 400, {"error": "nothing to send yet — answer a word first"}
    token = os.environ.get("GITHUB_ISSUES_TOKEN")
    if not token:
        return 503, {"error": "reviewer inbox not configured yet",
                     "fallback": "github"}
    public = bool(args.get("public_consent"))
    if not public:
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
    place = ", ".join(p for p in (country, city, record["place"]["neighborhood"]) if p)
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
    payload = {"ok": True, "stored": len(clean_answers),
               "issue": issue.get("number"), "issue_url": issue.get("html_url")}
    if idem:
        _idem_receipts[idem] = (201, payload)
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

    def do_OPTIONS(self):
        self._send(204, {})

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path in ("/", "/health"):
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
            self._send(200, check(args["text"], args["country"], args["register"]))
        except (KeyError, ValueError) as exc:
            self._send(400, {"error": str(exc)})
        except Exception as exc:
            self._send(502, {"error": "localize failed", "detail": str(exc)[:300]})

    def log_message(self, fmt, *args):  # quiet; hosts capture stderr anyway
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
