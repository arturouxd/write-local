import unittest
from v96 import (compare_threshold_rules, freeze_benchmark_manifest,
                 freeze_prediction, prediction_revisit, verify_prediction)

RULES = [{"name": "3-strand", "min_strands": 3, "min_types": 1},
         {"name": "5-strand", "min_strands": 5, "min_types": 2,
          "require_dated_natural": True}]
CRITERIA = {"min_cases": 4, "max_false_claim_rate": 0.25}


def case(expected, strands, **kw):
    return {"split": "blind_holdout", "expected": expected,
            "strands": strands, "source_types": 2,
            "dated_natural": True, "rights_cleared": True, **kw}


class ThresholdTest(unittest.TestCase):
    def test_compared_no_auto_activate(self):
        r = compare_threshold_rules(
            [case("claim", 5), case("claim", 3), case("abstain", 1),
             case("abstain", 5, conflict=True)], RULES, CRITERIA)
        self.assertEqual(r["status"], "compared_still_provisional")
        self.assertEqual(r["winner"], "3-strand")
        self.assertFalse(r["auto_activate"])

    def test_unprotected_not_evaluable(self):
        cases = [case("claim", 5)] * 3 + [
            {**case("claim", 5), "split": "train"}]
        r = compare_threshold_rules(cases, RULES, CRITERIA)
        self.assertEqual(r["status"], "not_evaluable_thin_or_unprotected")
        self.assertIsNone(r["winner"])

    def test_criteria_must_predeclare(self):
        r = compare_threshold_rules([case("claim", 5)] * 4, RULES, {})
        self.assertEqual(r["status"], "criteria_not_predeclared")

    def test_false_claim_ceiling_excludes(self):
        r = compare_threshold_rules(
            [case("abstain", 5), case("abstain", 5), case("claim", 5),
             case("abstain", 1)], RULES,
            {"min_cases": 4, "max_false_claim_rate": 0})
        self.assertIsNone(r["winner"])


def spec(cuenca=2, mendoza=2, **kw):
    return {"cities": {
                "EC/Cuenca": {"min_families": 2,
                              "holdout_families": ["c%d" % i
                                                   for i in range(cuenca)]},
                "AR/Mendoza": {"min_families": 2,
                               "holdout_families": ["m%d" % i
                                                    for i in range(mendoza)]}},
            "train_families": ["t1"], "slices": ["city", "register"],
            "grading_rules": {"blind": True},
            "pass_criteria": {"max_false_claim_rate": 0.1}, **kw}


class FreezeTest(unittest.TestCase):
    def test_ready_only_full_quota(self):
        r = freeze_benchmark_manifest(spec())
        self.assertEqual(r["status"], "frozen_ready_to_grade")
        self.assertFalse(r["passed"])

    def test_quota_unmet_not_ready(self):
        r = freeze_benchmark_manifest(spec(cuenca=1))
        self.assertEqual(r["status"], "frozen_not_ready")
        self.assertIn("EC/Cuenca:quota_unmet", r["problems"])

    def test_train_overlap_rejected(self):
        r = freeze_benchmark_manifest(spec(train_families=["c0"]))
        self.assertIn("EC/Cuenca:train_overlap", r["problems"])

    def test_hash_changes_with_criteria(self):
        a = freeze_benchmark_manifest(spec())
        b = freeze_benchmark_manifest(
            spec(pass_criteria={"max_false_claim_rate": 0.2}))
        self.assertNotEqual(a["manifest_hash"], b["manifest_hash"])


PRED = {"sense_id": "s1", "country": "EC", "city": "Cuenca",
        "prediction": "abstain", "frozen_on": "2026-12-23",
        "rule_version": "v96", "seen_families": ["old"]}


class PredictionTest(unittest.TestCase):
    def test_freeze_windows_and_verify(self):
        r = freeze_prediction(PRED)
        self.assertEqual(r["revisit_on"]["30"], "2027-01-22")
        self.assertEqual(r["revisit_on"]["90"], "2027-03-23")
        self.assertTrue(verify_prediction(PRED, r["prediction_hash"]))
        self.assertFalse(verify_prediction(
            {**PRED, "prediction": "claim"}, r["prediction_hash"]))

    def test_not_due(self):
        r = prediction_revisit(PRED, "2027-01-10", [])
        self.assertEqual(r["status"], "not_due")

    def test_due_needs_fresh_unseen(self):
        evidence = [{"sense_id": "s1", "country": "EC", "city": "Cuenca",
                     "family": "old", "date": "2027-01-25",
                     "rights_cleared": True, "natural_use": True}]
        r = prediction_revisit(PRED, "2027-01-25", evidence)
        self.assertEqual(r["status"], "due_unjudgeable")
        evidence[0]["family"] = "new"
        r = prediction_revisit(PRED, "2027-01-25", evidence)
        self.assertEqual(r["status"], "judgeable")
        self.assertEqual(r["fresh_families"], ["new"])

    def test_wrong_city_never_judges(self):
        evidence = [{"sense_id": "s1", "country": "EC", "city": "Quito",
                     "family": "new", "date": "2027-01-25",
                     "rights_cleared": True, "natural_use": True}]
        r = prediction_revisit(PRED, "2027-01-25", evidence)
        self.assertEqual(r["status"], "due_unjudgeable")


if __name__ == "__main__":
    unittest.main()
