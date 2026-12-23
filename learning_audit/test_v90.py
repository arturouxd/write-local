"""v90 tests: rights refs, benchmark overlap, revisits, comparison."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v90


class RightsReferenceTest(unittest.TestCase):
    def test_sample_none_cleared(self):
        audit = v90.rights_reference_audit()
        self.assertEqual(audit["sample_size"], 6)
        self.assertEqual(audit["cleared_for_inspection"], 0)
        self.assertEqual(audit["blocked"], 6)
        self.assertFalse(audit["production_use"])

    def test_preseea_research_only_blocked(self):
        row = [r for r in v90.RIGHTS_REFERENCE_SAMPLE
               if r["source_id"] == "r-preseea-page"][0]
        self.assertIn("research_only", row["licence_or_terms"])
        self.assertFalse(row["aggregate_research_use"])

    def test_explicit_aggregate_record_would_clear(self):
        row = dict(v90.RIGHTS_REFERENCE_SAMPLE[0],
                   rights_ref="https://example.org/terms",
                   licence_or_terms="explicit_aggregate_research_allowed",
                   aggregate_research_use=True,
                   consent_basis="publisher_terms", expires_on="2027-12-23", revoked=False)
        audit = v90.rights_reference_audit([row])
        self.assertEqual(audit["cleared_for_inspection"], 1)


class BenchmarkOverlapTest(unittest.TestCase):
    def test_pack_not_ready(self):
        audit = v90.benchmark_overlap_audit()
        self.assertFalse(audit["ready_to_grade"])
        self.assertFalse(audit["pass_claimed"])
        self.assertEqual(audit["usable_in_production"], 0)
        self.assertEqual(audit["pure_holdout"], 2)


class ForecastRevisitTest(unittest.TestCase):
    FC = [{"id": "a", "sense_id":"a", "city":"Cuenca", "country":"EC", "due": "2027-01-21"},
          {"id": "b", "sense_id":"b", "city":"Mendoza", "country":"AR", "due": "2027-03-22"}]

    def test_due_without_fresh_evidence_not_judgeable(self):
        out = v90.forecast_revisits(self.FC, "2027-02-01")
        self.assertEqual((out["due"], out["upcoming"]), (1, 1))
        self.assertEqual(out["judgeable"], 0)
        self.assertEqual(out["correct_claimed"], 0)

    def test_due_with_fresh_families_judgeable(self):
        out = v90.forecast_revisits(self.FC, "2027-04-01", [{"sense_id":"a","city":"Cuenca","country":"EC","family_id":"fam-x","observed_on":"2027-02-01","independent":True,"unseen":True},{"sense_id":"b","city":"Mendoza","country":"AR","family_id":"fam-y","observed_on":"2027-03-01","independent":True,"unseen":True}])
        self.assertEqual(out["judgeable"], 2)


class MatchedComparisonTest(unittest.TestCase):
    BASE = dict(sense="s1", window="2026", register="informal",
                medium="press", audience="general")

    def test_unmatched_strata_refused(self):
        a = dict(self.BASE, place="EC/Cuenca", hits=5, exposure=100)
        b = dict(self.BASE, place="AR/Mendoza", hits=5, exposure=100,
                 register="formal")
        self.assertEqual(v90.matched_comparison([a, b])["status"],
                         "unmatched_strata")

    def test_thin_sample_wide_interval_no_claim(self):
        a = dict(self.BASE, place="EC/Cuenca", hits=1, exposure=10)
        b = dict(self.BASE, place="AR/Mendoza", hits=0, exposure=10)
        out = v90.matched_comparison([a, b])
        self.assertEqual(out["status"], "descriptive_only")
        self.assertTrue(out["intervals_overlap"])
        self.assertIsNone(out["locality_claim"])
        self.assertTrue(out["samples"][0]["thin_sample"])

    def test_wilson_bounds(self):
        iv = v90.wilson_interval(50, 100)
        self.assertLess(iv["low"], 0.5)
        self.assertGreater(iv["high"], 0.5)
        with self.assertRaises(ValueError):
            v90.wilson_interval(5, 0)


class UnattendedStatusTest(unittest.TestCase):
    def test_gaps_named(self):
        log = '{"run_id":"aaaaaaaa","trigger":"schedule","outcome":"success","chat_intervention":false,"replay_no_duplicates":true}' 
        out = v90.unattended_status(log)
        self.assertFalse(out["proof_complete"])
        self.assertIn("two_automatic_runs", out["missing"])
        self.assertIn("restart_recovery", out["missing"])
        self.assertIn("blocked_recovery", out["missing"])


if __name__ == "__main__":
    unittest.main()
