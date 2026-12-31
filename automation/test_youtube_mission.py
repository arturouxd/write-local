import json, unittest
from youtube_pilot import run_pilot, dashboard, PERMISSION_5
from owner_submissions import ingest, validate
from test_youtube_pilot import fake_fetch_factory

ENV = {"YOUTUBE_API_KEY": "k", "_force": "1"}
GOOD = {"owner_name": "Creadora", "owner_contact_ref": "c1",
        "source_ref": "own-recording-1", "city": "Cuenca",
        "country": "Ecuador",
        "consent": {"commercial_linguistic_use": True,
                    "speakers_consented": True, "scope": "commercial_linguistic_use",
                    "granted_on": "2026-12-31", "expires_on": None},
        "transcript_text": "A: ¿Qué tal?\nB: Todo bien, ñaño."}

class Mission(unittest.TestCase):
    def test_10_searches_quota_safe(self):
        st = {}
        fetch = fake_fetch_factory({})
        s = run_pilot(st, env=ENV, fetch_fn=fetch, today="2026-12-31")
        self.assertEqual(s["searched"], 10)
        self.assertLessEqual(s["quota_units"], 1010)
        self.assertEqual(st["youtube_quota"]["pilot_units"], s["quota_units"])

    def test_six_hour_gate(self):
        st = {"youtube_ops": {"next_search_after": "2027-01-01T00:00:00+00:00",
                              "_now": "2026-12-31T12:00:00+00:00"}}
        s = run_pilot(st, env={"YOUTUBE_API_KEY": "k"},
                      fetch_fn=fake_fetch_factory({}), today="2026-12-31")
        self.assertEqual(s["searched"], 0)
        self.assertEqual(s["skipped_reason"], "six_hour_batch_gate")

    def test_dashboard_real_counters(self):
        d = dashboard({})
        self.assertEqual(d["candidates_discovered"], 0)
        self.assertEqual(d["learning_eligible"], 0)
        self.assertIn("blocker", d)

    def test_permission_5_never_fully_from_trainability(self):
        self.assertNotIn("fully_authorized", PERMISSION_5.values())

    def test_owner_ingest_and_replay_no_dup(self):
        st = {}
        s1 = ingest(st, [GOOD], "2026-12-31", private=True)
        n = len(st["observations"])
        s2 = ingest(st, [GOOD], "2026-12-31", private=True)
        self.assertEqual(s1["processed"], 1)
        self.assertEqual(len(st["observations"]), n)
        self.assertFalse(st["observations"][0]["production_ready"])

    def test_owner_rejects_no_consent_withdrawn_wrong_city(self):
        bad = dict(GOOD, city="Cuenca", country="Spain")
        self.assertIn("city_country_not_pilot", validate(bad, "2026-12-31"))
        bad2 = dict(GOOD, withdrawn_on="2026-12-31")
        self.assertIn("withdrawn", validate(bad2, "2026-12-31"))
        bad3 = json.loads(json.dumps(GOOD))
        bad3["consent"]["commercial_linguistic_use"] = False
        self.assertIn("no_commercial_consent", validate(bad3, "2026-12-31"))

if __name__ == "__main__":
    unittest.main()
