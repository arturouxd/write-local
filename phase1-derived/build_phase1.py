#!/usr/bin/env python3
"""Phase 1 isolated organize. Derived output only; inputs read-only.
Rules version phase1-rules-v1 (D1-D10 approved 2026-12-21). Deterministic."""
import json, hashlib, re, unicodedata, collections, os
from urllib.parse import urlparse
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT=os.path.dirname(os.path.abspath(__file__))
RULES="phase1-rules-v1"
def load(p):
    with open(os.path.join(ROOT,p),encoding='utf-8') as f: return json.load(f)
def norm(s):
    s=unicodedata.normalize('NFKD',str(s or '')).lower()
    s=''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+',' ',s).strip()
def h(s): return hashlib.sha256(s.encode()).hexdigest()
AI_MARKERS=('write local','chatgpt','claude','ai generated','ai-generated','groq','llm output')
LIST_MARKERS=('slang words','aussie slang','australian slang','words you need','phrases you','vocabulario','diccionario','dictionary','glossary','word list','expressions')
NATURAL_TYPES={'living-video','living-radio-podcast','living','living-oral-history','oral-archive','forum','living-ads'}
def strand_key(name,url,stype,country):
    n=norm(name)
    if any(m in n for m in AI_MARKERS): return 'EXCLUDED-AI-OUTPUT'
    # recycled AU slang lists: one weak strand family (strategy audit finding)
    if country=='AU' and stype=='reference' and any(m in n for m in ('slang','aussie','straya','lingo')):
        return 'recycled-list-family:AU'
    # creator handle
    m=re.search(r'@([a-z0-9_.]+)',str(name).lower())
    if m: return 'creator:'+m.group(1)
    if url:
        d=urlparse(url).netloc.lower().replace('www.','')
        # social platforms: path first segment is creator/channel
        if d in ('instagram.com','tiktok.com','facebook.com','youtube.com','x.com'):
            seg=[x for x in urlparse(url).path.split('/') if x]
            if seg: return f'creator:{d}/{seg[0].lower()}'
        if d: return 'domain:'+d
    return 'name:'+n
def place_label(src):
    t=norm(json.dumps(src,ensure_ascii=False))
    if 'creator from' in t or 'artist from' in t or 'local creator' in t: return 'creator-from'
    if 'set in' in t: return 'set-in'
    if 'about' in t and 'place' in t: return 'about'
    return 'unknown'
def main():
    reg=load('data/sources-registry.json')['sources']
    cand=load('data/candidate-queue.json')['candidates']
    quorum=load('data/quorum-evidence.json')['evidence']
    trust=load('data/trust.json')
    inputs={}
    for p in ['data/sources-registry.json','data/candidate-queue.json','data/quorum-evidence.json','data/trust.json']:
        inputs[p]=h(open(os.path.join(ROOT,p),'rb').read().decode('utf-8',errors='surrogateescape')) if False else hashlib.sha256(open(os.path.join(ROOT,p),'rb').read()).hexdigest()
    sources=[]
    for i,s in enumerate(sorted(reg,key=lambda x:(norm(x['name']),x.get('url',''))),1):
        country=(s.get('place') or {}).get('country','')
        rights=s.get('licensing_access') or 'unknown-aggregate-only'
        sources.append({
          'source_id':f'src-{i:03d}','name':s['name'],'type':s['type'],'format':s.get('format'),
          'place':s.get('place'),'place_label_type':place_label(s),'url':s.get('url'),
          'evidence_state':s.get('evidence_state'),'inspection_basis':s.get('inspection_basis'),
          'pending_reason':s.get('pending_reason'),'trust_label':s.get('trust'),
          'rights':rights,'rights_defaulted': 'licensing_access' not in s,
          'independence_note':s.get('independence'),'independence_missing':'independence' not in s,
          'strand_key':strand_key(s['name'],s.get('url'),s['type'],country),
          'excluded_ai_output': any(m in norm(s['name']) for m in AI_MARKERS),
          'observed_date':None,'recency':'unknown-undated-never-recent','status_raw':s.get('status')})
    by_name={norm(s['name']):s for s in sources}
    def match_source(name):
        n=norm(name)
        if n in by_name: return by_name[n],'exact'
        # containment either way, longest
        hits=[s for k,s in by_name.items() if k and (k in n or n in k)]
        if hits: return sorted(hits,key=lambda s:-len(s['name']))[0],'containment'
        return None,'unmatched'
    # trust reviewer votes
    cmap={'Ecuador':'EC','Mexico':'MX','Argentina':'AR','Australia':'AU'}
    votes={}
    for key,v in trust.get('words',{}).items():
        place,term=key.split(':',1); parts=place.split('/')
        votes[(norm(term),cmap.get(parts[0],parts[0]),norm(parts[1]) if len(parts)>1 else '')]=v
    records=[]
    for c in sorted(cand,key=lambda x:(x['place'].get('country',''),norm(x['place'].get('city')),norm(x['term']),norm(x['meaning']))):
        country=c['place'].get('country',''); city=c['place'].get('city') or None
        obs=[]; excluded=0
        for s in c['sources']:
            if any(m in norm(s['name']) for m in AI_MARKERS):
                excluded+=1; continue
            m,how=match_source(s['name'])
            stype=(m['type'] if m else s.get('type'))
            if stype=='digestion-2026-12-21': stype='unknown-process-label'
            obs.append({'source_name':s['name'],'source_id':m['source_id'] if m else None,'match':how,
              'type':stype,'inspection_basis':m['inspection_basis'] if m else 'unknown',
              'evidence_state':m['evidence_state'] if m else 'unknown',
              'rights':m['rights'] if m else 'unknown-aggregate-only',
              'place_label_type':m['place_label_type'] if m else 'unknown',
              'strand_key':m['strand_key'] if m else strand_key(s['name'],None,stype,country),
              'recorded_date':s.get('date'),'observed_date':None,'recency':'unknown-undated-never-recent',
              'register':None,'age_generation':None,'counter_evidence':False})
        # quorum video evidence, place-scoped: city must match if candidate has city
        for e in quorum:
            if norm(e['word'])!=norm(c['term']): continue
            for p in e.get('places',[]):
                pc,_,pcity=p.partition('/')
                if pc!=country: continue
                if city and norm(pcity)!=norm(city): continue
                if not city and pcity: continue
                for creator in e.get('creators',[]):
                    obs.append({'source_name':f"quorum video: {creator}",'source_id':None,'match':'quorum-evidence',
                      'type':'living-video','inspection_basis':'summary','evidence_state':'checked',
                      'rights':'unknown-aggregate-only','place_label_type':'unknown',
                      'strand_key':'creator:'+norm(creator),'recorded_date':None,'observed_date':None,
                      'recency':'unknown-undated-never-recent','register':None,'age_generation':None,'counter_evidence':False})
        # dedupe observations by strand+type keeping first sorted
        seen=set(); ded=[]
        for o in sorted(obs,key=lambda x:(x['strand_key'],x['type'],x['source_name'])):
            k=(o['strand_key'],o['type'])
            if k in seen: continue
            seen.add(k); ded.append(o)
        obs=ded
        strands=sorted({o['strand_key'] for o in obs})
        types=sorted({o['type'] for o in obs})
        v=votes.get((norm(c['term']),country,norm(city)))
        named_yes=v.get('distinct_named_yes',0) if v else 0
        no_count=0; offensive=0
        if v:
            for k,n in v.get('counts',{}).items():
                if k.lower().startswith('no'): no_count+=n
                if 'offensive' in k.lower(): offensive+=n
        counter=[]
        if no_count: counter.append(f'reviewer-no:{no_count}')
        if offensive: counter.append(f'reviewer-offensive:{offensive}')
        if 'dunny'==norm(c['term']): counter.append('reported-counter-evidence:fading/dated (digestion report, not in source record)')
        conflict=bool(counter) and (named_yes>0 or len(strands)>=2)
        recent=False  # no observed dates in inputs; recorded/hunt date is not observed date
        natural=any(o['type'] in NATURAL_TYPES for o in obs)
        # tier
        if conflict: tier='conflicting'
        elif named_yes>=10 and named_yes>no_count: tier='reviewer-validated'
        elif named_yes>=3 and named_yes>no_count: tier='reviewer-corroborated'
        elif len(strands)>=5 and len(types)>=2 and recent and not counter: tier='strongly-corroborated'
        elif len(strands)>=3: tier='source-corroborated'
        elif len(strands)==2: tier='candidate'
        elif len(strands)==1 and natural: tier='candidate'
        else: tier='insufficient'
        gates={'quality':bool(obs) and any(o['inspection_basis'] not in ('unknown','not-recorded','not-inspected') for o in obs),
               'scope_city':bool(city),'conflict_clear':not conflict,'rights_aggregate_only_ok':True,
               'risk_clear':offensive==0,'benchmark_passed':False}
        usable=tier in ('source-corroborated','strongly-corroborated','reviewer-corroborated','reviewer-validated') and all(gates.values())
        idiom=' ' in c['term'].strip() or any(w in norm(c['meaning']) for w in ('idiom','expression','greeting','just kidding'))
        capture={
          'context':{'state':'captured' if city else 'insufficient','evidence':f"{country}/{city}" if city else country},
          'cultural_nuance':{'state':'flagged' if offensive or conflict else ('captured' if named_yes else 'insufficient'),'evidence':'reviewer vote' if v else 'no register/risk evidence in record'},
          'idiomatic_expressions':{'state':'captured' if idiom and obs else 'insufficient','evidence':'multiword/idiom sense with source' if idiom and obs else 'no idiom evidence'},
          'specific_terminology':{'state':'captured' if obs else 'insufficient','evidence':f"{len(strands)} strand(s)"}}
        records.append({
          'sense_id':'sense-'+h(norm(c['term'])+'|'+norm(c['meaning'])+'|'+country+'|'+norm(city))[:12],
          'expression':c['term'],'sense_meaning':c['meaning'],
          'place':{'country':country,'city':city,'neighborhood':c['place'].get('neighborhood')},
          'register':None,'age_generation':None,'observations':obs,'strand_count':len(strands),'strands':strands,
          'source_types':types,'natural_use_evidence':natural,'recent_evidence':recent,
          'reviewer':{'named_yes':named_yes,'no':no_count,'offensive':offensive,'age_groups':v.get('by_age_group') if v else None},
          'counter_evidence':counter,'conflict_gate_blocks_use':conflict,'excluded_ai_observations':excluded,
          'tier':tier,'gates':gates,'usable_in_production':usable,'capture':capture,'rules_version':RULES})
    # near-threshold worklist
    work=[]
    for r in records:
        if r['tier'] in ('reviewer-validated','strongly-corroborated'): continue
        missing=[]
        if r['strand_count']==2: missing.append('1 independent strand to reach 3')
        if r['strand_count']>=3 and not r['natural_use_evidence']: missing.append('1 dated natural-talk strand')
        if not r['place']['city']: missing.append('city scope metadata')
        if any(o['match']=='unmatched' for o in r['observations']): missing.append('source registry match/metadata')
        if not r['recent_evidence']: missing.append('observed date (undated never recent)')
        if r['strand_count']<2 and not missing: continue
        if r['strand_count']<2: continue
        priority=0
        if r['place']['city'] in ('Cuenca','Mendoza'): priority+=100
        priority+=r['strand_count']*10+(5 if r['natural_use_evidence'] else 0)-len(missing)
        work.append({'sense_id':r['sense_id'],'expression':r['expression'],'place':r['place'],'tier':r['tier'],
                     'strand_count':r['strand_count'],'source_types':r['source_types'],'missing':missing,'priority':priority})
    work=sorted(work,key=lambda x:(-x['priority'],norm(x['expression'])))
    summary={
      'rules_version':RULES,'inputs_sha256':inputs,'sources':len(sources),'candidates':len(records),
      'sources_checked':sum(1 for s in sources if s['evidence_state']=='checked'),
      'sources_pending':sum(1 for s in sources if s['evidence_state']=='pending'),
      'tiers':dict(sorted(collections.Counter(r['tier'] for r in records).items())),
      'tiers_by_country':{co:dict(sorted(collections.Counter(r['tier'] for r in records if r['place']['country']==co).items())) for co in sorted({r['place']['country'] for r in records})},
      'usable_in_production':sum(1 for r in records if r['usable_in_production']),
      'single_strand':sum(1 for r in records if r['strand_count']==1),
      'data_debt':{
        'sources_missing_rights':sum(1 for s in sources if s['rights_defaulted']),
        'sources_missing_independence':sum(1 for s in sources if s['independence_missing']),
        'sources_place_label_unknown':sum(1 for s in sources if s['place_label_type']=='unknown'),
        'sources_inspection_not_recorded':sum(1 for s in sources if s['inspection_basis'] in ('not-recorded','not-inspected')),
        'candidates_country_only':sum(1 for r in records if not r['place']['city']),
        'candidates_neighborhood_evidence':sum(1 for r in records if r['place']['neighborhood']),
        'observations_unmatched_registry':sum(1 for r in records for o in r['observations'] if o['match']=='unmatched'),
        'observations_total':sum(len(r['observations']) for r in records)},
      'near_threshold_count':len(work)}
    def dump(name,obj):
        with open(os.path.join(OUT,name),'w',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,indent=1,sort_keys=True); f.write('\n')
    dump('sources-normalized.json',{'rules_version':RULES,'sources':sources})
    dump('sense-records.json',{'rules_version':RULES,'records':records})
    dump('near-threshold-worklist.json',{'rules_version':RULES,'worklist':work})
    dump('summary.json',summary)
    manifest={'rules_version':RULES,'inputs_sha256':inputs,'outputs':{}}
    for n in ['sources-normalized.json','sense-records.json','near-threshold-worklist.json','summary.json']:
        manifest['outputs'][n]=hashlib.sha256(open(os.path.join(OUT,n),'rb').read()).hexdigest()
    dump('manifest.json',manifest)
    print(json.dumps(summary,ensure_ascii=False,indent=1))
if __name__=='__main__': main()
