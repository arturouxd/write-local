"""v100 pipeline health gate + integration batch mechanism."""
import pathlib, sys, unittest
from datetime import datetime, timezone
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import pipeline_health as ph
import integration as integ

NOW = datetime(2026, 12, 23, tzinfo=timezone.utc)
GOOD_OBS = {"expression": "manso", "city": "Mendoza", "country": "Argentina",
            "creator_family": "Example Radio", "locator": "t=00:12:30",
            "date": "2026-12-20", "url": "https://example.org/ep1",
            "inspection_basis": "direct", "natural_use": True,
            "context": "possible_natural_use_needs_review",
            "rights_decision": {"status": "cleared_for_inspection", "revoked": False,
                "checked_by": "test", "consent_basis": "test only",
                "rights_ref": "https://example.org/rights", "aggregate_research_use": True,
                "checked_on": "2026-12-20", "expires_on": "2099-12-31"}}
GOOD_SRC = {"name": "Example Journal", "url": "https://example.org/feed",
            "city": "Mendoza", "country": "Argentina",
            "creator_family": "Example University", "licence": "CC BY 4.0",
            "rights_ref": "https://example.org/licence",
            "checked_on": "2026-12-23"}

class TestPipelineHealth(unittest.TestCase):
    def test_current_repo_red_earliest_upstream(self):
        result = ph.evaluate(ph.snapshot(now=NOW), NOW)
        self.assertEqual(result["level"], "RED")
        self.assertIsNotNone(result["earliest_red"])
        self.assertFalse(result["canary_ok"])

    def test_downstream_not_counted_after_red(self):
        result = ph.evaluate(ph.snapshot(now=NOW), NOW)
        stages = result["snapshot"]["stages"]
        red_idx = next(i for i, s in enumerate(stages) if s["status"] == "RED")
        for s in stages[red_idx + 1:]:
            self.assertFalse(s["counted_progress"])
            self.assertEqual(s["blocked_by_upstream"], stages[red_idx]["name"])

    def test_canary_pass_only_with_accepted_batch(self):
        ledger = {"batches": [{"date": "2026-12-23", "new_sources_accepted": 1,
                                "observations_integrated": 1,
                                "tier_or_dashboard_delta": 1, "duplicates": 0}]}
        self.assertTrue(ph.canary_from_ledger(ledger, NOW)["ok"])
        ledger["batches"][0]["duplicates"] = 1
        self.assertFalse(ph.canary_from_ledger(ledger, NOW)["ok"])

    def test_history_entry_shape(self):
        result = ph.evaluate(ph.snapshot(now=NOW), NOW)
        entry = ph.history_entry(result)
        self.assertEqual(entry["sources"], result["snapshot"]["headline"]["sources"])
        self.assertIn("stages", entry)

    def test_workflow_wires_health_and_summary(self):
        wf = (pathlib.Path(__file__).parent.parent / ".github/workflows/"
              "write-local-automation.yml").read_text()
        self.assertIn("test_v100", wf)
        engine = (pathlib.Path(__file__).parent / "engine.py").read_text()
        self.assertIn("pipeline_health", engine)
        self.assertIn("pipeline_health_history", engine)

class TestIntegration(unittest.TestCase):
    def test_good_observation_and_source_accepted(self):
        entry, obs, src = integ.run_batch(
            {"batch_id": "t1", "date": "2026-12-23", "observations": [GOOD_OBS],
             "sources": [GOOD_SRC], "tier_or_dashboard_delta": 1})
        self.assertEqual(entry["observations_integrated"], 1)
        self.assertEqual(entry["new_sources_accepted"], 1)
        self.assertEqual(entry["tier_or_dashboard_delta"], 1)
        self.assertFalse(entry["production_use"])

    def test_mention_undated_uncleared_rejected(self):
        bad = {**GOOD_OBS, "context": "mention", "natural_use": False}
        entry, _, _ = integ.run_batch({"observations": [bad]})
        self.assertEqual(entry["observations_integrated"], 0)
        bad2 = {k: v for k, v in GOOD_OBS.items() if k != "date"}
        entry, _, _ = integ.run_batch({"observations": [bad2]})
        self.assertEqual(entry["observations_integrated"], 0)
        bad3 = {**GOOD_OBS, "rights_decision": {"status": "pending"}}
        entry, _, _ = integ.run_batch({"observations": [bad3]})
        self.assertEqual(entry["observations_integrated"], 0)

    def test_duplicate_rejected_and_delta_zero_without_acceptance(self):
        entry, _, _ = integ.run_batch(
            {"observations": [GOOD_OBS, GOOD_OBS], "tier_or_dashboard_delta": 5})
        self.assertEqual(entry["observations_integrated"], 1)
        self.assertEqual(entry["duplicates"], 1)
        entry, _, _ = integ.run_batch(
            {"observations": [{**GOOD_OBS, "natural_use": False}],
             "tier_or_dashboard_delta": 5})
        self.assertEqual(entry["tier_or_dashboard_delta"], 0)

    def test_blind_and_ai_rejected(self):
        for patch in ({"blind_reserved": True}, {"ai_generated": True}):
            entry, _, _ = integ.run_batch({"observations": [{**GOOD_OBS, **patch}]})
            self.assertEqual(entry["observations_integrated"], 0)

if __name__ == "__main__":
    unittest.main()
