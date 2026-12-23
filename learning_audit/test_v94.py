import unittest

from v94 import (cultural_context_assessment, digest_phrase_sense,
                 mine_unknown_phrases)


def obs(phrase="qué nota", family="a", city="Cuenca", **kw):
    base = {"phrase": phrase, "country": "EC", "city": city,
            "family": family, "locator": "https://example.org/1",
            "date": "2026-12-01", "rights_cleared": True}
    base.update(kw)
    return base


class MineUnknown(unittest.TestCase):
    def test_two_families_same_city_stages(self):
        out = mine_unknown_phrases([obs(), obs(family="b")], ["manso"])
        self.assertEqual(len(out["staged"]), 1)
        self.assertFalse(out["staged"][0]["production_use"])

    def test_single_family_is_lead_only(self):
        out = mine_unknown_phrases([obs(), obs()], [])
        self.assertEqual(out["staged"], [])
        self.assertEqual(len(out["leads"]), 1)

    def test_same_family_other_city_does_not_stage(self):
        out = mine_unknown_phrases(
            [obs(), obs(family="b", city="Quito")], [])
        self.assertEqual(out["staged"], [])

    def test_known_accent_folded_excluded(self):
        out = mine_unknown_phrases([obs(phrase="Mánso")], ["manso"])
        self.assertEqual(out["excluded"]["known"], 1)

    def test_uncleared_never_counts(self):
        out = mine_unknown_phrases(
            [obs(rights_cleared=False), obs(family="b")], [])
        self.assertEqual(out["staged"], [])
        self.assertEqual(out["excluded"]["uncleared_or_incomplete"], 1)

    def test_min_families_floor(self):
        with self.assertRaises(ValueError):
            mine_unknown_phrases([], [], min_families=1)


def record(**kw):
    base = {"phrase": "hacer vaca", "gloss": "pool money together",
            "kind": "idiom", "purpose": "request", "register": "informal",
            "country": "EC", "city": "Cuenca", "family": "a",
            "locator": "t=00:01:12", "date": "2026-12-01",
            "natural_use": True}
    base.update(kw)
    return base


class Digest(unittest.TestCase):
    def test_complete_natural_ready(self):
        self.assertEqual(digest_phrase_sense(record())["status"],
                         "ready_for_cross_reference")

    def test_mention_supporting_only(self):
        self.assertEqual(
            digest_phrase_sense(record(natural_use=False))["status"],
            "supporting_only_mention")

    def test_missing_fields_incomplete(self):
        out = digest_phrase_sense(record(gloss="", locator=""))
        self.assertEqual(out["status"], "incomplete")
        self.assertIn("gloss", out["missing"])

    def test_variant_needs_parent(self):
        out = digest_phrase_sense(record(kind="variant"))
        self.assertIn("variant_without_parent", out["problems"])


class Context(unittest.TestCase):
    def cell(self, v):
        return {"value": v, "locator": "t=00:02:00"}

    def test_unknown_preserved(self):
        out = cultural_context_assessment({})
        self.assertEqual(out["appropriateness"], "unknown")
        self.assertEqual(len(out["unknown"]), 8)

    def test_value_without_locator_unknown(self):
        out = cultural_context_assessment(
            {"audience": {"value": "friends"}})
        self.assertIn("audience", out["unknown"])

    def test_evidenced_context_only(self):
        out = cultural_context_assessment({
            "audience": self.cell("friends"),
            "relationship": self.cell("peers"),
            "reception": self.cell("warm")})
        self.assertEqual(out["appropriateness"],
                         "evidenced_for_this_context_only")

    def test_risk_flag_unresolved(self):
        out = cultural_context_assessment({
            "audience": self.cell("friends"),
            "relationship": self.cell("peers"),
            "reception": self.cell("warm"),
            "risk": self.cell("high")})
        self.assertEqual(out["appropriateness"], "unresolved_risk_flagged")


if __name__ == "__main__":
    unittest.main()
