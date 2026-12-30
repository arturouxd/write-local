"""Count work in the actual research cycle. No claims or inferred costs."""
from collections import Counter
import os
import re


def activity(log, before, after):
    counts = Counter()
    for row in log:
        result = row["result"]
        if row["target"] == "discovery_plan":
            continue
        if result.startswith(("rights_", "restricted:rights_")):
            counts["permissions_blocked"] += 1
        elif result.startswith("done_hits_"):
            counts["pages_processed"] += 1
        elif result.startswith("accepted:"):
            counts["transcript_jobs_processed"] += 1
        elif result.startswith(("feed_items_", "sitemap_urls_")):
            key = "feed_items_scanned" if result.startswith("feed") else "urls_scanned"
            match = re.search(r"_scanned_(\d+)", result)
            if match:
                counts[key] += int(match[1])
            if not match or "_errors_" in result:
                counts["errors"] += 1
        elif result.startswith(("blocked_retry", "fetch_blocked", "transcript_blocked",
                                "route_error", "malformed_", "not_a_")):
            counts["errors"] += 1
        else:
            counts["other_skips"] += 1
    if after > before:
        status = "observations_staged"
    elif counts["pages_processed"] or counts["transcript_jobs_processed"] or counts["feed_items_scanned"]:
        status = "processed_no_new_observations"
    elif counts["urls_scanned"]:
        status = "urls_only"
    elif counts["permissions_blocked"] or counts["errors"]:
        status = "blocked"
    else:
        status = "no_processing_recorded"
    return dict(status=status, counts=dict(counts), before=before, after=after,
                new_observations=after-before, cost_usd=None, production_use=False)


def record(run, before, after, counts=None, delta=None, health=None):
    data = activity(run["log"], before, after)
    run.update(activity=data, scheduled=os.getenv("GITHUB_EVENT_NAME") == "schedule",
               workflow_run_id=os.getenv("GITHUB_RUN_ID"))
    path = os.getenv("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf8") as report:
            print("### Write Local research •", data["status"], file=report)
            print(f"Staged observations {before} → {after}. Cost unmeasured. No claims promoted.", file=report)
            if counts:
                print(f"Evidence loop: scanned {counts['scanned']}, blocked {counts['blocked']}, "
                      f"AV access gaps {counts['audiovisual_access_gaps']}, candidates {counts['candidates']}, "
                      f"accepted {counts['accepted']}, rejected {counts['rejected']} "
                      f"{counts['rejected_by_reason']}, new {counts['new_observations']}.", file=report)
            if counts and "discovery_searched" in counts:
                watch = counts.get("source_watch", {})
                if "new_urls" in watch:
                    print(f"Source discovery: {watch['new_urls']} new URL leads "
                          f"({watch['new_by_provider']}), {watch['pending_urls']} pending review. "
                          "Excluded from observation and usable counts.", file=report)
                elif watch.get("error"):
                    print("Source queue unavailable: " + watch["error"], file=report)
                audio = counts.get("listening", {})
                if "feeds" in audio:
                    print(f"Listening: {audio['opportunities']} access leads, "
                          f"{len(audio['feeds'])} configured feeds, {audio['new_episodes']} episodes, "
                          f"{audio['new_signals']} new research signals. No city claims. "
                          f"Feed status {audio['feeds']}", file=report)
                if "conversation_sources" in counts:
                    print(f"Conversation sources: {counts['conversation_sources']} registered, "
                          f"{counts['conversation_enabled']} enabled, "
                          f"{counts['conversation_items']} items inspected, "
                          f"{counts['conversation_observations']} research observations saved. "
                          "Research-only, no production use; disabled sources make no requests.",
                          file=report)
                if "speech_context" in counts:
                    ctx = counts["speech_context"]
                    print(f"Historical speech comparisons: {ctx['matched_documents']} documents, "
                          f"{ctx['occurrences']} occurrences. Excluded from city evidence. "
                          f"Source status {ctx['status']}", file=report)
                if "context_queries" in counts:
                    print(f"Context searches this run {counts['context_queries']}. "
                          f"Authorized transcript targets {counts['authorized_targets']}. "
                          f"Retained direct matches {counts['direct_inspections_total']}, "
                          f"linked leads {counts['linked_leads_total']}, "
                          f"research candidates {counts['research_candidates_total']}. "
                          "All remain research-only.", file=report)
                if "pending_direct_review" in counts:
                    print(f"Awaiting direct review: {counts['pending_direct_review']}. "
                          f"Passed preliminary checks: {counts['passed_precheck']}. "
                          "Neither count establishes usable evidence.", file=report)
                print(f"Discovery executed: searched {counts['discovery_searched']}, "
                      f"found {counts['discovery_found']}, matched {counts['discovery_matched']}, "
                      f"staged {counts['discovery_staged']}, accepted {counts['discovery_accepted']}. "
                      f"Route items unique {counts['route_unique']}, new {counts['route_new']}, "
                      f"repeat {counts['route_repeat']}. "
                      f"Schedule gap {counts['schedule_gap_hours']}h"
                      f"{' ALARM >2h' if counts['schedule_gap_alarm'] else ''}. "
                      f"Yield alarm: {counts['yield_alarm']}.", file=report)
            if counts and "expansion_podcast_candidates" in counts:
                print(f"Discovery expansion: podcast/radio candidates {counts['expansion_podcast_candidates']}, "
                      f"local feed candidates {counts['expansion_local_candidates']}, "
                      f"transcript tags {counts['expansion_transcript_tags']}, "
                      f"unknown leads {counts['expansion_unknown_leads']}, "
                      f"reviewer queued {counts['expansion_reviewer_queued']}, "
                      f"graph nodes {counts['expansion_graph_nodes']}. Cost $0.", file=report)
            if delta:
                print(f"Weekly delta: {delta['status']} "
                      f"(period_days={delta.get('period_days')}, "
                      f"staged_delta={delta.get('staged_observations_delta')}).", file=report)
            if health:
                import pipeline_health
                print(pipeline_health.render_markdown(health), file=report)
            for name, n in sorted(data["counts"].items()):
                print("-", name, n, file=report)
            if data["counts"].get("permissions_blocked"):
                print("\nCheck current permission decisions before retrying those sources.", file=report)
