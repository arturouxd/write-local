"""v90 checklist batch: actual rights refs, benchmark overlap, revisits.

Offline/private mechanisms. Rights rows record what was actually found on
2026-12-23; none clears a source for inspection. Public availability,
robots access, a feed/sitemap, or an unspecified Creative Commons note
never counts as permission for aggregate research use.
"""
import json
import math
from datetime import date
from pathlib import Path

from v89 import unattended_proof_from_log, validate_rights_reference

ROOT = Path(__file__).resolve().parent.parent
CHECKED_ON = "2026-12-23"

# ------------------------------------------------------- actual rights refs
# Each row: what a dated check of the source's own terms/licence found.
# aggregate_research_use stays False unless terms explicitly allow it.
RIGHTS_REFERENCE_SAMPLE = (
    {
        "source_id": "r-notimercio-feed", "city": "Cuenca", "country": "EC",
        "rights_ref": None,
        "licence_or_terms": "no_terms_found_in_search_2026-12-23",
        "aggregate_research_use": False,
        "consent_basis": "none_recorded",
        "checked_on": CHECKED_ON, "checked_by": "takeshi",
        "finding": "Feed/sitemap exist; no site terms or licence found. "
                   "Blocked until publisher terms or permission recorded.",
    },
    {
        "source_id": "r-uazuay-sitemap", "city": "Cuenca", "country": "EC",
        "rights_ref": "https://dspace-test.ucuenca.edu.ec/handle/123456789/36300?locale=es",
        "licence_or_terms": "item_level_creative_commons_variant_unspecified",
        "aggregate_research_use": False,
        "consent_basis": "per_item_licence_must_be_read",
        "checked_on": CHECKED_ON, "checked_by": "takeshi",
        "finding": "Repository items state Creative Commons without the "
                   "variant on the item page. Item-by-item licence check "
                   "required; sitemap as a whole is not cleared.",
    },
    {
        "source_id": "r-losandes-sitemap", "city": "Mendoza", "country": "AR",
        "rights_ref": None,
        "licence_or_terms": "no_terms_found_in_search_2026-12-23",
        "aggregate_research_use": False,
        "consent_basis": "none_recorded",
        "checked_on": CHECKED_ON, "checked_by": "takeshi",
        "finding": "No site terms found. Blocked; do not infer permission "
                   "from the public sitemap.",
    },
    {
        "source_id": "r-mdzol-sitemap", "city": "Mendoza", "country": "AR",
        "rights_ref": "https://singulardigital.mx/general/muchos-riesgos-e-inversiones-millonarias-los-secretos-del-negocio-de-la-ropa-mdz-online/",
        "licence_or_terms": "copyright_all_rights_reserved_per_page_footer_mirror",
        "aggregate_research_use": False,
        "consent_basis": "none_recorded",
        "checked_on": CHECKED_ON, "checked_by": "takeshi",
        "finding": "Page footer states copyright, all rights reserved "
                   "(seen via mirror). Also blind-reserved: untouched. "
                   "Blocked without publisher permission.",
    },
    {
        "source_id": "r-diariouno-sitemap", "city": "Mendoza", "country": "AR",
        "rights_ref": None,
        "licence_or_terms": "no_terms_found_in_search_2026-12-23",
        "aggregate_research_use": False,
        "consent_basis": "none_recorded",
        "checked_on": CHECKED_ON, "checked_by": "takeshi",
        "finding": "No site terms found. Blocked until terms/permission.",
    },
    {
        "source_id": "r-preseea-page", "city": "Quito", "country": "EC",
        "rights_ref": "https://preseea.uah.es/corpus/PRESEEA-Manual de consulta-1.0.pdf",
        "licence_or_terms": "research_only_noncommercial_citation_required",
        "aggregate_research_use": False,
        "consent_basis": "corpus_manual_research_use_only",
        "checked_on": CHECKED_ON, "checked_by": "takeshi",
        "finding": "Manual: materials consultable free, exclusively for "
                   "research, commercial use prohibited, citation required. "
                   "Not cleared for a commercial product; also blind-"
                   "reserved. Research-only route needs Arturo decision.",
    },
)


def rights_reference_audit(rows=RIGHTS_REFERENCE_SAMPLE):
    """Validate the checked sample; report cleared vs blocked honestly."""
    out = []
    for row in rows:
        verdict = validate_rights_reference(row)
        out.append(dict(row, **verdict))
    return {
        "checked_on": CHECKED_ON,
        "sample_size": len(out),
        "cleared_for_inspection": sum(r["cleared_for_inspection"] for r in out),
        "blocked": sum(not r["cleared_for_inspection"] for r in out),
        "rows": out,
        "permission_claim": "none_inferred",
        "production_use": False,
        "next": "Publisher permission or explicit aggregate-use terms per "
                "source; PRESEEA research-only scope decision by Arturo.",
    }


# ------------------------------------------------------ benchmark overlap
def benchmark_overlap_audit(pack=None):
    """Check train/holdout family overlap in the frozen pack (task 19)."""
    if pack is None:
        pack = json.loads((ROOT / "data/benchmark-pack.json").read_text())
    items = pack.get("items", [])
    buckets = {}
    for item in items:
        buckets.setdefault(item.get("bucket", "unknown"), []).append(item)
    holdout = pack.get("holdout_audit", {})
    pure = holdout.get("pure_holdout", 0)
    return {
        "records": pack.get("records"),
        "items": len(items),
        "buckets": {k: len(v) for k, v in sorted(buckets.items())},
        "holdout_audit": holdout,
        "pure_holdout": pure,
        "ready_to_grade": False,
        "pass_claimed": False,
        "usable_in_production": 0,
        "status": "not_ready_pure_holdout_below_minimum"
                  if pure < 10 else "review_readiness",
        "next": "Reserve fresh creator families before collection; never "
                "inspect reserved families to fill the pack.",
    }


# --------------------------------------------------------- forecast revisit
def forecast_revisits(forecasts, as_of, fresh_evidence=()):
    """Due forecasts judgeable only with matched fresh evidence.

    Evidence rows need sense_id, city, country, family_id, observed_on,
    independent=True, unseen=True. Bare family IDs never unlock a sense.
    """
    if isinstance(as_of, str): as_of=date.fromisoformat(as_of)
    evidence=[e for e in (fresh_evidence or ()) if isinstance(e,dict)]
    due,upcoming=[],[]
    for fc in forecasts:
        matched=[]
        for e in evidence:
            try: observed=date.fromisoformat(str(e.get("observed_on")))
            except Exception: continue
            if (e.get("sense_id")==fc.get("sense_id") or e.get("sense_id")==fc.get("id")) \
               and e.get("city")==fc.get("city") and str(e.get("country","")).upper()==str(fc.get("country","")).upper() \
               and e.get("family_id") and e.get("independent") is True and e.get("unseen") is True \
               and observed<=as_of and e.get("family_id") not in (fc.get("known_family_ids") or ()):
                matched.append(e)
        row=dict(fc,judgeable=bool(matched),matched_evidence=len(matched),
                 outcome="judgeable_with_matched_fresh_evidence" if matched else "awaiting_fresh_unseen_evidence")
        (due if date.fromisoformat(fc["due"])<=as_of else upcoming).append(row)
    return {"as_of":as_of.isoformat(),"due":len(due),"upcoming":len(upcoming),
            "judgeable":sum(r["judgeable"] for r in due),"correct_claimed":0,
            "rows":due,"production_use":False}

# ------------------------------------------------- matched comparison (15)
def wilson_interval(hits, exposure, z=1.96):
    """95% Wilson interval for a rate; thin samples stay visibly wide."""
    if exposure <= 0 or not 0 <= hits <= exposure:
        raise ValueError("need 0 <= hits <= exposure, exposure > 0")
    p = hits / exposure
    denom = 1 + z * z / exposure
    centre = (p + z * z / (2 * exposure)) / denom
    half = z * math.sqrt(p * (1 - p) / exposure
                         + z * z / (4 * exposure ** 2)) / denom
    return {"rate": p, "low": max(0.0, centre - half),
            "high": min(1.0, centre + half), "exposure": exposure,
            "thin_sample": exposure < 30}


def matched_comparison(samples):
    """Compare city rates only within matched strata, with uncertainty.

    Samples need sense/window/register/medium/audience plus hits/exposure.
    Unmatched strata or a single city return descriptive refusal, never a
    locality claim. Missing evidence is not absence.
    """
    keys = ("sense", "window", "register", "medium", "audience")
    if len(samples) < 2 or any(not all(s.get(k) for k in keys + ("place",))
                               for s in samples):
        return {"status": "insufficient", "locality_claim": None}
    strata = {tuple(s[k] for k in keys) for s in samples}
    if len(strata) != 1:
        return {"status": "unmatched_strata", "locality_claim": None}
    rows = []
    for s in samples:
        rows.append(dict(place=s["place"],
                         **wilson_interval(s["hits"], s["exposure"])))
    overlap = not (max(r["low"] for r in rows)
                   > min(r["high"] for r in rows))
    return {"status": "descriptive_only", "samples": rows,
            "intervals_overlap": overlap,
            "locality_claim": None,
            "note": "Overlap or thin samples: no city-difference claim."}


# ------------------------------------------------------------- unattended
def unattended_status(log_text):
    """Task 28 status from a real run log; proof gaps named, not hidden."""
    proof = unattended_proof_from_log(log_text)
    missing = []
    if proof.get("scheduled_successful_runs",0) < 2:
        missing.append("two_automatic_runs")
    if not proof["replay_no_duplicates"]:
        missing.append("replay_no_duplicates")
    if not proof["restart_recovered"]:
        missing.append("restart_recovery")
    if not proof["blocked_recovered"]:
        missing.append("blocked_recovery")
    return dict(proof, missing=missing,
                proof_complete=not missing,
                status="proof_complete" if not missing
                else "proof_open:" + ",".join(missing))
