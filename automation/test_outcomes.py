import unittest
import adapters, integration, pipeline_health, route_yield
from test_v100 import GOOD_OBS

ROWS = [{"city": city, "expression": str(i)} for city in ("Cuenca","Mendoza") for i in range(12)]

class Outcomes(unittest.TestCase):
    def test_both_cities_with_two_requests(self):
        for key, name in [('YOUTUBE_API_KEY','youtube_data_api'),('EXA_API_KEY','exa_search'),('TAVILY_API_KEY','tavily_search')]:
            _, stats = adapters.search_adapter(name, ROWS, set(), env={key:'fake'}, fetch_fn=lambda *a:'{}')
            self.assertEqual(stats['queries'], ['Cuenca:0','Mendoza:0'])

    def test_dead_end_rotates(self):
        state = {}
        def run():
            return adapters.search_adapter('tavily_search', ROWS, set(), env={'TAVILY_API_KEY':'fake'},
                fetch_fn=lambda *a:'{}', quota_state=state)[1]['queries']
        self.assertTrue(set(run()).isdisjoint(run()))

    def test_metadata_cannot_enter_batch(self):
        for change in (dict(context='mention_or_list'),dict(locator='exa_search:title_metadata'),
                       dict(ai_output=True),dict(split='holdout'),dict(date='unknown'),
                       dict(rights_decision={'status':'cleared'}),
                       dict(rights_decision={**GOOD_OBS['rights_decision'],'restrictions':['aggregate_metadata_only']})):
            self.assertFalse(integration.validate_observation({**GOOD_OBS,**change})[0],change)

    def test_rejected_hits_do_not_count(self):
        stats = dict(route='exa_search',searched=2,found=30,matched=5,staged=4,accepted=0)
        state = {'evidence_loop':{'discovery':{'stats':[stats],'accepted':0}}}
        self.assertEqual(pipeline_health.snapshot(state=state)['stages'][0]['output'],0)
        scores = route_yield.update_scores(state,[stats])
        self.assertEqual(scores['exa_search']['score'],0)
        self.assertNotIn('exa_search',route_yield.allocate(state))

    def test_no_fake_planned_output(self):
        self.assertEqual(pipeline_health.snapshot(state={})['stages'][0]['output'],0)

    def test_review_backlog_replay_and_rights(self):
        row = dict(GOOD_OBS, id="a", context="mention_or_list", natural_use=False)
        rows = [row, row, dict(row,id="b",holdout=True),dict(row,id="c",rights_decision={})]
        result = integration.review_backlog(rows)
        self.assertEqual(result, integration.review_backlog(rows))
        self.assertEqual(result['pending_ids'], ['a'])
        self.assertEqual(result['passed_precheck'], 0)
        self.assertEqual(sum(result['blocked'].values()), 3)
        self.assertFalse(result['production_use'])

    def test_query_history_does_not_spend_quota(self):
        state = {'tavily_quota_month':'2026-12','tavily_quota_credits':900}
        _, stats = adapters.search_adapter('tavily_search', ROWS, set(), env={'TAVILY_API_KEY':'fake'},
            fetch_fn=lambda *a:self.fail('quota exceeded'), quota_state=state,today='2026-12-28')
        self.assertEqual(stats['searched'],0)
        self.assertNotIn('recent_queries',state)
