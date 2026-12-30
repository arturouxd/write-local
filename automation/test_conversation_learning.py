"""Minga Autonomous Conversation Learning v1.0 acceptance tests (16)."""
import copy, json, unittest
import conversation_learning as cl
import listening
from evidence_loop import cultural_assessment
from policy import family_key, blind_reserved
from test_conversation import RECORDS, Reader, cfg, source, TEXT

def run(state, config, reader):
    return listening.cycle(state, RECORDS, "run-1", config, reader)

class Acceptance(unittest.TestCase):
    def test_01_unseen_authorized_processed(self):
        state = {"observations": []}
        stats, _ = run(state, cfg(source()), Reader())
        self.assertEqual(stats["conversation_items"], 1)
        self.assertTrue(state["observations"][0]["dimensions"]["provenance"])

    def test_02_same_twice_no_duplicate(self):
        state = {"observations": []}
        run(state, cfg(source()), Reader()); n = len(state["observations"])
        run(state, cfg(source()), Reader())
        self.assertEqual(len(state["observations"]), n)

    def test_03_republished_no_false_corroboration(self):
        twin = source(id="twin", origin_id="o2", creator_family="Twin Interview",
                      url="https://example.org/twin", city_evidence_ref="https://example.org/twin")
        state = {"observations": []}
        run(state, cfg(source(), twin), Reader(
            {"https://example.org/interview": TEXT, "https://example.org/twin": TEXT}))
        self.assertEqual(cl.dashboard_counters(state)["independent_corroborations"], 0)

    def test_04_permission_withdrawn_stops(self):
        s = source(); s["rights_decision"] = dict(s["rights_decision"], revoked=True)
        reader = Reader(); stats, _ = run({"observations": []}, cfg(s), reader)
        self.assertEqual(reader.calls, [])
        self.assertEqual(cl.classify_status(s), "RESTRICTED")

    def test_05_unknown_location_no_city(self):
        s = source(geography_status="unverified")
        reader = Reader(); run({"observations": []}, cfg(s), reader)
        self.assertEqual(reader.calls, [])

    def test_06_cuenca_spain_not_ecuador(self):
        s = source(city="Cuenca", country="ES")
        reader = Reader(); stats, _ = run({"observations": []}, cfg(s), reader)
        self.assertEqual(reader.calls, [])
        self.assertIn("geography", stats["conversation_status"][s["id"]])

    def test_07_blocked_others_continue(self):
        bad = source(id="bad", origin_id="ob", url="https://example.org/bad",
                     city_evidence_ref="https://example.org/bad")
        state = {"observations": []}
        stats, _ = run(state, cfg(bad, source()), Reader(fail=("/bad",)))
        self.assertEqual(stats["conversation_items"], 1)

    def test_08_unsupported_meaning_uncertain(self):
        d = cl.dimensions(source(), {"expression": "x"}, "x aqui", "", "possible_natural_use_needs_review")
        self.assertEqual(d["meaning"], "unknown")
        self.assertIn("meaning", d["uncertainty"])

    def test_09_contradiction_preserved_investigated(self):
        state = {"observations": []}
        stats, goals = run(state, cfg(source()), Reader(
            {"https://example.org/interview": "[p.1] Ya no se usa manso aqui.\n"}))
        self.assertEqual(goals[("mendoza", "manso")], "resolve_conflict")
        self.assertEqual(cl.dashboard_counters(state)["contradictions"], 1)

    def test_10_unknown_reception_unknown(self):
        self.assertEqual(cl.reception("")["appropriateness"], "unknown")
        a = cultural_assessment([dict(reception="unknown", locator="p.1",
                                      audience="unknown", relationship="unknown")])
        self.assertEqual(a["appropriateness"].get("unknown"), 1)

    def test_11_rejected_favor_not_inappropriate(self):
        r = cl.reception("Hoy no puedo, perdon.")
        self.assertEqual(r["response_type"], "declined_favor")
        self.assertEqual(r["appropriateness"], "unknown")
        self.assertFalse(r["reason_known"])

    def test_12_objection_wording_separate(self):
        r = cl.reception("Prefiero que me trate de usted.")
        self.assertEqual(r["response_type"], "objection_to_wording")
        self.assertTrue(r["about_wording"])

    def test_13_gap_influences_executed_search(self):
        state = {"observations": []}
        cl.curiosity_enqueue(state, [dict(city="Mendoza", expression="manso",
                                          action="seek_independent_origin")], "r1")
        calls = []
        executed = cl.curiosity_execute(state, "r2",
            lambda c, e, a: calls.append((c, e, a)) or 3)
        self.assertEqual(calls, [("Mendoza", "manso", "seek_independent_origin")])
        self.assertEqual(executed[0]["hits"], 3)
        self.assertEqual(state["research_queue"][0]["status"], "executed")

    def test_14_restart_preserves_knowledge(self):
        state = {"observations": []}
        run(state, cfg(source()), Reader())
        restored = json.loads(json.dumps(state))  # simulated restart
        self.assertEqual(len(restored["observations"]), len(state["observations"]))
        self.assertTrue(restored["knowledge_history"])

    def test_15_dashboard_persisted_actual(self):
        state = {"observations": []}
        run(state, cfg(source()), Reader())
        d = cl.dashboard_counters(json.loads(json.dumps(state)))
        self.assertEqual(d["conversations_inspected"], 1)
        self.assertEqual(d["production_ready_claims"], 0)
        self.assertIn("READY", d["sources_by_status"])

    def test_16_synthetic_never_real_evidence(self):
        s = source(synthetic=True)
        reader = Reader(); run({"observations": []}, cfg(s), reader)
        self.assertEqual(reader.calls, [])

    # Extra v1.0 checks: statuses, aliases, PDF/VTT routes
    def test_statuses_and_aliases(self):
        for name, url in [("Encuentro Educativo UNCuyo", "https://revistas.uncu.edu.ar/x"),
                          ("Revista Pucara Universidad de Cuenca", "https://publicaciones.ucuenca.edu.ec/x")]:
            fam = family_key(name, url)
            self.assertTrue(blind_reserved(fam), fam)
        self.assertEqual(cl.classify_status(source()), "READY")
        self.assertEqual(cl.classify_status(source(requires_payment=True)), "PAYMENT_REQUIRED")
        self.assertEqual(cl.classify_status(
            source(creator_family="Universidad Nacional de Cuyo")), "BLIND_RESERVED")

    def test_pdf_and_vtt_routes(self):
        pdf = b"%PDF-1.4\n1 0 obj<</Length 60>>stream\nBT (Fue un manso trabajo) Tj ET\nendstream\nendobj\n%%EOF"
        self.assertIn("[p.1]", cl.pdf_text(pdf))
        self.assertIn("manso", cl.pdf_text(pdf))
        with self.assertRaises(ValueError):
            cl.pdf_text(b"%PDF-1.4 no text")
        s = source(format="vtt")
        vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nFue un manso trabajo\n"
        state = {"observations": []}
        stats, _ = run(state, cfg(s), Reader({"https://example.org/interview": vtt}))
        self.assertEqual(stats["conversation_observations"], 1)
        self.assertEqual(state["observations"][0]["locator"], "00:00:01")

if __name__ == "__main__":
    unittest.main()
