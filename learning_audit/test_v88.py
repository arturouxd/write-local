import unittest
from datetime import date

from challenges import run_challenges
from learning import (benchmark_reserve_audit, correction_ledger,
                      disagreement_summary, privacy_lifecycle, proof_card,
                      reviewer_sample, scorecard, unattended_audit)
from origins import gate
from plan import build
from rights import audit as rights_audit, classify_note


class RightsCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rights = rights_audit()

    def test_registry_never_clears(self):
        reg = self.rights["registry"]
        self.assertEqual(reg["total"], 339)
        self.assertEqual(reg["missing_access_notes"], 250)
        self.assertEqual(reg["cleared_for_inspection"], 0)
        self.assertTrue(all(not r["cleared_for_inspection"]
                            for r in reg["rows"]))
        self.assertEqual(self.rights["permission_claim"], "none_inferred")

    def test_city_scope_and_blocked(self):
        reg = self.rights["registry"]
        self.assertEqual(reg["city_scoped"] + reg["city_scope_missing"], 339)
        self.assertEqual(reg["city_scope_missing"], 41)
        self.assertEqual(reg["blocked_reason_counts"]["url_not_https"], 8)
        self.assertEqual(reg["blocked_reason_counts"]["no_url_recorded"], 2)

    def test_configured_inputs_mapped_not_cleared(self):
        # v100: seven routes cleared by documented CC BY-NC-SA
        # licences (same family); every other input uncleared, none inferred.
        cfg = self.rights["configured_inputs"]
        self.assertEqual((cfg["total"], cfg["cleared"]), (25, 7))
        cleared = [i for i in cfg["items"] if i["cleared_for_inspection"]]
        self.assertEqual([i["id"] for i in cleared],
                         ["r-ucacue-oactiva-feed", "r-ucacue-killkana-feed",
                          "r-ucacue-decisiongerencial-feed", "r-daya-uazuay-feed",
                          "r-udalaw-uazuay-feed", "r-cuenca-como-vamos-feed",
                          "r-mendoza-ciudad-ckan-feed"])
        self.assertTrue(all(i["missing_gate_fields"] == [] for i in cleared))
        for item in cfg["items"]:
            if item["cleared_for_inspection"]:
                continue
            self.assertEqual(item["gate"], "not_cleared_for_research")
            self.assertIn("rights_ref", item["missing_gate_fields"])
            self.assertIn("consent", item["missing_gate_fields"])

    def test_note_classification_never_clears(self):
        self.assertEqual(classify_note(None), "missing")
        self.assertEqual(classify_note("CC BY-NC 4.0"),
                         "explicit_open_license_note_unverified")
        self.assertEqual(classify_note("public read; aggregate only"),
                         "aggregate_only_note")

    def test_av_and_everyday_gaps_honest(self):
        av = self.rights["audiovisual_access"]
        self.assertEqual(av["configured_caption_links"], 0)
        self.assertEqual(av["speaker_turns_verified"], 0)
        self.assertIsNone(av["transcript_error_rate"])
        for city in ("EC/Cuenca", "AR/Mendoza"):
            missing = self.rights["everyday_coverage"]["pilot_cities"][city][
                "everyday_categories_missing"]
            for category in ("menus", "marketplaces", "community_groups"):
                self.assertIn(category, missing)

    def test_verification_queue_pilot_first(self):
        queue = self.rights["verification_queue"]
        self.assertEqual(queue[0]["kind"], "configured_input")
        self.assertTrue(any(q.get("city") in ("Cuenca", "Mendoza")
                            for q in queue))


class Challenges(unittest.TestCase):
    def test_all_probes_pass(self):
        result = run_challenges()
        self.assertTrue(result["all_pass"], result["cases"])
        self.assertEqual(result["passed"], result["total"])
        self.assertFalse(result["production_use"])

    def test_ai_output_gate_regression(self):
        meta = dict(split="research", holdout=False, rights="aggregate-only",
                    rights_status="cleared", visibility="public",
                    access_ok=True, consent="verified",
                    creator_family="x", url="https://example.org",
                    city="Cuenca", country="EC", id="x", platform="x",
                    rights_ref="synthetic", ai_output=True)
        self.assertEqual(gate(meta), "ai_output_not_evidence")


class LearningLoop(unittest.TestCase):
    def test_reviewer_sample_reproducible_and_balanced(self):
        items = [dict(sense_id=f"{city}-s{i}", place=city, priority=i % 5,
                      risk=(i % 7 == 0))
                 for i in range(20) for city in ("EC/Cuenca", "AR/Mendoza")]
        a = reviewer_sample(items, "seed-1", 8, 4)
        b = reviewer_sample(items, "seed-1", 8, 4)
        self.assertEqual(a, b)
        self.assertEqual(len(a["sample"]), 12)
        self.assertEqual(len({x["sense_id"] for x in a["sample"]}), 12)
        random_cities = [x["place"] for x in a["sample"]
                         if x["stratum"] == "random"]
        self.assertEqual(random_cities.count("EC/Cuenca"), 4)
        self.assertFalse(a["research_blocked_on_reviewers"])

    def test_disagreement_preserved(self):
        summary = disagreement_summary(
            [{"grade": "local"}, {"grade": "local"}, {"grade": "risky"}])
        self.assertTrue(summary["dissent_preserved"])
        self.assertFalse(summary["majority_is_truth"])

    def test_correction_ledger_idempotent_and_linked(self):
        event = dict(id="e1", kind="correction", cause="city_swap",
                     affected_claims=["sense-a", "sense-b"])
        ledger = correction_ledger([event, dict(event),
                                    dict(id="e2", kind="abstention",
                                         cause="weak_evidence",
                                         affected_claims=["sense-a"])])
        self.assertEqual(len(ledger["events"]), 2)
        self.assertEqual(ledger["affected_claim_counts"]["sense-a"], 2)
        self.assertFalse(ledger["single_edit_is_truth"])
        with self.assertRaises(ValueError):
            correction_ledger([event, dict(event, cause="other")])

    def test_proof_card_unknowns_stay_unknown(self):
        plan = build(date(2026, 12, 22))
        card = proof_card(plan["claims"][0])
        self.assertEqual(card["decision"], "abstain")
        self.assertFalse(card["production_use"])
        self.assertFalse(card["comprehension_tested"])
        self.assertIn("benchmark not passed", card["limits"][1])

    def test_scorecard_fixed_denominators_no_fabrication(self):
        card = scorecard(date(2026, 12, 22), checklist_verified=11)
        self.assertEqual(card["records"]["total"], 438)
        self.assertEqual(card["records"]["usable_in_production"], 0)
        self.assertIsNone(card["accuracy"])
        self.assertIsNone(card["autonomy_rate"])
        self.assertEqual(card["sources"]["cleared_for_inspection"], 0)
        self.assertTrue(card["pilot"]["all_abstain"])

    def test_benchmark_reserve_not_ready(self):
        reserve = benchmark_reserve_audit()
        self.assertEqual(reserve["holdout_audit"]["pure_holdout"], 2)
        self.assertFalse(reserve["pass_claimed"])
        self.assertEqual(reserve["usable_in_production"], 0)
        self.assertEqual(len(reserve["criteria_sha256"]), 64)

    def test_unattended_proof_requires_real_ledger(self):
        self.assertFalse(unattended_audit([])["proof_complete"])
        runs = [dict(run_id=str(i), trigger="schedule", outcome="success",
                     chat_intervention=False, restart_recovered=True,
                     replay_no_duplicates=True, blocked_recovered=True)
                for i in range(2)]
        self.assertTrue(unattended_audit(runs)["proof_complete"])

    def test_privacy_lifecycle(self):
        sub = dict(idempotency_key="k1", name="Ana", content="hola",
                   attribution_consent=False)
        result = privacy_lifecycle([sub, dict(sub)])
        self.assertEqual(len(result["records"]), 1)  # retry deduped
        record = next(iter(result["records"].values()))
        self.assertIsNone(record["attribution"])  # no consent, no name
        withdrawn = privacy_lifecycle(
            [dict(sub, attribution_consent=True, withdraw=True)])
        record = next(iter(withdrawn["records"].values()))
        self.assertTrue(record["withdrawn"])
        self.assertFalse(record["content_retained"])
        self.assertIsNone(record["attribution"])
        self.assertTrue(withdrawn["recovered_ok"])
        with self.assertRaises(ValueError):
            privacy_lifecycle([sub, dict(sub, content="changed")])


if __name__ == "__main__":
    unittest.main()
