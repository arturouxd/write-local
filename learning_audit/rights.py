"""Rights and coverage audit (checklist 08-10).

Offline and metadata-only. This module never infers permission from public
availability, a licensing note, robots access, or prior inspection. A source
is cleared only by the explicit intake gate in origins.gate(); everything
audited here stays uncleared until a human-verified rights reference, consent
basis, split, visibility and access decision are recorded upstream.
"""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

from origins import ROOT, gate, token

PILOT = (("EC", "Cuenca"), ("AR", "Mendoza"))
CONFIG_FILES = ("routes", "targets", "transcript-targets")

# Fields the strict intake gate needs before any content may be opened.
GATE_FIELDS = (
    "split", "holdout", "rights", "rights_status", "rights_ref",
    "visibility", "access_ok", "consent", "creator_family", "url",
    "city", "country", "id", "platform",
)

EVERYDAY_CATEGORIES = (
    "public_posts", "forums", "community_groups", "sports", "menus",
    "marketplaces", "ads", "licensed_material",
)
AV_FORMATS = {
    "video", "music-video", "podcast", "radio", "audio", "audio-archive",
    "podcast archive", "podcast cycle", "podcast transcript",
    "radio podcast", "sound cycle", "audio-transcript", "transcript",
    "oral corpus",
}


def classify_note(note):
    """Classify a free-text licensing/access note without clearing it."""
    if not note or not str(note).strip():
        return "missing"
    text = str(note).casefold()
    if "cc by" in text or "creative commons" in text:
        return "explicit_open_license_note_unverified"
    if any(k in text for k in ("verify", "unverified", "unstated", "no bulk",
                               "no open licence", "no open license",
                               "access via", "local team", "sample")):
        return "access_or_license_to_verify"
    if "copyright" in text:
        return "copyright_aggregate_only_note"
    if "aggregate" in text:
        return "aggregate_only_note"
    return "note_present_unclassified"


def _place(source):
    place = source.get("place") or {}
    city = (place.get("city") or "").strip() or None
    return place.get("country"), city


def everyday_categories(source):
    """Conservative keyword mapping; a mapping is a lead, not permission."""
    blob = json.dumps(source, ensure_ascii=False).casefold()
    url = (source.get("url") or "").casefold()
    found = []
    if any(k in blob for k in ("facebook", "instagram", "tiktok")):
        found.append("public_posts")
    if source.get("type") == "forum" or "forum" in blob or "foro" in blob:
        found.append("forums")
    if "facebook.com/groups/" in url:
        found.append("community_groups")
    if any(k in blob for k in ("fútbol", "futbol", "sports", "deporte")):
        found.append("sports")
    if any(k in blob for k in ("menu", "menú", "restaurant menu")):
        found.append("menus")
    if any(k in blob for k in ("marketplace", "mercado libre", "classifieds")):
        found.append("marketplaces")
    if source.get("type") == "living-ads" or "ads collection" in blob:
        found.append("ads")
    if classify_note(source.get("licensing_access")) == \
            "explicit_open_license_note_unverified":
        found.append("licensed_material")
    return found


def source_record(index, source):
    country, city = _place(source)
    url = source.get("url") or ""
    parsed = urlsplit(url) if url else None
    blocked = []
    note_class = classify_note(source.get("licensing_access"))
    if note_class == "missing":
        blocked.append("rights_note_missing")
    elif note_class != "explicit_open_license_note_unverified":
        blocked.append("rights_not_cleared")
    else:
        blocked.append("license_note_unverified")
    if not city:
        blocked.append("city_scope_missing")
    if not url:
        blocked.append("no_url_recorded")
    elif parsed.scheme != "https":
        blocked.append("url_not_https")
    if "facebook.com/groups/" in url.casefold():
        blocked.append("community_group_excluded_until_consent_route")
    if source.get("evidence_state") == "pending":
        blocked.append("pending:" + str(source.get("pending_reason") or "unspecified"))
    if source.get("inspection_basis") in ("not-recorded", "not-inspected", "metadata"):
        blocked.append("inspection_basis_weak_or_missing")
    return {
        "row": index,
        "name": source.get("name"),
        "type": source.get("type"),
        "format": source.get("format"),
        "country": country,
        "city": city,
        "scope": "city" if city else "country_or_unscoped",
        "evidence_state": source.get("evidence_state"),
        "inspection_basis": source.get("inspection_basis"),
        "pending_reason": source.get("pending_reason"),
        "rights_note_class": note_class,
        "independence_note_present": bool(source.get("independence")),
        "everyday_categories": everyday_categories(source),
        "audiovisual": source.get("format") in AV_FORMATS,
        "blocked_reasons": blocked,
        # The registry alone can never clear a source for new inspection.
        "cleared_for_inspection": False,
        "permission_claim": "none_inferred",
    }


def _counter(rows, field):
    return dict(sorted(Counter(str(r.get(field)) for r in rows).items()))


def configured_audit():
    """Map every configured route/target to its exact missing gate fields."""
    out = []
    for name in CONFIG_FILES:
        entries = json.loads((ROOT / "automation" / (name + ".json")).read_text())
        for entry in entries:
            missing = [f for f in GATE_FIELDS
                       if entry.get(f) in (None, "", [], {})]
            out.append({
                "config": name,
                "id": entry.get("id"),
                "city": entry.get("city"),
                "country": entry.get("country"),
                "kind": entry.get("kind") or entry.get("source_type") or "target",
                "gate": gate(entry),
                "missing_gate_fields": missing,
                "caption_link_present": bool(entry.get("caption_url")),
                "access_note": entry.get("access") or entry.get("note"),
                "cleared_for_inspection": gate(entry) == "admitted",
                "next_question": (
                    "Record verified rights_ref, consent basis, split/holdout, "
                    "visibility, access_ok and platform before inspection; "
                    "do not infer any of them from public availability."),
            })
    return out


def verification_queue(rows, configured, limit=40):
    """Cuenca/Mendoza first, then configured inputs, then explicit notes."""
    def rank(row):
        pilot = (row["country"], row["city"]) in PILOT
        explicit = row["rights_note_class"] == \
            "explicit_open_license_note_unverified"
        return (0 if pilot else 1, 0 if explicit else 1,
                0 if row["evidence_state"] == "pending" else 1, row["row"])

    queue = []
    for item in configured:
        queue.append({
            "priority": 0, "kind": "configured_input", "id": item["id"],
            "city": item["city"], "gate": item["gate"],
            "question": item["next_question"],
            "missing_gate_fields": item["missing_gate_fields"],
        })
    for row in sorted(rows, key=rank)[:limit]:
        queue.append({
            "priority": 1 if (row["country"], row["city"]) in PILOT else 2,
            "kind": "registry_source", "row": row["row"], "name": row["name"],
            "city": row["city"], "country": row["country"],
            "rights_note_class": row["rights_note_class"],
            "blocked_reasons": row["blocked_reasons"],
            "question": (
                "Verify the actual licence/terms and consent basis for "
                "aggregate research use, record a rights reference and "
                "access route, or keep this source blocked."),
        })
    return queue


def audit():
    sources = json.loads(
        (ROOT / "data/sources-registry.json").read_text())["sources"]
    rows = [source_record(i, s) for i, s in enumerate(sources, 1)]
    configured = configured_audit()

    pilot_coverage = {}
    for country, city in PILOT:
        local = [r for r in rows if (r["country"], r["city"]) == (country, city)]
        cats = Counter(c for r in local for c in r["everyday_categories"])
        pilot_coverage[f"{country}/{city}"] = {
            "sources": len(local),
            "checked": sum(r["evidence_state"] == "checked" for r in local),
            "pending": sum(r["evidence_state"] == "pending" for r in local),
            "rights_note_present": sum(
                r["rights_note_class"] != "missing" for r in local),
            "audiovisual": sum(r["audiovisual"] for r in local),
            "everyday_categories_present": dict(sorted(cats.items())),
            "everyday_categories_missing": [
                c for c in EVERYDAY_CATEGORIES if not cats.get(c)],
        }

    av = [r for r in rows if r["audiovisual"]]
    return {
        "production_use": False,
        "permission_claim": "none_inferred",
        "registry": {
            "total": len(rows),
            "cleared_for_inspection": 0,
            "rights_note_classes": _counter(rows, "rights_note_class"),
            "missing_access_notes": sum(
                r["rights_note_class"] == "missing" for r in rows),
            "independence_note_present": sum(
                r["independence_note_present"] for r in rows),
            "city_scoped": sum(bool(r["city"]) for r in rows),
            "city_scope_missing": sum(not r["city"] for r in rows),
            "by_country": _counter(rows, "country"),
            "by_type": _counter(rows, "type"),
            "by_format": _counter(rows, "format"),
            "by_evidence_state": _counter(rows, "evidence_state"),
            "by_inspection_basis": _counter(rows, "inspection_basis"),
            "blocked_reason_counts": dict(sorted(Counter(
                b.split(":")[0] for r in rows
                for b in r["blocked_reasons"]).items())),
            "rows": rows,
        },
        "configured_inputs": {
            "total": len(configured),
            "cleared": sum(c["cleared_for_inspection"] for c in configured),
            "gate_counts": dict(sorted(Counter(
                c["gate"] for c in configured).items())),
            "items": configured,
        },
        "audiovisual_access": {
            "registry_av_sources": len(av),
            "av_pending": sum(r["evidence_state"] == "pending" for r in av),
            "av_transcript_basis": sum(
                r["inspection_basis"] == "transcript" for r in av),
            "configured_caption_links": sum(
                c["caption_link_present"] for c in configured),
            "speaker_turns_verified": 0,
            "transcript_error_rate": None,
            "status": "blocked_until_permitted_timed_material",
        },
        "everyday_coverage": {
            "category_counts_all_registry": dict(sorted(Counter(
                c for r in rows for c in r["everyday_categories"]).items())),
            "pilot_cities": pilot_coverage,
            "mapping_basis": "keyword_lead_only_not_permission",
        },
        "verification_queue": verification_queue(rows, configured),
        "next": (
            "Verify actual permissions/consent on the queue, beginning with "
            "configured inputs and Cuenca/Mendoza; task 08 stays open until "
            "real rights references are recorded."),
    }


if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=False, sort_keys=True, indent=2))
