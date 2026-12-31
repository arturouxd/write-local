import json, unittest
from youtube_pilot import classify, run_pilot, check_trainability

def fake_fetch_factory(permitted_map, license_map=None):
    calls = []
    def fetch(url, timeout=30):
        calls.append(url)
        if "videoTrainability" in url:
            vid = url.split("id=")[-1]
            return json.dumps({"videoId": vid, "permitted": permitted_map.get(vid, ["None"])})
        if "/videos?" in url:
            ids = url.split("id=")[-1].split("&")[0].split("%2C")
            return json.dumps({"items": [
                {"id": i, "status": {"license": (license_map or {}).get(i, "youtube"),
                                     "privacyStatus": "public"},
                 "contentDetails": {"duration": "PT10M"}} for i in ids]})
        # search: one video per city query
        vid = "cuenca1" if "Cuenca" in url or "EC" in url else "mendoza1"
        return json.dumps({"items": [{"id": {"videoId": vid},
            "snippet": {"title": "Entrevista", "channelId": "c1",
                        "channelTitle": "Canal", "publishedAt": "2026-01-01T00:00:00Z"}}]})
    fetch.calls = calls
    return fetch

class TestClassify(unittest.TestCase):
    def test_all(self): self.assertEqual(classify(["All"], "youtube"), "TRAINABLE_ALL_PENDING_DELIVERY")
    def test_cc(self): self.assertEqual(classify(["None"], "creativeCommon"), "CC_PENDING_DELIVERY")
    def test_named(self): self.assertEqual(classify(["Meta"], "youtube"), "NAMED_COMPANIES_ONLY")
    def test_none(self): self.assertEqual(classify(["None"], "youtube"), "NONE")
    def test_unknown(self): self.assertEqual(classify([], None), "UNKNOWN")

class TestPilot(unittest.TestCase):
    def test_no_key_zero_search(self):
        fetch = fake_fetch_factory({})
        st = run_pilot({}, env={}, fetch_fn=fetch, today="2026-12-31")
        self.assertEqual(st["searched"], 0)
        self.assertEqual(fetch.calls, [])
        self.assertIn("missing_credential:YOUTUBE_API_KEY", st["errors"])

    def test_cycle_registers_and_never_eligible(self):
        fetch = fake_fetch_factory({"cuenca1": ["All"], "mendoza1": ["None"]},
                                   {"mendoza1": "creativeCommon"})
        state = {}
        st = run_pilot(state, env={"YOUTUBE_API_KEY": "k"}, fetch_fn=fetch, today="2026-12-31")
        self.assertEqual(st["searched"], 10)
        self.assertEqual(st["new_candidates"], 2)
        self.assertEqual(st["trainable_all"], 1)
        self.assertEqual(st["cc"], 1)
        self.assertEqual(st["pending_delivery"], 2)
        self.assertEqual(st["learning_eligible"], 0)
        for rec in state["youtube_rights_registry"].values():
            self.assertFalse(rec["learning_eligible"])
        # replay: no duplicates
        st2 = run_pilot(state, env={"YOUTUBE_API_KEY": "k"}, fetch_fn=fetch, today="2026-12-31")
        self.assertEqual(st2["new_candidates"], 0)
        self.assertEqual(len(state["youtube_rights_registry"]), 2)

    def test_withdrawal_downgrade_on_recheck(self):
        state = {"youtube_rights_registry": {"v1": {
            "video_id": "v1", "license": "youtube", "permitted": ["All"],
            "rights_status": "TRAINABLE_ALL_PENDING_DELIVERY",
            "checked_on": "2026-12-20", "learning_eligible": False}}}
        fetch = fake_fetch_factory({"v1": ["None"]})
        st = run_pilot(state, env={}, fetch_fn=fetch, today="2026-12-31")
        self.assertEqual(st["rechecked"], 1)
        self.assertEqual(st["downgraded"], 1)
        self.assertEqual(state["youtube_rights_registry"]["v1"]["rights_status"], "NONE")

    def test_quota_guard(self):
        state = {"youtube_quota": {"date": "2026-12-31", "units": 7950}}
        fetch = fake_fetch_factory({})
        st = run_pilot(state, env={"YOUTUBE_API_KEY": "k"}, fetch_fn=fetch, today="2026-12-31")
        self.assertEqual(st["searched"], 0)
        self.assertIn("youtube_daily_quota_guard", st["errors"])

    def test_trainability_no_key_in_url(self):
        fetch = fake_fetch_factory({"x": ["All"]})
        self.assertEqual(check_trainability("x", fetch), ["All"])
        self.assertNotIn("key=", fetch.calls[0])

if __name__ == "__main__":
    unittest.main()
