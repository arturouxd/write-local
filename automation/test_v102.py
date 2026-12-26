"""v102 discovery fix: executed search + seen ledger + schedule guard.

Pipeline RED Step 1 (Dec 25): GitHub dropped hourly slots, same 87
academic/dataset items rescanned, candidates 0, no seen ledger, 15,067
query plans never executed, staged frozen at 5.
"""
import json
import pathlib
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone

import discovery_search as ds
import seen_ledger as sl
from evidence_loop import gate_observations

WF = pathlib.Path(__file__).resolve().parent.parent / ".github" / \
    "workflows" / "write-local-automation.yml"
SELECTED = ([{"expression": e, "city": "Cuenca", "country": "Ecuador"}
             for e in ("chendo", "gara", "muco", "pacheco", "caldoso",
                       "hacer vaca", "la foca", "aguanta un cinco",
                       "achachay", "chirisiqui", "trucha", "chazo")]
            + [{"expression": e, "city": "Mendoza", "country": "Argentina"}
               for e in ("manso", "pandito", "chiflete", "sopaipilla",
                         "movida", "pibes", "rejunte", "cuyano",
                         "laburar", "lomito", "acequia", "zonda")])
NO_SLEEP = lambda s: None


def gdelt_body(articles):
    return json.dumps({"articles": articles})


class TestGdelt(unittest.TestCase):
    def test_queries_chunked_per_city_capped(self):
        qs = ds.gdelt_queries(SELECTED)
        self.assertEqual(len(qs), 2)  # v103 pacing: 1 per city, cap 2
        self.assertIn('"chendo"', qs[0]["query"])
        self.assertTrue(qs[0]["query"].endswith("Cuenca"))

    def test_stages_title_match_metadata_only(self):
        def fetch(url):
            if "chendo" in url:
                return gdelt_body([{
                    "url": "https://example.ec/nota-chendo",
                    "title": "El chendo cuencano explicado",
                    "domain": "example.ec", "seendate": "20261220T120000Z",
                    "language": "Spanish", "sourcecountry": "Ecuador"}])
            return "{}"
        staged, stats = ds.search_gdelt(SELECTED, set(), fetch_fn=fetch,
                                        sleep_fn=NO_SLEEP)
        self.assertEqual(stats["searched"], 2)  # v103 pacing
        self.assertEqual(stats["found"], 1)
        self.assertEqual(len(staged), 1)
        o = staged[0]
        self.assertEqual(o["expression"], "chendo")
        self.assertEqual(o["date"], "2026-12-20")
        self.assertFalse(o["production_use"])
        self.assertFalse(o["qualifying_for_tier"])
        self.assertNotIn("title", o)  # metadata only, no copied text
        accepted, rejected = gate_observations(staged, [])
        self.assertEqual(len(accepted), 1)
        # replay: same candidate id rejected as duplicate, zero new
        accepted2, rejected2 = gate_observations(staged, accepted)
        self.assertEqual(accepted2, [])
        self.assertEqual(rejected2["duplicate_id"], 1)

    def test_429_stops_route_recorded_not_fatal(self):
        def fetch(url):
            raise urllib.error.HTTPError(url, 429, "slow down", {}, None)
        staged, stats = ds.search_gdelt(SELECTED, set(), fetch_fn=fetch,
                                        sleep_fn=NO_SLEEP)
        self.assertEqual(staged, [])
        self.assertEqual(stats["searched"], 1)  # stopped after first 429
        self.assertEqual(stats["errors"], {"http_429": 1})

    def test_no_title_match_counted_not_staged(self):
        def fetch(url):
            return gdelt_body([{"url": "https://example.ec/otra-nota",
                                "title": "Sin relacion",
                                "domain": "example.ec",
                                "seendate": "20261220T120000Z"}])
        staged, stats = ds.search_gdelt(SELECTED[:6], set(), fetch_fn=fetch,
                                        sleep_fn=NO_SLEEP)
        self.assertEqual(staged, [])
        self.assertEqual(stats["rejected"]["no_title_or_slug_match"], 1)


class TestCommonCrawl(unittest.TestCase):
    def test_pairs_spread_and_blind_excluded(self):
        pairs = ds.cc_pairs(SELECTED, cursor=0)
        self.assertLessEqual(len(pairs), ds.CC_MAX_QUERIES)
        domains = [p["domain"] for p in pairs]
        self.assertTrue(all(domains.count(d) <= 2 for d in set(domains)))

    def test_stages_slug_capture(self):
        def fetch(url):
            if "collinfo" in url:
                return json.dumps([{"id": "CC-MAIN-2026-51",
                                    "cdx-api": "https://index.commoncrawl.org/CC-MAIN-2026-51-index"}])
            import re as _re
            m = _re.search(r"url=([^/]+)/\*([a-z0-9-]+)\*", url)
            domain, slug = m.group(1), m.group(2)
            return json.dumps({"url": f"https://{domain}/nota-{slug}-local",
                               "timestamp": "20261201093000",
                               "status": "200", "mime": "text/html"})
        staged, stats = ds.search_common_crawl(SELECTED, set(), fetch_fn=fetch,
                                               sleep_fn=NO_SLEEP)
        self.assertGreaterEqual(len(staged), 1)
        self.assertTrue(all(o["context"] == "mention_or_list"
                            for o in staged))
        self.assertTrue(all(not o["production_use"] for o in staged))

    def test_index_failures_recorded_bounded(self):
        def fetch(url):
            if "collinfo" in url:
                return json.dumps([{"id": "CC-MAIN-2026-51",
                                    "cdx-api": "https://index.commoncrawl.org/CC-MAIN-2026-51-index"}])
            raise urllib.error.HTTPError(url, 504, "timeout", {}, None)
        staged, stats = ds.search_common_crawl(SELECTED, set(), fetch_fn=fetch,
                                               sleep_fn=NO_SLEEP)
        self.assertEqual(staged, [])
        self.assertEqual(stats["searched"], ds.CC_MAX_FAILURES)
        self.assertEqual(stats["errors"], {"http_504": ds.CC_MAX_FAILURES})


class TestLedgerYieldGuard(unittest.TestCase):
    def test_ledger_new_repeat_replay(self):
        state = {}
        first = sl.ledger_update(state, "r-x", ["a", "b", "b", "c"])
        self.assertEqual((first["unique"], first["new"], first["repeat"]),
                         (3, 3, 0))
        replay = sl.ledger_update(state, "r-x", ["a", "b", "c"])
        self.assertEqual((replay["new"], replay["repeat"]), (0, 3))
        third = sl.ledger_update(state, "r-x", ["c", "d"])
        self.assertEqual((third["new"], third["repeat"]), (1, 1))

    def test_yield_alarm_three_zero_cycles(self):
        state = {}
        for _ in range(2):
            out = sl.yield_record(state, "2026-12-25T00:00:00+00:00", 0, 0, 0)
        self.assertFalse(out["alarm"])
        out = sl.yield_record(state, "2026-12-25T01:00:00+00:00", 0, 0, 0)
        self.assertTrue(out["alarm"])
        out = sl.yield_record(state, "2026-12-25T02:00:00+00:00", 1, 1, 1)
        self.assertFalse(out["alarm"])

    def test_schedule_guard_skip_duplicate_and_gap_alarm(self):
        now = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
        state = {"runs": [{"at": (now - timedelta(minutes=10)).isoformat()}]}
        guard = sl.schedule_guard(state, "schedule", now=now)
        self.assertTrue(guard["skip"])
        self.assertFalse(sl.schedule_guard(state, "push", now=now)["skip"])
        state = {"runs": [{"at": (now - timedelta(hours=7, minutes=17)).isoformat()}]}
        guard = sl.schedule_guard(state, "schedule", now=now)
        self.assertFalse(guard["skip"])
        self.assertTrue(guard["gap_alarm"])
        self.assertAlmostEqual(guard["gap_hours"], 7.28, places=2)

    def test_workflow_two_crons(self):
        text = WF.read_text()
        self.assertIn('- cron: "7 * * * *"', text)
        self.assertIn('- cron: "37 * * * *"', text)
        self.assertIn("test_v102", text)


if __name__ == "__main__":
    unittest.main()
