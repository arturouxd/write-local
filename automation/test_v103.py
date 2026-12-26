"""v103 free-routes yield fix."""
import json, unittest, urllib.error
from datetime import datetime, timedelta, timezone
import discovery_search as ds
import route_yield as ry
from test_v102 import SELECTED, NO_SLEEP, gdelt_body

class TestPacingCooldown(unittest.TestCase):
    def test_fewer_queries_longer_spacing(self):
        self.assertEqual(ds.GDELT_MAX_QUERIES, 2)
        self.assertGreaterEqual(ds.GDELT_SPACING_S, 12)
        self.assertEqual(ds.CC_MAX_QUERIES, 3)
        self.assertGreaterEqual(ds.CC_SPACING_S, 8)
        self.assertEqual(len(ds.gdelt_queries(SELECTED)), 2)
    def test_cooldown_backoff_persist_reset(self):
        health={}; now=datetime(2026,12,25,tzinfo=timezone.utc)
        st={"route":"gdelt_doc","searched":1,"found":0,"staged":0,"errors":{"http_429":1}}
        ds.record_route_health(health,st,now=now)
        self.assertTrue(ds.route_cooled(health,"gdelt_doc",now=now+timedelta(hours=1)))
        self.assertFalse(ds.route_cooled(health,"gdelt_doc",now=now+timedelta(hours=3)))
        ds.record_route_health(health,st,now=now)
        self.assertEqual(health["gdelt_doc"]["cooldown_hours"],4.0)
        ds.record_route_health(health,{"route":"gdelt_doc","searched":1,"found":2,"staged":1,"errors":{}},now=now)
        self.assertEqual(health["gdelt_doc"]["throttle_streak"],0)
    def test_cooled_route_skipped_others_run(self):
        health={"gdelt_doc":{"cooldown_until":"2999-01-01T00:00:00+00:00"}}
        def fetch(url):
            if "package_search" in url: return json.dumps({"result":{"results":[]}})
            return "{}"
        staged,stats=ds.search_discovery(SELECTED[:2],set(),fetch_fn=fetch,sleep_fn=NO_SLEEP,route_health=health,routes=[])
        by={s["route"]:s for s in stats}
        self.assertEqual(by["gdelt_doc"]["errors"],{"cooldown_skip":1})
        self.assertIn("municipal_ckan",by)

class TestCkanTranscript(unittest.TestCase):
    def test_ckan_exact_open_licence_stages(self):
        def fetch(url):
            if "ciudaddemendoza" in url:
                return json.dumps({"result":{"results":[{"name":"acequias","title":"Acequia urbana","notes":"red","license_id":"cc-by","metadata_modified":"2026-01-02T00:00:00","tags":[]}]}})
            return json.dumps({"result":{"results":[]}})
        sel=[{"expression":"acequia","city":"Mendoza","country":"Argentina"}]
        staged,stats=ds.search_ckan(sel,set(),fetch_fn=fetch,sleep_fn=NO_SLEEP)
        self.assertEqual(stats["searched"],1)
        self.assertEqual(len(staged),1)
        self.assertEqual(staged[0]["route"],"municipal_ckan")
    def test_ckan_closed_licence_rejected(self):
        def fetch(url):
            return json.dumps({"result":{"results":[{"name":"x","title":"manso barrio","notes":"","license_id":"notspecified","metadata_modified":"2026-01-02","tags":[]}]}})
        sel=[{"expression":"manso","city":"Mendoza","country":"Argentina"}]
        staged,stats=ds.search_ckan(sel,set(),fetch_fn=fetch,sleep_fn=NO_SLEEP)
        self.assertEqual(staged,[])
        self.assertTrue(any(k.startswith("licence_not_open") for k in stats["rejected"]))
    def test_transcript_no_cleared_route_zero_requests(self):
        calls=[]
        staged,stats=ds.scan_transcript_tags([],SELECTED,set(),fetch_fn=lambda u: calls.append(u))
        self.assertEqual(calls,[]); self.assertEqual(staged,[])
        self.assertIn("no_cleared_podcast_rss_route",stats["errors"])

class TestYieldLearning(unittest.TestCase):
    def test_score_allocate_alarm(self):
        state={}
        stats=[{"route":"municipal_ckan","searched":2,"found":5,"matched":2,"staged":1,"rejected":{},"errors":{}},
               {"route":"gdelt_doc","searched":1,"found":0,"matched":0,"staged":0,"rejected":{},"errors":{"http_429":1}}]
        ry.update_scores(state,stats)
        alloc=ry.allocate(state)
        self.assertEqual(alloc["municipal_ckan"],5)
        self.assertGreaterEqual(alloc["gdelt_doc"],1)
        for _ in range(3):
            ry.update_scores(state,[{"route":r,"searched":1,"found":0,"matched":0,"staged":0,"rejected":{},"errors":{}} for r in ry.ROUTES])
        self.assertTrue(ry.zero_yield_alarm(state)["alarm"])

if __name__=="__main__": unittest.main()
