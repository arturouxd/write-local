# Write Local accounts and access ledger

No secret values in this file. Keys/tokens live only in GitHub Secrets or provider dashboards.

## Active free accounts / keys

| Service | Account / owner | Plan / cost | Secret name | Status | Date |
|---|---|---|---|---|---|
| Google Cloud / YouTube Data API v3 | elnomad.com Google ecosystem, project `write-local-discovery` | Free quota, no billing trial | `YOUTUBE_API_KEY` | Key restricted to YouTube Data API v3, added to GitHub Secrets, live run searched 2 found 10 staged 8 | 2026-12-26 |
| Tavily | Google sign-in, elnomad.com ecosystem | Free Researcher, 1,000 credits/month, no card; engine self-cap 900 credits/month basic search; do not enable Pay as you go | `TAVILY_API_KEY` | Key added to GitHub Secrets, live v108 quota 2 credits used | 2026-12-26 |
| Exa | Dashboard account | Free $10 credits/month, $10 onboarding credits added; engine lite search self-cap $9/month equivalent = 2,250 searches/month; do not add card/auto-recharge | `EXA_API_KEY` | Key created and added to GitHub Secrets; v108 active but not searched due adapter crash before it, fixed v109 pending push/run | 2026-12-26 |
| GitHub | `arturouxd/write-local` | Free | Actions secrets | Automation runs here | existing |
| Render | `write-local.onrender.com` | Free | `GROQ_API_KEY`, `GITHUB_ISSUES_TOKEN` in Render env | Hosted server | existing |
| Groq | Write Local | Free tier | Render env only | Localize AI | existing |

## Free next, not opened yet

- Reddit API: new public API requests closed 2026-10-31 per current research; approval/blocked, do not create workaround. Adapter secrets remain `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT` if access ever granted.

## Free, approval may be needed

- Instagram/Facebook: Meta app/token, secrets `META_ACCESS_TOKEN`, `INSTAGRAM_USER_ID`, `FACEBOOK_PAGE_ID`.
- TikTok: developer organization **Write Local** and app **Write Local** (Other type, Education category) created 2026-12-27; URL prefix `https://arturouxd.github.io/write-local/` verified 2026-12-27; Terms/Privacy pages live after v110 push. Sandbox **Write Local Test** configured 2026-12-28: Web platform, Login Kit, redirect URI `https://write-local.onrender.com/tiktok/callback`, scopes `user.info.basic` + `video.list`, target user `write.local`. Render holds the Sandbox client key/secret pair in env names only: `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`; values are never recorded here, in chat, or in screenshots. Live callback proof 2026-12-28: authorized account `write.local`, 0 recent videos, no posting, no token shown/stored. Demo video recorded; Production imported the Sandbox configuration, explanation + demo submitted 2026-12-28. **Not approved 2026-12-28**: reviewer said the demo did not show a complete continuous end-to-end flow — it must start at the submitted Website URL, click the TikTok Login entry, complete OAuth, and show `user.info.basic` + `video.list` data inside the product UI, not switch to a pre-opened callback tab. v113 pushed 2026-12-28 (b4114e5): homepage TikTok Login entry live and callback page showing account/video metadata with return link verified by Arturo; first re-recorded demo skipped the OAuth permission screen because write.local was already authorized (auto-auth). v114 adds disable_auto_auth=1 to the TikTok authorize URL so the permission screen always shows; pending Arturo push, demo re-record, and resubmit. After approval, Render must switch to the Production pair. Authorized accounts only, no posting. Research API is academic/nonprofit only; commercial users not eligible, no workaround.
- ASR: free model, authorized audio/video only, `ASR_MODEL_PATH`, `ASR_AUTHORIZED_MEDIA_DIR`.

## Paid/license, wait budget

- Movies/TV dialogue/subtitles: `MOVIES_TV_LICENSED_API_KEY`.
- Restricted corpora licenses: `CORPUS_API_KEY`.
- Paid search/social data beyond free quotas.

## Rules

- Free first. Prove system. Then invest.
- Paid APIs $0, paid subscriptions $0, automatic spending disabled.
- Never paste keys in chat or screenshots.
- El Nomad Google ecosystem/Drive is fine for projects/work; do not confuse building Write Local with building El Nomad web.

## Conversation sources registered 2026-12-29 (no account, no key, no spend)

- Mendoza Encuentro Educativo (UNCuyo journal) and Cuenca Revista Pucara
  (Universidad de Cuenca) publisher transcript items are registered in
  `automation/listening.json` as disabled conversation sources, READY FOR
  REVIEW not LIVE. No account was opened, no key/token exists, no request
  is made while disabled, and no outreach was sent. Rights/blockers are
  recorded per source in listening.json; noncommercial licence scope stays
  out of the user product until Arturo's commercial-scope decision.
