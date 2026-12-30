"""Write Local v1.1 boundary tests (novel cases, offline only).

One section per Minga fix: access before network, meaning before
evidence, reception, actual follow-up, measurements, end-to-end
simulated-feed proof per city. No live network, no real state.
"""
import copy, io, json, os, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import conversation_learning as cl
import listening
from research_feedback import assess, probe
from test_conversation import RECORDS, Reader, cfg, source, TEXT

ROOT = Path(__file__).resolve().parent.parent


def inspect(line=TEXT, records=RECORDS, config=None, state=None, **flags):
    s = source(**flags)
    reader = Reader({s["url"]: line})
    state = {"observations": []} if state is None else state
    stats, goals = listening.cycle(state, records, "r1",
                                   config or cfg(s), reader)
    result, _ = assess(state["observations"],
                       stats["conversation_targets"], records, "r1")
    return reader, state, stats, goals, result


class Offline(unittest.TestCase):
    def setUp(self):
        guard = patch("socket.socket.connect",
                      side_effect=AssertionError("offline only"))
        guard.start()
        self.addCleanup(guard.stop)


class AccessBeforeNetwork(Offline):
    def test_conflicting_metadata_always_blocked_zero_requests(self):
        cases = [
            ({"restricted": True}, "RESTRICTED"),
            ({"waiting_permission": True}, "WAITING_PERMISSION"),
            ({"awaiting_permission": True}, "WAITING_PERMISSION"),
            ({"requires_payment": True}, "PAYMENT_REQUIRED"),
            ({"payment_required": True}, "PAYMENT_REQUIRED"),
            ({"paywall": True}, "PAYMENT_REQUIRED"),
            ({"unpaid": True}, "PAYMENT_REQUIRED"),
            ({"withdrawn": True}, "RESTRICTED"),
            ({"permission_withdrawn": True}, "RESTRICTED"),
            ({"synthetic": True}, "RESTRICTED"),
            ({"ai_generated": True}, "RESTRICTED"),
            ({"geography_status": "unverified"}, "VERIFY_LICENSE"),
            ({"origin_checked": False}, "VERIFY_LICENSE"),
            ({"creator_family": "Universidad Nacional de Cuyo",
              "url": "https://uncuyo.edu.ar/interview",
              "city_evidence_ref": "https://uncuyo.edu.ar/interview"},
             "BLIND_RESERVED"),
            ({"creator_family": "Universidad de Cuenca",
              "city": "Cuenca", "country": "EC",
              "url": "https://ucuenca.edu.ec/interview",
              "city_evidence_ref": "https://ucuenca.edu.ec/interview"},
             "BLIND_RESERVED"),
        ]
        for flags, status in cases:
            with self.subTest(flags=flags):
                s = source(**flags)  # enabled + cleared, yet blocked
                reader = Reader({s["url"]: TEXT})
                state = {"observations": []}
                stats, _ = listening.cycle(state, RECORDS, "r1", cfg(s), reader)
                self.assertEqual(reader.calls, [])
                self.assertEqual(state["observations"], [])
                self.assertEqual(cl.classify_status(s), status)
                self.assertFalse(cl.eligibility(s)["eligible"])
                self.assertEqual(
                    state["conversation_registry"][s["id"]]["status"], status)
        # Expired / revoked rights decisions, conflicting with enabled.
        for patch_decision in ({"review_on": "2020-01-01"},
                               {"revoked": True},
                               {"participants_cleared": False}):
            with self.subTest(patch=patch_decision):
                s = source()
                s["rights_decision"] = dict(s["rights_decision"],
                                            **patch_decision)
                reader = Reader()
                state = {"observations": []}
                listening.cycle(state, RECORDS, "r1", cfg(s), reader)
                self.assertEqual(reader.calls, [])
                self.assertFalse(cl.eligibility(s)["eligible"])

    def test_blocked_source_leaves_eligible_one_running(self):
        blocked = source(id="blocked-1", restricted=True,
                         origin_id="o-blocked",
                         url="https://example.org/blocked",
                         city_evidence_ref="https://example.org/blocked")
        reader = Reader({"https://example.org/blocked": TEXT,
                         "https://example.org/interview": TEXT})
        state = {"observations": []}
        stats, _ = listening.cycle(state, RECORDS, "r1",
                                   cfg(blocked, source()), reader)
        self.assertNotIn("https://example.org/blocked", reader.calls)
        self.assertNotIn("https://example.org/robots.txt",
                         [c for c in reader.calls
                          if c.endswith("blocked")])
        self.assertEqual(stats["conversation_items"], 1)
        self.assertTrue(state["observations"])

    def test_stable_key_retry_and_registry_due_date(self):
        s = source()
        future = (datetime.now(timezone.utc)
                  + timedelta(hours=3)).isoformat()
        state = {"observations": [], "listening_retry": {s["id"]: future}}
        reader = Reader()
        stats, _ = listening.cycle(state, RECORDS, "r1", cfg(s), reader)
        self.assertEqual(reader.calls, [])
        self.assertEqual(stats["conversation_status"][s["id"]], "cooldown")
        # Registry lookup uses the same stable key and sees the retry.
        entry = state["conversation_registry"][s["id"]]
        self.assertEqual(entry["status"], "TEMPORARILY_BLOCKED")
        self.assertEqual(entry["next_check"], future)
        # Unchanged + not due: not re-investigated.
        blocked = source(id="waiting-1", waiting_permission=True)
        state2 = {}
        t0 = datetime.now(timezone.utc)
        cl.registry_update(state2, [blocked], "run-a", now=t0)
        cl.registry_update(state2, [blocked], "run-b",
                           now=t0 + timedelta(days=1))
        self.assertEqual(
            state2["conversation_registry"]["waiting-1"]["last_checked_run"],
            "run-a")
        # Due date passed: re-investigated.
        cl.registry_update(state2, [blocked], "run-c",
                           now=t0 + timedelta(days=31))
        self.assertEqual(
            state2["conversation_registry"]["waiting-1"]["last_checked_run"],
            "run-c")

    def test_fingerprint_deterministic_across_processes(self):
        s = source(waiting_permission=True)
        local = cl.fingerprint(s, cl.classify_status(s))
        code = ("import json,sys; sys.path.insert(0,'.');"
                "import conversation_learning as cl;"
                "s=json.loads(sys.argv[1]);"
                "print(cl.fingerprint(s, cl.classify_status(s)))")
        out = subprocess.run(
            [sys.executable, "-B", "-c", code, json.dumps(s)],
            cwd=Path(__file__).parent, capture_output=True, text=True,
            env=dict(os.environ, PYTHONHASHSEED="12345"), check=True)
        self.assertEqual(out.stdout.strip(), local)

    def test_approved_feed_blocker_alias_zero_requests(self):
        feed = {"id": "feed-1", "city": "Mendoza",
                "url": "https://example.org/feed.xml",
                "payment_required": True}
        reader = Reader()
        config = {"opportunities": [], "approved_feeds": [feed],
                  "conversation_sources": []}
        stats, _ = listening.cycle({"observations": []}, RECORDS, "r1",
                                   config, reader)
        self.assertEqual(reader.calls, [])
        self.assertEqual(stats["feeds"]["feed-1"], "restricted")


class MeaningBeforeEvidence(Offline):
    def test_genuine_positive_fixture_qualifies(self):
        _, state, _, goals, result = inspect(
            "[p.9] Armaron un manso operativo barrial y juntaron "
            "a todo el vecindario durante semanas.\n")
        self.assertEqual(result["research_candidates"], 1)
        obs = state["observations"][0]
        self.assertEqual(obs["dimensions"]["meaning_status"], "supported")
        self.assertEqual(obs["dimensions"]["meaning"], RECORDS[0]["sense"])
        self.assertEqual(goals[("mendoza", "manso")],
                         "seek_independent_origin")

    def test_contrast_pairs_literal_vs_intensifier(self):
        for line in ("[p.1] El perro de la esquina es manso y duerme "
                     "todo el dia.\n",
                     "[p.1] Un caballo manso pastaba cerca del canal.\n",
                     "[p.1] El rio bajaba manso entre las piedras.\n"):
            with self.subTest(line=line):
                _, state, _, _, result = inspect(line)
                self.assertEqual(result["research_candidates"], 0)
                for o in state["observations"]:
                    self.assertEqual(o["context"], "ambiguous_sense")
                    self.assertEqual(o["dimensions"]["meaning"], "unknown")
                    self.assertNotEqual(
                        o["dimensions"]["meaning_status"], "supported")

    def test_non_natural_modes_never_candidates_or_corroboration(self):
        lines = {
            "quotation": "[p.1] La cronista conto que fue un manso "
                         "operativo barrial.\n",
            "advertising": "[p.1] Aprovecha la oferta, manso descuento "
                           "en cuotas sin interes.\n",
            "teaching": "[p.1] En el vocabulario local, manso significa "
                        "algo enorme.\n",
            "fiction": "[p.1] El personaje vivio un manso operativo "
                       "en el capitulo final de la novela.\n",
            "name": "[p.1] Saludo a Don Manso en la puerta del mercado "
                    "y siguio caminando.\n",
        }
        for mode, line in lines.items():
            with self.subTest(mode=mode):
                _, state, _, _, result = inspect(line)
                self.assertEqual(result["research_candidates"], 0)
                self.assertTrue(state["observations"])
                for o in state["observations"]:
                    self.assertEqual(o["context"], "mention_or_list")
                    self.assertEqual(
                        o["dimensions"]["speech_mode_detail"], mode)
                self.assertEqual(
                    cl.dashboard_counters(state, RECORDS)
                    ["independent_corroborations"], 0)
                # Defence in depth: relabelling context cannot promote it.
                for o in state["observations"]:
                    o["context"] = "possible_natural_use_needs_review"
                targets = listening.conversation_targets(
                    RECORDS, state["observations"], cfg(source()))
                again, _ = assess(state["observations"], targets,
                                  RECORDS, "r2")
                self.assertEqual(again["research_candidates"], 0)

    def test_ambiguous_gloss_preserved_and_investigated(self):
        _, state, _, goals, result = inspect(
            "[p.4] El plato quedo pandito sobre la mesa del patio.\n")
        self.assertEqual(result["research_candidates"], 0)
        obs = [o for o in state["observations"]
               if o["expression"] == "pandito"][0]
        self.assertEqual(obs["dimensions"]["meaning"], "unknown")
        self.assertEqual(obs["dimensions"]["meaning_status"], "ambiguous")
        self.assertEqual(goals[("mendoza", "pandito")],
                         "investigate_meaning")
        decision = [d for d in result["decisions"]
                    if d["expression"] == "pandito"][0]
        self.assertEqual(decision["action"], "investigate_meaning")


class ReceptionBoundaries(Offline):
    def test_two_phrasings_per_case(self):
        for text in ("Esa palabra me encanta.",
                     "Me gusta esa expresion, suena muy linda."):
            r = cl.reception(text)
            self.assertEqual(r["response_type"], "positive_about_wording")
            self.assertTrue(r["about_wording"])
            # Liking a word is not appropriateness evidence.
            self.assertEqual(r["appropriateness"], "unknown")
        for text in ("Hoy no puedo, perdon.",
                     "Otro dia mejor, no tengo tiempo."):
            r = cl.reception(text)
            self.assertEqual(r["response_type"], "declined_favor")
            self.assertEqual(r["appropriateness"], "unknown")
        for text in ("Prefiero que me trate de usted.",
                     "Esa palabra me incomoda, mejor no la digas."):
            r = cl.reception(text)
            self.assertEqual(r["response_type"], "objection_to_wording")
            self.assertTrue(r["about_wording"])

    def test_negation_and_unrelated(self):
        for text in ("Esa palabra no me incomoda para nada.",
                     "No me molesta esa expresion, usala tranquilo."):
            self.assertNotEqual(cl.reception(text)["response_type"],
                                "objection_to_wording")
        r = cl.reception("El colectivo pasa a las seis por la esquina.")
        self.assertEqual(r["response_type"], "other_response")
        self.assertEqual(r["appropriateness"], "unknown")
        r = cl.reception("Me incomoda un poco, la verdad.")
        self.assertEqual(r["response_type"],
                         "negative_response_cause_unclear")
        self.assertEqual(r["appropriateness"], "unknown")

    def test_only_verified_response_counts_in_pipeline(self):
        def reception_of(text):
            obs = listening.inspect_conversation(
                source(), RECORDS, text, "r1")
            return [o for o in obs if o["expression"] == "manso"][0][
                "reception"]
        unlabelled = reception_of(
            "[p.1] Fue un manso trabajo de equipo.\n\n"
            "[p.2] Prefiero que me trate de usted.\n")
        self.assertEqual(unlabelled["response_type"], "unknown")
        self.assertFalse(unlabelled["response_verified"])
        same_speaker = reception_of(
            "[p.1] ANA: Fue un manso trabajo de equipo.\n\n"
            "[p.2] ANA: Prefiero que me trate de usted.\n")
        self.assertEqual(same_speaker["response_type"], "unknown")
        verified = reception_of(
            "[p.1] ANA: Fue un manso trabajo de equipo.\n\n"
            "[p.2] LUIS: Prefiero que me trate de usted.\n")
        self.assertEqual(verified["response_type"], "objection_to_wording")
        self.assertTrue(verified["response_verified"])


class ActualFollowUp(Offline):
    def queued(self, count=1, run="r1"):
        state = {}
        cl.curiosity_enqueue(state, [
            dict(city="Mendoza", expression="item" + str(i),
                 action="resolve_conflict") for i in range(count)], run)
        return json.loads(json.dumps(state))

    def test_genuine_zero_result_response_is_executed(self):
        state = self.queued()
        executed = cl.curiosity_execute(
            state, "r2",
            lambda *a: dict(attempted=2, responses=2, results=0))
        self.assertEqual(len(executed), 1)
        item = state["research_queue"][0]
        self.assertEqual(item["status"], "executed")
        self.assertEqual((item["attempts"], item["responses"],
                          item["results"]), (2, 2, 0))
        self.assertEqual(state["executed_searches"][0]["results"], 0)

    def test_failure_cooldown_and_recovery(self):
        state = self.queued()
        t0 = datetime.now(timezone.utc)
        def fail(*a):
            raise OSError("provider down")
        cl.curiosity_execute(state, "r2", fail, now=t0)
        item = state["research_queue"][0]
        self.assertEqual(item["status"], "queued")
        self.assertEqual(item["attempts"], 1)
        self.assertFalse(state.get("executed_searches"))
        calls = []
        cl.curiosity_execute(state, "r3",
                             lambda *a: calls.append(a) or 1,
                             now=t0 + timedelta(hours=1))
        self.assertEqual(calls, [])  # cooldown: no attempt, not executed
        executed = cl.curiosity_execute(
            state, "r4",
            lambda *a: dict(attempted=1, responses=1, results=3),
            now=t0 + timedelta(hours=7))
        self.assertEqual(len(executed), 1)
        self.assertEqual(state["research_queue"][0]["status"], "executed")
        self.assertEqual(state["research_queue"][0]["attempts"], 2)

    def test_quota_and_deferred_pending(self):
        state = self.queued(7)
        calls = []
        cl.curiosity_execute(state, "r2",
                             lambda *a: calls.append(a) or 1, quota=2)
        self.assertEqual(len(calls), 2)
        self.assertEqual(sum(q["status"] == "queued"
                             for q in state["research_queue"]), 5)

    def test_skipped_cooldown_adapter_not_executed(self):
        state = self.queued()
        until = (datetime.now(timezone.utc)
                 + timedelta(hours=2)).isoformat()
        cl.curiosity_execute(
            state, "r2",
            lambda *a: dict(attempted=0, responses=0, results=0,
                            cooldown_until=until, reason="cooldown"))
        item = state["research_queue"][0]
        self.assertEqual(item["status"], "queued")
        self.assertEqual(item["attempts"], 0)
        self.assertFalse(state.get("executed_searches"))

    def test_engine_two_cycles_changed_query_reaches_adapter(self):
        import engine
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            config = {"opportunities": [], "approved_feeds": [],
                      "conversation_sources": [source()]}
            config_path = tmp / "listening.json"
            config_path.write_text(json.dumps(config))
            (tmp / "targets.json").write_text("[]")
            (tmp / "transcript.json").write_text("[]")
            state_path = tmp / "state.json"
            reader = Reader()
            adapter_calls = []
            def fake_search(selected, seen, **kw):
                adapter_calls.append(copy.deepcopy(selected))
                return [], [dict(route="gdelt_doc", searched=1, found=0,
                                 matched=0, staged=0, rejected={},
                                 errors={}, item_ids=[], queries=[],
                                 titles=[])]
            def fake_scan(routes, selected, seen, fetch_fn=None):
                return [], dict(route="podcast_radio_transcript_tags",
                                searched=0, found=0, matched=0, staged=0,
                                rejected={}, errors={}, item_ids=[],
                                queries=[], titles=[],
                                transcript_tags_found=0), \
                    {"edges": [], "guests": {}}
            env = {k: v for k, v in os.environ.items()
                   if k not in ("WRITE_LOCAL_DISABLE_DISCOVERY",
                                "GITHUB_EVENT_NAME")}
            env["GITHUB_STEP_SUMMARY"] = ""
            argv = ["engine.py", "--targets", str(tmp / "targets.json"),
                    "--state", str(state_path),
                    "--transcript-targets", str(tmp / "transcript.json")]
            with patch.object(listening, "CONFIG", config_path), \
                    patch.object(listening, "download", reader), \
                    patch.object(engine, "search_discovery", fake_search), \
                    patch.object(engine, "scan_feed_transcript_tags",
                                 fake_scan), \
                    patch.object(engine, "load_routes", lambda: []), \
                    patch.object(engine.speech_context, "refresh",
                                 lambda state, run: ({}, dict(
                                     status="offline",
                                     matched_documents=0, occurrences=0,
                                     production_use=False))), \
                    patch.dict(os.environ, env, clear=True), \
                    patch.object(sys, "argv", argv):
                with redirect_stdout(io.StringIO()):
                    engine.main()  # cycle N: finding queued
                state1 = json.loads(state_path.read_text())
                queued = [q for q in state1["research_queue"]
                          if q["status"] == "queued"
                          and q["expression"] == "manso"]
                self.assertTrue(queued, state1["research_queue"])
                self.assertEqual(queued[0]["action"],
                                 "seek_independent_origin")
                calls_cycle1 = len(adapter_calls)
                with redirect_stdout(io.StringIO()):
                    engine.main()  # cycle N+1: follow-up dispatches
            state2 = json.loads(state_path.read_text())
            follow_up = adapter_calls[calls_cycle1]
            self.assertEqual(follow_up, [dict(
                city="mendoza", expression="manso",
                research_goal="seek_independent_origin")])
            # The changed query (goal-steered probe) reached the adapter.
            self.assertEqual(probe("youtube_data_api", follow_up[0], 0),
                             "testimonio")
            executed = [e for e in state2["executed_searches"]
                        if e["expression"] == "manso"]
            self.assertEqual(len(executed), 1)
            self.assertEqual(executed[0]["attempts"], 1)
            self.assertEqual(executed[0]["responses"], 1)
            self.assertEqual(executed[0]["results"], 0)
            self.assertTrue(state2["assessment_history"])


class Measurements(Offline):
    def test_known_vs_new_and_unavailable(self):
        _, state, _, _, _ = inspect()
        counters = cl.dashboard_counters(state, RECORDS)
        self.assertEqual(counters["known_expressions_observed"], 2)
        self.assertEqual(counters["new_expressions_discovered"], 0)
        state["discovered_expressions"] = [
            dict(city="Mendoza", expression="brand-new-phrase")]
        counters = cl.dashboard_counters(state, RECORDS)
        self.assertEqual(counters["new_expressions_discovered"], 1)
        counters = cl.dashboard_counters(state)  # no vocabulary supplied
        self.assertIn("new_expressions_discovered",
                      counters["data_availability"])
        self.assertIn("production_ready_claims",
                      counters["data_availability"])

    def test_audio_once_per_clip_and_unavailable_explicit(self):
        state = {"observations": [
            dict(source_id="s1", city="Mendoza", expression="manso",
                 context="mention_or_list", clip_id="clip-a",
                 audio_seconds=60),
            dict(source_id="s1", city="Mendoza", expression="pandito",
                 context="mention_or_list", clip_id="clip-a",
                 audio_seconds=60)],
            "conversation_history": {
                "h1": dict(source_id="s1", audio_seconds_processed=90.0,
                           audio_duration_basis="cue_end", clip_id="clip-b"),
                "h2": dict(source_id="s2", audio_seconds_processed=None,
                           audio_duration_basis="unavailable",
                           clip_id="clip-c")}}
        counters = cl.dashboard_counters(state, RECORDS)
        self.assertEqual(counters["audio_clips_processed"], 2)
        self.assertEqual(counters["audio_minutes_processed"], 2.5)
        self.assertEqual(counters["audio_duration_unavailable_clips"], 1)
        self.assertIn("audio_minutes_processed",
                      counters["data_availability"])

    def test_vtt_span_measured_once(self):
        s = source(format="vtt")
        vtt = ("WEBVTT\n\n00:00:01.000 --> 00:00:30.000\n"
               "Fue un manso trabajo de equipo\n\n"
               "00:01:00.000 --> 00:01:30.000\n"
               "Y otro manso operativo barrial\n")
        state = {"observations": []}
        reader = Reader({s["url"]: vtt})
        listening.cycle(state, RECORDS, "r1", cfg(s), reader)
        counters = cl.dashboard_counters(state, RECORDS)
        self.assertEqual(counters["audio_clips_processed"], 1)
        self.assertEqual(counters["audio_minutes_processed"], 1.5)

    def test_production_count_from_actual_gate(self):
        records = [dict(expression="a", place={"city": "Mendoza"},
                        usable_in_production=True),
                   dict(expression="b", place={"city": "Mendoza"},
                        usable_in_production=False)]
        counters = cl.dashboard_counters({"observations": []}, records)
        self.assertEqual(counters["production_ready_claims"], 1)

    def test_dashboard_restart_duplicate_replay_and_render(self):
        _, state, _, _, _ = inspect()
        before = cl.dashboard_counters(state, RECORDS)
        restored = json.loads(json.dumps(state))  # restart
        self.assertEqual(cl.dashboard_counters(restored, RECORDS), before)
        reader = Reader()
        stats, _ = listening.cycle(restored, RECORDS, "r2",
                                   cfg(source()), reader)
        self.assertEqual(stats["conversation_status"]["conv-fixture-mendoza"],
                         "repeat_no_new")
        self.assertEqual(reader.calls, [])
        self.assertEqual(cl.dashboard_counters(restored, RECORDS), before)
        # Rendered static dashboard vs saved private-pipeline counters.
        sys.path.insert(0, str(ROOT / "tools"))
        import build_source_dashboard as dash
        summary = dash.summarise([], [], [], None)
        summary["conversation_learning"] = before
        html = dash.render(summary, [])
        self.assertIn("private pipeline counters", html)
        self.assertIn(f"<b>{before['conversations_inspected']}</b>", html)
        self.assertIn(f"<b>{before['known_expressions_observed']}</b>", html)
        summary["conversation_learning"] = {
            "status": "no_persisted_automation_state_in_this_checkout"}
        self.assertIn("Unavailable", dash.render(summary, []))

    def test_simulated_never_in_real_counters(self):
        state = {"observations": [dict(
            source_id="sim", city="Mendoza", expression="manso",
            context="possible_natural_use_needs_review", simulated=True,
            family="sim-family",
            dimensions=dict(meaning_status="supported",
                            speech_mode_detail="spontaneous_use_candidate"))]}
        counters = cl.dashboard_counters(state, RECORDS)
        self.assertEqual(counters["linguistic_observations"], 0)
        self.assertEqual(counters["simulated_observations"], 1)
        self.assertEqual(counters["known_expressions_observed"], 0)


def feed_source(city, country, family, feed_url):
    s = source(id=f"sim-feed-{city.lower()}", city=city, country=country,
               creator_family=family, url=feed_url,
               city_evidence_ref=feed_url,
               origin_id=f"sim-origin-{city.lower()}",
               format="feed", simulated=True, asset_paths=["/items/"])
    return s


def json_feed(items):
    return json.dumps({"items": items})


class SimulatedFeedProof(Offline):
    def test_new_item_enters_assessment_per_city(self):
        mendoza = feed_source("Mendoza", "AR", "Example Mendoza Interview",
                              "https://example.org/mendoza-feed")
        cuenca = feed_source("Cuenca", "EC", "Example Cuenca Interview",
                             "https://example.org/cuenca-feed")
        config = {"opportunities": [], "approved_feeds": [],
                  "conversation_sources": [mendoza, cuenca],
                  "allow_simulated": True}
        pages = {
            "https://example.org/mendoza-feed": json_feed([
                dict(id="m1", url="https://example.org/items/m1",
                     date_published="2026-09-01")]),
            "https://example.org/cuenca-feed": json_feed([
                dict(id="c1", url="https://example.org/items/c1",
                     date_published="2026-09-01")]),
            "https://example.org/items/m1":
                "[p.1] El caballo es manso y tranquilo.\n",
            "https://example.org/items/c1":
                "[p.1] Contaron un chendo en la reunion del barrio.\n",
            "https://example.org/items/m2":
                "[p.7] Armaron un manso operativo barrial durante "
                "semanas con todo el vecindario.\n",
            "https://example.org/items/c2":
                "[p.3] ¡Chendo! Era broma, nadie se enojo en la mesa.\n",
            "https://example.org/items/m3":
                "[p.8] Fue un manso trabajo de equipo.\n",
        }
        reader = Reader(pages)
        state = {"observations": []}

        # Cycle 1: only ambiguous/mention items in the changing feed.
        stats, _ = listening.cycle(state, RECORDS, "sim-1", config, reader)
        result, _ = assess(state["observations"],
                           stats["conversation_targets"], RECORDS, "sim-1")
        self.assertEqual(result["research_candidates"], 0)
        self.assertEqual(result["simulated_candidates"], 0)
        cl.record_assessment(state, result, "sim-1", state["observations"])

        # Cycle 2: feed changes; new eligible items enter assessment
        # without being added by hand. One blocked item makes no request.
        pages["https://example.org/mendoza-feed"] = json_feed([
            dict(id="m1", url="https://example.org/items/m1",
                 date_published="2026-09-01"),
            dict(id="m2", url="https://example.org/items/m2",
                 date_published="2026-09-20"),
            dict(id="m3", url="https://example.org/items/m3",
                 date_published="2026-09-21",
                 _write_local=dict(restricted=True))])
        pages["https://example.org/cuenca-feed"] = json_feed([
            dict(id="c1", url="https://example.org/items/c1",
                 date_published="2026-09-01"),
            dict(id="c2", url="https://example.org/items/c2",
                 date_published="2026-09-20")])
        calls_before = len(reader.calls)
        stats, _ = listening.cycle(state, RECORDS, "sim-2", config, reader)
        self.assertNotIn("https://example.org/items/m3", reader.calls)
        self.assertIn("https://example.org/items/m2", reader.calls)
        self.assertIn("https://example.org/items/c2", reader.calls)
        result, _ = assess(state["observations"],
                           stats["conversation_targets"], RECORDS, "sim-2")
        # Simulated outcomes stay separate from real evidence.
        self.assertEqual(result["research_candidates"], 0)
        self.assertEqual(result["simulated_candidates"], 2)
        entries = cl.record_assessment(state, result, "sim-2",
                                       state["observations"])
        by_city = {e["city"]: e for e in entries if e["simulated"]
                   and e["judgment"]["candidates"]}
        self.assertEqual(set(by_city), {"mendoza", "cuenca"})
        for entry in by_city.values():
            self.assertIsNotNone(entry["prior_judgment"])
            self.assertTrue(entry["evidence_locators"])
            self.assertEqual(entry["what_changed"],
                             "judgment_or_evidence_changed")
            self.assertIn("reception_reason", entry["stayed_uncertain"])
            self.assertEqual(entry["next_search"],
                             "seek_independent_origin")
            self.assertFalse(entry["repeat_result"])
        counters = cl.dashboard_counters(state, RECORDS)
        self.assertEqual(counters["linguistic_observations"], 0)
        self.assertGreater(counters["simulated_observations"], 0)
        # Simulated findings never enqueue real searches.
        self.assertFalse([q for q in state.get("research_queue", [])
                          if q["expression"] in ("manso", "chendo")])

        # Cycle 3: unchanged feed repeats with no duplicates.
        n_obs = len(state["observations"])
        stats, _ = listening.cycle(state, RECORDS, "sim-3", config, reader)
        self.assertEqual(len(state["observations"]), n_obs)
        result, _ = assess(state["observations"],
                           stats["conversation_targets"], RECORDS, "sim-3")
        entries = cl.record_assessment(state, result, "sim-3",
                                       state["observations"])
        repeats = [e for e in entries if e["simulated"]
                   and e["judgment"]["candidates"]]
        self.assertTrue(repeats)
        self.assertTrue(all(e["repeat_result"] for e in repeats))

    def test_simulated_blocked_in_real_config_and_universities_disabled(self):
        sim = feed_source("Mendoza", "AR", "Example Mendoza Interview",
                          "https://example.org/mendoza-feed")
        reader = Reader()
        state = {"observations": []}
        stats, _ = listening.cycle(state, RECORDS, "r1", cfg(sim), reader)
        self.assertEqual(reader.calls, [])
        self.assertEqual(stats["conversation_status"][sim["id"]],
                         "simulated_not_enabled_in_real_config")
        real = json.loads(Path(listening.CONFIG).read_text())
        self.assertEqual(len(real["conversation_sources"]), 2)
        for s in real["conversation_sources"]:
            self.assertFalse(s["enabled"])
            self.assertEqual(cl.classify_status(s), "BLIND_RESERVED")
            flipped = copy.deepcopy(s)
            flipped["enabled"] = True
            self.assertFalse(cl.eligibility(flipped)["eligible"])


if __name__ == "__main__":
    unittest.main()
