"""Minga Dec 31 2026 audit B01-B10 regression tests."""
import json, os, pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parent))
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import integration as integ
import pipeline_health as ph
import route_yield
import server

ROOT = pathlib.Path(__file__).parent.parent
GOOD_OBS = {"expression": "manso", "city": "Mendoza", "country": "Argentina",
            "creator_family": "Example Radio", "locator": "t=00:12:30",
            "date": "2026-12-20", "url": "https://example.org/ep1",
            "inspection_basis": "direct", "natural_use": True,
            "context": "possible_natural_use_needs_review",
            "rights_decision": {"status": "cleared_for_inspection", "revoked": False,
                "checked_by": "test", "consent_basis": "test only",
                "rights_ref": "https://example.org/rights",
                "aggregate_research_use": True,
                "checked_on": "2026-12-20", "expires_on": "2099-12-31"}}
GOOD_SRC = {"name": "Example Journal", "url": "https://example.org/feed",
            "city": "Mendoza", "country": "Argentina",
            "creator_family": "Example University", "licence": "CC BY 4.0",
            "rights_ref": "https://example.org/licence",
            "checked_on": "2026-12-23"}

class TestAudit(unittest.TestCase):
    def test_b01_b04_no_unqualified_in_prompt_count_honest(self):
        included, total = server._qualified_local_forms("EC", "Cuenca")
        self.assertEqual(included, [])  # usable 0, benchmark not passed
        self.assertEqual(total, 438)
        src = (ROOT / "server.py").read_text()
        self.assertNotIn("json.dumps(forms,", src)
        self.assertIn('"local_forms_considered": len(forms_included)', src)

    def test_b02_invalid_url_date_geography_rights_rejected(self):
        for patch in ({"url": "not a url"}, {"url": "ftp://x"},
                      {"date": "2026-13-40"}, {"date": "20/12/2026"},
                      {"city": "Cuenca", "country": "Spain"},
                      {"city": "unknown"}, {"country": "Nowhere"}):
            ok, _ = integ.validate_observation({**GOOD_OBS, **patch})
            self.assertFalse(ok, patch)
        for patch in ({"url": "notaurl"}, {"licence": "unverified"},
                      {"licence": "unknown"}, {"checked_on": "bad"},
                      {"checked_on": "2099-01-01"},
                      {"rights_ref": "http://example.org/licence"},
                      {"city": "Cuenca", "country": "Spain"}):
            ok, _ = integ.validate_source({**GOOD_SRC, **patch})
            self.assertFalse(ok, patch)
        self.assertTrue(integ.validate_observation(GOOD_OBS)[0])
        self.assertTrue(integ.validate_source(GOOD_SRC)[0])

    def test_b03_meaning_guard_fails_swaps(self):
        self.assertFalse(server._meaning_guard(
            "Open on Saturday.", "Abrimos el domingo.")["ok"])
        self.assertFalse(server._meaning_guard(
            "Pay 10, then 20.", "Paga 20, luego 10.")["ok"])
        self.assertFalse(server._meaning_guard(
            "Do not pay on Saturday; pay on Sunday.",
            "Paga el sabado, no el domingo.")["ok"])
        self.assertTrue(server._meaning_guard(
            "Open on Saturday, pay 10.", "Abrimos el sábado, paga 10.")["ok"])

    def test_b05_b06_weekly_status_and_real_timestamps(self):
        state = {"observations": [], "runs": [{"at": "2026-12-31T10:00:00+00:00"}],
                 "evidence_loop": {"weekly_delta": {"status": "weekly_delta",
                                     "to": "2026-12-31T10:00:00+00:00"},
                                   "discovery": {"at": "2026-12-31T10:00:00+00:00",
                                                 "stats": [], "accepted": 0}}}
        snap = ph.snapshot(state=state)
        weekly = [s for s in snap["stages"] if s["name"].startswith("12")][0]
        self.assertEqual(weekly["output"], 1)
        self.assertEqual(weekly["last_movement"], "2026-12-31T10:00:00+00:00")
        for s in snap["stages"]:
            if s["name"].startswith("8 "):
                continue  # ledger batch date is a real timestamp
            self.assertNotIn(s["last_movement"], ("2026-12-21", "2026-12-23"))

    def test_b07_delta_measured_not_caller_supplied(self):
        entry, _, _ = integ.run_batch(
            {"observations": [GOOD_OBS], "tier_or_dashboard_delta": 99})
        self.assertEqual(entry["tier_or_dashboard_delta"], 1)

    def test_b08_more_cron_slots(self):
        wf = (ROOT / ".github/workflows/write-local-automation.yml").read_text()
        self.assertGreaterEqual(wf.count("- cron:"), 4)

    def test_b09_zero_yield_route_backs_off(self):
        state = {"route_scores": {"gdelt_doc": {"cycles": 40, "accepted": 0,
                                                "score": 0.0, "zero_streak": 40}}}
        self.assertEqual(route_yield.allocate(state, cycle=3)["gdelt_doc"], 0)
        self.assertEqual(route_yield.allocate(state, cycle=10)["gdelt_doc"], 1)

    def test_b10_title_not_prototype(self):
        for f in ("index.html", "preview.html"):
            self.assertNotIn("design prototype</title>",
                             (ROOT / f).read_text()[:500])

if __name__ == "__main__":
    unittest.main()
