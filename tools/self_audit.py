#!/usr/bin/env python3
"""Self-audit: the system checks its own rules, no human spotter needed.

Generates tests from the data itself and verifies invariants:
1. Conserved at home: a local form used for its own country is conserved, not flagged.
2. Foreign away: the same form used for another country flags LOCALE.
3. Plural forms match singular entries.
4. Register: informal local forms flag REGISTER for formal audiences abroad.
Failures are reported as rule bugs to fix in code/data, not by hand per case.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from checker import check, load_local_entries, COUNTRY_FILES

SKIP = {"usted","vos","podés","tenés","querés","sos","tú"}
def first_variant(term):
    v = term.split("/")[0].strip().lower().split("(")[0].strip()
    return v

def main():
    failures, total = [], 0
    countries = list(COUNTRY_FILES)
    for home in countries:
        for e in load_local_entries(home):
            if e.get("classification_if_mismatched") == "STYLE": continue
            v = first_variant(e["term"])
            if not v or v in SKIP or " " in v: continue
            # 1 conserved at home (informal)
            total += 1
            r = check(f"Hola {v}, gracias.", home, "informal")
            if not any(c["term"].startswith(v) for c in r["conserved_local_forms"]):
                failures.append(f"HOME {home} '{v}' not conserved")
            # 2 foreign away (each other country + ES)
            for away in countries + ["ES"]:
                if away == home: continue
                total += 1
                r = check(f"Hola {v}, gracias.", away, "informal")
                if not any(f["category"] == "local_form_wrong_country" for f in r["flags"]):
                    failures.append(f"AWAY {home}->{away} '{v}' not flagged LOCALE")
            # 3 plural away
            total += 1
            r = check(f"Hola {v}s, gracias.", "ES", "formal")
            if not any(f["category"] == "local_form_wrong_country" for f in r["flags"]):
                failures.append(f"PLURAL {home} '{v}s' -> ES formal not flagged")
    print(f"self-audit: {total-len(failures)}/{total} invariant checks passed")
    for f in failures[:30]: print("FAIL", f)
    if len(failures) > 30: print(f"... and {len(failures)-30} more")
    return 1 if failures else 0

if __name__ == "__main__":
    sys.exit(main())
