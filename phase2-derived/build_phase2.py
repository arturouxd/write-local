#!/usr/bin/env python3
"""Phase 2 targeted digestion. Derived only; phase1 inputs read-only.
Rules phase2-rules-v1: D1 no volume hunting; dated independent strands only;
undated never recent; derivative same strand; rights unknown aggregate-only;
AI/operational feedback never evidence; conflict/scope gates block promotion."""
import json, hashlib, os, collections, copy
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT=os.path.dirname(os.path.abspath(__file__))
def load(p):
    with open(os.path.join(ROOT,p),encoding='utf-8') as f: return json.load(f)
# (expression,city) -> new dated strand or None; conservative acceptance
ADD={
 ('manso','Mendoza'):dict(name='Instagram @wabifunclub Mendoza reel',url='https://www.instagram.com/reel/DK3AFwxpkgH/',date='2025-06-13',type='living-video',strand='creator:instagram.com/wabifunclub',natural=True,note='Mendoza sense huge/awesome'),
 ('pandito','Mendoza'):dict(name='San Rafael Digital Pandito feature',url='https://www.sanrafaeldigital.com/post/pandito-el-emprendimiento-de-dos-mendocinas-en-buenos-aires-que-aman-las-tortitas-fue-como-sent',date='2025-02-18',type='living',strand='domain:sanrafaeldigital.com',natural=True,note='shallow pool; far/lost shade flagged unmerged'),
 ('topar','Mendoza'):dict(name='Instagram @tortitaspandito directions reel',url='https://www.instagram.com/reel/DH3sh_jAKc2/',date='2025-03-31',type='living-video',strand='creator:instagram.com/tortitaspandito',natural=True,note='donde topa directions'),
 ('acequia','Mendoza'):dict(name='Mendoza Post Los Corralitos acequia',url='https://www.mendozapost.com/policiales/borracho-cayo-con-su-auto-en-una-acequia-en-los-corralitos/',date='2025-08-03',type='living',strand='domain:mendozapost.com',natural=True,note='roadside irrigation channel'),
 ('zonda','Mendoza'):dict(name='El Nueve Lluvias y Zonda en Mendoza',url='https://elnueve.com/mendoza/lluvias-y-zonda-en-mendoza-a-que-hora-y-donde-se-esperan_20261220/',date='2026-12-20',type='living',strand='domain:elnueve.com',natural=True,note='named wind event; definition rests on glossary'),
 ('lomito','Mendoza'):dict(name='Inmendoza Nole lomo',url='https://www.inmendoza.com/nole-lomos-mendoza-gastronomia/',date='2026-12-09',type='living',strand='domain:inmendoza.com',natural=True,note='loaded steak sandwich; Gauchito duplicate collapsed first'),
 ('caldoso','Cuenca'):dict(name='ECUASUR No vayas a Cuenca sin saber esto',url='https://ecuasurfmradio.com/2024/10/30/no-vayas-a-cuenca-sin-saber-esto/',date='2024-10-30',type='living-radio-podcast',strand='domain:ecuasurfmradio.com',natural=False,note='guide, weak natural talk'),
 ('chendo','Cuenca'):dict(name='Notimercio De gara a chendo',url='https://notimercio.ec/2026/11/03/de-gara-a-chendo-las-palabras-con-las-que-cuenca-cuenta-su-identidad/',date='2026-11-03',type='living',strand='domain:notimercio.ec',natural=False,note='news compilation, illustrative'),
}
# date fixes for existing observations by source-name substring
DATEFIX={'notimercio':'2026-11-03','ecuador.travel':'2024-10-24','matador':'2018-02-09','uazuay':'2017-01-17',"q'gara":'2026-10-18','mendoza travel':'2026-12-04','el nueve':'2024-06-07','academia argentina':'2012-01-01','gauchito':'2023-11-10'}
# scope-blocked finds recorded, not counted for city
SCOPE_BLOCKED=[
 dict(expression='guambra',city='Cuenca',found='Ecuador Chequea 2024-07-05 Quito usage + ASALE Ec. 2010',reason='Ecuador/Andean scope, not Cuenca; counter-evidence to Cuenca-only'),
 dict(expression='pacheco',city='Cuenca',found='Francisco Stereo FB 2026-09-11',reason='Ecuador-wide, city unverified'),
 dict(expression='choco',city='Mendoza',found='Guiñazú Viajes reel 2026-12-18 choco=dog generic',reason='partial meaning, curly-haired scope unconfirmed, counter-evidence open'),
 dict(expression='chiflete',city='Mendoza',found='WineTourFun guide 2024-07-27',reason='reference guide, provenance/AI unverified, not natural talk'),
 dict(expression='muco',city='Cuenca',found='none',reason='only recycled lists; honest gap'),
]
PENDING_SAMPLE=dict(sampled=15,metadata_digested=9,no_gain=6,
 note='metadata-digested, pending listening substate; listing/scripted summary is not natural-talk strand; pending total remains 74 for listening/transcript')
def main():
    data=load('phase1-derived/sense-records.json'); records=copy.deepcopy(data['records'])
    before=collections.Counter(r['tier'] for r in records)
    changes=[]
    for r in records:
        key=(r['expression'],(r.get('place') or {}).get('city'))
        # collapse known duplicates: lomito Gauchito quorum+music same creator; gara Q'GARA duplicate
        if key in (('lomito','Mendoza'),('gara','Cuenca')):
            seen=set(); obs=[]
            for o in r['observations']:
                k='gauchito' if 'gauchito' in o['source_name'].lower() else ("q'gara" if "q'gara" in o['source_name'].lower() else o['strand_key']+o['type'])
                if k in seen: continue
                seen.add(k); obs.append(o)
            if len(obs)!=len(r['observations']): changes.append(f"{key[0]} duplicate strand collapsed {len(r['observations'])}->{len(obs)} observations")
            r['observations']=obs
        for o in r['observations']:
            for sub,d in DATEFIX.items():
                if sub in o['source_name'].lower() and not o.get('observed_date'):
                    o['observed_date']=d; o['recency']='dated-recent' if d>='2024-01-01' else 'dated-not-recent'
        if key in ADD:
            a=ADD[key]
            if a['strand'] not in {o['strand_key'] for o in r['observations']}:
                r['observations'].append(dict(source_name=a['name'],source_id=None,match='phase2-targeted',type=a['type'],
                  inspection_basis='public-metadata',evidence_state='checked',rights='unknown-aggregate-only',
                  place_label_type='creator-from',strand_key=a['strand'],recorded_date='2026-12-21',
                  observed_date=a['date'],recency='dated-recent',register=None,age_generation=None,
                  counter_evidence=False,url=a['url'],natural_use=a['natural'],note=a['note']))
                changes.append(f"{key[0]} +1 dated strand {a['date']}")
        strands={o['strand_key'] for o in r['observations']}
        types={o['type'] for o in r['observations']}
        dated_recent=any(o.get('recency')=='dated-recent' for o in r['observations'])
        r['strand_count']=len(strands); r['source_types']=sorted(types); r['has_dated_recent']=dated_recent
        old=r['tier']
        if r.get('conflict_gate_blocks_use'): r['tier']='conflicting'
        elif len(strands)>=5 and len(types)>=2 and dated_recent and not r.get('counter_evidence'): r['tier']='strongly-corroborated'
        elif len(strands)>=3: r['tier']='source-corroborated'
        elif len(strands)==2: r['tier']='candidate'
        else: r['tier']=old if old in ('candidate','insufficient') else 'insufficient'
        if r['tier']!=old: changes.append(f"{key[0]} tier {old}->{r['tier']} strands={len(strands)}")
    after=collections.Counter(r['tier'] for r in records)
    work=[r for r in records if r['tier']=='candidate' and r['strand_count']==2]
    summary=dict(rules_version='phase2-rules-v1',records=len(records),tiers_before=dict(before),tiers_after=dict(after),
      usable_in_production=0,benchmark_gate='not passed',changes=sorted(changes),scope_blocked=SCOPE_BLOCKED,
      pending_sample=PENDING_SAMPLE,pending_total=74,near_threshold_candidate_2strand=len(work),
      inputs_sha256={p:hashlib.sha256(open(os.path.join(ROOT,p),'rb').read()).hexdigest() for p in ['phase1-derived/sense-records.json','phase1-derived/near-threshold-worklist.json']})
    for name,obj in [('sense-records-phase2.json',dict(rules_version='phase2-rules-v1',records=records)),
                     ('summary-phase2.json',summary)]:
        with open(os.path.join(OUT,name),'w',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,indent=1,sort_keys=True)
    print(json.dumps(summary,ensure_ascii=False,indent=1))
if __name__=='__main__': main()
