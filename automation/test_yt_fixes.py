#!/usr/bin/env python3
"""YT01-YT08 + retention regression tests (Minga bug hunt 2026-12-31)."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(__file__))
import owner_submissions as own, youtube_pilot as yt

TODAY = "2026-12-31"
def entry(**kw):
    e = {"owner_name": "Ana", "owner_contact_ref": "ana@x",
         "city": "Cuenca", "country": "Ecuador", "source_ref": "own-1",
         "transcript_text": "hola ñaño\nqué más ve",
         "consent": {"commercial_linguistic_use": True,
                     "speakers_consented": True,
                     "scope": "commercial_linguistic_use",
                     "granted_on": "2026-12-01", "expires_on": None}}
    e.update(kw); return e

class YT01Privacy(unittest.TestCase):
    def test_public_manifest_sensitive_rejected(self):
        st = {}
        r = own.ingest(st, [entry()], TODAY, private=False)
        self.assertEqual(r["processed"], 0)
        self.assertIn("sensitive_in_public_repo", r["errors"])
        self.assertEqual(st.get("observations", []), [])
    def test_private_no_raw_context_in_state(self):
        st = {}
        r = own.ingest(st, [entry()], TODAY, private=True)
        self.assertEqual(r["processed"], 1)
        blob = json.dumps(st)
        self.assertNotIn("ñaño", blob); self.assertNotIn("ana@x", blob)
        self.assertIn("context_sha256", blob)

class YT02Withdrawal(unittest.TestCase):
    def test_withdrawal_downgrades_staged(self):
        st = {}; own.ingest(st, [entry()], TODAY, private=True)
        self.assertTrue(all(o["rights_status"] == "fully_authorized"
                            for o in st["observations"]))
        r = own.ingest(st, [entry(withdrawn_on="2026-12-31")], TODAY,
                       private=True)
        self.assertEqual(r["observations_downgraded"], 2)
        self.assertTrue(all(o["rights_status"] == "withdrawn" and
                            not o["production_ready"] and o["research_only"]
                            for o in st["observations"]))

class YT04Consent(unittest.TestCase):
    def test_scope_and_future_date(self):
        e = entry(); e["consent"]["scope"] = ""
        self.assertIn("missing_consent_scope",
                      own.validate(e, TODAY, private=True))
        e = entry(); e["consent"]["granted_on"] = "2027-06-01"
        self.assertIn("granted_on_in_future",
                      own.validate(e, TODAY, private=True))
        e = entry(); e["consent"]["expires_on"] = "2026-01-01"
        self.assertIn("expires_before_granted",
                      own.validate(e, TODAY, private=True))

def fail_fetch(url): raise OSError("down")
def ok_fetch(url):
    if "videoTrainability" in url: return json.dumps({"permitted": ["None"]})
    if "/search" in url:
        return json.dumps({"items": [{"id": {"videoId": "v1"},
            "snippet": {"title": "t", "channelId": "c1"}}],
            "nextPageToken": "TOK2"})
    return json.dumps({"items": [{"id": "v1", "status":
        {"license": "youtube", "privacyStatus": "public"}}]})

class YT03Failure(unittest.TestCase):
    def test_all_searches_fail_not_live(self):
        st = {"youtube_ops": {"_now": "2026-12-31T00:00:00+00:00",
                              "last_success_at": "2026-12-30T00:00:00+00:00"}}
        r = yt.run_pilot(st, env={"YOUTUBE_API_KEY": "k"},
                         fetch_fn=fail_fetch, today=TODAY)
        self.assertEqual(r["searched"], 10)
        self.assertEqual(r["search_succeeded"], 0)
        self.assertEqual(st["youtube_ops"]["status"], "discovery_failed")
        self.assertEqual(st["youtube_ops"]["last_success_at"],
                         "2026-12-30T00:00:00+00:00")

class YT05Recheck(unittest.TestCase):
    def test_license_privacy_revalidated_and_removed_deleted(self):
        st = {"youtube_rights_registry": {
            "old1": {"video_id": "old1", "license": "creativeCommon",
                     "privacy": "public", "checked_on": "2026-12-01",
                     "rights_status": "CC_PENDING_DELIVERY",
                     "title": "x"},
            "gone": {"video_id": "gone", "license": "youtube",
                     "privacy": "public", "checked_on": "2026-12-01",
                     "rights_status": "NONE", "title": "y"}},
              "youtube_ops": {"_now": "2026-12-31T00:00:00+00:00",
                              "next_search_after": "2027-01-01T00:00:00+00:00"}}
        def fetch(url):
            if "videoTrainability" in url:
                return json.dumps({"permitted": ["None"]})
            return json.dumps({"items": [{"id": "old1", "snippet":
                {"title": "x2", "channelId": "c"}, "status":
                {"license": "youtube", "privacyStatus": "public"}}]})
        r = yt.run_pilot(st, env={"YOUTUBE_API_KEY": "k"},
                         fetch_fn=fetch, today=TODAY)
        reg = st["youtube_rights_registry"]
        self.assertNotIn("gone", reg)               # removed -> deleted
        self.assertEqual(reg["old1"]["license"], "youtube")  # CC revoked
        self.assertEqual(reg["old1"]["rights_status"], "NONE")
        self.assertEqual(r["downgraded"], 1)

class YT06Expansion(unittest.TestCase):
    def test_expansion_and_pagination(self):
        self.assertNotEqual(yt.expanded_query("Cuenca", "podcast Cuenca", 1),
                            "podcast Cuenca")
        st = {"youtube_ops": {"_now": "2026-12-31T00:00:00+00:00"}}
        yt.run_pilot(st, env={"YOUTUBE_API_KEY": "k"}, fetch_fn=ok_fetch,
                     today=TODAY)
        self.assertTrue(st["youtube_ops"]["page_tokens"])  # TOK2 stored
        self.assertEqual(st["youtube_ops"]["query_round"], 1)

class Retention(unittest.TestCase):
    def test_stale_metadata_purged_on_failed_refresh(self):
        st = {"youtube_rights_registry": {"v9": {
                "video_id": "v9", "title": "secret title",
                "channel_title": "chan", "url": "https://x",
                "checked_on": "2026-11-01", "rights_status": "NONE"}},
              "youtube_ops": {"_now": "2026-12-31T00:00:00+00:00",
                              "next_search_after": "2027-01-01T00:00:00+00:00"}}
        r = yt.run_pilot(st, env={}, fetch_fn=fail_fetch, today=TODAY)
        rec = st["youtube_rights_registry"]["v9"]
        self.assertNotIn("title", rec); self.assertIn("metadata_purged_on", rec)
        self.assertEqual(r["purged"], 1)

class YT08ASR(unittest.TestCase):
    def test_audio_via_transcribe_fn_and_waiting(self):
        e = entry(transcript_text=None, audio_path="/private/a.mp3")
        st = {}
        r = own.ingest(st, [e], TODAY, private=True,
                       transcribe_fn=lambda p: "hola desde audio")
        self.assertEqual(r["processed"], 1)
        st2 = {}
        r2 = own.ingest(st2, [e], TODAY, private=True, transcribe_fn=None)
        self.assertIn("asr_unavailable", r2["errors"])

if __name__ == "__main__":
    unittest.main()
