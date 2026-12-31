"""v99 momentum schedule: hourly cron + push trigger, no loops.

Why v98 had no Actions run: the workflow only triggered on schedule
(6-hourly) and manual dispatch; pushes to main never started it.
v99 adds a paths-filtered push trigger on main and a temporary hourly
cron (Arturo 2026-12-23, revert to 6-hourly when he says proof is
enough). Safety: automation-state is not main so state commits cannot
retrigger; concurrency prevents overlap; rights gate means uncleared
routes make zero requests however often the cycle runs.
"""
import pathlib
import unittest

WF = pathlib.Path(__file__).resolve().parent.parent / ".github" / "workflows" / "write-local-automation.yml"


class TestV99MomentumSchedule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = WF.read_text()

    def test_hourly_cron_temporary_labelled(self):
        # v102: two cron entries (:07/:37) + engine min-interval guard,
        # because GitHub dropped most single hourly slots.
        cron_lines = [l.strip() for l in self.text.splitlines()
                      if l.strip().startswith("- cron:")]
        self.assertEqual(cron_lines, ['- cron: "7 * * * *"', '- cron: "22 * * * *"',
                                      '- cron: "37 * * * *"', '- cron: "52 * * * *"'])
        self.assertIn("TEMPORARY momentum schedule", self.text)
        self.assertIn("revert", self.text.lower())

    def test_push_trigger_main_paths_only(self):
        self.assertIn("push:", self.text)
        self.assertIn("branches: [main]", self.text)
        for path in ('"automation/**"', '"learning_audit/**"',
                     '".github/workflows/write-local-automation.yml"'):
            self.assertIn(path, self.text)

    def test_state_branch_cannot_retrigger(self):
        # push trigger is main-only; automation-state commits never match.
        push_block = self.text.split("push:")[1].split("workflow_dispatch")[0]
        self.assertNotIn("automation-state", push_block.split("paths:")[0])

    def test_manual_dispatch_kept(self):
        self.assertIn("workflow_dispatch:", self.text)

    def test_concurrency_no_overlap_no_cancel(self):
        self.assertIn("group: write-local-automation", self.text)
        self.assertIn("cancel-in-progress: false", self.text)

    def test_permissions_contents_write_only(self):
        self.assertIn("permissions:\n  contents: write", self.text)

    def test_cycle_and_persist_steps_present(self):
        self.assertIn("python3 automation/engine.py --max-targets 4", self.text)
        self.assertIn("git push origin automation-state", self.text)
        self.assertIn("test_v99", self.text)


if __name__ == "__main__":
    unittest.main()
