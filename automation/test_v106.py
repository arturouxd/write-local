import unittest
from discovery_expansion import (asr_status, local_feed_candidates,
    plain_channel_metrics, podcast_radio_candidates, reviewer_intake,
    scan_feed_transcript_tags, source_graph_crawl, unknown_phrase_mining)
from providers import ACTIVE_IDS

SEL = [{"expression": "manso", "city": "Mendoza", "country": "Argentina"},
       {"expression": "chendo", "city": "Cuenca", "country": "Ecuador"}]
FEED = """<?xml version="1.0"?><rss xmlns:podcast="https://podcastindex.org/namespace/1.0"><channel>
<item><title>Manso Mendoza entrevista con vecinas</title><link>https://example.org/ep1</link>
<author>Invitada Uno</author><pubDate>Mon, 01 Dec 2026 00:00:00 GMT</pubDate>
<podcast:transcript url="https://example.org/ep1.vtt" type="text/vtt"/></item>
<item><title>Charla de barrio charla de barrio</title><link>https://example.org/ep2</link></item>
</channel></rss>"""
ROUTE = {"id": "r-test-podcast", "kind": "rss", "city": "Mendoza",
         "country": "Argentina", "creator_family": "Radio Ejemplo Mendoza",
         "url": "https://example.org/feed",
         "rights_decision": {"status": "cleared_for_inspection",
                             "aggregate_research_use": True,
                             "rights_ref": "https://example.org/licence",
                             "consent_basis": "test", "checked_by": "test",
                             "checked_on": "2026-12-26",
                             "expires_on": "2027-06-26", "revoked": False}}

class V106(unittest.TestCase):
    def test_podcast_radio_candidates_from_registry(self):
        out = podcast_radio_candidates()
        self.assertGreaterEqual(out["registered_radio_podcast"], 29)
        self.assertGreater(out["candidate_count"], 20)
        self.assertTrue(all(c["requests_made"] == 0 for c in out["candidates"]))
        self.assertTrue(all(not c["canonical"] for c in out["candidates"]))
    def test_transcript_tag_scan_cleared_only(self):
        def fetch(url):
            return "User-agent: *\nAllow: /" if url.endswith("robots.txt") else FEED
        rows, st, graph = scan_feed_transcript_tags([ROUTE], SEL, set(), fetch_fn=fetch)
        self.assertEqual(st["searched"], 1)
        self.assertEqual(st["transcript_tags_found"], 1)
        self.assertGreaterEqual(st["found"], 2)
        self.assertIn("Invitada Uno", graph["guests"])
        uncleared = dict(ROUTE, rights_decision=None)
        rows2, st2, _ = scan_feed_transcript_tags([uncleared], SEL, set(),
                                                  fetch_fn=fetch)
        self.assertEqual(st2["searched"], 0)
    def test_local_feed_candidates_staged(self):
        out = local_feed_candidates(routes=[ROUTE])
        self.assertGreater(out["candidate_count"], 0)
        self.assertTrue(out["by_kind"])
        self.assertTrue(all(c["requests_made"] == 0 for c in out["candidates"]))
    def test_unknown_phrase_mining_ngrams_quoted(self):
        leads = unknown_phrase_mining(
            ["Charla de barrio en la esquina", "Otra charla de barrio hoy",
             'Dicen "de ley" siempre', 'Otra vez "de ley"'], ["manso"])
        phrases = {l["phrase"] for l in leads}
        self.assertIn("de ley", phrases)
        self.assertTrue(any("charla" in p for p in phrases))
        self.assertTrue(all(l["status"] == "unknown_lead_not_claimed" for l in leads))
    def test_source_graph_crawl(self):
        g = source_graph_crawl(podcast_radio_candidates(),
                               local_feed_candidates(routes=[ROUTE]),
                               feed_edges=[{"from": "r", "to": "guest", "kind": "guest_or_author"}])
        self.assertGreater(g["node_count"], 20)
        self.assertFalse(g["canonical"])
    def test_reviewer_intake_privacy_and_gates(self):
        out = reviewer_intake([
            {"city": "Cuenca", "country": "Ecuador", "name": "Secret Name",
             "sources": "https://example.org/video\nhttp://bad.example/x",
             "new_words": "palabra nueva\nchendo"},
            {"city": "Cuenca", "name": "Public Name", "public_consent": True,
             "new_words": "otra palabra"},
            {"sources": "https://example.org/no-city"}], ["chendo"])
        self.assertEqual(out["queued"], 4)
        self.assertTrue(all(q["reviewer_name"] != "Secret Name" for q in out["queue"]))
        self.assertTrue(any(q["reviewer_name"] == "Public Name" for q in out["queue"]))
        self.assertEqual(out["rejected"].get("link_not_https"), 1)
        self.assertEqual(out["rejected"].get("missing_city"), 1)
    def test_asr_status_only_and_plain_metrics(self):
        a = asr_status(env={})
        self.assertEqual(a["requests_made"], 0)
        self.assertIn("ASR_MODEL_PATH", a["missing_env"])
        m = plain_channel_metrics(
            [{"route": "x", "searched": 2, "found": 3, "matched": 1,
              "staged": 1, "errors": {}, "rejected": {}},
             {"route": "youtube_data_api", "searched": 0, "found": 0,
              "matched": 0, "staged": 0,
              "errors": {"missing_credential:YOUTUBE_API_KEY": 1},
              "rejected": {}}], [])
        self.assertEqual(m["totals"]["cost_usd"], 0)
        yt = [c for c in m["channels"] if c["channel"] == "youtube_data_api"][0]
        self.assertEqual(yt["status"], "waiting_for_key_or_permission")
        for pid in ("podcast_radio_expansion", "local_feeds_staged", "reviewer_intake"):
            self.assertIn(pid, ACTIVE_IDS)
if __name__ == "__main__":
    unittest.main()
