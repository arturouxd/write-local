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
        self.assertEqual(calls,["chendo Cuenca Ecuador entrevista","chendo Cuenca Ecuador conversación"])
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
                patch.object(engine.speech_context, "SOURCES", []), \
                patch("socket.socket.connect",side_effect=AssertionError("no external access")), \
                contextlib.redirect_stdout(io.StringIO()):
                engine.main()
                engine.main()
                state=engine.load_state(f)
                self.assertEqual(len(state["observations"]),1)
                self.assertEqual(state["evidence_loop"]["learning"]["research_candidates"],1)
                self.assertEqual(calls,['chendo Cuenca Ecuador entrevista "CC BY"',"chendo Cuenca Ecuador testimonio"])
                self.assertEqual(state["runs"][-1]["evidence_loop"]["counts"]["context_queries"],1)
                t.write_text(json.dumps([dict(TARGET,rights_decision=dict(TARGET["rights_decision"],revoked=True))]))
                fetch.reset_mock()
                engine.main()
                fetch.assert_not_called()
                self.assertEqual(calls[-1],'chendo Cuenca Ecuador transcripción "CC0"')
                state=engine.load_state(f)
                self.assertEqual(state["evidence_loop"]["learning"]["research_candidates"],0)
                self.assertEqual(state["runs"][-1]["promotions"],0)

    def test_idle_feed_preserves_prior_conflict(self):
        import contextlib, io, os, sys, tempfile, engine
        from unittest.mock import patch
        captured = []
        def search(rows, *args, **kwargs):
            captured.extend(rows)
            return [], []
        with tempfile.TemporaryDirectory() as td, patch.object(sys, "argv",
                ["engine","--state",td+"/s","--targets",td+"/none","--transcript-targets",td+"/none"]), \
             patch.dict(os.environ, {"WRITE_LOCAL_DISABLE_DISCOVERY":"0","GITHUB_STEP_SUMMARY":"","GITHUB_EVENT_NAME":"push"}), \
             patch.object(engine, "load_routes", return_value=[]), \
             patch.object(engine, "load_records", return_value=[dict(RECORD,tier="candidate")]), \
             patch.object(engine.speech_context, "SOURCES", []), \
             patch.object(engine.listening, "cycle", return_value=({"new_episodes":0},{("cuenca","chendo"):"resolve_conflict"})), \
             patch.object(engine,"search_discovery",side_effect=search), \
             patch("socket.socket.connect",side_effect=AssertionError("offline")), contextlib.redirect_stdout(io.StringIO()):
            engine.main()
        self.assertEqual(captured[0]["research_goal"],"resolve_conflict")


class ContextTests(unittest.TestCase):
    def setUp(self):
        import speech_context as ctx
        from unittest.mock import patch
        from datetime import date
        clock = patch.object(ctx, "date", wraps=date)
        clock.start().today.return_value = date(2026, 12, 29)
        self.addCleanup(clock.stop)
        self.ctx = ctx
        self.calls = []
        self.pages = {}
        for t, line in zip(ctx.SOURCES, ['Los pibes saludan. Dijo “pibes”.', 'Los de “Acequia” trabajan en el canal público “Acequia”.']):
            self.pages[t["url"]] = (f'<p>Palabras de la Presidenta {t["speaker"]} Mendoza {t["marker"]}</p>'
                                     f'<p>{line}</p><a href="{ctx.LICENSE}">CC</a>')

    def read(self, url):
        self.calls.append(url)
        return "User-agent: *\nAllow: /" if url.endswith("/robots.txt") else self.pages[url]

    def test_separate_history_and_search(self):
        from research_feedback import probe
        state = {"observations": []}
        active, report = self.ctx.refresh(state, "one", self.read)
        self.assertEqual(report["occurrences"], 4)
        self.assertEqual(state["observations"], [])
        self.assertNotIn("saludan", str(state))
        self.assertEqual([h["cue"] for h in active["mendoza","pibes"]],
                         ["unresolved_usage", "inside_quotation"])
        before = copy.deepcopy(state)
        self.ctx.refresh(state, "two", self.read)
        self.assertEqual(state, before)
        self.assertEqual(len(self.calls), 4)
        rows = self.ctx.steer([dict(city="Mendoza", expression=x) for x in ("acequia","pibes")], active)
        self.assertEqual([probe("youtube_data_api", r, 0) for r in rows], ["riego vecinos","radio barrial"])
        for goal in ("resolve_conflict", "seek_independent_origin", "check_context"):
            r = dict(rows[0], research_goal=goal)
            self.assertEqual(self.ctx.steer([r], active), [r])

    def test_revocation_holdout_and_recheck(self):
        t = self.ctx.SOURCES[0]
        state = {}
        self.ctx.refresh(state, "one", self.read, [t])
        self.calls.clear()
        for r in (dict(t, holdout=True), dict(t, rights_decision=dict(t["rights_decision"], revoked=True)),
                  dict(t, rights_decision=dict(t["rights_decision"], review_on="2026-12-28")),
                  dict(t, url="https://example.org/a",caption_url="https://example.org/a")):
            self.assertFalse(self.ctx.refresh(state, "two", self.read, [r])[0])
        self.assertFalse(self.calls)
        entry = next(iter(state["speech_comparisons"].values()))
        entry["retry_on"] = "2026-12-28"
        self.pages[t["url"]] = self.pages[t["url"]].replace(self.ctx.LICENSE,"")
        self.assertFalse(self.ctx.refresh(state,"three",self.read,[t])[0])
        self.assertEqual(len(entry["versions"]),1)
        self.assertEqual(entry["status"],"license_unconfirmed")

    def test_robots_identity_and_errors(self):
        t = self.ctx.SOURCES[0]
        for fetch in (lambda url: "User-agent: *\nDisallow: /", lambda url: 1/0):
            self.assertFalse(self.ctx.refresh({},"one",fetch,[t])[0])
        self.pages[t["url"]] = self.pages[t["url"]].replace("Mendoza","CABA")
        self.assertFalse(self.ctx.refresh({},"two",self.read,[t])[0])

    def test_country_and_goal_reach_provider(self):
        from adapters import _request
        env = dict(YOUTUBE_API_KEY="x", TAVILY_API_KEY="x", EXA_API_KEY="x")
        for city, country in (("Cuenca","Ecuador"),("Mendoza","Argentina")):
            for provider in ("youtube_data_api","tavily_search","exa_search"):
                url, _, body = _request(provider, dict(expression="x",city=city,probe="vecinos"),env)
                q = json.loads(body)["query"] if body else parse_qs(urlsplit(url).query)["q"][0]
                self.assertIn(city+" "+country+" vecinos", q)


class Listening(unittest.TestCase):
    def setUp(self):
        import listening
        self.l = listening
        self.t = dict(TARGET, url="https://example.org/rss", asset_paths=["/show/"],
            origin_type="human_conversation", rights_decision=dict(TARGET["rights_decision"],
            recurring_feed=True, participants_cleared=True, public_aggregate_metadata=True))
        self.t.pop("caption_url")
        self.cfg = {"opportunities":[], "approved_feeds":[self.t]}
        self.state = {"observations":[]}
        self.calls = []
        self.item = """<item><guid>first</guid><pubDate>Tue, 01 Dec 2026 12:00:00 GMT</pubDate>
        <podcast:transcript type="text/vtt" url="https://example.org/show/a.vtt"/>
        <enclosure type="audio/mpeg" url="https://example.org/show/a.mp3"/></item>"""
        self.rows = [dict(city="Cuenca", expression="chendo")]

    def read(self, url, limit):
        self.calls.append(url)
        if url.endswith("/robots.txt"):
            return b"User-agent: *\nAllow: /"
        if url.endswith("/rss"):
            return ('<rss xmlns:podcast="https://podcastindex.org/namespace/1.0"><channel>'+
                    self.item+'</channel></rss>').encode()
        if url.endswith(".mp3"):
            return b"fake"
        if url.endswith("b.vtt"):
            return b"WEBVTT\n\n00:00:11.000 --> 00:00:14.000\nYa no se usa chendo.\n"
        return b"WEBVTT\n\n00:00:08.000 --> 00:00:11.000\nEs chendo pues.\n"

    def cycle(self, asr=None):
        return self.l.cycle(self.state, [RECORD], "test", self.cfg, self.read, asr)

    def test_follow_up_and_new_episode(self):
        r,g = self.cycle()
        self.assertEqual((r["new_signals"],g),(1,{}))
        self.assertFalse(any(x.endswith("mp3") for x in self.calls))
        r,g = self.cycle()
        self.assertEqual(r["new_episodes"],0)
        row = self.l.steer(self.rows,g)[0]
        from research_feedback import probe
        self.assertEqual(probe("youtube_data_api",row,0),"radio barrial")
        self.item = self.item.replace("first","copy") + self.item
        self.assertEqual(self.cycle()[0]["new_signals"],0)
        self.item = self.item.replace("copy","second").replace("a.vtt","b.vtt") + self.item
        self.assertEqual(self.cycle()[0]["new_episodes"],1)
        self.assertEqual(self.cycle()[1]["cuenca","chendo"],"resolve_conflict")
        self.assertNotIn("pues",str(self.state))
        self.assertEqual(self.state["observations"],[])
        self.t["rights_decision"]["revoked"]=True
        self.calls.clear()
        self.assertFalse(self.cycle()[1])
        self.assertFalse(self.calls)

    def test_no_permission_no_download(self):
        self.t["rights_decision"]["participants_cleared"]=False
        self.assertEqual(self.cycle()[0]["new_episodes"],0)
        self.assertEqual(self.calls,[])

    def test_bad_episode_does_not_block_next(self):
        self.item=self.item.replace("first","bad").replace("example.org","other.org")+self.item
        self.assertEqual(self.cycle()[0]["new_episodes"],0)
        self.assertEqual(self.cycle()[0]["new_episodes"],1)
        self.assertFalse(any("other.org" in u for u in self.calls))

    def test_audio_only_by_explicit_permission(self):
        self.item=self.item.replace("text/vtt","application/pdf")
        self.assertEqual(self.cycle()[0]["new_episodes"],0)
        self.assertFalse(any(x.endswith("mp3") for x in self.calls))
        self.t["rights_decision"]["audio_transcription"]=True
        r,_=self.cycle(lambda data:[(9,"es chendo pues")])
        self.assertEqual(r["new_signals"],1)
        self.assertEqual(r["feeds"][self.t["id"]],"asr_first_120s")

    def test_cooldown_and_immediate_alternative(self):
        slow = dict(self.t, id="slow", url="https://example.org/bad")
        self.cfg["approved_feeds"] = [slow,dict(self.t,id="paid",requires_payment=True),
                                     dict(self.t,id="wait",waiting_permission=True),self.t]
        r,_ = self.cycle()
        self.assertEqual(r["new_episodes"],1)
        self.assertEqual(self.calls.count(self.t["url"]),1)
        self.calls.clear()
        r,_ = self.cycle()
        self.assertEqual(r["feeds"]["slow"],"cooldown")
        self.assertNotIn(slow["url"],self.calls)
        self.assertEqual(r["feeds"]["paid"],"restricted")
        self.assertEqual(r["feeds"]["wait"],"restricted")

    def test_open_discovery_is_not_authorization(self):
        from research_feedback import probe
        rows = self.l.prioritize_open(self.rows+[dict(self.rows[0],research_goal="resolve_conflict")])
        self.assertIn("CC BY",probe("exa_search",rows[0],0))
        self.assertEqual(rows[1]["research_goal"],"resolve_conflict")
        self.assertNotIn("rights_decision",rows[0])
