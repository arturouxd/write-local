"""Minga v91 bug hunt regressions (v92 reliability). Offline only."""
import json, pathlib, sys, tempfile, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/"learning_audit"))
from collections import Counter
import discovery, engine, fetch_routes as fr, policy
from learning import privacy_lifecycle, scorecard
import v89, v90, v91
DECISION={"status":"cleared","aggregate_research_use":True,"rights_ref":"https://example.org/terms","consent_basis":"test","checked_on":"2026-12-23","checked_by":"test","expires_on":"2027-12-23","revoked":False}
FEED='<rss><channel><item><title>Que gara vecino</title><link>https://example.ec/a</link><description>habla local</description></item></channel></rss>'
def stub_factory(calls):
    def stub(url):
        calls.append(url)
        return "User-agent: *\nAllow: /\n" if url.endswith("robots.txt") else FEED
    return stub
class V92(unittest.TestCase):
    def route(self,**kw):
        r={"id":"r","kind":"rss","city":"Cuenca","country":"Ecuador","creator_family":"Example EC","url":"https://example.ec/feed/","rights":"aggregate-only","split":"research","rights_decision":DECISION}
        r.update(kw); return r
    def test01_country_names_and_mismatch(self):
        for country in ("EC","Ecuador"):
            calls=[]; obs,reason=fr.inspect_route(self.route(),[{"expression":"gara","city":"Cuenca","country":country}],set(),fetch_fn=stub_factory(calls))
            self.assertEqual(len(obs),1,country); self.assertTrue(calls)
        calls=[]; obs,reason=fr.inspect_route(self.route(),[{"expression":"gara","city":"Cuenca","country":"AR"}],set(),fetch_fn=stub_factory(calls))
        self.assertEqual(obs,[]); self.assertEqual(calls,[]); self.assertIn("geography_mismatch",reason)
        # Full configured rotation: uncleared routes make zero requests;
        # v98 the three licence-cleared UCACUE Cuenca routes are the only fetchers.
        calls=[]; counts=Counter(); records=discovery.load_records(); offsets=set(); off=0
        while off not in offsets:
            offsets.add(off); p=discovery.plan(records,offset=off,limit=24)
            for route in fr.load_routes():
                _,status=fr.inspect_route(route,p["items"],set(),fetch_fn=stub_factory(calls)); counts[status.split(":")[0]]+=1
            off=p["next_offset"]
        self.assertTrue(calls); self.assertTrue(all(any(h in c for h in ("ucacue.edu.ec","uazuay.edu.ec","ciudaddemendoza.gob.ar")) for c in calls),calls)
        self.assertEqual(sum(counts.values()),1095)
    def test02_permission_controls_intake(self):
        calls=[]; obs,reason=fr.inspect_route(self.route(rights_decision=None),["gara"],set(),fetch_fn=stub_factory(calls))
        self.assertEqual((obs,calls),([],[])); self.assertIn("rights_decision",reason)
        targets=json.loads((pathlib.Path(__file__).parent/"targets.json").read_text())
        calls=[]; state={"jobs":{},"observations":[],"runs":[]}
        engine.run_cycle(targets,state,fetch_fn=stub_factory(calls)); self.assertEqual(calls,[])
    def test03_revoked_expired_rights(self):
        good={"source_id":"x","city":"Cuenca","country":"EC","rights_ref":"https://example.org/terms","licence_or_terms":"explicit","aggregate_research_use":True,"consent_basis":"publisher","checked_on":"2026-12-23","checked_by":"test","expires_on":"2027-12-23","revoked":False}
        self.assertTrue(v89.validate_rights_reference(good)["cleared_for_inspection"])
        for change in ({"revoked":True},{"expires_on":"2025-01-01"}):
            out=v89.validate_rights_reference(dict(good,**change)); self.assertFalse(out["cleared_for_inspection"])
    def test04_reserved_caption_never_fetched(self):
        blind=next("fixture-"+str(i) for i in range(200) if policy.blind_reserved("fixture-"+str(i)))
        with tempfile.TemporaryDirectory() as d:
            tr=pathlib.Path(d)/"tr.json"; state=pathlib.Path(d)/"state.json"
            tr.write_text(json.dumps([{"id":"s","expression":"gara","city":"Cuenca","country":"EC","creator_family":blind,"url":"https://example.org/a","caption_url":"https://example.org/cap","rights":"aggregate-only","split":"research","rights_decision":DECISION}]))
            calls=[]; old=engine.fetch; engine.fetch=stub_factory(calls)
            try:
                argv=sys.argv; sys.argv=["engine","--targets",d+"/none","--state",str(state),"--transcript-targets",str(tr)]
                # routes uncleared: also zero calls; isolate transcript by empty routes via monkeypatch
                old_routes=engine.load_routes; engine.load_routes=lambda:[]
                try: engine.main()
                finally: engine.load_routes=old_routes; sys.argv=argv
            finally: engine.fetch=old
            self.assertEqual(calls,[])
    def test05_recovery_not_certified_from_failed_manual(self):
        out=v90.unattended_status('manual run_id=aaaaaaaaaaaaaaaa manual run_id=bbbbbbbbbbbbbbbb restart_recovered=false blocked_recovered=false no duplicates check failed')
        self.assertFalse(out["proof_complete"]); self.assertEqual(out["scheduled_successful_runs"],0)
        raw="\n".join(json.dumps({"run_id":i,"log":[]}) for i in ["411db616","5b2c439a","4583d367"])
        self.assertEqual(v90.unattended_status(raw)["unique_run_ids"],3)
        self.assertFalse(v90.unattended_status(raw)["proof_complete"])
    def test06_weekly_nested_and_empty(self):
        a=scorecard("2026-12-23",11); b=json.loads(json.dumps(a))
        b["records"]["tiers"]["insufficient"]-=1; b["records"]["tiers"]["candidate"]+=1
        out=v91.weekly_delta_guard(a,b); self.assertEqual(out["delta"]["insufficient"],-1); self.assertEqual(out["delta"]["candidate"],1)
        self.assertIsNone(v91.weekly_delta_guard({},{})["learning_claim"])
    def test07_benchmark_both_cities_distinct_ids(self):
        cands=[{"family":"sim"+str(i),"city":"Cuenca","country":"EC"} for i in range(70)]
        out=v89.reserve_fresh_families(cands,set(),"demo",holdout_percent=50,min_per_city=10)
        self.assertFalse(out["ready_to_grade"]); self.assertEqual(out["holdout_per_city"]["AR/Mendoza"],0)
        plan=v91.benchmark_intake_plan(2,pure_by_city={"EC/Cuenca":2,"AR/Mendoza":2})
        self.assertFalse(plan["ready_to_grade"])  # caller counts unverified
    def test08_forecast_matched_only(self):
        fc=[{"id":"one","sense_id":"one","city":"Cuenca","country":"EC","due":"2026-01-01"},{"id":"two","sense_id":"two","city":"Mendoza","country":"AR","due":"2026-01-01"}]
        self.assertEqual(v90.forecast_revisits(fc,"2027-01-01",["unrelated"])["judgeable"],0)
        ev=[{"sense_id":"one","city":"Cuenca","country":"EC","family_id":"f1","observed_on":"2026-06-01","independent":True,"unseen":True}]
        self.assertEqual(v90.forecast_revisits(fc,"2027-01-01",ev)["judgeable"],1)
    def test09_privacy_withdrawal_linked(self):
        s={"idempotency_key":"1","name":"Example","content":"Synthetic","attribution_consent":True}
        for events in ([s,dict(s,withdraw=True)],[s,dict(s,idempotency_key="2",withdraw=True)],[s,dict(s,idempotency_key="2",withdraw=True),dict(s,idempotency_key="2",withdraw=True)]):
            recs=list(privacy_lifecycle(events)["records"].values())
            self.assertEqual(len(recs),1); self.assertTrue(recs[0]["withdrawn"]); self.assertFalse(recs[0]["content_retained"]); self.assertIsNone(recs[0]["attribution"])
    def test10_partial_state_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"state.json"; p.write_text('{"discovery_offset":24}')
            with self.assertRaises(ValueError): engine.load_state(p)
            self.assertEqual(p.read_text(),'{"discovery_offset":24}')
            with self.assertRaises(ValueError): engine.save(p,{"discovery_offset":24})
if __name__=="__main__": unittest.main()
