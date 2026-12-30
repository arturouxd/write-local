#!/usr/bin/env python3
"""Build sources-dashboard.html — evidence maturity first (V67 direction).

The dashboard measures the strength of our knowledge, not the volume of
our data. Five maturity stages, each with its own unit — they are NOT a
conversion funnel and are never presented as one:

  Discovery     sources registered
  Investigation sources checked (with inspection basis) vs pending
  Extraction    candidate linguistic records (not necessarily unique words)
  Corroboration distinct expression/place pairs with living-use quorum
  Validation    independent human validation under the approved criteria

Counts come only from structured canonical data: registry evidence_state /
inspection_basis, candidate queue, quorum evidence, trust.json. Missing
structured values are shown as unknown — never inferred from free text.
Nothing here promotes a candidate or changes corroboration/validation rules.
"""
import collections
import datetime
import html
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from place_identity import canonical_place  # BUG-045 canonical place identity
COUNTRY_NAMES = {"EC": "Ecuador", "MX": "Mexico", "AR": "Argentina", "AU": "Australia"}
KNOWN_STATES = {"checked", "pending", "excluded"}


def load(name):
    return json.load(open(ROOT / "data" / name, encoding="utf-8"))


def countries_of(source):
    """Canonical country codes for a source; 'EC/MX/AR' spans three."""
    raw = (source.get("place") or {}).get("country") or ""
    return [c.strip() for c in str(raw).split("/") if c.strip()]


def city_of(record, code=None):
    """Canonical city display (BUG-045): known aliases group as one place;
    unknown cities keep their entered spelling."""
    raw = ((record.get("place") or {}).get("city") or "").strip()
    if not raw:
        return ""
    country = COUNTRY_NAMES.get(code or (record.get("place") or {}).get("country"),
                                (record.get("place") or {}).get("country"))
    return canonical_place(country, raw)["city"]


def canonical_place_string(place):
    """'AR/Cordoba' -> 'AR/Córdoba' for quorum place strings."""
    code, _, city = str(place).partition("/")
    if not city:
        return place
    return f"{code}/{canonical_place(COUNTRY_NAMES.get(code, code), city)['city']}"


def fmt_of(source):
    if source.get("format"):
        return source["format"]
    url = (source.get("url") or "").lower()
    if ".pdf" in url:
        return "pdf"
    return {"living-video": "video", "living-music-video": "music-video", "reference": "doc"}.get(source.get("type"), source.get("type") or "other")


def state_of(source):
    """Structured evidence state; missing/unrecognised stays unknown."""
    state = source.get("evidence_state")
    return state if state in KNOWN_STATES else "unknown"


def basis_of(source):
    return source.get("inspection_basis") or "unknown"


def corroborated_pairs(evidence):
    """Distinct (expression, place) pairs meeting the living-use quorum.

    Recomputed from the evidence itself (3+ videos, 2+ creators, one
    place); the stored label alone never counts. Duplicate records for
    the same expression/place count once.
    """
    pairs = {}
    for e in evidence:
        places = {canonical_place_string(p) for p in e.get("places", [])
                  if p and not p.endswith("/")}
        if e.get("videos", 0) >= 3 and len(set(e.get("creators", []))) >= 2 and len(places) == 1:
            pairs[(e.get("word", "").strip().lower(), next(iter(places)))] = e
    return pairs


def validation_summary(trust):
    """Human validation from trust.json under the approved tiers.

    Returns None when there is no reviewer data to judge from, so the
    dashboard can say 'not yet verified' instead of inventing a zero.
    """
    if not trust or not trust.get("words"):
        return None
    tiers = collections.Counter(w.get("agreement", "candidate") for w in trust["words"].values())
    return {
        "expressions_with_votes": len(trust["words"]),
        "distinct_named_reviewers": trust.get("distinct_named_reviewers"),
        "validated": tiers.get("validated", 0),
        "human_corroborated": tiers.get("corroborated", 0),
        "contested": tiers.get("contested", 0),
    }


def summarise(registry, queue, evidence, trust, ledger=None, staged=0):
    states = collections.Counter(state_of(s) for s in registry)
    bases = collections.Counter(basis_of(s) for s in registry if state_of(s) == "checked")
    pairs = corroborated_pairs(evidence)
    unique_candidates = {
        (c["term"].strip().lower(), (c.get("place") or {}).get("country", ""),
         canonical_place(COUNTRY_NAMES.get((c.get("place") or {}).get("country"),
                                           (c.get("place") or {}).get("country")),
                         city_of(c))["id"])
        for c in queue}

    codes = sorted({c for s in registry for c in countries_of(s)}
                   | {(c.get("place") or {}).get("country", "") for c in queue} - {""})
    geo = {}
    for code in codes:
        srcs = [s for s in registry if code in countries_of(s)]
        cands = [c for c in queue if (c.get("place") or {}).get("country") == code]
        cities = {}
        for name in sorted({city_of(r, code) for r in srcs + cands}):
            cities[name or "(city not specified)"] = {
                "sources": sum(1 for s in srcs if city_of(s, code) == name),
                "checked": sum(1 for s in srcs if city_of(s, code) == name and state_of(s) == "checked"),
                "pending": sum(1 for s in srcs if city_of(s, code) == name and state_of(s) == "pending"),
                "candidates": sum(1 for c in cands if city_of(c, code) == name),
            }
        geo[code] = {
            "name": COUNTRY_NAMES.get(code, code),
            "sources": len(srcs),
            "checked": sum(1 for s in srcs if state_of(s) == "checked"),
            "pending": sum(1 for s in srcs if state_of(s) == "pending"),
            "excluded": sum(1 for s in srcs if state_of(s) == "excluded"),
            "candidate_records": len(cands),
            "music_videos": sum(1 for s in srcs if s.get("type") == "living-music-video"),
            "music_videos_checked": sum(1 for s in srcs if s.get("type") == "living-music-video" and state_of(s) == "checked"),
            "corroborated": sorted(w for (w, p) in pairs if p.startswith(code + "/")),
            "cities": cities,
        }

    def pair_key(e):
        places = {canonical_place_string(p) for p in e.get("places", [])
                  if p and not p.endswith("/")}
        return (e.get("word", "").strip().lower(), next(iter(places)) if len(places) == 1 else "")

    disagreement = [s for s in registry if any(k in str(s.get("status", "")).lower()
                    for k in ("disput", "disagree", "challenged"))]
    _today = datetime.date.today()
    _accepted_week = 0
    for _b in (ledger or {}).get("batches", []):
        try: _d = datetime.date.fromisoformat(str(_b.get("date"))[:10])
        except Exception: continue
        if 0 <= (_today - _d).days <= 7:
            _accepted_week += int(_b.get("new_sources_accepted", 0)) + int(_b.get("observations_integrated", 0))
    summary = {
        "generated": _today.isoformat(),
        "pipeline_flow": {"registered": len(registry), "staged": staged,
                          "accepted_this_week": _accepted_week},
        "maturity": {
            "discovery_sources_registered": len(registry),
            "investigation_checked": states.get("checked", 0),
            "investigation_pending": states.get("pending", 0),
            "investigation_excluded": states.get("excluded", 0),
            "investigation_unknown_state": states.get("unknown", 0),
            "inspection_basis_of_checked": dict(bases),
            "extraction_candidate_records": len(queue),
            "extraction_unique_term_place": len(unique_candidates),
            "corroboration_expressions": len(pairs),
            "corroboration_detail": sorted(f"{w} ({p})" for (w, p) in pairs),
            "video_evidence_records": len(evidence),
            "video_evidence_still_candidate": sum(1 for e in evidence if pair_key(e) not in pairs),
            "validation": validation_summary(trust),
        },
        "geography": geo,
        "priorities": {
            "pending_sources": states.get("pending", 0),
            "pending_by_country": {c: g["pending"] for c, g in geo.items()},
            # v76 digestion: pending is a reasoned queue, not a mystery pile.
            # Reasons come only from the structured pending_reason field;
            # a pending source without one shows as reason-not-recorded.
            "pending_by_type": dict(collections.Counter(
                s.get("type", "?") for s in registry if state_of(s) == "pending")),
            "pending_by_reason": dict(collections.Counter(
                (s.get("pending_reason") or "reason-not-recorded")
                for s in registry if state_of(s) == "pending")),
            "single_source_candidates": sum(1 for c in queue if len(c.get("sources", [])) <= 1),
            "weak_basis_checked": sum(bases.get(b, 0) for b in ("summary", "metadata", "preview", "catalogue", "fragment")),
            "basis_not_recorded": bases.get("not-recorded", 0) + bases.get("unknown", 0),
            "disagreement_flagged_sources": len(disagreement),
            "excluded_sources": states.get("excluded", 0),
            "neighbourhood_exact_evidence_records": sum(
                1 for c in queue if (c.get("place") or {}).get("neighborhood")
                and len(c.get("sources") or []) >= 3),
            "neighbourhood_coverage_denominator": len(queue),
            "neighbourhood_coverage": (
                f"{sum(1 for c in queue if (c.get('place') or {}).get('neighborhood') and len(c.get('sources') or []) >= 3)}/{len(queue)} exact-evidence records; "
                "optional bonus only; insufficient/no claim otherwise"),
            "smallest_required_scope": "city",
            "neighbourhood_required": False,
        },
        # Legacy keys kept for existing consumers (backbone_audit).
        "sources": len(registry),
        "checked": states.get("checked", 0),
        "pending": states.get("pending", 0),
        "queue": len(queue),
        "quorum_words": len(evidence),  # legacy name: video-evidence records, NOT corroborated expressions
        "queue_by_country": {c: g["candidate_records"] for c, g in geo.items()},
        "by_country": {c: g["sources"] for c, g in geo.items()},
        "by_format": dict(collections.Counter(fmt_of(s) for s in registry)),
        "by_type": dict(collections.Counter(s.get("type", "?") for s in registry)),
    }
    videos = [s for s in registry if fmt_of(s) in ("video", "music-video")]
    summary["videos"] = len(videos)
    summary["videos_checked"] = sum(1 for s in videos if state_of(s) == "checked")
    music = [s for s in registry if s.get("type") == "living-music-video" or fmt_of(s) == "music-video"]
    summary["music_videos"] = len(music)
    summary["music_videos_checked"] = sum(1 for s in music if state_of(s) == "checked")
    summary["music_videos_pending"] = sum(1 for s in music if state_of(s) == "pending")
    summary["music_videos_by_country"] = {c: sum(1 for s in music if c in countries_of(s)) for c in geo}
    for key, typ in [("corpora","linguistic-corpus"),("radio_podcasts","living-radio-podcast"),("university_repositories","university-repository"),("everyday_visual","everyday-visual")]:
        items=[s for s in registry if s.get("type")==typ]
        summary[key]=len(items); summary[key+"_checked"]=sum(1 for s in items if state_of(s)=="checked"); summary[key+"_pending"]=sum(1 for s in items if state_of(s)=="pending")
    summary["pdfs"] = sum(1 for s in registry if fmt_of(s) == "pdf")
    summary["docs_pdfs"] = sum(1 for s in registry if fmt_of(s) in ("doc", "pdf"))
    return summary


def esc(x):
    return html.escape(str(x))


def render(summary, registry):
    m, geo, pri = summary["maturity"], summary["geography"], summary["priorities"]
    basis = m["inspection_basis_of_checked"]
    basis_text = ", ".join(f"{esc(k)} {v}" for k, v in sorted(basis.items(), key=lambda kv: -kv[1]))
    val = m["validation"]
    if val is None:
        validation_big = "<b>Not yet verified</b>"
        validation_body = "<p>No reviewer data to judge from yet.</p>"
    elif val["validated"]:
        validation_big = f"<b>{val['validated']}</b>"
        validation_body = ("<p>expressions validated by independent human reviewers "
                           "(10+ named yes, yes ahead of no).</p>")
    else:
        validation_big = "<b>Not yet verified</b>"
        validation_body = ("<p>No expression yet meets the validation rule "
                           "(10+ distinct named yes, yes ahead of no). "
                           f"{val['expressions_with_votes']} expressions have human votes from "
                           f"{val['distinct_named_reviewers']} distinct named reviewer(s); "
                           f"{val['human_corroborated']} human-corroborated, {val['contested']} contested.</p>")
    corroboration_detail = ", ".join(esc(d) for d in m["corroboration_detail"]) or "none yet"

    stages = [
        ("1 · Discovery", f"<b>{m['discovery_sources_registered']}</b>",
         "<p>sources registered in the source hunt. Registration is not knowledge — "
         "it only says we found something worth examining.</p>"),
        ("2 · Investigation", f"<b>{m['investigation_checked']} of {m['discovery_sources_registered']}</b>",
         f"<p>sources checked; {m['investigation_pending']} still pending, "
         f"{m['investigation_excluded']} excluded, {m['investigation_unknown_state']} unknown state. "
         f"Inspection basis of the checked sources: {basis_text}. "
         "A summary or metadata check is weaker than inspecting the original or a transcript.</p>"),
        ("3 · Extraction", f"<b>{m['extraction_candidate_records']}</b>",
         f"<p>candidate linguistic records extracted ({m['extraction_unique_term_place']} unique "
         "term + place pairs; records are not necessarily unique words). "
         "These are source-hunt candidates, not totals for the whole knowledge base, "
         "and none is promoted automatically.</p>"),
        ("4 · Corroboration", f"<b>{m['corroboration_expressions']}</b>",
         f"<p>distinct expressions with corroborated living use "
         f"(3+ independent videos, 2+ creators, one place): {corroboration_detail}. "
         f"There are {m['video_evidence_records']} video-evidence records in total; "
         f"{m['video_evidence_still_candidate']} are still candidate — evidence records "
         "are not corroborated expressions.</p>"),
        ("5 · Validation", validation_big, validation_body),
    ]
    stage_html = "".join(
        f"<section class=stage><h2>{esc(t)}</h2>{big}{body}</section>" for t, big, body in stages)

    geo_rows = ""
    for code, g in geo.items():
        city_rows = "".join(
            f"<tr><td>{esc(city)}</td><td>{d['sources']}</td><td>{d['checked']}</td>"
            f"<td>{d['pending']}</td><td>{d['candidates']}</td></tr>"
            for city, d in sorted(g["cities"].items(), key=lambda kv: -kv[1]["candidates"]))
        geo_rows += (
            f"<section><h2>{esc(g['name'])} ({esc(code)})</h2>"
            f"<p>{g['sources']} sources · {g['checked']} checked · {g['pending']} pending · "
            f"{g['candidate_records']} candidate records · "
            f"{g.get('music_videos_checked',0)}/{g.get('music_videos',0)} music videos checked · corroborated: "
            f"{esc(', '.join(g['corroborated']) or 'none yet')}</p>"
            f"<details><summary>Cities</summary><div class=wrap><table>"
            f"<thead><tr><th>City</th><th>Sources</th><th>Checked</th><th>Pending</th>"
            f"<th>Candidates</th></tr></thead><tbody>{city_rows}</tbody></table></div></details></section>")

    priorities = (
        f"<section><h2>Research priorities — what we still need to learn</h2><ul>"
        f"<li><b>{pri['pending_sources']} sources pending</b> investigation "
        f"({esc(', '.join(f'{c} {n}' for c, n in pri['pending_by_country'].items() if n))}). "
        f"By type: {esc(', '.join(f'{t} {n}' for t, n in sorted(pri.get('pending_by_type', {}).items(), key=lambda kv: -kv[1])))}. "
        f"Why still pending: {esc(', '.join(f'{r} {n}' for r, n in sorted(pri.get('pending_by_reason', {}).items(), key=lambda kv: -kv[1])))} — "
        "pending sources are excluded from extraction and quorum until honestly digested; "
        "a reason is recorded, never guessed.</li>"
        f"<li><b>{pri['single_source_candidates']} candidate records rest on a single source</b> — "
        "the weakest extraction layer; they need a second independent strand or a reviewer.</li>"
        f"<li><b>{pri['weak_basis_checked']} checked sources were inspected only as summary, "
        f"metadata, preview, catalogue or fragment</b>, and {pri['basis_not_recorded']} checked "
        "sources do not record what was inspected — re-inspect originals before relying on them.</li>"
        f"<li><b>{pri['disagreement_flagged_sources']} sources carry disagreement flags</b> "
        "(disputed/challenged terms) — kept visible, never silently merged.</li>"
        f"<li><b>Excluded sources: {pri['excluded_sources']}</b> recorded as excluded; "
        "pending and excluded are different conditions and stay separate.</li>"
        f"<li><b>Source ecosystem:</b> {summary.get('corpora_checked',0)}/{summary.get('corpora',0)} corpora checked, "
        f"{summary.get('radio_podcasts_checked',0)}/{summary.get('radio_podcasts',0)} radio/podcasts checked (rest pending listening), "
        f"{summary.get('university_repositories_checked',0)}/{summary.get('university_repositories',0)} university repositories checked, "
        f"{summary.get('everyday_visual',0)} everyday-visual sources yet (design recorded, contributor photos need consent/location/privacy rules before collection).</li>"
        f"<li><b>Human validation is the thinnest layer</b> — reviewer recruitment in the "
        "places above matters more than registering more sources.</li></ul></section>")

    def counter_table(counter, title):
        top = max(counter.values()) if counter else 1
        rows = "".join(
            f"<div class=row><span>{esc(k)}</span><b>{v}</b>"
            f"<i style='width:{max(4, 100 * v / top)}%'></i></div>"
            for k, v in sorted(counter.items(), key=lambda kv: -kv[1]))
        return f"<section><h2>{esc(title)}</h2>{rows}</section>"

    def source_cell(s):
        name = esc(s.get("name", ""))
        if s.get("url"):
            return f"<a href='{html.escape(s['url'], quote=True)}'>{name}</a>"
        return name

    # Conversation counters come from the private pipeline's persisted
    # state; this static page is a different surface rendering them.
    conv = summary.get("conversation_learning") or {}
    if conv.get("status") == "no_persisted_automation_state_in_this_checkout":
        conv_html = ("<section><h2>Conversation learning</h2>"
                     "<p>Unavailable: no persisted automation state in "
                     "this checkout. No numbers are inferred.</p></section>")
    elif conv:
        unavailable = conv.get("data_availability") or {}
        unavail_html = "".join(
            f"<li>{esc(k)}: unavailable ({esc(v)})</li>"
            for k, v in sorted(unavailable.items()))
        conv_html = (
            "<section><h2>Conversation learning (private pipeline counters, "
            "rendered statically)</h2>"
            f"<p>Sources discovered <b>{esc(conv.get('sources_discovered', 0))}</b> · "
            f"conversations inspected <b>{esc(conv.get('conversations_inspected', 0))}</b> · "
            f"linguistic observations <b>{esc(conv.get('linguistic_observations', 0))}</b> · "
            f"known expressions observed <b>{esc(conv.get('known_expressions_observed', 0))}</b> · "
            f"new expressions discovered <b>{esc(conv.get('new_expressions_discovered', 0))}</b> · "
            f"audio minutes processed <b>{esc(conv.get('audio_minutes_processed', 0))}</b> · "
            f"independent corroborations <b>{esc(conv.get('independent_corroborations', 0))}</b> · "
            f"production-ready claims <b>{esc(conv.get('production_ready_claims', 0))}</b>.</p>"
            + (f"<p>Unavailable data:</p><ul>{unavail_html}</ul>"
               if unavail_html else "")
            + "<p>Simulated observations are counted separately and never "
              "enter these real counters.</p></section>")
    else:
        conv_html = ""

    trs = "".join(
        f"<tr><td>{esc((s.get('place') or {}).get('country', ''))}</td>"
        f"<td>{esc(city_of(s) or '—')}</td><td>{esc(fmt_of(s))}</td>"
        f"<td>{esc(state_of(s))}</td><td>{esc(basis_of(s))}</td>"
        f"<td>{source_cell(s)}</td><td>{esc(s.get('status', ''))}</td></tr>"
        for s in sorted(registry, key=lambda x: ((x.get("place") or {}).get("country", ""), fmt_of(x), x.get("name", ""))))

    return f"""<!DOCTYPE html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'>
<title>Write Local — Evidence Dashboard</title><style>
:root{{--ink:#172b25;--paper:#f7f5ef;--accent:#176b58;--line:#dcddd5}}
*{{box-sizing:border-box}}body{{margin:0;font-family:system-ui;background:var(--paper);color:var(--ink)}}
main{{max-width:1180px;margin:auto;padding:36px 22px 64px}}
h1{{font-size:clamp(34px,6vw,64px);letter-spacing:-.05em;margin:0}}
h2{{margin-top:0}}.sub{{color:#5c6b62}}
.stages{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;margin:28px 0}}
.stage,section{{background:#fff;border:1px solid var(--line);border-radius:16px;padding:20px}}
.stage b{{font-size:34px;display:block;color:var(--accent)}}
.stage p,section p,li{{line-height:1.5}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px;margin:14px 0}}
.row{{display:grid;grid-template-columns:1fr auto;gap:8px;margin:12px 0}}
.row i{{grid-column:1/-1;height:8px;background:var(--accent);border-radius:99px}}
table{{width:100%;border-collapse:collapse;background:#fff}}
th,td{{text-align:left;padding:10px;border-bottom:1px solid var(--line);vertical-align:top}}
a{{color:var(--accent)}}.wrap{{overflow:auto;border:1px solid var(--line);border-radius:16px;margin-top:18px}}
details summary{{cursor:pointer;color:var(--accent);font-weight:600}}
@media (max-width:640px){{main{{padding:22px 14px 48px}}th,td{{padding:8px}}}}
</style></head><body><main>
<p>WRITE LOCAL / EVIDENCE</p>
<h1>How much do we actually know?</h1>
<p class=sub>Evidence maturity, not data volume. Generated {esc(summary['generated'])} from the
source registry, candidate queue, video-quorum evidence and reviewer trust data.
Scope: the current source hunt (Ecuador, Mexico, Argentina, Australia) — candidate records
below are source-hunt records, not totals for the entire knowledge base.</p>
<p class=sub><strong>These five stages have different units and overlapping evidence states.
They are not a funnel</strong> — a source, a candidate record, a corroborated expression and a
validated expression are different things, and the numbers do not convert into each other.</p>
<div class=stages>{stage_html}</div>
<section><h2>Pipeline flow — registered / staged / accepted</h2>
<p><b>Registered {summary.get('pipeline_flow',{}).get('registered',0)}</b> sources in registry ·
<b>Staged {summary.get('pipeline_flow',{}).get('staged',0)}</b> observations waiting integration ·
<b>Accepted this week {summary.get('pipeline_flow',{}).get('accepted_this_week',0)}</b> from integration ledger.
Staged is not knowledge; only accepted batches move registry/queue/tier numbers.</p></section>
{conv_html}
<h2>Where do we know it? Country → city</h2>
<p class=sub>City is the smallest required proof scope. Depth is claimed only where evidence
supports it. “City not specified” means the record is national or unplaced — it is shown, not
hidden or guessed. Neighbourhood depth is {esc(pri['neighbourhood_coverage'])}.</p>
<div class=grid>{geo_rows}</div>
{priorities}
<div class=grid>{counter_table(summary['by_format'], 'Sources by format')}
{counter_table(summary['by_type'], 'Sources by type')}</div>
<h2>All registered sources</h2>
<div class=wrap><table><thead><tr><th>Country</th><th>City</th><th>Format</th>
<th>Evidence state</th><th>Inspection basis</th><th>Source</th><th>Notes</th></tr></thead>
<tbody>{trs}</tbody></table></div>
<p class=sub>Rules unchanged: video corroboration needs 3+ independent videos, 2+ creators,
one place; human corroboration needs 3+ distinct named yes with yes ahead of no; validation
needs 10+. Nothing is auto-promoted or auto-validated. Reviewer names are never shown here.
Words are data; creators' scripts and song lyrics are not republished — music videos contribute aggregate candidate words only.</p>
</main></body></html>"""


def main():
    registry = load("sources-registry.json")["sources"]
    queue = load("candidate-queue.json")["candidates"]
    evidence = load("quorum-evidence.json")["evidence"]
    try:
        trust = load("trust.json")
    except FileNotFoundError:
        trust = None
    try: ledger = load("integration-ledger.json")
    except Exception: ledger = {"batches": []}
    # Conversation counters from persisted automation state when present
    # (automation-state branch checkout / local state); never simulated.
    staged, conv = 0, None
    for cand in (ROOT / "automation/state/state.json", ROOT / "state.json"):
        try:
            state = json.loads(cand.read_text())
            staged = len(state.get("observations", []))
            conv = (state.get("evidence_loop", {}).get("conversation_dashboard")
                    or {"sources_discovered": len(state.get("conversation_registry", {})),
                        "conversations_inspected": len(state.get("conversation_history", {})),
                        "production_ready_claims": 0, "production_use": False})
            break
        except Exception:
            continue
    summary = summarise(registry, queue, evidence, trust, ledger=ledger, staged=staged)
    summary["conversation_learning"] = conv or {
        "status": "no_persisted_automation_state_in_this_checkout",
        "production_ready_claims": 0, "production_use": False}
    _html = render(summary, registry)
    try:
        _conf = load("confidence.json")
        _tc = ", ".join(f"{k} {v}" for k, v in sorted(_conf["tier_counts"].items()))
        _sec = (f"<section><h2>Confidence tiers (v86 preview, provisional, city-scope)</h2>"
                f"<p>{_conf['total_records']} sense records: {_tc}. "
                f"Benchmark gate: {_conf['benchmark_gate']}; usable in production "
                f"{_conf['usable_in_production']}. Counts and provenance only, no "
                f"percentages. Candidate/insufficient/conflicting abstain or neutral "
                f"fallback; conflict gates use; undated never recent; unknown rights "
                f"aggregate-only; AI output never evidence. City is the smallest "
                f"required proof scope; neighbourhood is optional bonus only "
                f"with exact evidence and never a gate.</p></section>")
        _html = _html.replace("</body>", _sec + "</body>") if "</body>" in _html else _html + _sec
    except Exception:
        pass
    (ROOT / "sources-dashboard.html").write_text(_html, encoding="utf-8")
    (ROOT / "data/source-dashboard-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary["maturity"], ensure_ascii=False))


if __name__ == "__main__":
    main()
