import json, unittest
from adapters import ADAPTERS, health, search_adapter, search_all_adapters
from discovery_search import search_apple_podcasts, search_crossref, search_discovery, search_wikipedia
from providers import ACTIVE_IDS, DISABLED
from source_channels import channel_metrics, classify, connection_map, load_registry
SEL=[{"expression":"manso","city":"Mendoza","country":"Argentina"},
     {"expression":"chendo","city":"Cuenca","country":"Ecuador"}]
def fake(url):
    if "itunes" in url: return json.dumps({"results":[{"collectionName":"Manso Mendoza radio","feedUrl":"https://example.com/feed.xml","releaseDate":"2026-01-01"}]})
    if "crossref" in url: return json.dumps({"message":{"items":[{"title":["Manso Mendoza habla"],"URL":"https://doi.org/10.1/x","issued":{"date-parts":[[2024]]}}]}})
    return json.dumps({"query":{"search":[{"title":"manso"}]}})
class V105(unittest.TestCase):
    def test_all_339_classified_unconnected_zero(self):
        conn=connection_map()
        self.assertEqual(conn["registered_sources"],339)
        self.assertEqual(conn["unconnected"],0)
        self.assertEqual(sum(conn["by_channel"].values()),339)
        self.assertGreater(conn["staged_feed_candidate_count"],50)
    def test_social_and_corpus_adapters(self):
        yt=classify({"name":"x","type":"living-video","url":"https://www.youtube.com/watch?v=abc","place":{"city":"Cuenca"}})
        self.assertEqual(yt["adapter"],"youtube"); self.assertIn("no_channel_id",yt["blocked_reason"])
        ig=classify({"name":"x","type":"living-video","url":"https://www.instagram.com/reel/abc/","place":{}})
        self.assertEqual(ig["adapter"],"instagram_graph")
    def test_adapters_blocked_no_credential_zero_requests(self):
        calls=[]
        rows,stats=search_all_adapters(SEL,set(),env={},fetch_fn=lambda u,h,d: calls.append(u) or "{}")
        self.assertEqual(calls,[]); self.assertEqual(rows,[])
        self.assertTrue(all(s["searched"]==0 and s["errors"] for s in stats))
        h=health(env={})
        self.assertTrue(all(a["status"]=="adapter_ready_waiting_credential" for a in h))
        self.assertTrue(all(a["missing_env"] for a in h))
    def test_adapter_active_with_credential_fake(self):
        def fetch(url,headers,data):
            self.assertIn("googleapis",url); self.assertNotIn("secret",url.split("key=")[0])
            return json.dumps({"items":[{"id":{"videoId":"v1"},"snippet":{"title":"Manso Mendoza entrevista"}}]})
        from discovery_search import _adapter_candidate,_vet_candidate
        rows,st=search_adapter("youtube_data_api",SEL,set(),env={"YOUTUBE_API_KEY":"k"},
                               fetch_fn=fetch,candidate_fn=_adapter_candidate,vet_fn=_vet_candidate)
        self.assertEqual(st["searched"],2); self.assertGreaterEqual(st["found"],1)
    def test_paid_budget_guard(self):
        rows,st=search_adapter("movies_tv_licensed",SEL,set(),
                               env={"MOVIES_TV_LICENSED_API_KEY":"k"},fetch_fn=lambda u,h,d:"{}")
        self.assertEqual(st["searched"],0)
        self.assertIn("paid_budget_zero",list(st["errors"])[0])
    def test_new_free_channels_stage(self):
        for fn in (search_apple_podcasts,search_crossref,search_wikipedia):
            rows,st=fn(SEL,set(),fetch_fn=fake,sleep_fn=lambda s:None)
            self.assertGreaterEqual(st["searched"],1); self.assertGreaterEqual(st["found"],1)
        for pid in ("apple_podcasts_search","crossref_works","wikipedia_api","registry_339_sources"):
            self.assertIn(pid,ACTIVE_IDS)
        for pid in ("youtube_data_api","instagram_graph","tiktok_api","reddit_api"):
            self.assertIn(pid,DISABLED)
    def test_channel_metrics_and_cycle_includes_adapters(self):
        rows,st=search_discovery(SEL,set(),fetch_fn=lambda u: fake(u) if any(x in u for x in ("itunes","crossref","wikipedia")) else "{}",
                                 sleep_fn=lambda s:None,routes=[])
        routes={s["route"] for s in st}
        self.assertIn("youtube_data_api",routes); self.assertIn("apple_podcasts_search",routes)
        m=channel_metrics(st,health(env={}))
        self.assertEqual(m["registered_sources"],339); self.assertEqual(m["unconnected"],0)
        self.assertEqual(m["cost_total"],0); self.assertFalse(m["automatic_spending"])
if __name__=="__main__": unittest.main()
