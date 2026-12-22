"""Read-only, deterministic research audit against Write Local v86 snapshots."""
from pathlib import Path
from collections import Counter, defaultdict
from datetime import date
import argparse, hashlib, json, unicodedata

BASE = Path(__file__).resolve().parents[1]/'phase-direct-inspection'/'sense-records.json'
PILOT = ('EC/Cuenca','AR/Mendoza')


def norm(s):
    return ' '.join(unicodedata.normalize('NFC',s).casefold().split())


def key(x):
    p=x['place']
    return (p.get('country') or '?')+'/'+(p.get('city') or '?')


def dated_natural(o):
    try:
        date.fromisoformat(o.get('observed_date') or '')
    except (ValueError, TypeError):
        return False
    return (o.get('qualifying_for_tier') is True and o.get('natural_use') is True
            and o.get('inspection_basis') in {'transcript','full-text','audio-listened','video-watched','direct-observation'}
            and bool(o.get('locator') and o.get('context_note')))


def inspect(x):
    # Explicit prior derivative merges are warnings scoped to this sense.
    # Never transfer an identity or merge across senses from a name match.
    parent={}
    def root(a):
        parent.setdefault(a,a)
        while a!=parent[a]:
            parent[a]=parent[parent[a]]
            a=parent[a]
        return a
    events=x['observations']
    for o in events:
        a,b=o.get('strand_key_before_derivative_merge'),o.get('strand_key')
        if a and b:
            ra,rb=root(a),root(b)
            parent[max(ra,rb)]=min(ra,rb)
    active=set(x['qualifying_strands'])
    groups=defaultdict(list)
    for k in sorted(active):
        groups[root(k)].append(k)
    overlaps=[v for v in groups.values() if len(v)>1]
    uncertain=sum(o.get('strand_identity_uncertain') is not False for o in events)
    counters=sum(o.get('counter_evidence') is True for o in events)
    natural=any(dated_natural(o) for o in events)
    if x['tier']=='conflicting' or counters or x.get('counter_evidence'):
        priority,task=0,'Compare supporting and opposing uses in the same period and register.'
    elif overlaps:
        priority,task=1,'Trace shared originals before treating these sources as independent.'
    elif not natural:
        priority,task=2,'Find dated spontaneous use with a precise locator and check for a competing meaning.'
    elif uncertain:
        priority,task=3,'Verify unresolved speaker and source identities across formats.'
    else:
        priority,task=4,'Seek a counterexample in a different audience or time period.'
    if not x['place'].get('city'):
        task='Establish city evidence without inferring it from a publisher. '+task
    return dict(sense_id=x['sense_id'],expression=x['expression'],meaning=x['sense_meaning'],
                place=key(x), tier=x['tier'], observations=len(events),
                recorded_qualifying_keys=len(active), groups_after_prior_links=len(groups),
                suspected_overlaps=overlaps, identity_unknown_or_uncertain=uncertain,
                dated_located_natural=natural, counter_observations=counters,
                priority=priority, next_question=task, independence_verdict='unverified')


def snapshot(records):
    out={}
    for x in records:
        sid=x['sense_id']
        if not sid or sid in out:
            raise ValueError('Missing or duplicate sense ID')
        out[sid]=inspect(x)
    if not out:
        raise ValueError('Empty input cannot replace a baseline')
    return out


def matrix(rows):
    forms=defaultdict(lambda:defaultdict(list))
    for sid,x in sorted(rows.items()):
        forms[norm(x['expression'])][x['place']].append(dict(
            sense_id=sid,meaning=x['meaning'],tier=x['tier']))
    return {form:{city:places.get(city) or 'unknown' for city in PILOT}
            for form,places in sorted(forms.items()) if set(places).intersection(PILOT)}


def delta(old,new):
    common=sorted(old.keys() & new.keys())
    changed=[]
    for sid in common:
        a,b=old[sid],new[sid]
        if any(a[k]!=b[k] for k in ('expression','meaning','place')):
            raise ValueError('Sense definition changed. Reconcile before comparison: '+sid)
        shifts={k:[a[k],b[k]] for k in a if a[k]!=b[k]}
        if shifts:
            changed.append(dict(sense_id=sid,changes=shifts))
    return dict(matched=len(common), added=sorted(new.keys()-old.keys()),
                removed=sorted(old.keys()-new.keys()), changes=changed,
                accuracy_change=None, explanation='Changes in evidence are not an accuracy score.')


def audit(path,previous=None):
    def read(p):
        raw=Path(p).read_bytes()
        data=json.loads(raw)
        return snapshot(data['records']),hashlib.sha256(raw).hexdigest()
    rows,sha=read(path)
    pilot=[x for x in rows.values() if x['place'] in PILOT]
    queue=sorted(pilot,key=lambda x:(x['priority'], x['place'],norm(x['expression']),x['sense_id']))
    pairs={p:next((x['sense_id'] for x in queue if x['place']==p),None) for p in PILOT}
    result=dict(snapshot_sha256=sha, total=len(rows),
                tiers=dict(Counter(x['tier'] for x in rows.values())),
                city_matrix=matrix(rows),pilot_queue=queue,first_by_city=pairs,
                review_flags=[x for x in rows.values() if x['suspected_overlaps']],
                weekly_change=None, production_use=False, promotions=0)
    if previous:
        before,result['previous_sha256']=read(previous)
        result['weekly_change']=delta(before,rows)
    return result


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--snapshot',type=Path,default=BASE)
    arg.add_argument('--previous',type=Path)
    a=arg.parse_args()
    print(json.dumps(audit(a.snapshot,a.previous),ensure_ascii=False,sort_keys=True,indent=2))
