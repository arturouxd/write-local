#!/usr/bin/env python3
"""Write Local hosted server — dependency-free HTTP, ready to deploy.

Mirrors the MCP tools over HTTP (see openapi.yaml and CONTRACT.md):
  POST /check    {text, country, register} -> flags + conserved forms
  POST /mcp      remote MCP (stateless JSON-RPC: initialize, ping,
                 tools/list, tools/call — same three tools as stdio)
  GET  /lookup?term=veci&country=EC        -> sourced entries
  GET  /forms?country=MX&region=&limit=50  -> local forms
  GET  /health                             -> {"ok": true, ...}
  GET  /                                   -> door map (JSON)

CORS open (read/check only, no state, no accounts). Run locally:
  python3 server.py            # http://127.0.0.1:8765
  PORT=8080 python3 server.py  # hosts inject PORT
Deploy anywhere that runs Python (Fly, Render, Railway, a VPS) with
start command `python3 server.py`. Nothing is stored; text is checked
and discarded.
"""
import json, os, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from checker import check
from mcp_server import handle as mcp_handle
from mcp_server import tool_lookup_local_form, tool_list_local_forms

DOORS = {"tool": "write-local",
         "tagline": "AI writing that sounds like home, not like a translation.",
         "contract": "v1 (CONTRACT.md) — add-only, never rename or remove",
         "endpoints": ["POST /check", "POST /localize", "POST /mcp (remote MCP)",
                       "GET /lookup?term=&country=",
                       "GET /forms?country=&region=&limit=", "GET /health"],
         "static_api": "https://arturouxd.github.io/write-local/api/index.json",
         "web": "https://arturouxd.github.io/write-local/",
         "repo": "https://github.com/arturouxd/write-local"}


def localize(args):
    """AI localize via Groq free tier. Key from env only, never in code."""
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        return {"error": "AI not configured", "fallback": "phrase engine"}
    text, country = args["text"], args["country"]
    city, register = args.get("city") or "", args.get("register") or "formal"
    forms = tool_list_local_forms({"country": country, "limit": 30})
    prompt = (f"Localize this text for {country} {city}, audience register {register}. "
              f"Sound from the place, not translated. Use local forms naturally, never force slang. "
              f"Local forms data: {json.dumps(forms, ensure_ascii=False)[:3000]} "
              "Return JSON only with keys localized and choices, choices explain local words used. Text: " + text)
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
    result["place"] = {"country": country, "city": city}
    return result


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
        if u.path not in ("/check", "/mcp", "/localize"):
            self._send(404, {"error": "not found", "doors": DOORS["endpoints"]})
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            args = json.loads(self.rfile.read(n) or b"{}")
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
                self._send(200, localize(args)); return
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
