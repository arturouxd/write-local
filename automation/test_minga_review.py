"""Offline regression contract for the 916dcfa patch. No network or live state."""
import json
import unittest
from unittest.mock import patch
import conversation_learning as cl
import listening
from research_feedback import assess
from test_conversation import RECORDS, Reader, cfg, source, TEXT


class IndependentReview(unittest.TestCase):
    def setUp(self):
        guard = patch("socket.socket.connect", side_effect=AssertionError("offline only"))
        guard.start()
        self.addCleanup(guard.stop)

    def inspect(self, line=TEXT, **flags):
        s = source(**flags)
        reader = Reader({s["url"]: line})
        state = {"observations": []}
        stats, _ = listening.cycle(state, RECORDS, "r1", cfg(s), reader)
        result, _ = assess(state["observations"], stats["conversation_targets"], RECORDS, "r1")
        return reader.calls, state, result

    def blocked(self, flag):
        calls, state, _ = self.inspect(**{flag: True})
        self.assertEqual(calls, [], "No requests, including robots, before eligibility")
        self.assertFalse(state["observations"])

    def test_restricted(self):
        self.blocked("restricted")

    def test_waiting(self):
        self.blocked("waiting_permission")

    def test_payment(self):
        self.blocked("requires_payment")

    def test_payment_alias(self):
        self.blocked("payment_required")

    def test_synthetic(self):
        self.blocked("synthetic")

    def test_allowed_control(self):
        calls, state, _ = self.inspect()
        self.assertTrue(calls)
        self.assertTrue(state["observations"])
        self.assertTrue(all(o["production_use"] is False for o in state["observations"]))

    def test_other_sense(self):
        _, state, result = self.inspect("[p.1] El caballo es manso y tranquilo.")
        self.assertEqual(result["research_candidates"], 0)
        for o in state["observations"]:
            self.assertNotEqual(o["dimensions"]["meaning"], RECORDS[0]["sense"])

    def test_reported(self):
        _, _, r = self.inspect("[p.1] El periodista dijo que era un manso trabajo.")
        self.assertEqual(r["research_candidates"], 0)

    def test_ad(self):
        _, _, r = self.inspect("[p.1] Comprá ahora, manso descuento.")
        self.assertEqual(r["research_candidates"], 0)

    def test_positive_wording(self):
        self.assertNotEqual(cl.reception("Esa palabra me encanta.")["response_type"],
                            "objection_to_wording")

    def test_objection_control(self):
        self.assertEqual(cl.reception("Prefiero que me trate de usted.")["response_type"],
                         "objection_to_wording")

    def test_decline_control(self):
        self.assertEqual(cl.reception("Hoy no puedo.")["appropriateness"], "unknown")

    def queued(self, count=1):
        state = {}
        cl.curiosity_enqueue(state, [dict(city="Mendoza", expression="item"+str(i),
            action="resolve_conflict") for i in range(count)], "r1")
        return json.loads(json.dumps(state))

    def test_next_cycle_only(self):
        calls = []
        cl.curiosity_execute(self.queued(), "r1", lambda *args: calls.append(args) or 1)
        self.assertFalse(calls)

    def test_budget(self):
        calls = []
        state = self.queued(7)
        cl.curiosity_execute(state, "r2", lambda *args: calls.append(args) or 1)
        self.assertGreater(len(calls), 0)
        self.assertLessEqual(len(calls), 4)
        self.assertGreaterEqual(sum(q["status"] == "queued" for q in state["research_queue"]), 3)

    def test_no_dispatch(self):
        # Adapter returns number of searches attempted, not number of results.
        state = self.queued()
        cl.curiosity_execute(state, "r2", lambda *args: 0)
        self.assertFalse(state.get("executed_searches"))
        self.assertNotEqual(state["research_queue"][0]["status"], "executed")

    def test_known_is_not_discovery(self):
        _, state, _ = self.inspect()
        self.assertEqual(cl.dashboard_counters(state, RECORDS)["new_expressions_discovered"], 0)
