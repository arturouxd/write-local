"""v91 tests: permission packets, benchmark quotas, recovery drill."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v91


class PermissionPacketTest(unittest.TestCase):
    def test_packets_draft_not_sent_none_cleared(self):
        audit = v91.permission_packet_audit()
        self.assertEqual(audit["packet_count"], 6)
        self.assertEqual(audit["sent"], 0)
        self.assertEqual(audit["cleared_for_inspection"], 0)
        self.assertTrue(all(p["status"] == "draft_not_sent"
                            for p in audit["packets"]))

    def test_packet_scope_excludes_text_and_personal_data(self):
        packet = v91.permission_packet_audit()["packets"][0]
        self.assertIn("transcripts", packet["requested_scope"]["not_stored"])
        self.assertIn("personal data",
                      packet["requested_scope"]["not_stored"])
        self.assertFalse(packet["production_use"])


class BenchmarkQuotaTest(unittest.TestCase):
    def test_shortfall_per_city(self):
        plan = v91.benchmark_intake_plan(10, pure_family_ids_by_city={"EC/Cuenca": ["a"],
                                              "AR/Mendoza": ["b"]})
        self.assertEqual(plan["fresh_families_still_needed_total"], 18)
        self.assertFalse(plan["ready_to_grade"])
        self.assertEqual(plan["usable_in_production"], 0)

    def test_quota_met_still_no_pass_claimed(self):
        plan = v91.benchmark_intake_plan(2, pure_family_ids_by_city={"EC/Cuenca": ["a","b"],
                                             "AR/Mendoza": ["c","d"]})
        self.assertTrue(plan["ready_to_grade"])
        self.assertFalse(plan["pass_claimed"])

    def test_bad_minimum_refused(self):
        with self.assertRaises(ValueError):
            v91.benchmark_intake_plan(0)


class RecoveryDrillTest(unittest.TestCase):
    def test_drill_simulation_only(self):
        drill = v91.recovery_drill()
        self.assertTrue(drill["restart_state_preserved"])
        self.assertTrue(drill["replay_no_duplicates"])
        self.assertTrue(drill["blocked_retry_recovered"])
        self.assertFalse(drill["real_unattended_proof_complete"])


class WeeklyDeltaGuardTest(unittest.TestCase):
    BASE = {"cohort_id":"records-438:sources-335","records": 438, "sources": 335, "benchmark_records": 37,
            "insufficient": 413, "candidate": 8, "source_corroborated":11,
            "strongly_provisional":3,"conflicting":3,"usable": 0}

    def test_fixed_denominator_delta(self):
        after = dict(self.BASE, insufficient=410, candidate=11)
        out = v91.weekly_delta_guard(self.BASE, after)
        self.assertEqual(out["delta"]["candidate"], 3)

    def test_denominator_change_refused(self):
        after = dict(self.BASE, records=500)
        out = v91.weekly_delta_guard(self.BASE, after)
        self.assertIsNone(out["learning_claim"])


if __name__ == "__main__":
    unittest.main()
