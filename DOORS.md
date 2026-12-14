# Write Local — every door

One tool, every way in. Users get a web page. AIs get tools they can call.

| Door | Who it's for | Status |
|---|---|---|
| Web app (`index.html`) | People: paste, pick country + register, check | In repo; live once GitHub Pages is enabled (Settings > Pages > main / root) |
| MCP server (`mcp_server.py`) | AI platforms/assistants call it themselves, mid-conversation | In repo, tested |
| `/write-local` named command (`.claude/commands/write-local.md`) | Internal company AI, accessed by name like Meta's internal tools | In repo |
| Claude Skill (`skills/write-local/SKILL.md`) | Claude reviews with Write Local rules every time | In repo, measured 53/60 -> 58/60 |
| Tool manifest (`tool.json`) | Internal AI directories register the tool from one file | In repo |
| HTTP API (`openapi.yaml`) | Any platform over HTTP | Spec only — not hosted yet |
| CLI (`checker.py`) | Terminal, scripts, CI checks on customer copy | In repo, tested |
| GitHub repo | Proof, source, contributions | Live: https://github.com/arturouxd/write-local |
| Data files (`data/*.json`) | Researchers, other tools, quorum evidence | In repo; EC part-validated, MX/AR sourced drafts |

## MCP — connect an AI client

Write Local is a dependency-free MCP server over stdio. Tools:
`check_writing`, `lookup_local_form`, `list_local_forms`.

Claude Code / Claude desktop-style MCP config:

```json
{
  "mcpServers": {
    "write-local": {
      "command": "python3",
      "args": ["/path/to/write-local/mcp_server.py"]
    }
  }
}
```

Any MCP-capable client (Claude, ChatGPT connectors that speak MCP, internal
company AI with MCP support) uses the same shape: name the server, point at
`mcp_server.py`, and the model can call `check_writing` itself — no human
pasting rules. Hosted/remote MCP is future work; today it runs locally.

## HTTP API — spec, not hosted

`openapi.yaml` specifies `POST /check`, `GET /lookup`, `GET /forms`,
mirroring the MCP tools, for the future hosted service. No endpoint is live
yet; the spec exists so platforms can plan integration and so hosting is a
deployment step, not a redesign.

## Named access — /write-local

Inside a company AI, tools are called by name. Install
`.claude/commands/write-local.md` (see README) or register `tool.json` in
the internal directory, then anyone types:

```text
/write-local MX formal Hola, ¿tienes un minuto? Vale, te llamo luego.
```
