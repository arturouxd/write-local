"""Canonical place identity for Write Local (BUG-045).

Known places and their aliases live in data/place-aliases.json — the one
source of truth shared by the server and the counting loop; reviewer.html
embeds the same table for candidate selection (regression-checked for
parity). Matching is country-scoped and alias-based: accents/case fold
only for places we know, so "Cordoba" and "Córdoba" in Argentina are one
place, while an unknown town keeps its exact spelling in its identity
and is never merged with a different town by guesswork. The reviewer's
original entered spelling is always preserved alongside the canonical
identity; canonicalization never rewrites what they typed.
"""
import json
import pathlib
import re
import unicodedata

_DATA = pathlib.Path(__file__).resolve().parent / "data" / "place-aliases.json"
PLACE_ALIASES = json.loads(_DATA.read_text(encoding="utf-8"))


def fold_place(value):
    """Accent/case/punctuation fold used ONLY for known-alias lookup."""
    s = unicodedata.normalize("NFKD", str(value or ""))
    s = s.encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


_FOLDED = {}
_COUNTRIES = {}
for _country, _places in PLACE_ALIASES.items():
    _COUNTRIES[fold_place(_country)] = _country
    _FOLDED[_country] = {}
    for _place in _places:
        for _alias in _place.get("aliases") or [_place["city"]]:
            _FOLDED[_country][fold_place(_alias)] = (_place["id"], _place["city"])


def canonical_place(country, city):
    """Return {id, country, city, original, known} for an entered place.

    `city` is the canonical display name for a known place, the entered
    spelling for an unknown one. `original` is always what was entered
    (trimmed, single-spaced). Country names fold to their canonical form
    only when they name a known reviewer country.
    """
    entered_country = " ".join(str(country or "").split())
    original = " ".join(str(city or "").split())
    canonical_country = _COUNTRIES.get(fold_place(entered_country), entered_country)
    if not original:
        return {"id": "", "country": canonical_country, "city": "",
                "original": "", "known": False}
    hit = _FOLDED.get(canonical_country, {}).get(fold_place(original))
    if hit:
        return {"id": hit[0], "country": canonical_country, "city": hit[1],
                "original": original, "known": True}
    # Unknown place: identity preserves accents exactly (case/spacing
    # only fold), so unrelated towns are never merged by assumption.
    return {"id": f"unknown:{fold_place(canonical_country)}:{original.lower()}",
            "country": canonical_country, "city": original,
            "original": original, "known": False}
