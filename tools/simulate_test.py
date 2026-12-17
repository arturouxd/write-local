#!/usr/bin/env python3
"""Simulation test: fake reviewers, in memory only. Never touches real data.

This is how we test the backbone before real reviewers arrive: feed the
counting loop invented submissions and check the verdicts. Synthetic data
lives only in this file and is never written to data/ or GitHub.
Run: python3 tools/simulate_test.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from count_reviews import count_submissions
from quorum import video_verdict

YES = "Yes, we say it"
NO = "No, we don't say it"


def sub(name, answers, age="35-44", country="Ecuador", city="Cuenca"):
    return {
        "credit_name": name,
        "age_group": age,
        "place": {"country": country, "city": city},
        "answers": answers,
        "sources": "",
    }


def word(result, term="abombe"):
    return result["words"][f"Ecuador/Cuenca:{term}"]


checks = []

# 1. Same person three times must NOT corroborate.
r = count_submissions([sub("Ana", {"abombe": YES})] * 3)
checks.append(("same person x3 not corroborated", word(r)["agreement"] == "candidate" and word(r)["total"] == 1))

# 2. Three distinct named yes, no no -> corroborated, NOT validated.
r = count_submissions([sub(n, {"abombe": YES}) for n in ("Ana", "Luis", "Maria")])
checks.append(("3 distinct yes corroborated not validated", word(r)["agreement"] == "corroborated"))

# 2b. Ten distinct named yes, yes ahead -> validated. Nine is not enough.
r = count_submissions([sub(f"Reviewer{i}", {"abombe": YES}) for i in range(10)])
checks.append(("10 distinct yes validated", word(r)["agreement"] == "validated"))
r = count_submissions([sub(f"Reviewer{i}", {"abombe": YES}) for i in range(9)])
checks.append(("9 distinct yes only corroborated", word(r)["agreement"] == "corroborated"))
r = count_submissions([sub(f"Reviewer{i}", {"abombe": YES}) for i in range(10)]
                      + [sub(f"No{i}", {"abombe": NO}) for i in range(10)])
checks.append(("10 yes vs 10 no contested not validated", word(r)["agreement"] == "contested"))

# 2c. Private by default: no reviewer names published.
r = count_submissions([sub("Ana Private", {"abombe": YES})])
checks.append(("names private by default", "reviewers_credited" not in r and "Ana Private" not in str(r) and r["distinct_named_reviewers"] == 1))

# 3. Three yes against four no -> contested, never corroborated.
r = count_submissions(
    [sub(n, {"abombe": YES}) for n in ("Ana", "Luis", "Maria")]
    + [sub(n, {"abombe": NO}) for n in ("Juan", "Rosa", "Pedro", "Lucia")]
)
checks.append(("3 yes vs 4 no contested", word(r)["agreement"] == "contested"))

# 4. Test submissions never count.
r = count_submissions(
    [sub("Arturo (test)", {"abombe": YES}), sub("Ana", {"abombe": YES}), sub("Luis", {"abombe": YES})]
)
checks.append(("test vote excluded", word(r)["agreement"] == "candidate" and r["test_submissions_excluded"] == 1))

# 5. Anonymous votes shown, cannot corroborate alone.
r = count_submissions([sub(None, {"abombe": YES}) for _ in range(3)])
checks.append(("anonymous x3 not corroborated", word(r)["agreement"] == "candidate" and word(r)["total"] == 3))

# 6. Age disagreement is kept, not flattened.
r = count_submissions(
    [sub("Ana", {"abombe": YES}, age="18-24"), sub("Don Jose", {"abombe": NO}, age="65+")]
)
checks.append(
    (
        "age split kept",
        word(r)["by_age_group"]["18-24"][YES] == 1 and word(r)["by_age_group"]["65+"][NO] == 1,
    )
)

# 7. Same reviewer re-grading a text counts once, latest wins.
r = count_submissions(
    [
        sub("Ana", {"grade:ec-1": "Sounds local, publish it"}),
        sub("Ana", {"grade:ec-1": "Sounds local, small fix"}),
    ]
)
checks.append(("re-grade counts once, latest wins", r["grades"]["Ecuador/Cuenca:ec-1"]["total"] == 1 and r["grades"]["Ecuador/Cuenca:ec-1"]["small_fix"] == 1))

# 8. Video evidence: same place corroborates, split places do not.
checks.append(("videos same place corroborated", video_verdict(3, ["a", "b"], ["EC/Cuenca"]) == "corroborated"))
checks.append(("videos split places candidate", video_verdict(3, ["a", "b"], ["EC/Cuenca", "EC/Quito"]) == "candidate"))
checks.append(("videos one creator candidate", video_verdict(5, ["a"], ["EC/Cuenca"]) == "candidate"))

# 9. Pip 2026-12-16: Sometimes/Other counted, ::who kept, ::note never a
# vote, latest primary + who win per named reviewer.
r = count_submissions([
    sub("Ana", {"abombe": "Sometimes", "abombe::who": "Old people", "abombe::note": "only grandma"}),
    sub("Ana", {"abombe": YES, "abombe::who": "Both"}),
    sub("Luis", {"abombe": "Other", "abombe::note": "it depends"}),
])
checks.append(("pip sometimes/other/who/note counting",
               word(r)["counts"] == {YES: 1, "Other": 1}
               and word(r)["who_counts"] == {"Both": 1}
               and word(r)["total"] == 2))
r = count_submissions([sub(n, {"abombe": "Sometimes"}) for n in ("Ana", "Luis", "Maria")])
checks.append(("sometimes x3 not corroborated as yes", word(r)["agreement"] == "candidate"))

failed = [name for name, ok in checks if not ok]
# 10. v62: offensive blocks corroboration; stale who not counted.
r = count_submissions([sub(n, {"abombe": YES}) for n in ("Ana","Luis","Maria")] +
                      [sub(n, {"abombe": "Offensive"}) for n in ("Jose","Rosa","Pedro","Juan")])
checks.append(("offensive majority not corroborated", word(r)["agreement"] == "contested"))
r = count_submissions([sub("Ana", {"abombe": "No", "abombe::who": "Old people"})])
checks.append(("stale who not counted", word(r)["who_counts"] == {}))
r = count_submissions([sub("Ana", {"grade:ec-1": "Sounds local, publish it"}, country="Mexico", city="Mexico City")])
checks.append(("grade counted per place", "Mexico/Mexico City:ec-1" in r["grades"]))

# 11. v65 BUG-037/033 counting: legacy Old-people primary = yes+who;
# same idempotency key twice = one anonymous vote, not two.
r = count_submissions([sub("Ana", {"abombe": "Old people"})])
checks.append(("legacy old-people primary normalized",
               word(r)["counts"] == {YES: 1} and word(r)["who_counts"] == {"Old people": 1}))
_d = sub(None, {"abombe": YES}); _d["idempotency_key"] = "k-1"
r = count_submissions([_d, dict(_d)])
checks.append(("same idempotency key counts once", word(r)["total"] == 1))

for name, ok in checks:
    print(("PASS " if ok else "FAIL ") + name)
print(f"\n{len(checks) - len(failed)}/{len(checks)} simulation checks passed. Real data untouched.")
sys.exit(1 if failed else 0)
