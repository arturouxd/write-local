import unittest

from v93 import (autonomy_demonstration, language_change_audit,
                 strategy_trial_guard)


def sample(period, hits, exposure=200, families=(), city="Cuenca",
           country="EC", medium="radio", **extra):
    row = {"sense_id": "s1", "city": city, "country": country,
           "period": period, "medium": medium, "register": "informal",
           "audience": "local", "exposure": exposure, "hits": hits,
           "families": list(families)}
    row.update(extra)
    return row


class LanguageChangeTest(unittest.TestCase):
    def test_emerging_on_matched_strata(self):
        out = language_change_audit([
            sample("before", 0),
            sample("after", 60, families=["a", "b", "c", "d"])])
        self.assertEqual(out["rows"][0]["signals"], ["emerging_candidate"])
        self.assertFalse(out["production_use"])

    def test_source_mix_shift_is_inconclusive(self):
        out = language_change_audit([
            sample("before", 0, medium="radio"),
            sample("after", 60, medium="social",
                   families=["a", "b", "c", "d"])])
        self.assertEqual(out["rows"][0]["status"],
                         "inconclusive_source_mix")
        self.assertEqual(out["rows"][0]["signals"], [])

    def test_thin_matched_exposure_insufficient(self):
        out = language_change_audit([
            sample("before", 0, exposure=20),
            sample("after", 10, exposure=20, families=["a", "b", "c"])])
        self.assertEqual(out["rows"][0]["status"],
                         "insufficient_matched_exposure")

    def test_declining_and_meaning_shift(self):
        out = language_change_audit([
            sample("before", 60, families=["a", "b", "c", "d"],
                   meanings={"old": ["a", "b"]}),
            sample("after", 0, meanings={})])
        self.assertIn("declining_candidate", out["rows"][0]["signals"])
        out = language_change_audit([
            sample("before", 40, families=["a", "b", "c"],
                   meanings={"old": ["a", "b"]},
                   sensitivity={"neutral": ["a", "b"]}),
            sample("after", 40, families=["d", "e", "f"],
                   meanings={"new": ["d", "e"]},
                   sensitivity={"risky": ["d", "e"]})])
        signals = out["rows"][0]["signals"]
        self.assertIn("meaning_shift_candidate", signals)
        self.assertIn("sensitivity_shift_candidate", signals)

    def test_migration_is_candidate_pairing_only(self):
        out = language_change_audit([
            sample("before", 0),
            sample("after", 60, families=["a", "b", "c", "d"]),
            sample("before", 60, city="Quito",
                   families=["a", "b", "c", "d"]),
            sample("after", 0, city="Quito")])
        self.assertEqual(len(out["migrations"]), 1)
        self.assertEqual(out["migrations"][0]["status"],
                         "migration_candidate_only")

    def test_invalid_samples_counted_not_used(self):
        out = language_change_audit([sample("before", 5, exposure=2),
                                     {"sense_id": "x"}])
        self.assertEqual(out["invalid_samples"], 2)
        self.assertEqual(out["rows"], [])


def snap(as_of, **over):
    base = {"as_of": as_of, "decisions": ["d1"], "discoveries": [],
            "errors": ["e1"], "gaps": ["g1", "g2"], "cost_usd": 0}
    base.update(over)
    return base


LEDGER = [{"run_id": "r1", "at":"2026-01-01T10:00:00Z", "scheduled": True, "success": True},
          {"run_id": "r2", "at":"2026-02-01T10:00:00Z", "scheduled": True, "success": True}]


class AutonomyRecordTest(unittest.TestCase):
    def test_simulation_never_counts_as_real(self):
        out = autonomy_demonstration(
            snap("2026-01-01"), snap("2026-07-01", discoveries=["n1"]),
            LEDGER, "simulated")
        self.assertEqual(out["status"], "simulation_only_not_real_operation")
        self.assertEqual(out["diff"]["discoveries"]["new"], ["n1"])

    def test_first_day_record(self):
        out = autonomy_demonstration(snap("2026-01-01"), snap("2026-01-01"), LEDGER, "real")
        self.assertEqual(out["status"], "auditable_record_ready_claim_still_gated")
        self.assertEqual(out["distinct_scheduled_successful_runs"], 1)
        self.assertFalse(out["production_use"])

    def test_outside_period_or_missing_clock(self):
        for at in (None, "2025-01-01T10:00:00Z", "2027-01-01T10:00:00Z", "2026-01-01"):
            out = autonomy_demonstration(snap("2026-01-01"), snap("2026-07-01"),
                                         [dict(r, at=at) for r in LEDGER], "real")
            self.assertEqual(out["status"], "incomplete_record")

    def test_real_record_ready_but_claim_gated(self):
        out = autonomy_demonstration(
            snap("2026-01-01"),
            snap("2026-07-15", cost_usd=12, gaps=["g1"]), LEDGER, "real")
        self.assertEqual(out["status"],
                         "auditable_record_ready_claim_still_gated")
        self.assertEqual(out["diff"]["cost_usd"]["delta"], 12)
        self.assertNotEqual(out["before_sha256"], out["after_sha256"])
        self.assertFalse(out["production_use"])

    def test_incomplete_record_named(self):
        out = autonomy_demonstration(snap("2026-01-01", cost_usd=None),
                                     snap("2026-07-15"), [], "real")
        self.assertEqual(out["status"], "incomplete_record")
        self.assertIn("before.cost_usd", out["missing"])


def arm(**over):
    base = {"cohort": "cuenca-mendoza-1", "independent_grade": True,
            "budget": 100, "eligible": 100, "correct": 60,
            "false_claims": 2, "coverage": 70}
    base.update(over)
    return base


class StrategyGuardTest(unittest.TestCase):
    def test_gain_is_candidate_never_auto_activate(self):
        out = strategy_trial_guard(arm(), arm(correct=75, coverage=80))
        self.assertEqual(out["status"], "candidate_for_review")
        self.assertFalse(out["activate"])

    def test_quality_or_coverage_loss_rolls_back(self):
        self.assertEqual(strategy_trial_guard(
            arm(), arm(correct=50))["status"], "rollback_keep_current")
        self.assertEqual(strategy_trial_guard(
            arm(), arm(coverage=60))["status"], "rollback_keep_current")
        self.assertEqual(strategy_trial_guard(
            arm(), arm(false_claims=9))["status"], "rollback_keep_current")

    def test_unmatched_cost_and_thin_sample_refused(self):
        self.assertEqual(strategy_trial_guard(
            arm(), arm(budget=200))["status"], "unmatched_cost_or_cohort")
        self.assertEqual(strategy_trial_guard(
            arm(eligible=10, correct=6, coverage=7, false_claims=0),
            arm(eligible=10, correct=9, coverage=9, false_claims=0)
        )["status"], "inconclusive_thin_sample")

    def test_margin_allows_small_dip_without_rollback(self):
        out = strategy_trial_guard(arm(), arm(correct=58, coverage=85),
                                   quality_margin=0.05)
        self.assertEqual(out["status"], "candidate_for_review")


if __name__ == "__main__":
    unittest.main()
