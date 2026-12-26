import json, pathlib, unittest
from adapters import (YOUTUBE_DAILY_UNIT_CAP, health, search_adapter,
                      search_all_adapters)
SEL=[{"expression":"manso","city":"Mendoza","country":"Argentina"},
     {"expression":"chendo","city":"Cuenca","country":"Ecuador"}]
SECRETS=["YOUTUBE_API_KEY","TAVILY_API_KEY","EXA_API_KEY","META_ACCESS_TOKEN",
 "INSTAGRAM_USER_ID","FACEBOOK_PAGE_ID","TIKTOK_ACCESS_TOKEN","REDDIT_CLIENT_ID",
 "REDDIT_CLIENT_SECRET","REDDIT_USER_AGENT","MOVIES_TV_LICENSED_API_KEY",
 "CORPUS_API_KEY","ASR_MODEL_PATH","ASR_AUTHORIZED_MEDIA_DIR"]
class V107(unittest.TestCase):
    def test_workflow_wires_all_secrets_cycle_step_only(self):
        y=(pathlib.Path(__file__).parent.parent/".github/workflows/write-local-automation.yml").read_text()
        for n in SECRETS:
            self.assertIn(f"{n}: ${{{{ secrets.{n} }}}}",y)
        cycle=y.split("Run one staged cycle")[1]
        for n in SECRETS: self.assertIn(n,cycle)
        tests=y.split("Run one staged cycle")[0]
        self.assertNotIn("secrets.",tests)
        self.assertNotIn("echo $",y)
    def test_missing_credential_zero_requests_all(self):
        calls=[]
        rows,st=search_all_adapters(SEL,set(),env={},fetch_fn=lambda u,h,d: calls.append(u) or "{}")
        self.assertEqual((calls,rows),([],[]))
        self.assertTrue(all(s["searched"]==0 and s["cost"]==0 for s in st))
    def test_youtube_present_searches_quota_guard(self):
        calls=[]
        def fetch(u,h,d):
            calls.append(u)
            return json.dumps({"items":[{"id":{"videoId":"v1"},"snippet":{"title":"Manso Mendoza entrevista"}}]})
        qs={}
        rows,st=search_adapter("youtube_data_api",SEL,set(),env={"YOUTUBE_API_KEY":"k"},
                               fetch_fn=fetch,quota_state=qs,today="2026-12-26")
        self.assertEqual(st["searched"],2); self.assertEqual(st["quota_units"],200)
        self.assertEqual(st["cost"],0); self.assertEqual(qs["youtube_quota_units"],200)
        self.assertNotIn("k",json.dumps(st["queries"]))
        # cap reached: zero further requests
        qs["youtube_quota_units"]=YOUTUBE_DAILY_UNIT_CAP
        rows,st=search_adapter("youtube_data_api",SEL,set(),env={"YOUTUBE_API_KEY":"k"},
                               fetch_fn=fetch,quota_state=qs,today="2026-12-26")
        self.assertEqual(st["searched"],0); self.assertIn("youtube_daily_quota_guard",st["errors"])
        self.assertEqual(len(calls),2)
        # next day resets
        rows,st=search_adapter("youtube_data_api",SEL,set(),env={"YOUTUBE_API_KEY":"k"},
                               fetch_fn=fetch,quota_state=qs,today="2026-12-27")
        self.assertEqual(st["searched"],2)
    def test_health_youtube_active_others_blocked(self):
        h={a["id"]:a for a in health(env={"YOUTUBE_API_KEY":"k"})}
        self.assertEqual(h["youtube_data_api"]["status"],"active")
        self.assertEqual(h["tavily_search"]["status"],"adapter_ready_waiting_credential")
if __name__=="__main__": unittest.main()
