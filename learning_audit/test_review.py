import unittest
from copy import deepcopy
from review import audit,BASE,delta,inspect,matrix,snapshot

def item(sid='a',word='manso',city='Mendoza',country='AR',meaning='intensifier'):
    return dict(sense_id=sid,expression=word,place=dict(city=city,country=country),
                sense_meaning=meaning,observations=[],qualifying_strands=[],tier='insufficient')

class Audit(unittest.TestCase):
    def test_repeat(self):
        x=item()
        x['observations']=[dict(strand_key='speaker-a')]*30
        x['qualifying_strands']=['speaker-a']
        y=inspect(x)
        self.assertEqual((y['observations'],y['groups_after_prior_links']),(30,1))
        self.assertEqual(y['identity_unknown_or_uncertain'],30)

    def test_links(self):
        x=item()
        x['qualifying_strands']=['a','b','c','d']
        x['observations']=[dict(strand_key_before_derivative_merge=a,strand_key=b)
                            for a,b in [('a','b'),('b','c'),('c','a')]]
        y=inspect(x)
        self.assertEqual(y['suspected_overlaps'],[['a','b','c']])
        self.assertEqual(y['groups_after_prior_links'],2)
        self.assertEqual(y['priority'],1)

    def test_same_form_other_sense(self):
        xs=[item(),item('b','manso','Cuenca','EC','tame')]
        row=matrix(snapshot(xs))['manso']
        self.assertNotEqual(row['EC/Cuenca'][0]['meaning'],row['AR/Mendoza'][0]['meaning'])

    def test_unknown(self):
        self.assertEqual(matrix(snapshot([item()]))['manso']['EC/Cuenca'],'unknown')

    def test_counter(self):
        x=item()
        x['observations']=[dict(counter_evidence=True)]
        self.assertEqual(inspect(x)['priority'],0)

    def test_incomplete(self):
        x=item()
        x['observations']=[dict(verified_natural_use=True,qualifying_for_tier=True)]
        self.assertFalse(inspect(x)['dated_located_natural'])

    def test_no_false_baseline(self):
        self.assertIsNone(audit(BASE)['weekly_change'])
        with self.assertRaises(ValueError):snapshot([])
        with self.assertRaises(ValueError):snapshot([item(),item()])

    def test_matched(self):
        old=snapshot([item(),item('b')])
        new=snapshot([dict(item(),tier='candidate'),item('c')])
        d=delta(old,new)
        self.assertEqual((d['matched'],d['removed'],d['added']),(1,['b'],['c']))
        self.assertEqual(d['changes'][0]['changes']['tier'],['insufficient','candidate'])
        self.assertIsNone(d['accuracy_change'])

    def test_shift(self):
        with self.assertRaises(ValueError):
            delta(snapshot([item()]),snapshot([item(meaning='different')]))

    def test_v86(self):
        report=audit(BASE,BASE)
        self.assertEqual(report['total'],438)
        self.assertEqual(len(report['pilot_queue']),37)
        self.assertEqual({x['expression'] for x in report['review_flags']},{'muco','pacheco','caldoso','gara'})
        self.assertEqual(report['weekly_change']['changes'],[])
        self.assertEqual(report['promotions'],0)
        self.assertFalse(report['production_use'])
        self.assertEqual(report,audit(BASE,BASE))

    def test_direct(self):
        x=item()
        o=dict(inspection_basis='transcript',natural_use=True,qualifying_for_tier=True,
               locator='00:02',observed_date='2026-12-21',context_note='fixture')
        x['observations']=[o]
        self.assertTrue(inspect(x)['dated_located_natural'])
        o['inspection_basis']='summary'
        self.assertFalse(inspect(x)['dated_located_natural'])
