# Write Local engine connections • 2026-12-29
Scope covers the shadow research connections changed in #17 and #18. The founder owns release decisions. Implementation owns the engine and integration. Independent review covers methodology, regressions and UI accuracy.

## Inputs and decisions
GitHub Actions restores automation-state/state.json and invokes automation/engine.py on schedule or eligible main changes. The schedule guard skips near duplicates. The engine reads canonical records and approved targets without writing them. policy.py and research_feedback.py check rights, holdouts and provenance before inspection.

speech_context.py checks two reviewed Casa Rosada archive URLs and their license markers. Historical quotation and naming cues guide queries only. listening.py reads listening.json. Its nine opportunities grant no access. No recurring feed is active in this release. Future feeds need scoped clearance and robots checks before timed transcripts or separately authorized audio. MP3 processing requires trusted local Whisper weights, numpy and ffmpeg. Validate these, host paths, participant scope, resource bounds and public metadata retention before enabling a feed.

## Outputs and recovery
Prior listening signals guide later searches before historical comparisons and open-license discovery fill gaps. discovery_search.py and adapters.py use existing provider limits for YouTube, Tavily and Exa. A search result never grants permission. Blocked or expired sources cannot create new evidence. Single-feed errors can enter cooldown and other feeds can continue.

activity.py writes the GitHub summary. State schema 1 adds optional speech_comparisons, listening_history, listening_cursor, listening_retry and evidence_loop reports. Only metadata and hashes persist for these paths. No raw media, credentials or transcript text belongs in public state. Dashboard v4 reads saved state and main registry, not every diagnostic. Neither comparison nor listening signals qualify public claims.

Test with offline unittest discovery in automation and learning_audit, including test_research_feedback. Revert the combined main merge to restore prior behavior, retaining automation-state and all prior observations. No migration.

## Autonomous conversation bridge • 2026-12-29 • READY FOR REVIEW, not LIVE
listening.json also registers `conversation_sources`: single publisher
transcript items (not recurring podcast feeds). Both registered items are
disabled and make zero requests: Mendoza Encuentro Educativo Prieto Castillo
interview (CC BY-NC 4.0, formal edited, Dec 2026 issue, Sep 2025 UNCuyo
interview, desgrabacion credit) and Cuenca Pucara Encalada interview
(conditional; article licence/date unverified, mention-heavy). Blockers are
recorded per source in listening.json, including blind-family determination
(UNCuyo / Universidad de Cuenca were previously treated as blind-reserved
and not evaded), participant scope, exact item date, PDF text route, and
the noncommercial commercial-scope decision. No eligible podcast feed was
found for either city; approved_feeds stays empty.

When a reviewer enables a source and every gate passes (unambiguous
city+country with evidence, current non-revoked rights explicitly allowing
transcript inspection for noncommercial aggregate research, participants
cleared, human conversation, not holdout/blind/synthetic), listening.py
fetches once through robots + pre-reviewed-host checks, parses page or
timestamp locators, classifies context per canonical expression, and saves
staged research observations through the existing independence gate.
Only locator, context, hashes and metadata persist; raw transcript text is
never stored. Repeat items make no new request, syndicated duplicates are
rejected by content digest, blocked/PDF items enter cooldown without
blocking other sources, and expired/withdrawn rights or ambiguous
geography fail closed before any fetch and drop prior candidates on
re-assessment. engine.py merges derived per-expression targets into
research_feedback.assess, so a saved possible-natural observation becomes
a research candidate and steers the next search (for example
seek_independent_origin); mention/counter observations never become
candidates. activity.py and state evidence_loop.listening/learning expose
conversation counts for the dashboard/summary. Everything remains
research-only: qualifying_strand and production_use stay False, canonical
data and holdouts are untouched. Proof today is fixture/replay in
automation/test_conversation.py only; live proof requires reviewer
enablement plus a scheduled cycle. Rollback: revert this branch; disabled
registry entries and state history can be retained for audit.
