"""Minga v84 bug regressions (v85). Offline only."""
import json, pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from policy import contains_expression, vet
from discovery import plan
from engine import load_state, save
from fetch_routes import inspect_route, parse_feed_status

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROUTE = {"id": "r-test", "kind": "rss", "city": "Cuenca",
         "creator_family": "Notimercio", "url": "https://notimercio.ec/feed/"}
FEED = """<rss><channel><item><title>El garaje municipal</title>
<link>https://notimercio.ec/garaje</link><description>noticias</description>
</item><item><title>Que gara, vecino</title>
<link>https://notimercio.ec/gara</link><description>habla local</description>
</item></channel></rss>"""

def fake_fetch(url):
    if url.endswith("robots.txt"):
        e = Exception("nf"); e.code = 404; raise e
    return FEED

class V85Bugs(unittest.TestCase):
    def test_false_match_word_boundary(self):
        self.assertFalse(contains_expression("el garaje municipal", "gara"))
        self.assertTrue(contains_expression("que gara, vecino", "gara"))
        obs, _ = inspect_route(ROUTE, [{"expression": "gara", "city": "Cuenca",
            "country": "Ecuador", "neighborhood": "Centro"}], set(), fetch_fn=fake_fetch)
        self.assertEqual(len(obs), 1)
        self.assertEqual(obs[0]["country"], "Ecuador")
        self.assertIsNone(obs[0]["neighborhood"]); self.assertEqual(obs[0]["target_neighborhood"], "Centro")

    def test_geography_not_lost(self):
        obs, _ = inspect_route(ROUTE, [{"expression": "gara", "city": "Mendoza"}],
                               set(), fetch_fn=fake_fetch)
        self.assertEqual(obs, [])  # Mendoza item never staged as Cuenca

    def test_malformed_feed_reported(self):
        items, err = parse_feed_status("<rss><channel><item>")
        self.assertEqual(items, []); self.assertTrue(err.startswith("malformed_feed"))
        obs, reason = inspect_route(ROUTE, ["gara"], set(),
            fetch_fn=lambda u: (_ for _ in ()).throw(type("E", (Exception,), {"code": 404})())
            if u.endswith("robots.txt") else "<rss><broken")
        self.assertEqual(obs, []); self.assertTrue(reason.startswith("malformed_feed"))

    def test_sitemap_full_coverage(self):
        pages = "".join(f"<url><loc>https://notimercio.ec/p{i}</loc></url>" for i in range(700))
        pages += "<url><loc>https://notimercio.ec/que-gara-vecino</loc></url>"
        sm = f"<urlset>{pages}</urlset>"
        route = dict(ROUTE, kind="sitemap", url="https://notimercio.ec/sitemap.xml")
        obs, reason = inspect_route(route, [{"expression": "gara", "city": "Cuenca"}],
            set(), fetch_fn=lambda u: (_ for _ in ()).throw(type("E", (Exception,), {"code": 404})())
            if u.endswith("robots.txt") else sm)
        self.assertEqual(len(obs), 1); self.assertIn("scanned_701", reason)

    def test_empty_queue_no_crash(self):
        dp = plan(records=[], offset=0, limit=24)
        self.assertEqual(dp["items"], []); self.assertEqual(dp["next_offset"], 0)

    def test_truncated_state_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "state.json"
            save(p, {"jobs": {}, "observations": [{"id": "1"}], "runs": []})
            good = p.read_text()
            p.write_text(good[:20])  # truncated
            with self.assertRaises(Exception):
                load_state(p)
            self.assertEqual(p.read_text(), good[:20])  # untouched
            save(p, {"jobs": {}, "observations": [], "runs": []})
            self.assertEqual(load_state(p)["observations"], [])

    def test_holdout_pending_rights_gated(self):
        base = {"expression": "gara", "city": "Cuenca", "creator_family": "X Radio",
                "url": "https://x.example", "rights": "aggregate-only", "split": "research"}
        self.assertFalse(vet(dict(base, holdout=True), set())[0])
        self.assertFalse(vet(dict(base, split="holdout"), set())[0])
        self.assertFalse(vet(dict(base, rights_status="pending"), set())[0])
        self.assertFalse(vet(dict(base, rights="pending-rights"), set())[0])
        route = dict(ROUTE, holdout=True)
        obs, reason = inspect_route(route, ["gara"], set(), fetch_fn=fake_fetch)
        self.assertEqual(obs, []); self.assertIn("holdout", reason)

    def test_reviewer_privacy_and_stale_hood(self):
        rev = (ROOT / "reviewer.html").read_text()
        self.assertIn('name:consent?snapName:""', rev)
        self.assertIn('age:consent?snapAge:""', rev)
        self.assertIn('neighborhood:consent?g.neighborhood:""', rev)
        self.assertIn("hoodByPlace", rev)
        self.assertEqual(rev, (ROOT / "reviewer-visual-v47.html").read_text())

if __name__ == "__main__":
    unittest.main()
