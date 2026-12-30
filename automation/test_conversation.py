"""First autonomous conversation bridge: fixture/replay only.

The registered Mendoza/Cuenca sources stay disabled (READY FOR REVIEW,
not LIVE). These tests enable a fictional fixture source in an isolated
in-memory state to prove discovery -> inspection -> locator/context ->
dedup -> saved research evidence -> next query, with no raw transcript
stored and no production use.
"""
import copy, json, unittest
from pathlib import Path

import listening
from research_feedback import assess, probe, steer

RECORDS = [
    {"expression": "manso", "place": {"country": "AR", "city": "Mendoza"},
     "sense": "huge, impressive, excessive", "tier": "source-corroborated"},
    {"expression": "pandito", "place": {"country": "AR", "city": "Mendoza"},
     "sense": "shallow", "tier": "source-corroborated"},
    {"expression": "chendo", "place": {"country": "EC", "city": "Cuenca"},
     "sense": "joke", "tier": "source-corroborated"},
]

def source(**over):
    base = {
        "id": "conv-fixture-mendoza", "enabled": True,
        "city": "Mendoza", "country": "AR",
        "geography_status": "unambiguous",
        "city_evidence_ref": "https://example.org/interview",
        "creator_family": "Example Mendoza Interview",
        "url": "https://example.org/interview",
        "origin_type": "human_conversation", "origin_id": "fixture-origin-1",
        "origin_checked": True, "item_date": "2026-09-15",
        "register": "formal", "speech_mode": "interview", "formal_edited": True,
        "rights_decision": {
            "status": "cleared_for_inspection", "revoked": False,
            "aggregate_research_use": True, "transcript_inspection": True,
            "public_aggregate_metadata": True, "participants_cleared": True,
            "consent_basis": "fixture CC BY-NC aggregate research only",
            "rights_ref": "https://example.org/interview",
            "checked_by": "fixture", "checked_on": "2026-01-01",
            "review_on": "2099-12-31",
            "restrictions": ["noncommercial_aggregate_research_only",
                             "formal_edited", "no_raw_transcript_storage",
                             "no_production_use", "attribution_required"]},
    }
    base.update(over)
    return base

TEXT = ("[p.361] Fue un manso trabajo de equipo zxqw durante meses.\n\n"
        "[p.362] La palabra pandito significa poco profundo en la lista.\n")

class Reader:
    def __init__(self, pages=None, fail=()):
        self.pages = pages or {"https://example.org/interview": TEXT}
        self.fail = fail
        self.calls = []
    def __call__(self, url, limit):
        self.calls.append(url)
        if any(x in url for x in self.fail):
            raise OSError("blocked fixture")
        if url.endswith("/robots.txt"):
            return b"User-agent: *\nAllow: /"
        return self.pages[url].encode()

def cfg(*sources):
    return {"opportunities": [], "approved_feeds": [],
            "conversation_sources": list(sources)}

class Conversation(unittest.TestCase):
    def cycle(self, state, config, reader):
        return listening.cycle(state, RECORDS, "fixture-run", config, reader)

    def test_trace_to_saved_evidence_and_next_query(self):
        state, reader = {"observations": []}, Reader()
        stats, goals = self.cycle(state, cfg(source()), reader)
        self.assertEqual(stats["conversation_items"], 1)
        self.assertEqual(stats["conversation_observations"], 2)
        obs = [o for o in state["observations"] if o["expression"] == "manso"]
        self.assertEqual(len(obs), 1)
        self.assertEqual(obs[0]["locator"], "p.361")
        self.assertEqual(obs[0]["context"], "possible_natural_use_needs_review")
        self.assertTrue(obs[0]["formal_edited"])
        self.assertFalse(obs[0]["production_use"])
        self.assertFalse(obs[0]["qualifying_strand"])
        self.assertNotIn("zxqw", str(state))  # no raw transcript stored
        targets = stats.pop("conversation_targets")
        result, _ = assess(state["observations"], targets, RECORDS, "r")
        self.assertEqual(result["direct_inspections"], 2)
        self.assertEqual(result["research_candidates"], 1)  # mention excluded
        self.assertFalse(result["production_use"])
        decision = [d for d in result["decisions"] if d["expression"] == "manso"][0]
        self.assertEqual(decision["action"], "seek_independent_origin")
        row = steer([{"city": "Mendoza", "expression": "manso"}], result)[0]
        self.assertEqual(probe("youtube_data_api", row, 0), "testimonio")
        self.assertEqual(goals[("mendoza", "manso")], "seek_independent_origin")

    def test_repeat_no_new_no_refetch(self):
        state, reader = {"observations": []}, Reader()
        self.cycle(state, cfg(source()), reader)
        calls = len(reader.calls)
        stats, _ = self.cycle(state, cfg(source()), reader)
        self.assertEqual(stats["conversation_status"]["conv-fixture-mendoza"],
                         "repeat_no_new")
        self.assertEqual(len(reader.calls), calls)
        self.assertEqual(len(state["observations"]), 2)

    def test_syndication_duplicate_content(self):
        state = {"observations": []}
        twin = source(id="conv-fixture-twin", origin_id="fixture-origin-2",
                      creator_family="Twin Example Interview",
                      url="https://example.org/twin",
                      city_evidence_ref="https://example.org/twin")
        reader = Reader({"https://example.org/interview": TEXT,
                         "https://example.org/twin": TEXT})
        stats, _ = self.cycle(state, cfg(source(), twin), reader)
        self.assertEqual(stats["conversation_status"]["conv-fixture-twin"],
                         "duplicate_content_syndication")
        self.assertEqual(len(state["observations"]), 2)

    def test_blocked_fallback_other_source_continues(self):
        state = {"observations": []}
        bad = source(id="conv-fixture-bad", origin_id="fixture-origin-bad",
                     url="https://example.org/bad",
                     city_evidence_ref="https://example.org/bad")
        reader = Reader(fail=("/bad",))
        stats, _ = self.cycle(state, cfg(bad, source()), reader)
        self.assertTrue(stats["conversation_status"]["conv-fixture-bad"]
                        .startswith("blocked_"))
        self.assertEqual(stats["conversation_items"], 1)
        self.assertEqual(len(state["observations"]), 2)
        # PDF publisher items fail closed until a text route is enabled.
        pdf = Reader({"https://example.org/interview": "%PDF-1.7 fixture"})
        stats2, _ = self.cycle({"observations": []}, cfg(source()), pdf)
        self.assertEqual(stats2["conversation_items"], 0)
        self.assertTrue(stats2["conversation_status"]["conv-fixture-mendoza"]
                        .startswith("blocked_"))

    def test_expired_and_withdrawn_rights(self):
        expired = source()
        expired["rights_decision"] = dict(expired["rights_decision"],
                                          review_on="2020-01-01")
        reader = Reader()
        stats, goals = self.cycle({"observations": []}, cfg(expired), reader)
        self.assertEqual(reader.calls, [])
        self.assertEqual(stats["conversation_status"]["conv-fixture-mendoza"],
                         "rights_decision_expired")
        # Withdrawal after inspection drops the candidate on re-assess.
        state = {"observations": []}
        self.cycle(state, cfg(source()), Reader())
        withdrawn = source()
        withdrawn["rights_decision"] = dict(withdrawn["rights_decision"],
                                            revoked=True)
        targets = listening.conversation_targets(
            RECORDS, state["observations"], cfg(withdrawn))
        result, _ = assess(state["observations"], targets, RECORDS, "r")
        self.assertEqual(result["research_candidates"], 0)
        reader2 = Reader()
        stats2, goals2 = self.cycle(state, cfg(withdrawn), reader2)
        self.assertEqual(reader2.calls, [])
        self.assertEqual(goals2, {})

    def test_ambiguous_geography_and_blind_family_no_fetch(self):
        for over, reason in [
                ({"country": "EC"}, "ambiguous_geography_country_mismatch"),
                ({"geography_status": "unverified"},
                 "ambiguous_geography_unverified"),
                ({"creator_family": "Universidad Nacional de Cuyo",
                  "url": "https://uncuyo.edu.ar/interview",
                  "city_evidence_ref": "https://uncuyo.edu.ar/interview"},
                 "blind_family_reserved")]:
            reader = Reader()
            stats, _ = self.cycle({"observations": []},
                                  cfg(source(**over)), reader)
            self.assertEqual(reader.calls, [], over)
            self.assertEqual(
                stats["conversation_status"]["conv-fixture-mendoza"], reason)

    def test_counter_evidence_steers_to_resolve_conflict(self):
        state = {"observations": []}
        reader = Reader({"https://example.org/interview":
                         "[p.363] Ya no se usa manso en el barrio.\n"})
        stats, goals = self.cycle(state, cfg(source()), reader)
        self.assertEqual(goals[("mendoza", "manso")], "resolve_conflict")
        result, _ = assess(state["observations"],
                           stats.pop("conversation_targets"), RECORDS, "r")
        self.assertEqual(result["research_candidates"], 0)

    def test_registered_sources_ready_not_live(self):
        real = json.loads(Path(listening.CONFIG).read_text())
        self.assertEqual(real["approved_feeds"], [])
        self.assertEqual(len(real["conversation_sources"]), 2)
        def no_fetch(url, limit):
            raise AssertionError("disabled source must make zero requests")
        state = {"observations": []}
        stats, goals = listening.cycle(state, RECORDS, "r", real, no_fetch)
        self.assertEqual((stats["conversation_enabled"],
                          stats["conversation_items"],
                          stats["conversation_observations"]), (0, 0, 0))
        self.assertEqual(state["observations"], [])
        for s in real["conversation_sources"]:
            self.assertFalse(s["enabled"])
            self.assertTrue(s["blockers"])
            # Even flipping enabled alone must fail closed.
            flipped = copy.deepcopy(s); flipped["enabled"] = True
            ok, _ = listening.conversation_reason(flipped)
            self.assertFalse(ok, s["id"])

if __name__ == "__main__":
    unittest.main()
