import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import run_cycle
from policy import blind_reserved, classify_context, vet

PAGE = "<p>En Cuenca el caldoso es una palabra muy usada en la jerga local de la ciudad.</p><p>Texto sin relacion alguna con el tema buscado aqui.</p>"
DECISION={"status":"cleared","aggregate_research_use":True,"rights_ref":"https://example.org/terms","consent_basis":"synthetic_test","checked_on":"2026-12-23","checked_by":"test","expires_on":"2027-12-23","revoked":False}
T = [{"id":"t1","expression":"caldoso","city":"Cuenca","creator_family":"Radio X","url":"https://example.com/a","rights":"aggregate-only","split":"research","rights_decision":DECISION}]

class Engine(unittest.TestCase):
    def test_cycle_and_replay_no_duplicates(self):
        s = {"jobs":{},"observations":[],"runs":[]}
        run_cycle(T, s, fetch_fn=lambda u: PAGE)
        n = len(s["observations"]); self.assertGreaterEqual(n, 1)
        run_cycle(T, s, fetch_fn=lambda u: PAGE)
        self.assertEqual(len(s["observations"]), n)
        self.assertTrue(all(o["production_use"] is False for o in s["observations"]))
    def test_blocked_retries_not_crashes(self):
        s = {"jobs":{},"observations":[],"runs":[]}
        def boom(u): raise OSError("blocked")
        run_cycle(T, s, fetch_fn=boom)
        self.assertEqual(s["jobs"]["t1"]["status"], "blocked")
        self.assertIn("retry_after", s["jobs"]["t1"])
    def test_context_mention_not_natural(self):
        self.assertEqual(classify_context("caldoso significa algo en la jerga", "caldoso"), "mention_or_list")
        self.assertEqual(classify_context("nunca se dice caldoso aqui", "caldoso"), "counter_evidence")
    def test_vet_rights_and_blind(self):
        ok, r = vet({"expression":"x","city":"Cuenca","creator_family":"Radio X","url":"https://e.com","rights":"full","split":"research"}, set())
        self.assertFalse(ok)
        fam = next(f"fam{i}" for i in range(50) if blind_reserved(f"fam{i}"))
        ok, r = vet({"expression":"x","city":"Cuenca","creator_family":fam,"url":"https://e.com","rights":"aggregate-only","split":"research"}, set())
        self.assertFalse(ok); self.assertIn("blind", r)

if __name__ == "__main__":
    unittest.main()
