import json, pathlib, unittest
import adapters
from adapters import search_all_adapters, search_adapter
from discovery_search import _adapter_candidate, _vet_candidate
SEL=[{"expression":"manso","city":"Mendoza","country":"Argentina"},
     {"expression":"chendo","city":"Cuenca","country":"Ecuador"}]
ROOT=pathlib.Path(__file__).parent.parent
class V109(unittest.TestCase):
    def test_vet_rejection_plain_dict_no_keyerror(self):
        # v108 root cause: adapter rejected={} plain dict, vet did +=1
        cand=_adapter_candidate("tavily_search",SEL[0],"Manso Mendoza",
                                "https://example.com/manso")
        stats={"rejected":{},"errors":{}}
        seen={("manso","mendoza","example-com")}
        self.assertFalse(_vet_candidate(cand,seen,stats))
        self.assertEqual(stats["rejected"]["family_duplicate"],1)
    def test_one_adapter_crash_exa_still_searches(self):
        orig=adapters.search_adapter
        def flaky(aid,*a,**k):
            if aid=="youtube_data_api": raise KeyError("boom")
            return orig(aid,*a,**k)
        adapters.search_adapter=flaky
        try:
            rows,stats=search_all_adapters(
                SEL,set(),env={"EXA_API_KEY":"k","TAVILY_API_KEY":"k"},
                fetch_fn=lambda u,h,d: json.dumps({"results":[
                    {"title":"Manso Mendoza","url":"https://example.com/manso"}]}),
                candidate_fn=_adapter_candidate,vet_fn=_vet_candidate,
                quota_state={})
        finally:
            adapters.search_adapter=orig
        by={s["route"]:s for s in stats}
        self.assertIn("crash_KeyError",by["youtube_data_api"]["errors"])
        for aid in ("youtube_data_api","tavily_search","exa_search"):
            for f in ("searched","found","staged","errors"):
                self.assertIn(f,by[aid])
        self.assertGreater(by["exa_search"]["searched"],0)
        self.assertGreater(by["tavily_search"]["searched"],0)
    def test_duplicate_rejection_does_not_stop_exa(self):
        seen={("manso","mendoza","example-com")}
        rows,stats=search_all_adapters(
            SEL,seen,env={"EXA_API_KEY":"k","TAVILY_API_KEY":"k"},
            fetch_fn=lambda u,h,d: json.dumps({"results":[
                {"title":"Manso Mendoza","url":"https://example.com/manso"}]}),
            candidate_fn=_adapter_candidate,vet_fn=_vet_candidate,
            quota_state={})
        by={s["route"]:s for s in stats}
        self.assertGreater(by["exa_search"]["searched"],0)
        self.assertEqual(by["tavily_search"]["rejected"].get("family_duplicate"),1)
    def test_missing_key_blocked_zero_requests(self):
        calls=[]
        rows,st=search_adapter("exa_search",SEL,set(),env={},
            fetch_fn=lambda u,h,d: calls.append(u) or "{}")
        self.assertEqual((st["searched"],len(calls)),(0,0))
        self.assertIn("missing_credential:EXA_API_KEY",st["errors"])
    def test_workflow(self):
        y=(ROOT/".github/workflows/write-local-automation.yml").read_text()
        self.assertIn("test_v109",y)
if __name__=="__main__": unittest.main()
