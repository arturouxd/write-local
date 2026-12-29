import copy, json, unittest
from urllib.parse import parse_qs, urlsplit
from adapters import search_adapter
from evidence_loop import gate_observations
from research_feedback import annotate, assess, authorize, steer
from test_transcript import T
from transcript import inspect_transcript

RECORD = {"expression":"chendo","place":{"country":"EC","city":"Cuenca"},"sense":"joke"}
TARGET = dict(T, country="EC", caption_url="https://example.org/source.vtt",
              city_evidence_ref="fixture", sense="joke", origin_checked=True, origin_id="one",
              rights_decision=dict(T["rights_decision"], transcript_inspection=True,
                                   expires_on="2099-12-31"))

def inspect(target, phrase="Oye, eso es chendo, no te creo."):
    obs,_ = inspect_transcript(target,"[00:03] " + phrase,set())
    annotate(target,obs)
    return gate_observations(obs,[])[0]

class Feedback(unittest.TestCase):
    def test_replay_withdrawal_and_scope(self):
        obs=inspect(TARGET)
        lead=dict(obs[0],id="lead",context="mention_or_list",transcript_target_id=None)
        original=copy.deepcopy(obs)
        result,_ = assess(obs+[lead]+obs,[TARGET],[RECORD],"run")
        self.assertEqual((result["research_candidates"],result["linked_leads"]),(1,1))
        self.assertFalse(result["production_use"])
        self.assertEqual(obs,original)
        self.assertNotIn("Oye",str(obs))
        for change in ({"city":"Mendoza"},{"country":"AR"},{"sense":"other"},
                        {"origin_checked":False},{"holdout":True},{"city_evidence_ref":None},
                        {"rights_decision":dict(TARGET["rights_decision"],revoked=True)}):
            self.assertEqual(assess(obs,[dict(TARGET,**change)],[RECORD],"run")[0]["research_candidates"],0,change)

    def test_context_and_independence(self):
        alt=dict(TARGET,creator_family="Other Test",id="alt",origin_id="two",url="https://example.org/b")
        rows=inspect(TARGET)+inspect(alt,"Mira, eso fue chendo pues.")
        def count(ts,obs=rows,r=RECORD):
            return assess(obs,ts,[r],"run")[0]["independent_pairs"]
        self.assertEqual(count([TARGET,alt]),1)
        self.assertEqual(count([TARGET,dict(alt,origin_id="one")]),0)
        self.assertEqual(count([TARGET,alt],r=dict(RECORD,conflict_gate=True)),0)
        self.assertEqual(count([TARGET,alt],inspect(TARGET)+inspect(alt)),0)
        for phrase in ("chendo significa mentira","ya no se usa chendo"):
            data,_=assess(inspect(TARGET,phrase),[TARGET],[RECORD],"r")
            self.assertEqual(data["research_candidates"],0)

    def test_metadata_is_not_transcript_permission(self):
        self.assertFalse(authorize(dict(TARGET,rights_decision=T['rights_decision'])))
        self.assertFalse(authorize(dict(TARGET,rights_decision=dict(TARGET['rights_decision'],
                                         restrictions=['aggregate_metadata_only']))))
        self.assertTrue(authorize(TARGET))

    def test_request_changes_from_evidence_without_extra_queries(self):
        lead=dict(inspect(TARGET)[0],transcript_target_id=None,context='mention_or_list')
        data,_=assess([lead],[],[RECORD],"run")
        self.assertEqual(data["research_candidates"],0)
        queue=steer([{"city":"Cuenca","expression":"chendo"}],data)
        state={}; calls=[]
        def fake(url,h,d):
            calls.append(parse_qs(urlsplit(url).query)["q"][0])
            return "{}"
        for _ in range(2):
            search_adapter("youtube_data_api",queue,set(),env={"YOUTUBE_API_KEY":"fixture"},
                           fetch_fn=fake,quota_state=state)
        self.assertEqual(calls,["chendo Cuenca entrevista","chendo Cuenca conversación"])
        self.assertEqual(state["youtube_quota_units"],200)

    def test_conflicting_cues_survive_dedupe(self):
        obs=inspect(TARGET,"Bueno, eso es chendo. [00:06] ya no se usa chendo")
        data,_=assess(obs,[TARGET],[RECORD],"run")
        self.assertEqual(data["decisions"][0]["action"],"resolve_conflict")
        self.assertEqual(data["research_candidates"],0)

    def test_engine_state_to_next_request_and_revocation(self):
        import contextlib, io, os, sys, tempfile
        from pathlib import Path
        from unittest.mock import patch
        import engine
        calls=[]
        def discovery(rows,seen,**kwargs):
            _, stats = search_adapter("youtube_data_api", rows, seen,
                env={"YOUTUBE_API_KEY":"test"}, quota_state=kwargs["route_health"],
                fetch_fn=lambda url,*args: calls.append(parse_qs(urlsplit(url).query)["q"][0]) or "{}")
            return [], [stats]
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/"state.json"
            t=Path(td)/"targets.json"
            t.write_text(json.dumps([TARGET]))
            args=["engine","--state",str(f),"--targets",td+"/empty","--transcript-targets",str(t)]
            with patch.object(sys,"argv",args), patch.dict(os.environ,{"WRITE_LOCAL_DISABLE_DISCOVERY":"0",
                "GITHUB_EVENT_NAME":"push","GITHUB_STEP_SUMMARY":""}), patch.object(engine,"load_routes",return_value=[]), \
                patch.object(engine,"load_records",return_value=[dict(RECORD,tier="candidate")]), \
                patch.object(engine,"fetch",return_value="[00:03] Oye eso es chendo pues.") as fetch, \
                patch.object(engine,"search_discovery",side_effect=discovery), \
                patch("socket.socket.connect",side_effect=AssertionError("no external access")), \
                contextlib.redirect_stdout(io.StringIO()):
                engine.main()
                engine.main()
                state=engine.load_state(f)
                self.assertEqual(len(state["observations"]),1)
                self.assertEqual(state["evidence_loop"]["learning"]["research_candidates"],1)
                self.assertEqual(calls,["chendo Cuenca","chendo Cuenca testimonio"])
                self.assertEqual(state["runs"][-1]["evidence_loop"]["counts"]["context_queries"],1)
                t.write_text(json.dumps([dict(TARGET,rights_decision=dict(TARGET["rights_decision"],revoked=True))]))
                fetch.reset_mock()
                engine.main()
                fetch.assert_not_called()
                self.assertEqual(calls[-1],"chendo Cuenca")
                state=engine.load_state(f)
                self.assertEqual(state["evidence_loop"]["learning"]["research_candidates"],0)
                self.assertEqual(state["runs"][-1]["promotions"],0)
