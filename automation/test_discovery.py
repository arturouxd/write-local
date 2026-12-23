import unittest
from discovery import (access_registry, integration_ready, parameters, plan,
                       queries_for, variants)

class Discovery(unittest.TestCase):
    def test_parameters_expanded(self):
        p = parameters()
        self.assertEqual(p["expressions"], 438)
        self.assertEqual(p["smallest_required_scope"], "city")
        self.assertFalse(p["neighborhood_required"])
        self.assertEqual(p["query_templates"], 19)  # neighborhood template removed v86
        self.assertGreater(p["generated_queries_total"], 5000)
    def test_cuenca_mendoza_first(self):
        items = plan(limit=10)["items"]
        self.assertTrue(all(i["city"] in ("Cuenca","Mendoza") for i in items))
        self.assertTrue(all(i["qualifying_for_tier"] is False for i in items))
    def test_rotation(self):
        a, b = plan(offset=0, limit=5), plan(offset=5, limit=5)
        self.assertNotEqual([i["expression"] for i in a["items"]],
                            [i["expression"] for i in b["items"]])
    def test_queries_variants(self):
        self.assertIn("caldosa", variants("caldoso"))
        qs = queries_for({"expression":"chendo","place":{"city":"Cuenca"}})
        self.assertTrue(any("podcast transcript" in q for q in qs))
        self.assertTrue(any("#" in q for q in qs))
    def test_access_registry_339(self):
        a = access_registry()
        self.assertEqual(a["registered_sources"], 339)
        self.assertGreaterEqual(len(a["routes"]), 10)
    def test_integration_criteria(self):
        ok, missing = integration_ready({"url":"https://x","creator_family":"f",
            "city":"Cuenca","expression":"chendo","date":"2026-01-01",
            "locator":"t=00:01:00","rights":"aggregate-only",
            "explicit_natural":True,"context":"possible_natural_use_needs_review"})
        self.assertTrue(ok); self.assertEqual(missing, [])
        ok2, missing2 = integration_ready({"expression":"chendo"})
        self.assertFalse(ok2); self.assertIn("explicit_natural", missing2)

if __name__ == "__main__":
    unittest.main()
