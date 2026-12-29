import json
import unittest
from adapters import search_adapter
from discovery_search import _adapter_candidate, _vet_candidate
from source_watch import ROOT, public_url, update


class SourceWatch(unittest.TestCase):
    def test_local_articles_survive_title_miss_and_replay(self):
        articles = json.loads((ROOT/"source-watch.json").read_text())
        state = {"observations":[]}
        stats = []
        for article in articles:
            row = {"city":article["target_city"],"expression":article["target"]}
            result = {"title":article["url"].rstrip("/").split("/")[-1].replace("-"," "),
                      "url":article["url"]}
            obs, st = search_adapter("tavily_search",[row],set(),
                env={"TAVILY_API_KEY":"test"}, fetch_fn=lambda *a:json.dumps({"results":[result]}),
                candidate_fn=_adapter_candidate,vet_fn=_vet_candidate)
            self.assertEqual(obs,[])
            self.assertEqual(st["searched"],1)
            stats.append(st)
        first = update(state,stats,"test",seeds=[],registered=[])
        self.assertEqual(first["new_urls"],4)
        self.assertEqual(first["new_domain_families"],2)
        self.assertEqual(update(state,[],"replay")["new_urls"],0)
        self.assertEqual(state["observations"],[])
        self.assertTrue(all(not r["production_use"] for r in state["source_watch"].values()))

    def test_only_public_article_paths(self):
        for bad in ["http://example.org/a","https://user@example.org/a","https://example.org/?token=x",
                    "https://example.org/private?key=a","https://www.youtube.com/watch?v="]:
            self.assertFalse(public_url(bad))
        self.assertEqual(public_url("https://example.org/news/#a"),"https://example.org/news")

    def test_known_links_excluded(self):
        seeds=json.loads((ROOT/"source-watch.json").read_text())
        result=update({"observations":seeds[:2]},[],"test",registered=seeds[2:])
        self.assertEqual(result["pending_urls"],0)

    def test_unresolved_steers_existing_slots_only(self):
        from source_watch import steer_unresolved
        state = {}
        update(state,[],"run")
        rows = [{"city":"Mendoza","expression":"acequia"},
                {"city":"Cuenca","expression":"guambra","research_goal":"resolve_conflict"}]
        self.assertEqual([r["research_goal"] for r in steer_unresolved(rows,state)],
                         ["seek_authorized_context","resolve_conflict"])
        state["observations"] = json.loads((ROOT/"source-watch.json").read_text())
        update(state,[],"next")
        self.assertEqual(steer_unresolved(rows,state),rows)
