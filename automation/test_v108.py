import json, pathlib, unittest
from adapters import (EXA_MONTHLY_SEARCH_CAP, EXA_MONTHLY_USD_CAP,
                      TAVILY_MONTHLY_CREDIT_CAP, health, search_adapter)
SEL=[{"expression":"manso","city":"Mendoza","country":"Argentina"},
     {"expression":"chendo","city":"Cuenca","country":"Ecuador"}]
ROOT=pathlib.Path(__file__).parent.parent
class V108(unittest.TestCase):
    def test_accounts_ledger_no_secrets(self):
        t=(ROOT/"ACCOUNTS.md").read_text()
        for s in ["YOUTUBE_API_KEY","TAVILY_API_KEY","EXA_API_KEY",
                  "write-local-discovery","2026-10-31","900","2,250",
                  "automatic spending disabled","No secret values"]:
            self.assertIn(s,t)
        self.assertNotIn("tvly-",t)
    def test_tavily_guard_basic_cap_rollover(self):
        calls=[]
        def fetch(u,h,d):
            calls.append(json.loads(d))
            return json.dumps({"results":[{"title":"Manso Mendoza","url":"https://example.com/manso"}]})
        qs={}
        rows,st=search_adapter("tavily_search",SEL,set(),env={"TAVILY_API_KEY":"k"},
                               fetch_fn=fetch,quota_state=qs,today="2026-12-26")
        self.assertEqual(st["searched"],2); self.assertEqual(st["quota_credits"],2)
        self.assertEqual(st["quota_monthly_cap_credits"],900)
        self.assertEqual(TAVILY_MONTHLY_CREDIT_CAP,900)
        self.assertEqual(qs["tavily_quota_credits"],2); self.assertEqual(st["cost"],0)
        self.assertTrue(all(c["search_depth"]=="basic" for c in calls))
        qs["tavily_quota_credits"]=900
        rows,st=search_adapter("tavily_search",SEL,set(),env={"TAVILY_API_KEY":"k"},
                               fetch_fn=fetch,quota_state=qs,today="2026-12-27")
        self.assertEqual(st["searched"],0)
        self.assertIn("tavily_monthly_quota_guard",st["errors"]); self.assertEqual(len(calls),2)
        rows,st=search_adapter("tavily_search",SEL,set(),env={"TAVILY_API_KEY":"k"},
                               fetch_fn=fetch,quota_state=qs,today="2027-01-01")
        self.assertEqual(st["searched"],2); self.assertEqual(qs["tavily_quota_month"],"2027-01")
    def test_exa_guard_lite_cap_rollover(self):
        calls=[]
        def fetch(u,h,d):
            calls.append(json.loads(d))
            return json.dumps({"results":[{"title":"Chendo Cuenca","url":"https://example.com/chendo"}]})
        qs={}
        rows,st=search_adapter("exa_search",SEL,set(),env={"EXA_API_KEY":"k"},
                               fetch_fn=fetch,quota_state=qs,today="2026-12-26")
        self.assertEqual(st["searched"],2); self.assertEqual(st["quota_searches"],2)
        self.assertEqual(st["quota_monthly_cap_searches"],2250)
        self.assertEqual(EXA_MONTHLY_SEARCH_CAP,2250); self.assertEqual(EXA_MONTHLY_USD_CAP,9)
        self.assertEqual(st["quota_monthly_cap_usd_equivalent"],9); self.assertEqual(st["cost"],0)
        self.assertTrue(all(c["type"]=="lite" for c in calls))
        qs["exa_quota_searches"]=2250
        rows,st=search_adapter("exa_search",SEL,set(),env={"EXA_API_KEY":"k"},
                               fetch_fn=fetch,quota_state=qs,today="2026-12-27")
        self.assertEqual(st["searched"],0)
        self.assertIn("exa_monthly_quota_guard",st["errors"]); self.assertEqual(len(calls),2)
        rows,st=search_adapter("exa_search",SEL,set(),env={"EXA_API_KEY":"k"},
                               fetch_fn=fetch,quota_state=qs,today="2027-01-01")
        self.assertEqual(st["searched"],2)
    def test_partial_cap_allows_remainder_only(self):
        qs={"tavily_quota_month":"2026-12","tavily_quota_credits":899}
        rows,st=search_adapter("tavily_search",SEL,set(),env={"TAVILY_API_KEY":"k"},
                               fetch_fn=lambda u,h,d: '{"results":[]}',
                               quota_state=qs,today="2026-12-26")
        self.assertEqual(st["searched"],1); self.assertEqual(qs["tavily_quota_credits"],900)
    def test_health_and_workflow(self):
        h={a["id"]:a for a in health(env={"TAVILY_API_KEY":"k","EXA_API_KEY":"k"})}
        self.assertEqual(h["tavily_search"]["status"],"active")
        self.assertEqual(h["exa_search"]["status"],"active")
        self.assertIn("closed 2026-10-31",h["reddit_api"]["activation"])
        y=(ROOT/".github/workflows/write-local-automation.yml").read_text()
        self.assertIn("test_v108",y)
if __name__=="__main__": unittest.main()
