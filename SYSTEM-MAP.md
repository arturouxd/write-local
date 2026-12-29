# Write Local engine connections • 2026-12-29
Scope covers the shadow research connections changed in #17 and #18. The founder owns release decisions. Implementation owns the engine and integration. Independent review covers methodology, regressions and UI accuracy.

## Inputs and decisions
GitHub Actions restores automation-state/state.json and invokes automation/engine.py on schedule or eligible main changes. The schedule guard skips near duplicates. The engine reads canonical records and approved targets without writing them. policy.py and research_feedback.py check rights, holdouts and provenance before inspection.

speech_context.py checks two reviewed Casa Rosada archive URLs and their license markers. Historical quotation and naming cues guide queries only. listening.py reads listening.json. Its nine opportunities grant no access. No recurring feed is active in this release. Future feeds need scoped clearance and robots checks before timed transcripts or separately authorized audio. MP3 processing requires trusted local Whisper weights, numpy and ffmpeg. Validate these, host paths, participant scope, resource bounds and public metadata retention before enabling a feed.

## Outputs and recovery
Prior listening signals guide later searches before historical comparisons and open-license discovery fill gaps. discovery_search.py and adapters.py use existing provider limits for YouTube, Tavily and Exa. A search result never grants permission. Blocked or expired sources cannot create new evidence. Single-feed errors can enter cooldown and other feeds can continue.

activity.py writes the GitHub summary. State schema 1 adds optional speech_comparisons, listening_history, listening_cursor, listening_retry and evidence_loop reports. Only metadata and hashes persist for these paths. No raw media, credentials or transcript text belongs in public state. Dashboard v4 reads saved state and main registry, not every diagnostic. Neither comparison nor listening signals qualify public claims.

Test with offline unittest discovery in automation and learning_audit, including test_research_feedback. Revert the combined main merge to restore prior behavior, retaining automation-state and all prior observations. No migration.
