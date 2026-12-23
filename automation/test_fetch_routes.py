import unittest
from fetch_routes import inspect_route, parse_feed, parse_sitemap, robots_allows

RSS = """<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>El chendo cuencano</title><link>https://example.ec/a</link>
<pubDate>Mon, 01 Dec 2025 10:00:00 GMT</pubDate>
<description>En el mercado dicen chendo cuando bromean.</description></item>
<item><title>Otra nota</title><link>https://example.ec/b</link>
<description>Sin la palabra buscada en el resumen largo.</description></item>
</channel></rss>"""
SITEMAP = """<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>https://example.ar/nota-el-chiflete-mendocino</loc><lastmod>2025-11-02</lastmod></url>
<url><loc>https://example.ar/otra</loc></url></urlset>"""
ROBOTS_OK = "User-agent: *\nAllow: /\n"
ROBOTS_NO_FEED = "User-agent: *\nDisallow: /feed/\n"

def fake(pages):
    def f(url):
        if url.endswith("/robots.txt"): return pages.get("robots", ROBOTS_OK)
        return pages[url]
    return f

class FetchRoutes(unittest.TestCase):
    def route(self, kind="rss", url="https://example.ec/feed/"):
        return {"id":"r1","kind":kind,"city":"Cuenca","creator_family":"Example EC","url":url,"rights":"aggregate-only","split":"research","rights_decision":{"status":"cleared","aggregate_research_use":True,"rights_ref":"https://example.org/terms","consent_basis":"synthetic_test","checked_on":"2026-12-23","checked_by":"test","expires_on":"2027-12-23","revoked":False}}
    def test_parse_feed(self):
        items = parse_feed(RSS); self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["date"][:3], "Mon")
    def test_parse_sitemap(self):
        self.assertEqual(len(parse_sitemap(SITEMAP)), 2)
    def test_rss_stages_match_not_qualifying(self):
        obs, reason = inspect_route(self.route(), ["chendo"], set(),
            fetch_fn=fake({"https://example.ec/feed/": RSS}))
        self.assertEqual(len(obs), 1)
        self.assertFalse(obs[0]["qualifying_for_tier"]); self.assertFalse(obs[0]["production_use"])
        self.assertIn("feed_item:", obs[0]["locator"]); self.assertTrue(obs[0]["date"])
    def test_robots_disallow_refused(self):
        obs, reason = inspect_route(self.route(), ["chendo"], set(),
            fetch_fn=fake({"robots": ROBOTS_NO_FEED, "https://example.ec/feed/": RSS}))
        self.assertEqual(obs, []); self.assertTrue(reason.startswith("robots_disallow"))
    def test_sitemap_slug_match_mention_only(self):
        r = {"id":"r2","kind":"sitemap","city":"Mendoza","creator_family":"Example AR","url":"https://example.ar/sitemap.xml","rights":"aggregate-only","split":"research","rights_decision":{"status":"cleared","aggregate_research_use":True,"rights_ref":"https://example.org/terms","consent_basis":"synthetic_test","checked_on":"2026-12-23","checked_by":"test","expires_on":"2027-12-23","revoked":False}}
        obs, reason = inspect_route(r, ["chiflete"], set(),
            fetch_fn=fake({"https://example.ar/sitemap.xml": SITEMAP}))
        self.assertEqual(len(obs), 1); self.assertEqual(obs[0]["context"], "mention_or_list")
        self.assertEqual(obs[0]["date"], "2025-11-02")
    def test_family_duplicate_seen_skipped(self):
        seen = {("chendo", "cuenca", "example-ec")}
        obs, _ = inspect_route(self.route(), ["chendo"], seen,
            fetch_fn=fake({"https://example.ec/feed/": RSS}))
        self.assertEqual(obs, [])
    def test_fetch_blocked_logged_not_crash(self):
        def boom(url):
            if url.endswith("/robots.txt"): return ROBOTS_OK
            raise OSError("down")
        obs, reason = inspect_route(self.route(), ["chendo"], set(), fetch_fn=boom)
        self.assertEqual(obs, []); self.assertTrue(reason.startswith("fetch_blocked"))
    def test_robots_absent_allows(self):
        class E(Exception): code = 404
        def f(url): raise E()
        ok, _ = robots_allows("https://example.ec/feed/", fetch_fn=f)
        self.assertTrue(ok)

if __name__ == "__main__": unittest.main()
