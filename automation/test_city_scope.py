import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

from discovery import NEIGHBORHOODS, parameters, plan, queries_for
import confidence
from checker import check
sys.path.insert(0, str(ROOT / "tools"))
from benchmark import classify_error


class CityScope(unittest.TestCase):
    def test_default_discovery_is_city_scoped_not_neighborhood_targeted(self):
        record = {"expression": "chendo", "place": {"country": "EC", "city": "Cuenca", "neighborhood": None}}
        queries = queries_for(record)
        self.assertTrue(queries)
        self.assertTrue(all("Cuenca" in q or "#" in q for q in queries))
        for hood in NEIGHBORHOODS["Cuenca"]:
            self.assertFalse(any(hood in q for q in queries), hood)

    def test_neighborhood_query_only_bonus_with_record_evidence(self):
        record = {"expression": "chendo", "place": {"country": "EC", "city": "Cuenca", "neighborhood": "El Vergel"}}
        queries = queries_for(record)
        self.assertTrue(any("El Vergel" in q and "Cuenca" in q for q in queries))

    def test_plan_and_parameters_never_require_neighborhood(self):
        item = plan(limit=1)["items"][0]
        self.assertEqual(item["required_scope"], "city")
        self.assertFalse(item["neighborhood_required"])
        self.assertIn(item["neighborhood_status"],
                      {"optional_bonus_evidence_present", "optional_insufficient_coverage"})
        params = parameters()
        self.assertEqual(params["smallest_required_scope"], "city")
        self.assertFalse(params["neighborhood_required"])
        self.assertEqual(params["neighborhood_role"],
                         "optional_bonus_only_with_real_evidence")

    def test_confidence_missing_neighborhood_is_insufficient_not_gate(self):
        summary = confidence.summary("chendo", "EC", city="Cuenca", neighborhood="El Vergel")
        self.assertEqual(summary["place_scope"]["smallest_required_scope"], "city")
        self.assertFalse(summary["place_scope"]["neighborhood_required"])
        self.assertEqual(
            summary["place_scope"]["neighborhood_claim_without_exact_evidence"],
            "insufficient_coverage_no_claim")
        for match in summary["matched"]:
            self.assertFalse(match["place_scope"]["neighborhood_required"])
            self.assertIn(match["place_scope"]["neighborhood_claim"],
                          {"exact_evidence_present", "insufficient_coverage_no_claim"})

    def test_benchmark_and_confidence_data_are_city_scoped(self):
        conf = json.loads((ROOT / "data/confidence.json").read_text())
        self.assertEqual(conf["policy"]["smallest_required_scope"], "city")
        self.assertFalse(conf["policy"]["neighborhood_required"])
        self.assertTrue(all(not r["neighborhood_required"] for r in conf["records"]))
        bench = json.loads((ROOT / "data/benchmark-pack.json").read_text())
        self.assertEqual(bench["smallest_required_scope"], "city")
        self.assertFalse(bench["neighborhood_required"])
        self.assertTrue(all(i["required_scope"] == "city" and not i["neighborhood_required"]
                            for i in bench["items"]))

    def test_reviewer_neighborhood_optional_and_consent_preserved(self):
        reviewer = (ROOT / "reviewer.html").read_text()
        visual = (ROOT / "reviewer-visual-v47.html").read_text()
        self.assertEqual(reviewer, visual)
        self.assertIn("Neighborhood (optional)", reviewer)
        self.assertIn('neighborhood:consent?g.neighborhood:""', reviewer)

    def test_benchmark_hood_mismatch_is_not_extraction_error(self):
        expected = {"sense": "calm", "place": {"country": "AR", "city": "Mendoza", "neighborhood": "Centro"}, "strand_keys": ["a"], "tier": "candidate"}
        predicted = {**expected, "place": {"country": "AR", "city": "Mendoza", "neighborhood": None}}
        self.assertEqual(classify_error(expected, predicted), "none")
        predicted["place"] = {"country": "AR", "city": "Córdoba", "neighborhood": None}
        self.assertEqual(classify_error(expected, predicted), "extraction")

    def test_required_scope_always_city_and_exact_hood_needs_provenance(self):
        conf = json.loads((ROOT / "data/confidence.json").read_text())
        self.assertTrue(all(r["required_scope"] == "city" for r in conf["records"]))
        self.assertTrue(all(r["city_claim"] == "insufficient_coverage_no_claim"
                            for r in conf["records"] if not r["place"].get("city")))
        weak = {"place": {"country": "EC", "city": "Cuenca", "neighborhood": "Centro"},
                "tier": "insufficient", "qualifying_strands": 0, "strand_keys": []}
        self.assertEqual(confidence.place_scope(weak, "Centro")["neighborhood_claim"],
                         "insufficient_coverage_no_claim")

    def test_checker_other_city_form_is_not_city_evidence(self):
        # Find a same-country entry with a recorded city, then check it for
        # a different city: it must not appear as conserved city evidence.
        entries = json.loads((ROOT / "data/ecuador-seed.json").read_text())
        entry = next((e for e in entries if (e.get("place") or {}).get("city")), None)
        if entry is None:
            self.skipTest("no city-scoped Ecuador seed entry")
        term = entry["term"].split("/")[0].split("(")[0].strip()
        result = check(f"Hola, {term}.", "EC", "informal", city="Quito", neighborhood="Centro")
        self.assertFalse(any(c["term"] == term.lower() for c in result["conserved_local_forms"]
                             if c.get("evidence_scope") == "city"))
        self.assertEqual(result["place_scope"]["required_scope"], "city")
        self.assertFalse(result["place_scope"]["neighborhood_required"])

    def test_reviewer_identity_keys_are_city_only(self):
        reviewer = (ROOT / "reviewer.html").read_text()
        self.assertIn('function placeGroupKey(country,city,hood){return [country,canonicalCity(country,city),""]', reviewer)
        self.assertIn('function placeKey(term){const c=curCountry();return [c,canonicalCity(c,curCity()),"",term]', reviewer)
        self.assertNotIn('p.hood===hood', reviewer)

    def test_localize_claim_language_is_city_scoped(self):
        server = (ROOT / "server.py").read_text()
        self.assertIn("City is the smallest required proof scope", server)
        self.assertIn("optional_context_insufficient_evidence_no_claim", server)
        self.assertIn('"neighborhood_required": False', server)


if __name__ == "__main__":
    unittest.main()
