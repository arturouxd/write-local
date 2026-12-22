"""Run the private decision preview. All production gates remain closed."""
import argparse, json, math
from datetime import date,timedelta
from collections import Counter,defaultdict
from origins import inventory,lineage,inspect,norm,token,Path
from review import BASE, PILOT, audit, snapshot, key, dated_natural

CITIES=('EC/Cuenca','EC/Quito','EC/Guayaquil','EC/Loja','AR/Mendoza','CO/Bogotá')
def compare(samples):
    """Rates refer to comparable sampled material only. Unknown stays unknown."""
    if len(samples)<2 or any(not all(s.get(k) for k in
        ('sense','window','register','medium','exposure_unit','audience','place')) for s in samples):
        return dict(status='insufficient')
    strata={tuple(s[k] for k in ('sense','window','register','medium','exposure_unit','audience')) for s in samples}
    if len(strata)!=1 or len({s['place'] for s in samples})!=len(samples):
        return dict(status='unmatched')
    if any(type(s.get('exposure'))!=int or s['exposure']<=0 or type(s.get('hits'))!=int
           or not 0<=s['hits']<=s['exposure'] for s in samples):
        return dict(status='insufficient')
    return dict(status='descriptive_only',samples=[dict(place=s['place'],hits=s['hits'],
        exposure=s['exposure'],per_thousand=1000*s['hits']/s['exposure']) for s in samples])

def card(record,a,records):
    evidence=[o for o in record['observations'] if o.get('qualifying_for_tier') is True]
    conflict=bool(a['counter_observations'] or record.get('counter_evidence') or record['tier']=='conflicting')
    return dict(sense_id=a['sense_id'], expression=a['expression'],city=a['place'],
        recorded_tier=a['tier'],decision='abstain',production_use=False,
        meaning_candidate=a['meaning'],authenticity='dated example present' if a['dated_located_natural'] else 'unconfirmed',
        locality='distinctiveness unknown',frequency='unknown',currency='unverified',
        context={k:v.get('state','unknown') for k,v in record.get('capture',{}).items()},
        appropriateness={'friends':'unverified','advertising':'unverified','banking':'unverified'},
        independence='shared origin flagged' if a['suspected_overlaps'] else 'unverified',
        contradiction='review needed' if conflict else 'none flagged here',
        why=a['next_question'],source_groups=a['groups_after_prior_links'],
        references=[dict(source=o.get('source_id') or o.get('strand_key'),locator=o.get('locator'),
                        date=o.get('observed_date'),basis=o.get('inspection_basis')) for o in evidence],
        other_cities={c:[dict(sense_id=x['sense_id'],meaning=x['sense_meaning'])
            for x in records if key(x)==c and norm(x['expression'])==norm(a['expression'])] or 'unknown'
            for c in CITIES if c!=a['place']})

def forecast(cards,asof,sha):
    return [dict(id=token([sha,c['sense_id'],asof.isoformat(),days]),sense_id=c['sense_id'],
            snapshot=sha,rule='preview-1',cutoff=asof.isoformat(),decision=c['decision'],
            due=(asof+timedelta(days=days)).isoformat(),status='awaiting_unseen_evidence')
            for c in cards for days in (30,60,90)]

def strategy(control,trial):
    """Suggest only. No automatic activation or test-set access."""
    fields=['budget','eligible','correct','false_claims','resolved','coverage','abstentions']
    for r in (control,trial):
        if not r.get('cohort') or not r.get('independent_grade') is True or any(
           type(r.get(k))!=int or r[k]<0 for k in fields): return 'insufficient'
        if not r['eligible'] or not r['budget'] or any(r[k]>r['eligible'] for k in fields[2:]):
            return 'insufficient'
    if any(control[k]!=trial[k] for k in ('budget','eligible','cohort')):return 'unmatched'
    if trial['false_claims']>control['false_claims'] or any(trial[k]<control[k] for k in ('coverage','correct','resolved')):
        return 'keep_current'
    if trial['correct']>control['correct'] or trial['resolved']>control['resolved']:
        return 'candidate_for_review'
    return 'keep_current'

def research_queue(report,feedback):
    work={r['sense_id']:dict(sense_id=r['sense_id'],place=r['place'],expression=r['expression'],
        question=r['next_question'],priority=r['priority'],signals=Counter()) for r in report['pilot_queue']}
    ids={}
    for e in feedback:
        if e['kind'] not in {'correction','disagreement','wrong_prediction','new_use','repeated_edit',
                    'abstention','geography','regression','contradiction','tone_risk'}:
            raise ValueError('Unknown feedback category')
        if e.get('aggregate_consent') is not True or e.get('split')!='research':continue
        k=e['id']
        if k in ids and ids[k]!=e:raise ValueError('Conflicting feedback ID')
        if k not in ids:
            work[e['sense_id']]['signals'][e['kind']]+=1
            ids[k]=e
    for t in work.values():
        if t['signals']:
            t['priority']=min(t['priority'],1)
            t['question']='Investigate feedback without assuming correctness. '+t['question']
    return sorted(work.values(),key=lambda t:(t['priority'],-len(t['signals']),t['sense_id']))

def build(asof,feedback=()):
    data=json.loads(BASE.read_text())['records']
    report=audit(BASE)
    byid={x['sense_id']:x for x in data}
    cards=[card(byid[x['sense_id']],x,data) for x in report['pilot_queue']]
    return dict(asof=asof.isoformat(),production_use=False,source_inventory=inventory(),
        claims=cards,priorities=research_queue(report,feedback),
        forecasts=forecast(cards,asof,report['snapshot_sha256']),
        benchmark='closed',accuracy=None,automation_rate=None)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--as-of',type=date.fromisoformat,required=True)
    cli.add_argument('--feedback',type=Path)
    opts=cli.parse_args()
    feedback=json.loads(opts.feedback.read_text()) if opts.feedback else []
    print(json.dumps(build(opts.as_of,feedback),sort_keys=True,indent=2,ensure_ascii=False))
