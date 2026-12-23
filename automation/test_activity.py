import os, sys, unittest, tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
from activity import activity, record

class ActivityTest(unittest.TestCase):
    def test_status(self):
        for result, expected in [
            ('restricted:rights_not_aggregate_only','blocked'),
            ('feed_items_3_scanned_3_staged_0','processed_no_new_observations'),
            ('sitemap_urls_5_scanned_5_sub_0/0_queued_unscanned_0_staged_0','urls_only'),
            ('done_hits_0','processed_no_new_observations'),
            ('blocked_retry_24h','blocked')]:
            report=activity([dict(target="x",result=result)],1,1)
            self.assertEqual(report["status"], expected)
            self.assertIsNone(report["cost_usd"])

    def test_plan_only(self):
        self.assertEqual(activity([dict(target="discovery_plan",result="staged_24_expressions")],0,0)["status"], "no_processing_recorded")

    def test_summary(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"summary"
            with patch.dict(os.environ, GITHUB_STEP_SUMMARY=str(path), GITHUB_EVENT_NAME="schedule"):
                run=dict(log=[dict(target="x",result="done_hits_2")])
                record(run, 4, 6)
                self.assertTrue(run["scheduled"])
                self.assertNotIn("success",run)
                self.assertEqual(run["activity"]["new_observations"],2)
                self.assertIn("observations_staged",path.read_text())
