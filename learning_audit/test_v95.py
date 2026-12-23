import unittest
from v95 import (assess_claim_dimensions, classify_use_mode,
                 score_errors)

BASE = {"country": "EC", "city": "Cuenca", "family": "fam-a",
        "locator": "t=00:01:00", "date": "2026-12-01"}


class UseModeTest(unittest.TestCase):
    def test_spontaneous_natural_qualifies(self):
        r = classify_use_mode({**BASE, "mode": "spontaneous",
                               "natural_use": True})
        self.assertEqual(r["status"], "real_use")
        self.assertTrue(r["qualifying"])

    def test_explanation_never_real_use(self):
        for mode in ("teaching", "explanation", "quotation", "fiction",
                     "advertising", "name", "lyrics"):
            r = classify_use_mode({**BASE, "mode": mode,
                                   "natural_use": True})
            self.assertFalse(r["qualifying"], mode)
            self.assertTrue(r["status"].startswith("supporting_only"))

    def test_spontaneous_unconfirmed_supporting(self):
        r = classify_use_mode({**BASE, "mode": "spontaneous"})
        self.assertFalse(r["qualifying"])

    def test_ai_blocked(self):
        self.assertEqual(classify_use_mode(
            {**BASE, "mode": "ai_output"})["status"], "blocked_ai_output")
        self.assertEqual(classify_use_mode(
            {**BASE, "mode": "spontaneous", "natural_use": True,
             "ai_generated": True})["status"], "blocked_ai_output")

    def test_counterevidence_preserved_opposing(self):
        r = classify_use_mode({**BASE, "mode": "counterevidence"})
        self.assertEqual(r["status"], "opposing_evidence")
        self.assertFalse(r["qualifying"])

    def test_incomplete_and_unknown(self):
        self.assertEqual(classify_use_mode(
            {"mode": "spontaneous", "natural_use": True})["status"],
            "incomplete")
        self.assertEqual(classify_use_mode(
            {**BASE, "mode": "??"})["status"], "unknown_mode")


def full_dims():
    return {d: {"value": "x", "locator": "src#1"} for d in (
        "meaning", "naturalness", "frequency", "currency", "scope",
        "appropriateness", "independence", "contradiction")}


class ClaimTest(unittest.TestCase):
    def test_all_evidenced_still_gated(self):
        r = assess_claim_dimensions({"dimensions": full_dims()})
        self.assertEqual(r["decision"],
                         "all_dimensions_evidenced_still_gated")
        self.assertFalse(r["production_use"])

    def test_missing_dimension_abstains(self):
        dims = full_dims()
        del dims["appropriateness"]
        r = assess_claim_dimensions({"dimensions": dims})
        self.assertEqual(r["decision"], "abstain_insufficient_dimensions")
        self.assertIn("appropriateness", r["unknown"])

    def test_value_without_locator_unknown(self):
        dims = full_dims()
        dims["frequency"] = {"value": "common"}
        r = assess_claim_dimensions({"dimensions": dims})
        self.assertIn("frequency", r["unknown"])

    def test_contradiction_abstains(self):
        dims = full_dims()
        dims["meaning"] = {"value": "x", "locator": "a",
                           "opposing_locator": "b"}
        r = assess_claim_dimensions({"dimensions": dims})
        self.assertEqual(r["decision"], "abstain_contradicted")


class ScoreTest(unittest.TestCase):
    def test_separate_counts_fixed_denominator(self):
        r = score_errors([
            {"expected": "abstain", "predicted": "abstain"},
            {"expected": "claim", "predicted": "claim"},
            {"expected": "abstain", "predicted": "claim"},
            {"expected": "claim", "predicted": "abstain",
             "error_kind": "threshold"},
            {"expected": "claim", "predicted": "abstain",
             "error_kind": "extraction"},
        ])
        self.assertEqual(r["denominator"], 5)
        self.assertEqual(r["correct_abstentions"], 1)
        self.assertEqual(r["error_counts"]["false_claim"], 1)
        self.assertEqual(r["error_counts"]["threshold"], 1)
        self.assertEqual(r["error_counts"]["extraction"], 1)
        self.assertIsNone(r["blended_accuracy"])

    def test_zero_denominator_rates_null(self):
        r = score_errors([])
        self.assertEqual(r["denominator"], 0)
        self.assertTrue(all(v is None for v in r["error_rates"].values()))

    def test_invalid_cases_skipped(self):
        r = score_errors([{"expected": "x", "predicted": "claim"}, None])
        self.assertEqual(r["denominator"], 0)


if __name__ == "__main__":
    unittest.main()
