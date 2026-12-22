#!/usr/bin/env python3
"""Write Local MCP server — dependency-free, stdio, JSON-RPC 2.0.

Exposes Write Local as tools an AI assistant can call mid-conversation:
  check_writing      text + country + register -> flags + conserved forms
  lookup_local_form  term + country -> entries with source/status
  list_local_forms   country (+ region) -> local-form entries

Run:  python3 mcp_server.py
Speaks newline-delimited JSON-RPC on stdin/stdout (MCP stdio transport).
Logs, if any, go to stderr only — stdout is the protocol channel.
"""
import json, os, sys, unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from checker import check  # noqa: E402

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SERVER = {"name": "write-local", "version": "0.2.0"}
DEFAULT_PROTOCOL = "2024-11-05"

TOOLS = [
    {
        "name": "check_writing",
        "description": (
            "Check a Spanish draft for a named audience country and register "
            "(formal/informal). Returns flags classified PASS/STYLE/LOCALE/"
            "REGISTER/CULTURAL RISK with reasons, plus conserved local forms "
            "that must be kept, not corrected away. Correct Spanish is not "
            "the same as locally natural or socially appropriate Spanish."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The draft message to check."},
                "country": {"type": "string", "description": "ISO country of the audience, e.g. MX, EC, AR, ES, CO, US."},
                "register": {"type": "string", "enum": ["formal", "informal"],
                             "description": "Relationship register. Executives/customers/parents = formal unless already informal."},
                "city": {"type": "string", "description": "Optional audience city; city is smallest required proof scope."},
                "neighborhood": {"type": "string", "description": "Optional context only; never required or claimed without exact evidence."},
            },
            "required": ["text", "country", "register"],
        },
    },
    {
        "name": "lookup_local_form",
        "description": (
            "Look up a local word/expression in the Write Local database for a "
            "country. Returns matching entries with meaning, place, register, "
            "example, contrast term, source, status, and confidence. No match "
            "means no sourced entry — do not invent a regional norm."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "term": {"type": "string", "description": "Word or expression to look up, e.g. 'veci', 'yapa'."},
                "country": {"type": "string", "description": "ISO country, e.g. EC."},
            },
            "required": ["term", "country"],
        },
    },
    {
        "name": "list_local_forms",
        "description": (
            "List sourced local forms for a country, optionally filtered by "
            "region (e.g. Sierra, Costa). Local forms are identity to "
            "conserve, not errors to fix. Entries carry status "
            "(draft/reviewed) and confidence."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "country": {"type": "string", "description": "ISO country, e.g. EC."},
                "region": {"type": "string", "description": "Optional region filter, e.g. Sierra, Costa, Amazonía."},
                "city": {"type": "string", "description": "Optional exact city filter; country-scope entries are labeled, other-city entries excluded."},
                "limit": {"type": "integer", "description": "Max entries to return (default 50)."},
            },
            "required": ["country"],
        },
    },
]


def _norm(s):
    """Lowercase + strip accents, for forgiving term matching."""
    s = unicodedata.normalize("NFKD", (s or "").lower().strip())
    return "".join(c for c in s if not unicodedata.combining(c))


def load_entries(country=None):
    """All sourced entries from data/*.json (arrays of entry objects)."""
    entries = []
    if os.path.isdir(DATA_DIR):
        for name in sorted(os.listdir(DATA_DIR)):
            if not name.endswith(".json") or name.endswith(".v2.json"):
                continue  # .v2.json files are migration copies, not extra entries
            try:
                data = json.load(open(os.path.join(DATA_DIR, name), encoding="utf-8"))
            except (ValueError, OSError):
                continue
            if isinstance(data, list):
                entries.extend(e for e in data if isinstance(e, dict) and "term" in e and "place" in e)
    if country:
        entries = [e for e in entries if (e.get("place") or {}).get("country") == country.upper()]
    return entries


def tool_check_writing(args):
    return check(args["text"], args["country"], args["register"],
                 city=args.get("city"), neighborhood=args.get("neighborhood"))


def tool_lookup_local_form(args):
    term, country = _norm(args["term"]), args["country"].upper()
    hits = []
    for e in load_entries(country):
        variants = [_norm(v) for v in e["term"].split("/")]
        if term in variants or any(term == v or term in v.split() for v in variants):
            hits.append(e)
    return {"term": args["term"], "country": country, "found": len(hits), "entries": hits,
            "note": None if hits else "No sourced entry. Do not invent a regional norm."}


def tool_list_local_forms(args):
    country = args["country"].upper()
    region = args.get("region")
    limit = int(args.get("limit") or 50)
    entries = load_entries(country)
    if region:
        entries = [e for e in entries if _norm((e.get("place") or {}).get("region") or "") == _norm(region)]
    city = args.get("city")
    if city:
        entries = [e for e in entries
                   if not (e.get("place") or {}).get("city")
                   or _norm((e.get("place") or {}).get("city")) == _norm(city)]
    entries = [{**e, "required_scope": "city",
                "evidence_scope": "city" if (e.get("place") or {}).get("city") else "country",
                "city_claim": ("city_evidence_recorded" if city and (e.get("place") or {}).get("city") else "insufficient_coverage_no_claim"),
                "neighborhood_required": False,
                "neighborhood_claim": "insufficient_coverage_no_claim"} for e in entries]
    return {"country": country, "region": region, "city": city,
            "place_scope": {"required_scope": "city", "neighborhood_required": False},
            "total": len(entries),
            "returned": min(len(entries), limit), "entries": entries[:limit]}


HANDLERS = {"check_writing": tool_check_writing,
            "lookup_local_form": tool_lookup_local_form,
            "list_local_forms": tool_list_local_forms}


def handle(msg):
    """One JSON-RPC message in -> response dict or None (notification)."""
    method, mid, params = msg.get("method"), msg.get("id"), msg.get("params") or {}
    if mid is None:  # notification, e.g. notifications/initialized
        return None
    if method == "initialize":
        result = {
            "protocolVersion": params.get("protocolVersion") or DEFAULT_PROTOCOL,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER,
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if name not in HANDLERS:
            return {"jsonrpc": "2.0", "id": mid,
                    "error": {"code": -32602, "message": f"Unknown tool: {name}"}}
        try:
            out = HANDLERS[name](args)
        except (KeyError, TypeError, ValueError) as exc:
            return {"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": f"Tool error: {exc}"}],
                "isError": True}}
        result = {"content": [{"type": "text",
                                "text": json.dumps(out, ensure_ascii=False, indent=2)}],
                  "structuredContent": out, "isError": False}
    else:
        return {"jsonrpc": "2.0", "id": mid,
                "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        resp = handle(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
