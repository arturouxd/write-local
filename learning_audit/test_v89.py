import unittest

from v89 import (reserve_fresh_families, rights_sample_worksheet,
                 unattended_proof_from_log, validate_rights_reference)

GOOD = {"source_id": "x", "city": "Cuenca", "country": "EC",
        "rights_ref": "https://example.org/terms",
        "licence_or_terms": "CC BY 4.0", "aggregate_research_use": True,
        "consent_basis": "public licence", "checked_on": "2026-12-22",
        "checked_by": "reviewer", "expires_on": "2027-12-23", "revoked": False}


class RightsSampleTest(unittest.TestCase):
    def test_worksheet_starts_unverified_uncleared(self):
        sheet = rights_sample_worksheet(limit=5)
        self.assertEqual(sheet["sample_size"], 5)
        self.assertEqual(sheet["cleared"], 0)
        self.assertTrue(all(not r["cleared_for_inspection"]
                            and r["status"] == "unverified"
                            for r in sheet["rows"]))

    def test_complete_reference_clears(self):
        self.assertTrue(validate_rights_reference(GOOD)
                        ["cleared_for_inspection"])

    def test_public_availability_never_clears(self):
        bad = dict(GOOD, aggregate_research_use=None)
        result = validate_rights_reference(bad)
        self.assertFalse(result["cleared_for_inspection"])
        self.assertIn("aggregate_use_not_explicitly_allowed",
                      result["blocked_reasons"])

    def test_non_https_and_future_date_blocked(self):
        bad = dict(GOOD, rights_ref="http://example.org/terms",
                   checked_on="2999-01-01")
        reasons = validate_rights_reference(bad)["blocked_reasons"]
        self.assertIn("rights_ref_not_https", reasons)
        self.assertIn("checked_on_in_future", reasons)


class ReserveTest(unittest.TestCase):
    def test_known_and_duplicate_families_excluded(self):
        cands = [{"family": "Known", "city": "Cuenca", "country": "EC"},
                 {"family": "Fresh", "city": "Cuenca", "country": "EC"},
                 {"family": "fresh", "city": "Cuenca", "country": "EC"}]
        out = reserve_fresh_families(cands, ["known"], seed="s")
        reasons = [e["reason"] for e in out["excluded"]]
        self.assertIn("known_family_not_fresh", reasons)
        self.assertIn("duplicate_family", reasons)
        self.assertFalse(out["pass_claimed"])
        self.assertEqual(out["usable_in_production"], 0)

    def test_assignment_deterministic_and_not_ready_below_min(self):
        cands = [{"family": f"fam{i}", "city": "Mendoza", "country": "AR"}
                 for i in range(20)]
        a = reserve_fresh_families(cands, [], seed="seed1")
        b = reserve_fresh_families(cands, [], seed="seed1")
        self.assertEqual([r["family"] for r in a["holdout"]],
                         [r["family"] for r in b["holdout"]])
        self.assertFalse(a["ready_to_grade"])


class UnattendedProofTest(unittest.TestCase):
    LOG = ('{"run_id":"aaaaaaaa","trigger":"schedule","outcome":"success","chat_intervention":false,"replay_no_duplicates":true}\nblind_family_reserved family_duplicate\n'
           '{"run_id":"cccccccc","trigger":"schedule","outcome":"success","chat_intervention":false,"replay_no_duplicates":true}\n')

    def test_log_facts_extracted_honestly(self):
        proof = unattended_proof_from_log(self.LOG)
        self.assertEqual(proof["unique_run_ids"], 2)
        self.assertTrue(proof["replay_no_duplicates"])
        self.assertEqual(proof["blind_rejections_logged"], 1)
        # No restart/blocked recovery in log: proof stays open.
        self.assertFalse(proof["proof_complete"])

    def test_proof_completes_only_with_recovery_evidence(self):
        proof = unattended_proof_from_log(
            self.LOG + '{"run_id":"eeeeeeee","trigger":"schedule","outcome":"success","chat_intervention":false,"restart_recovered":true,"blocked_recovered":true}\n')
        self.assertTrue(proof["proof_complete"])


if __name__ == "__main__":
    unittest.main()
