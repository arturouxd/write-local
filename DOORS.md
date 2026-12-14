# Write Local — every door

One tool, every way in. Users get a web page. AIs get tools they can call.
The most important doors are the AI ones: MCP, named access, skill,
manifest, and API — so any AI can reach Write Local without a human
carrying rules in by hand.

| Door | Who it's for | Status |
|---|---|---|
| Web app | People: paste, pick country + register, check | **Live**: https://arturouxd.github.io/write-local/ |
| Static read-only API (`api/`) | Any AI/system: GET local forms with sources | **Live on GitHub Pages**: https://arturouxd.github.io/write-local/api/index.json |
| MCP server (`mcp_server.py`) | AI platforms/assistants call it themselves, mid-conversation | In repo, tested; runs locally in the client's config |
| `/write-local` named command | Internal company AI, accessed by name like Meta's internal tools | In repo; install one-liners below |
| Claude Skill (`skills/write-local/SKILL.md`) | Claude reviews with Write Local rules every time | In repo, measured 53/60 -> 58/60 |
| Tool manifest (`tool.json`) | Internal AI directories register the tool from one file | In repo |
| Install pack (`dist/write-local-install.zip`) | Command + skill + MCP config in one download | In repo |
| Hosted HTTP API (`server.py` + `openapi.yaml`) | Any platform: POST /check, GET /lookup, GET /forms | Ready to deploy, tested locally; **not hosted yet** — needs an account approval (below) |
| Remote MCP (`POST /mcp` in `server.py`) | AI clients connect over HTTPS, no local files | Built and tested locally (stateless JSON-RPC, same three tools); goes live with the same hosting decision as the HTTP API |
| CLI (`checker.py`) | Terminal, scripts, CI checks on customer copy | In repo, tested |
| GitHub repo | Proof, source, contributions | Live: https://github.com/arturouxd/write-local |
| Data files (`data/*.json`) | Researchers, other tools, quorum evidence | In repo; EC part-validated, MX/AR sourced drafts |

## Static API — live, read-only, no account

GitHub Pages serves generated JSON (`tools/build_api.py` builds it from
`data/`, the source of truth). Any AI or system can GET:

```text
https://arturouxd.github.io/write-local/api/index.json        door map + counts
https://arturouxd.github.io/write-local/api/forms/ec.json     Ecuador (76)
https://arturouxd.github.io/write-local/api/forms/mx.json     Mexico (36)
https://arturouxd.github.io/write-local/api/forms/ar.json     Argentina (32)
https://arturouxd.github.io/write-local/api/lookup.json       every term
https://arturouxd.github.io/write-local/api/lookup/veci.json  one term (accent-folded slug)
```

Entries carry meaning, place, register, example, contrast, source,
status, and confidence. No file for a term means no sourced entry —
do not invent a regional norm. Read-only by design: checking a draft
(`POST /check`) needs a running server, below.

## MCP — connect an AI client

Dependency-free MCP server over stdio. Tools: `check_writing`,
`lookup_local_form`, `list_local_forms`.

Claude Code (one command, from the repo folder):

```bash
claude mcp add write-local -- python3 "$PWD/mcp_server.py"
```

Claude Desktop / generic MCP client config (fix the path):

```json
{
  "mcpServers": {
    "write-local": {
      "command": "python3",
      "args": ["/absolute/path/to/write-local/mcp_server.py"]
    }
  }
}
```

Any MCP-capable client (Claude, ChatGPT connectors that speak MCP,
internal company AI with MCP support) uses the same shape: name the
server, point at `mcp_server.py`, and the model calls `check_writing`
itself. Remote MCP (HTTPS, no local files) needs hosting — below.

## Named access — /write-local

Inside a company AI, tools are called by name. Install one-liners:

```bash
# from a clone of the repo
mkdir -p ~/.claude/commands ~/.claude/skills
cp .claude/commands/write-local.md ~/.claude/commands/
cp -R skills/write-local ~/.claude/skills/

# or without cloning (command + skill only)
mkdir -p ~/.claude/commands ~/.claude/skills/write-local
curl -fsSL https://raw.githubusercontent.com/arturouxd/write-local/main/.claude/commands/write-local.md -o ~/.claude/commands/write-local.md
curl -fsSL https://raw.githubusercontent.com/arturouxd/write-local/main/skills/write-local/SKILL.md -o ~/.claude/skills/write-local/SKILL.md
```

Then anyone types:

```text
/write-local MX formal Hola, ¿tienes un minuto? Vale, te llamo luego.
/write-local EC informal Ya llegué, ñaña, ¿me das una yapa veci?
```

Internal directories register `tool.json` instead — same name, same tool.
One-download version: `dist/write-local-install.zip`.

## Hosted check API + remote MCP — ready, needs one approval

`server.py` is a dependency-free HTTP server mirroring the MCP tools
(`POST /check`, `GET /lookup`, `GET /forms`, `GET /health`, CORS open,
nothing stored), tested locally. `openapi.yaml` is its spec. Hosting is
one deploy step — but every host needs an account, so this door opens
only with the owner's approval. Free paths, honestly:

| Host | Fit | What the owner must approve |
|---|---|---|
| Cloudflare Workers | Free tier, global, no cold sleep; needs a JS/TS port or Python Workers (beta) | Cloudflare account + terms |
| Vercel | Free hobby tier; Python functions fit `server.py` shape | Vercel account + terms; hobby = non-commercial |
| Render | Free web service runs `python3 server.py` as-is; sleeps when idle | Render account + terms |
| Fly.io | Runs the server as-is, always-on possible; free allowance is limited, card usually required | Fly account + payment method |
| Railway | Simple deploy; trial credit, then paid | Railway account + payment method |

Recommendation: Render free first (zero code change, one deploy), move to
Cloudflare/Fly when traffic or sleep latency matters. Remote MCP rides
the same host: `POST /mcp` in `server.py` already serves the same three
tools over HTTPS (stateless JSON-RPC), tested locally. `render.yaml`
makes the Render deploy one click; `CONTRACT.md` freezes contract v1
(add-only) so improving the engine never breaks a door. Until then, MCP runs locally and the static API +
web app are the public doors. No account has been created and nothing
has been spent.

## Honest status

Live today: web app, GitHub repo, and the static API (v9/v10 pushed 2026-12-14).
In repo and tested: MCP, `/write-local`, Skill, manifest, install pack,
CLI, data, deploy-ready server. Decision only: hosting the POST API +
remote MCP (both built and tested; `render.yaml` ready). MX/AR data are sourced drafts; EC is part-validated.


Hosted door live: https://write-local.onrender.com (POST /check, POST /mcp, GET /health). Free tier sleeps when idle.
