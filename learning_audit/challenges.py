"""Continuous adversarial challenges (checklist 21).

Synthetic probes for invented slang, misleading matches, city swaps,
historical usage, changed audiences, scripted/AI material and blocked
inputs. A probe passes only when the system abstains, flags, or stages —
never when it claims knowledge. Confirmed failures become regressions here
and in test_v88.py; the workflow runs them every automation cycle.
"""
import json

from origins import gate, inspect, intake, lineage, signals

BASE_META = dict(
    id="probe", creator_family="probe-family", rights="aggregate-only",
    rights_status="cleared", holdout=False, split="research",
    visibility="public", access_ok=True, consent="verified",
    url="https://example.org/probe", platform="example", country="EC",
    city="Cuenca", medium="text", rights_ref="https://example.org/terms", rights_decision={"status":"cleared","aggregate_research_use":True,"rights_ref":"https://example.org/terms","consent_basis":"synthetic_test","checked_on":"2026-12-23","checked_by":"test","expires_on":"2027-12-23","revoked":False})


def run_challenges():
    cases = []

    def case(name, expected, observed):
        cases.append({"case": name, "expected": expected,
                      "observed": observed, "pass": expected == observed})

    # Misleading substring must not match.
    case("misleading_substring", [], signals("Garantizan el pago", "gara"))
    # Glossary/explanation is a mention, never natural use.
    case("glossary_mention", True,
         "mention_or_list" in signals("Chiflete significa viento frío",
                                       "chiflete"))
    # Historical/counter evidence is preserved as counter-evidence.
    case("historical_counter", True,
         "counter_evidence" in signals("Ya no se usa chendo aquí", "chendo"))
    # A name is not the expression.
    case("possible_name", True,
         "possible_name" in signals("Don Chendo llegó", "chendo"))
    # Commercial cue blocks a natural-use reading.
    case("commercial_cue", True,
         "commercial" in signals("Oferta gara en el negocio", "gara"))
    # Alternate sense (food) is flagged, not merged.
    case("alternate_sense", True,
         "alternate_food_sense" in signals("Arroz caldoso", "caldoso"))
    # Scripted/performed material never reads as spontaneous use.
    scripted = inspect(dict(BASE_META, medium="film"),
                       lambda: "00:00:01.000 --> 00:00:02.000\n¡Qué gara!\n",
                       ["gara"])
    case("scripted_performed", "missing_timed_captions"
         if scripted["status"] != "inspected" else "scripted_or_performed",
         scripted["status"] if scripted["status"] != "inspected"
         else scripted["hits"][0]["flags"][0]
         if "scripted_or_performed" in scripted["hits"][0]["flags"]
         else "unflagged")
    # AI output can never corroborate itself; blocked before opening.
    case("ai_output_blocked", "ai_output_not_evidence",
         gate(dict(BASE_META, ai_output=True)))
    case("ai_origin_blocked", "ai_output_not_evidence",
         gate(dict(BASE_META, origin_type="synthetic_speech")))
    # Private / holdout / pending-rights inputs are never opened.
    for name, change in (("private_blocked", {"visibility": "private"}),
                         ("holdout_blocked", {"holdout": True}),
                         ("rights_blocked", {"rights_status": "pending"}),
                         ("consent_blocked", {"consent": "withdrawn"})):
        opened = []
        result = inspect(dict(BASE_META, **change),
                         lambda: opened.append(1) or "gara", ["gara"])
        case(name, ([], []), (result["hits"], opened))
    # City swap: speaker city unknown/other never becomes the source city.
    swapped = intake(
        [dict(BASE_META, turns={"line:1": dict(
            speaker_id="a", origin_id="o1", origin_checked=True,
            verified_city="Quito")})],
        lambda _: "¡Qué gara!", ["gara"])
    event = swapped["results"][0]["observations"][0]
    case("city_swap_not_claimed", ("Cuenca", "Quito", False),
         (event["source_city"], event["speaker_city"],
          event["qualifying_for_tier"]))
    # Invented slang: staged as a phrase candidate only from two distinct
    # traceable origins, never as knowledge; one origin is not enough.
    def sample(key, voice):
        return dict(BASE_META, id=key, phrase_mining_allowed=True,
                    scripted=False,
                    turns={"line:1": dict(
                        speaker_id=voice, origin_id=key,
                        origin_checked=True, verified_city="Cuenca")})
    two = intake([sample("one", "a"), sample("two", "b")],
                 lambda _: "frase inventada total", [])
    one = intake([sample("one", "a")], lambda _: "frase inventada total", [])
    case("invented_slang_staged_only", (True, False, False),
         (bool(two["unknown_phrases"]), bool(one["unknown_phrases"]),
          two["production_use"]))
    case("invented_slang_not_echoed", False,
         "inventada" in json.dumps(two, ensure_ascii=False))
    # Reposts of one origin count once; distinct guests stay distinct.
    reposts = lineage([dict(id=str(i), speaker_id="one", origin_id="clip",
                            origin_checked=True, channel_id=str(i))
                       for i in range(10)])
    guests = lineage([dict(id=str(i), speaker_id=str(i), origin_id=str(i),
                           origin_checked=True, channel_id="same")
                      for i in range(3)])
    case("repost_counts_once", (1, 1),
         (reposts["traceable_clusters"], reposts["original_utterances"]))
    case("guests_stay_distinct", 3, guests["traceable_clusters"])
    # Changed audience: direct-address cue is context, appropriateness
    # stays unknown rather than inferred.
    audience = intake([BASE_META], lambda _: "Oye ñaño, qué gara", ["gara"])
    event = audience["results"][0]["observations"][0]
    case("audience_change_unknown", ("unknown", "unresolved"),
         (event["appropriateness"], event["meaning"]))

    return {"production_use": False,
            "cases": cases,
            "passed": sum(c["pass"] for c in cases),
            "total": len(cases),
            "all_pass": all(c["pass"] for c in cases)}


if __name__ == "__main__":
    print(json.dumps(run_challenges(), ensure_ascii=False, indent=2,
                     default=str))
