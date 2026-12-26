import json, unittest, urllib.error
from discovery_search import search_discovery, search_internet_archive, search_openalex, search_wiktionary
from providers import ACTIVE_IDS, DISABLED, SPENDING, gap_model, metrics, registry, source_expansion, unknown_phrases
from route_yield import ROUTES, allocate, update_scores
SEL=[{"expression":"manso","city":"Mendoza","country":"Argentina"},
     {"expression":"chendo","city":"Cuenca","country":"Ecuador"}]
def fake(url):
    if "openalex" in url: return json.dumps({"results":[{"title":"Manso Mendoza habla","publication_year":2024,"doi":"https://doi.org/10.1/x"}]})
    if "archive.org" in url: return json.dumps({"response":{"docs":[{"identifier":"x1","title":"Manso Mendoza radio","date":"2020-01-01"}]}})
    return json.dumps({"query":{"search":[{"title":"manso"}]}})
class V104(unittest.TestCase):
    def test_registry_free_active_paid_disabled(self):
        self.assertIn("openalex_works",ACTIVE_IDS); self.assertIn("tavily_search",DISABLED)
        self.assertIn("open_source_asr",DISABLED); self.assertFalse(SPENDING["automatic_spending"])
        self.assertEqual(SPENDING["paid_subscriptions_budget"],0)
        for p in registry(): self.assertIn("auth",p); self.assertIn("rights",p)
    def test_new_providers_stage_metadata(self):
        for fn in (search_openalex,search_internet_archive,search_wiktionary):
            rows,st=fn(SEL,set(),fetch_fn=fake,sleep_fn=lambda s:None)
            self.assertGreaterEqual(st["searched"],1); self.assertGreaterEqual(st["found"],1)
            self.assertTrue(all(r["production_use"] is False for r in rows))
    def test_failure_switches_same_cycle(self):
        def flaky(url):
            if "gdelt" in url or "openalex" in url: raise urllib.error.HTTPError(url,429,"x",None,None)
            return fake(url) if "archive" in url or "wiktionary" in url else "{}"
        rows,st=search_discovery(SEL,set(),fetch_fn=flaky,sleep_fn=lambda s:None,routes=[])
        self.assertTrue(any(s["errors"] for s in st)); self.assertTrue(any(s["searched"] for s in st))
    def test_gap_unknown_metrics_expansion(self):
        g=gap_model([{"expression":"manso","tier":"candidate","place":{"city":"Mendoza"}}],[],SEL)
        self.assertEqual(g["missing_dated_natural"],2)
        self.assertTrue(unknown_phrases(["Radio morlaca cuencana","Morlaca fiesta"], ["manso"]))
        m=metrics([{"searched":2,"found":3,"staged":1,"errors":{}}],1,[],[{"family":"x"}])
        self.assertEqual(m["cost_per_useful_discovery"],0)
        e=source_expansion([{"url":"https://radio.example/show","route":"podcast","city":"Cuenca"}],
                           [{"id":"r1","kind":"living-radio-podcast","url":"https://radio.example/feed","city":"Cuenca"}])
        self.assertTrue(e["candidates"]); self.assertFalse(e["candidates"][0]["canonical"])
    def test_yield_routes_extended(self):
        self.assertIn("wiktionary_api",ROUTES)
        state={}; update_scores(state,[{"route":"wiktionary_api","searched":2,"found":3,"matched":3,"staged":3,"rejected":{},"errors":{}}])
        self.assertIn("_order",allocate(state))
if __name__=="__main__": unittest.main()
