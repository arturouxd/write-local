import unittest, json
from datetime import date
from origins import intake,inspect,lineage,signals,inventory
from plan import build,compare,strategy,forecast
from review import audit,BASE

M=dict(id='example',creator_family='demo',rights='aggregate-only',rights_status='cleared',
       holdout=False,split='research',visibility='public',access_ok=True,consent='verified',
       url='https://example.org/demo',platform='example',country='EC',city='Cuenca',
       medium='short',rights_ref='https://example.org/terms',rights_decision={"status":"cleared","aggregate_research_use":True,"rights_ref":"https://example.org/terms","consent_basis":"synthetic_test","checked_on":"2026-12-23","checked_by":"test","expires_on":"2027-12-23","revoked":False})
CAP='WEBVTT\n\n00:00:01.200 --> 00:00:02.200\n¡Qué gara, ñaño!\n\n00:00:03.000 --> 00:00:04.000\nDon Chendo\n'
def event(i,who,work,**extra):
    return dict(id=str(i),speaker_id=who,origin_id=work,origin_checked=True,**extra)
class Tests(unittest.TestCase):
    def test_reposts(self):
        g=lineage([event(i,'one','clip',channel_id=str(i)) for i in range(20)])
        self.assertEqual((g['channels'],g['traceable_clusters'],g['original_utterances']),(20,1,1))
    def test_guests(self):
        g=lineage([event(i,str(i),str(i),channel_id='same') for i in range(2)])
        self.assertEqual((g['speakers'],g['traceable_clusters']),(2,2))
        self.assertEqual(g['independence'],'unverified')
    def test_alias(self):
        g=lineage([event(1,'x','A',platform='one'),event(2,'alias','B',platform='two')],{'alias':'x'})
        self.assertEqual((g['platforms'],g['speakers'],g['traceable_clusters']),(2,1,1))
    def test_script(self):
        self.assertEqual(lineage([event(i,str(i),str(i),script_id='one') for i in range(3)])['traceable_clusters'],1)
    def test_uncertain(self):
        self.assertEqual(lineage([event(1,None,'A')])['traceable_clusters'],0)
    def test_replay(self):
        a=event(1,'a','x')
        self.assertEqual(lineage([a,a])['observations'],1)
        with self.assertRaises(ValueError):lineage([a,dict(a,speaker_id='y')])
        with self.assertRaises(ValueError):lineage([a],{'a':'b','b':'a'})
    def test_gate(self):
        for field,val in [('rights','pending'),('holdout',True),('split','blind'),('access_ok',False),
                          ('visibility','private'),('consent','withdrawn'),('rights_ref','')]:
            x=inspect(dict(M,**{field:val}),lambda:self.fail('blocked input opened'),['gara'])
            self.assertEqual(x['hits'],[])
    def test_timed_turns(self):
        for medium in ('short','video','podcast','radio'):
            m=dict(M,medium=medium,turns={'ms:1200':dict(speaker_id='a',origin_id='p')})
            r=intake([m,m],lambda _:CAP,['qué gara','chendo'])
            self.assertEqual(len(r['results']),2)
            ev=r['results'][1]['observations']
            self.assertEqual(len(ev),1)
            self.assertEqual(ev[0]['locator'],'ms:1200')
            self.assertIsNone(ev[0]['speaker_city'])
            self.assertNotIn('ñaño',json.dumps(r,ensure_ascii=False))
    def test_gap(self):
        self.assertEqual(inspect(M,lambda:'untimed',['gara'])['status'],'missing_timed_captions')
    def test_scripted(self):
        self.assertIn('scripted_or_performed',inspect(dict(M,medium='film'),lambda:CAP,['gara'])['hits'][0]['flags'])
    def test_context(self):
        self.assertFalse(signals('Garantizan','gara'))
        for text,form,cue in [('Don Chendo','chendo','possible_name'),('arroz caldoso','caldoso','alternate_food_sense'),
                              ('chendo, la broma me dolió','chendo','negative_reception'),
                              ('chiflete significa viento frío','chiflete','mention_or_list')]:
            self.assertIn(cue,signals(text,form))
    def test_access(self):
        a=inventory()
        self.assertEqual((a['total'],a['missing_access_notes']),(335,246))
    def test_exposure(self):
        a=dict(sense='one',register='casual',window='2026',audience='friend',medium='oral',
               exposure_unit='turns',place='Cuenca',exposure=10000,hits=100)
        b=dict(a,place='Loja',exposure=100,hits=1)
        self.assertEqual([s['per_thousand'] for s in compare([a,b])['samples']],[10,10])
        self.assertEqual(compare([a,dict(b,register='formal')])['status'],'unmatched')
        self.assertEqual(compare([a,dict(b,exposure=0)])['status'],'insufficient')
    def test_review(self):
        d=build(date(2026,12,22))
        self.assertEqual(len(d['forecasts']),111)
        self.assertEqual([x['due'] for x in d['forecasts'][:3]],['2027-01-21','2027-02-20','2027-03-22'])
        self.assertTrue(all(x['decision']=='abstain' for x in d['claims']))
    def test_strategy(self):
        a=dict(budget=10,cohort='fixed',eligible=100,correct=50,coverage=10,false_claims=1,
               resolved=50,abstentions=20,independent_grade=True)
        for change,out in [(dict(budget=11),'unmatched'),(dict(correct=60,false_claims=2),'keep_current'),
                           (dict(correct=51),'candidate_for_review'),(dict(independent_grade=False),'insufficient')]:
            self.assertEqual(strategy(a,dict(a,**change)),out)
    def test_feedback(self):
        today=date(2026,12,22)
        base=build(today)
        sid=base['priorities'][-1]['sense_id']
        signal=dict(id='event',kind='correction',sense_id=sid,aggregate_consent=True,split='research')
        after=build(today,[signal,signal])
        self.assertEqual(base['claims'],after['claims'])
        self.assertEqual(next(x for x in after['priorities'] if x['sense_id']==sid)['signals']['correction'],1)
        self.assertEqual(build(today,[dict(signal,aggregate_consent=False)]),base)

    def test_discovery(self):
        def sample(k,voice):
            return dict(M,id=k,medium='text',phrase_mining_allowed=True,scripted=False,
                        turns={'line:1':dict(speaker_id=voice,origin_id=k,origin_checked=True,verified_city='Cuenca')})
        a,b=sample('one','a'),sample('two','b')
        loader=lambda k:'frase inventada'
        r=intake([a,b],loader,[])
        self.assertEqual(len(r['unknown_phrases']),1)
        self.assertNotIn('inventada',json.dumps(r))
        for other in (a,sample('two','a'),dict(b,scripted=True),dict(b,phrase_mining_allowed=False)):
            self.assertFalse(intake([a,other],loader,[])['unknown_phrases'])
        self.assertFalse(intake([a,b],loader,['frase inventada'])['unknown_phrases'])

    def test_bad_input(self):
        self.assertEqual(inspect(M,lambda:'',[])['status'],'empty')
        self.assertEqual(inspect(M,lambda:'<text start="..">x</text>',[])['status'],'invalid_timing')

    def test_reposted_clip(self):
        def media(k):
            return dict(M,id=k,phrase_mining_allowed=True,scripted=False,turns={
                'ms:1200':dict(verified_city='Cuenca',speaker_id=k,origin_id=k,duplicate_group='original',origin_checked=True)})
        self.assertFalse(intake([media('one'),media('two')],lambda _:CAP,[])['unknown_phrases'])

    def test_same_guest_other_episode(self):
        g=lineage([event(i,'one',str(i),observed_date='2026-01-%02d'%i) for i in range(1,31)])
        self.assertEqual((g['distinct_dates'],g['original_utterances'],g['traceable_clusters']),(30,30,1))
