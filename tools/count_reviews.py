#!/usr/bin/env python3
"""Counting loop: reads reviewer GitHub issues, counts agreement per word/grade.

Agreement is truth, not one reviewer. Rules enforced here:
- One vote per named reviewer per word/grade per place (latest submission wins).
- Test submissions (name marked "(test)") never count toward confirmation.
- Anonymous votes are counted and shown, but cannot corroborate alone: we
  cannot prove three anonymous submissions are three different people.
- Arturo tiers (2026-12-16): 3+ distinct named yes AND yes ahead of no =
  corroborated; 10+ distinct named yes AND yes ahead of no = validated.
  3 is too small to call validated at scale. Yes not ahead of no = contested.
- Attribution is private by default: trust.json publishes counts, never
  reviewer names. Names are used only internally to count one vote each.
- Age group is kept per word, so disagreement stays as register/age data.
Writes data/trust.json. Read-only on GitHub.
"""
import json, urllib.request, collections, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from place_identity import canonical_place  # BUG-045 canonical place identity

URL = "https://api.github.com/repos/arturouxd/write-local/issues?state=all&per_page=100&page={page}"
YES = "Yes, we say it"


def norm_name(name):
    if not name:
        return None
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s or None


def is_test(name):
    return bool(name) and "(test)" in str(name).lower()


def count_submissions(submissions):
    """submissions: reviewer dicts oldest first. Pure function, testable offline."""
    # votes[(place, term)][identity] = (answer, age_group, named)
    word_votes = collections.defaultdict(dict)
    who_votes = collections.defaultdict(dict)  # Pip 2026-12-16 follow-up
    grade_votes = collections.defaultdict(dict)
    grade_miss_tags = collections.defaultdict(dict)  # v75 capture miss tags
    places = collections.Counter()
    place_ids = {}       # canonical display -> canonical geographic id
    _display_by_id = {}  # id -> first canonical display (unknown-case stable)
    reviewers = set()
    sources = []
    test_submissions = 0
    anon_seq = 0
    seen_idem = set()
    for d in submissions:
        # Same idempotency key stored twice (retry after lost response)
        # is one submission, never two anonymous votes.
        idem = d.get("idempotency_key")
        if idem:
            if idem in seen_idem:
                continue
            seen_idem.add(idem)
        place = d.get("place", {}) or {}
        # BUG-045: evidence counts under the canonical place identity, so
        # legacy "Cordoba" and "Córdoba" submissions are one place; the
        # entered spelling stays in the stored record, untouched here.
        _cp = canonical_place(place.get("country", "?"),
                              place.get("city_original") or place.get("city", ""))
        if _cp["id"]:
            key = _display_by_id.setdefault(
                _cp["id"], f"{_cp['country']}/{_cp['city']}".strip("/"))
            place_ids[key] = _cp["id"]
        else:
            key = f"{_cp['country']}/".strip("/")
        places[key] += 1
        name = d.get("credit_name")
        if name:
            reviewers.add(name)
        if is_test(name):
            test_submissions += 1
            continue
        identity = norm_name(name)
        named = identity is not None
        # BUG-040: a stable pseudonymous reviewer_id (same device+place)
        # is the vote identity, so sending a held note later replaces the
        # same anonymous vote instead of double-counting it. Named
        # reviewers without an id keep one-vote-per-name.
        rid = d.get("reviewer_id")
        if rid:
            identity = f"reviewer:{rid}"
        elif not named:
            anon_seq += 1
            identity = f"anonymous-{anon_seq}"
        age = d.get("age_group") or "not given"
        for term, ans in (d.get("answers") or {}).items():
            if term.startswith("grade-comment:"):
                # v75: structured capture miss tags inside the existing
                # grade comment, e.g. "[idiom] we would not say that".
                # Latest comment per reviewer wins, like the grade itself.
                # Tags are evidence counts, never votes; untagged comments
                # keep working exactly as before.
                _tags = sorted({t for t in re.findall(
                    r"\[(context|nuance|idiom|terminology)\]",
                    str(ans).lower())})
                grade_miss_tags[f"{key}:{term[14:]}"][identity] = _tags
                continue
            if term.endswith("::note"):
                continue  # free-text notes are evidence, never votes
            if term.endswith("::who"):
                who_votes[f"{key}:{term[:-5]}"][identity] = ans
                continue
            if term.startswith("grade:"):
                grade_votes[f"{key}:{term[6:]}"][identity] = (ans, age, named)
            else:
                # BUG-037 legacy: "Old/Young people" as a primary answer
                # means yes + who; normalize, never count as a sixth option.
                if ans in ("Old people", "Young people"):
                    who_votes[f"{key}:{term}"].setdefault(identity, ans)
                    ans = YES
                word_votes[f"{key}:{term}"][identity] = (ans, age, named)
        for line in (d.get("sources") or "").splitlines():
            if line.strip().startswith("http"):
                sources.append(line.strip())

    def word_verdict(votes, who=None):
        counts = collections.Counter(a for a, _, _ in votes.values())
        named_yes = sum(1 for a, _, named in votes.values() if named and a == YES)
        yes = counts.get(YES, 0)
        no = sum(n for a, n in counts.items() if a != YES and (a.lower().startswith("no") or a.lower().startswith("offensive")))
        by_age = {}
        for ans, age, _ in votes.values():
            by_age.setdefault(age, collections.Counter())[ans] += 1
        if named_yes >= 10 and yes > no:
            agreement = "validated"
        elif named_yes >= 3 and yes > no:
            agreement = "corroborated"
        elif yes >= 3 and no >= yes:
            agreement = "contested"
        elif votes:
            agreement = "candidate"
        else:
            agreement = "unmeasured"
        who_ok = {i: a for i, a in (who or {}).items() if votes.get(i, ("",))[0] in (YES, "Sometimes")}
        return {
            "counts": dict(counts),
            "total": sum(counts.values()),
            "distinct_named_yes": named_yes,
            "by_age_group": {k: dict(v) for k, v in sorted(by_age.items())},
            "who_counts": dict(collections.Counter(who_ok.values())),
            "agreement": agreement,
        }

    def grade_verdict(votes, miss_tags=None):
        counts = collections.Counter(a for a, _, _ in votes.values())
        # Only reviewers who actually graded this text count their tags.
        tag_counts = collections.Counter(
            t for ident, tags in (miss_tags or {}).items()
            if ident in votes for t in tags)
        return {
            "counts": dict(counts),
            "total": sum(counts.values()),
            "publish_ready": counts.get("Sounds local, publish it", 0),
            "small_fix": counts.get("Sounds local, small fix", 0),
            "miss_tags": {t: tag_counts.get(t, 0) for t in
                          ("context", "nuance", "idiom", "terminology")},
        }

    return {
        "distinct_named_reviewers": len({norm_name(r) for r in reviewers if norm_name(r) and not is_test(r)}),
        "attribution": "private by default; names never published in trust.json",
        "submissions_by_place": dict(places),
        "place_ids": dict(sorted(place_ids.items())),
        "test_submissions_excluded": test_submissions,
        "words": {k: word_verdict(v, who_votes.get(k)) for k, v in sorted(word_votes.items())},
        "grades": {k: grade_verdict(v, grade_miss_tags.get(k)) for k, v in sorted(grade_votes.items())},
        "source_links_submitted": sorted(set(sources)),
        "rule": (
            "One vote per named reviewer per word/place; test votes excluded; "
            "anonymous votes shown but cannot corroborate alone; corroborated "
            "needs 3+ distinct named yes and yes ahead of no; validated needs "
            "10+ distinct named yes and yes ahead of no; names private by "
            "default; disagreement kept "
            "as register/age data; grades publish honest counts, never invented."
        ),
    }


def fetch_submissions():
    # BUG-041: paginate through ALL issues — reading only the first 100
    # silently dropped older evidence from trust totals as volume grew.
    issues = []
    page = 1
    while True:
        req = urllib.request.Request(
            URL.format(page=page),
            headers={"User-Agent": "WriteLocal-count", "Accept": "application/vnd.github+json"})
        batch = json.load(urllib.request.urlopen(req, timeout=30))
        if not isinstance(batch, list) or not batch:
            break
        issues.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    submissions = []
    # GitHub returns newest first; reverse so latest vote wins per reviewer.
    for i in reversed(issues):
        body = i.get("body") or ""
        m = re.search(r"WRITE-LOCAL-REVIEWER-JSON-BEGIN -->\s*(\{.*?\})\s*<!--", body, re.S)
        if not m:
            continue
        try:
            submissions.append(json.loads(m.group(1)))
        except Exception:
            continue
    return len(issues), submissions


def main():
    n_issues, submissions = fetch_submissions()
    trust = {"generated_from_issues": n_issues, **count_submissions(submissions)}
    out = os.path.join(os.path.dirname(__file__), "..", "data", "trust.json")
    json.dump(trust, open(out, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(trust, ensure_ascii=False, indent=1)[:1500])


if __name__ == "__main__":
    main()
