"""v98 evidence-loop connector: queue chooses, gate rejects, audits run on
real staged data, weekly snapshot honest. Staged only, usable 0."""
import unittest
from datetime import datetime, timedelta, timezone

from evidence_loop import (city_comparisons, cultural_assessment, cycle_counts,
                           gate_observations, priority_queue, speaker_tracing,
                           weekly_delta, weekly_snapshot)

DECISION = {"status": "cleared_for_inspection", "aggregate_research_use": True,
            "rights_ref": "https://example.edu/licence", "licence": "CC BY-NC-SA 4.0",
            "consent_basis": "publisher licence", "checked_on": "2026-12-23",
            "checked_by": "test", "expires_on": "2027-06-23", "revoked": False,
            "commercial_use": False, "production_use": False}
RECORDS = [
    {"expression": "gara", "place": {"city": "Cuenca", "country": "EC"},
     "tier": "candidate", "qualifying_strands": 1},
    {"expression": "manso", "place": {"city": "Mendoza", "country": "AR"},
     "tier": "source-corroborated", "qualifying_strands": 3},
    {"expression": "chendo", "place": {"city": "Cuenca", "country": "EC"},
     "tier": "insufficient", "qualifying_strands": 0},
    {"expression": "manso", "place": {"city": "Cuenca", "country": "EC"},
     "tier": "insufficient", "qualifying_strands": 0},
    {"expression": "vale", "place": {"city": "Bogotá", "country": "CO"},
     "tier": "candidate", "qualifying_strands": 0},
]


def obs(**kw):
    base = {"id": "o1", "expression": "gara", "city": "Cuenca",
            "family": "ucacue", "creator_family": "UCACUE",
            "url": "https://example.edu/a", "locator": "feed_item:x",
            "context": "mention_or_list", "rights": "aggregate-only",
            "split": "research", "rights_decision": DECISION,
            "excerpt_hash": "abc", "production_use": True}
    base.update(kw)
    return base


class QueueTest(unittest.TestCase):
    def test_queue_chooses_pilot_priority_and_rotates(self):
        q = priority_queue(RECORDS, [], cursor=0, limit=2)
        self.assertEqual([(i["city"], i["expression"]) for i in q["selected"]],
                         [("Cuenca", "gara"), ("Mendoza", "manso")])  # balanced
        self.assertTrue(all(i["city"] in ("Cuenca", "Mendoza")
                            for i in q["selected"] + q["next_selected"]))
        q2 = priority_queue(RECORDS, [], cursor=q["next_cursor"], limit=2)
        self.assertNotEqual([(i["city"], i["expression"]) for i in q2["selected"]],
                            [("Cuenca", "gara"), ("Mendoza", "manso")])
        self.assertFalse(q["selected"][0]["production_use"])


class GateTest(unittest.TestCase):
    def test_accepts_cleared_and_forces_staged(self):
        accepted, rejected = gate_observations([obs()], [])
        self.assertEqual(len(accepted), 1)
        self.assertFalse(accepted[0]["production_use"])
        self.assertFalse(accepted[0]["qualifying_for_tier"])
        self.assertEqual(sum(rejected.values()), 0)

    def test_rejects_rights_blind_duplicate_syndication_lineage_ai(self):
        existing = [obs(id="old", context="possible_natural_use_needs_review")]
        cands = [
            obs(id="r1", rights_decision=None),
            obs(id="r2", family="matador", creator_family="Matador Network",
                url="https://matadornetwork.com/x", excerpt_hash="z2"),
            obs(id="old", excerpt_hash="z3"),
            obs(id="r4", family="otherfam", excerpt_hash="abc"),
            obs(id="r5", family="speakerfam", excerpt_hash="z5",
                origin_id="orig1"),
            obs(id="r6", ai_output=True, excerpt_hash="z6"),
            obs(id="r7", context="possible_natural_use_needs_review",
                excerpt_hash="z7"),
        ]
        existing[0]["origin_id"] = "orig1"
        accepted, rejected = gate_observations(cands, existing)
        self.assertEqual(accepted, [])
        self.assertEqual(sum(rejected.values()), 7)
        for reason in ("rights_decision_revoked_or_unstated",
                       "blind_family_reserved", "duplicate_id",
                       "syndication_duplicate", "lineage_duplicate_origin_id",
                       "ai_output_not_evidence", "family_duplicate"):
            self.assertIn(reason, rejected)


class AuditSkillsTest(unittest.TestCase):
    def test_comparisons_tracing_cultural_on_real_staged(self):
        staged = [obs(), obs(id="o2", city="Mendoza", expression="manso",
                             family="fam2", excerpt_hash="def",
                             register="informal")]
        comp = city_comparisons(RECORDS, staged)
        self.assertEqual(comp["matched_expressions"], 1)  # manso both cities
        self.assertEqual(comp["cities"]["Cuenca"]["staged_observations"], 1)
        trace = speaker_tracing(staged)
        self.assertEqual(trace["speakers"], 0)  # honest zero, no fixtures
        self.assertEqual(trace["missing_identity"], 2)
        cult = cultural_assessment(staged)
        self.assertEqual(cult["assessed"], 2)
        self.assertEqual(cult["appropriateness"], {"unknown": 2})
        self.assertEqual(cult["calibration"], "none_claimed")

    def test_tracing_counts_real_identity_when_present(self):
        staged = [obs(speaker_id="s1", origin_id="u1", origin_checked=True,
                      platform="podcast", creator="Host")]
        trace = speaker_tracing(staged)
        self.assertEqual((trace["speakers"], trace["traceable_observations"]),
                         (1, 1))


class WeeklyTest(unittest.TestCase):
    def test_snapshot_delta_honest_period(self):
        comp = city_comparisons(RECORDS, [])
        t0 = datetime(2026, 12, 1, tzinfo=timezone.utc)
        s1 = weekly_snapshot(RECORDS, [], comp, at=t0.isoformat())
        s2 = weekly_snapshot(RECORDS, [obs()], comp,
                             at=(t0 + timedelta(days=8)).isoformat())
        d = weekly_delta([s1, s2])
        self.assertEqual(d["status"], "weekly_delta")
        self.assertEqual(d["staged_observations_delta"], 1)
        self.assertIsNone(d["accuracy_change"])
        short = weekly_delta([s1, weekly_snapshot(
            RECORDS, [], comp, at=(t0 + timedelta(hours=6)).isoformat())])
        self.assertEqual(short["status"], "insufficient_period_under_7_days")
        self.assertEqual(weekly_delta([s1])["status"],
                         "insufficient_history_first_snapshot")

    def test_cycle_counts(self):
        log = [{"target": "r1", "result": "feed_items_30_scanned_30_staged_1"},
               {"target": "r2", "result": "rights_decision_revoked_or_unstated"},
               {"target": "t1", "result": "restricted:transcript_access_gap:x"},
               {"target": "t2", "result": "transcript_access_gap:no_caption"}]
        from collections import Counter
        counts = cycle_counts(log, [obs()], Counter({"duplicate_id": 2}), 5, 6)
        self.assertEqual((counts["scanned"], counts["blocked"],
                          counts["audiovisual_access_gaps"],
                          counts["accepted"], counts["rejected"],
                          counts["new_observations"]), (30, 2, 2, 1, 2, 1))


if __name__ == "__main__":
    unittest.main()
