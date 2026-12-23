import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_routes import inspect_route, load_routes
from policy import blind_reserved, vet

FEED = """<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>Salud bucal en Cuenca</title><link>https://oactiva.ucacue.edu.ec/index.php/oactiva/article/view/1</link>
<description>Estudio con pacientes de Cuenca; la gara no aparece como termino local, solo contexto.</description>
<pubDate>Wed, 23 Dec 2026 10:00:00 -0500</pubDate></item></channel></rss>"""

class V97Test(unittest.TestCase):
    def route(self):
        return [r for r in load_routes() if r["id"] == "r-ucacue-oactiva-feed"][0]

    def test_cleared_cuenca_route_vets(self):
        r = self.route()
        self.assertEqual((r["city"], r["country"]), ("Cuenca", "Ecuador"))
        self.assertFalse(blind_reserved("universidad-catolica-de-cuenca"))
        ok, reason = vet({"expression": "gara", "city": r["city"],
                          "creator_family": r["creator_family"], "url": r["url"],
                          "rights": r["rights"], "split": r["split"],
                          "rights_decision": r["rights_decision"]}, set())
        self.assertTrue(ok, reason)
        d = r["rights_decision"]
        self.assertEqual(d["licence"], "CC BY-NC-SA 4.0")
        self.assertFalse(d["commercial_use"]); self.assertFalse(d["production_use"])
        self.assertIn("noncommercial_only", d["restrictions"])

    def test_blind_cuenca_family_still_reserved(self):
        # Universidad de Cuenca hashes into the blind reserve; renaming a
        # journal to evade it would break the holdout, so it stays untouched.
        self.assertTrue(blind_reserved("universidad-de-cuenca"))

    def test_inspection_stages_with_restrictions_no_duplicates(self):
        r = self.route(); seen = set()
        def stub(url):
            return "User-agent: *\nDisallow: /cache/\n" if url.endswith("robots.txt") else FEED
        obs, reason = inspect_route(r, [{"expression": "gara", "city": "Cuenca", "country": "EC"}], seen, fetch_fn=stub)
        self.assertIn("feed_items_1_scanned_1_staged_1", reason)
        self.assertEqual(len(obs), 1)
        self.assertFalse(obs[0]["production_use"]); self.assertFalse(obs[0]["qualifying_for_tier"])
        self.assertFalse(obs[0]["commercial_use"])
        self.assertIn("noncommercial_only", obs[0]["rights_decision"]["restrictions"])
        obs2, _ = inspect_route(r, [{"expression": "gara", "city": "Cuenca", "country": "EC"}], seen, fetch_fn=stub)
        ids = {o["id"] for o in obs}
        self.assertTrue(all(o["id"] in ids for o in obs2))  # replay: same ids, engine dedupes

if __name__ == "__main__":
    unittest.main()
