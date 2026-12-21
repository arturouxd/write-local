#!/usr/bin/env python3
"""Derived rules v2: fix Minga Phase1 challenges. Derived only, inputs snapshot read-only.
1 unmatched/quorum/containment observations cannot raise tier (supporting only).
2 strand identity creator/source-family canonical; platform/domain alone never merges
  distinct creators; same creator across platforms one strand; unknown creator collapses
  conservatively to one strand per record with explicit uncertainty.
3 structured counter-evidence; unresolved material conflict gates promotion/use.
4 worklist ranked by evidence quality, not count proximity alone.
No production change. Deterministic, reproducible from inputs/ snapshot."""
import json, hashlib, re, unicodedata, collections, os, copy
OUT=os.path.dirname(os.path.abspath(__file__))
INP=os.path.join(OUT,'inputs')
RULES='derived-rules-v2'
NATURAL_TYPES={'living-video','living-radio-podcast','living','living-oral-history','oral-archive','forum','living-ads'}
QUALIFYING_MATCH={'exact','phase2-targeted'}
# Same creator/family under different names/platforms -> one strand.
ALIASES=[
 ('marcelo ginart','creator:marcelo-ginart'),
 ('turismo mendoza','creator:turismo-mendoza'),
 ('palabras unicas mendoza turismo','creator:turismo-mendoza'),
 ('el nueve','family:elnueve'),('elnueve','family:elnueve'),
 ('gauchito','creator:gauchito'),
 ("q'gara",'creator:qgara'),('qgara','creator:qgara'),
 ('matador network','family:matadornetwork'),('matadornetwork','family:matadornetwork'),
 ('corpus ameresco','family:corpus-ameresco'),('corpusameresco','family:corpus-ameresco'),
]
SOCIAL={'instagram.com','tiktok.com','facebook.com','youtube.com','x.com'}
GENERIC_SEG={'reel','reels','watch','video','videos','shorts','post','posts','p','tv'}
def norm(s):
    s=unicodedata.normalize('NFKD',str(s or '')).lower()
    s=''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+',' ',s).strip()
def slug(s): return norm(s).replace(' ','-')
def canonical_strand(obs):
    """Return (strand_key_v2, identity_basis, uncertainty)."""
    name=str(obs.get('source_name') or '')
    n=norm(name); sk=str(obs.get('strand_key') or '')
    for needle,key in ALIASES:
        if needle in n or needle.replace(' ','') in sk.replace('-','').replace('.',''):
            return key,'alias-canonical',False
    # explicit @handle in name = creator, whatever platform/domain
    m=re.search(r'@([a-z0-9_.]+)',name.lower())
    if m: return 'creator:'+m.group(1).strip('.'),'handle-in-name',False
    # quorum creator name
    if name.lower().startswith('quorum video:'):
        creator=name.split(':',1)[1].strip()
        # "El Nueve / Feli Nobili" handled by alias above; slash = channel/person family
        if '/' in creator: return 'family:'+slug(creator.split('/')[0]),'quorum-channel-family',False
        return 'creator:'+slug(creator),'quorum-creator-name',False
    # creator:<platform>/<handle> ; generic segment = unknown creator, never a strand identity
    m=re.match(r'creator:([^/]+)/(.+)',sk)
    if m:
        handle=m.group(2).strip().lower()
        if handle in GENERIC_SEG:
            # try recover creator from source name: "... <Name> reel"
            mm=re.search(r'\b([A-Z][a-z]+(?: [A-Z][a-z]+)+) reel\b',name)
            if mm: return 'creator:'+slug(mm.group(1)),'creator-name-in-title',False
            return 'unknown-creator','social-post-creator-not-identified',True
        return 'creator:'+handle,'social-handle-platform-stripped',False
    if sk.startswith('creator:'):
        return 'creator:'+slug(sk[8:]),'creator-name',False
    if sk.startswith('domain:'):
        domain=sk[7:]
        if domain in SOCIAL:
            return 'unknown-creator','social-domain-only',True
        # publisher domain = source family; distinct named creators above already split out
        return 'family:'+domain,'publisher-domain-family',False
    if sk.startswith('recycled-list-family'):
        return sk,'recycled-list-family',False
    if sk.startswith('name:'):
        return 'named-source:'+slug(sk[5:]),'named-source-no-registry-match',True
    return 'unknown-creator','no-identity',True

# Structured counter-evidence known from reports/Phase2 scope blocks.
COUNTER_KNOWN={
 ('dunny','AU',None):[dict(kind='fading-dated-usage',scope='AU',status='unresolved',material=True,
   provenance='digestion report counter-evidence, now structured record',gates_promotion=True,gates_use=True)],
 ('guambra','EC','Cuenca'): [dict(kind='scope-counter-evidence',scope='Ecuador/Andean, not Cuenca-specific',status='unresolved',material=True,
   provenance='Phase2 scope-blocked: Ecuador Chequea Quito + ASALE Ec.',gates_promotion=True,gates_use=True)],
 ('choco','AR','Mendoza'):[dict(kind='sense-scope-counter-evidence',scope='generic dog sense; curly-haired Mendoza scope unconfirmed',status='unresolved',material=True,
   provenance='Phase2 scope-blocked find',gates_promotion=True,gates_use=True)],
}
def main():
    with open(os.path.join(INP,'sense-records-phase2.json'),encoding='utf-8') as f: records=copy.deepcopy(json.load(f)['records'])
    inputs={n:hashlib.sha256(open(os.path.join(INP,n),'rb').read()).hexdigest() for n in sorted(os.listdir(INP))}
    before=collections.Counter(r['tier'] for r in records)
    changes=[]
    for r in records:
        old_tier=r['tier']; old_strands=r.get('strand_count')
        for o in r['observations']:
            key,basis,uncertain=canonical_strand(o)
            o['strand_key_v1']=o.get('strand_key'); o['strand_key']=key
            o['strand_identity_basis']=basis; o['strand_identity_uncertain']=uncertain
            o['qualifying_for_tier']=o.get('match') in QUALIFYING_MATCH
            o['tier_role']='qualifying' if o['qualifying_for_tier'] else 'supporting-only-cannot-raise-tier'
            if not o['qualifying_for_tier']:
                o['supporting_reason']={'unmatched':'no registry source_id/provenance match',
                  'quorum-evidence':'sense+place matched but no source_id/url/date provenance in record',
                  'containment':'fuzzy containment match, not exact provenance'}.get(o.get('match'),'non-exact match')
        qual=[o for o in r['observations'] if o['qualifying_for_tier']]
        supp=[o for o in r['observations'] if not o['qualifying_for_tier']]
        qstrands=sorted({o['strand_key'] for o in qual})
        sstrands=sorted({o['strand_key'] for o in supp})
        qtypes=sorted({o['type'] for o in qual})
        natural_q=any(o['type'] in NATURAL_TYPES or o.get('natural_use') for o in qual)
        recent_q=any(o.get('recency')=='dated-recent' for o in qual)
        # structured counter-evidence
        counter=[]
        rev=r.get('reviewer') or {}
        if rev.get('offensive'): counter.append(dict(kind='reviewer-offensive',scope='record place',status='unresolved',material=True,count=rev['offensive'],provenance='trust.json reviewer counts',gates_promotion=True,gates_use=True))
        if rev.get('no'): counter.append(dict(kind='reviewer-no',scope='record place',status='unresolved',material=rev['no']>=(rev.get('named_yes') or 0),count=rev['no'],provenance='trust.json reviewer counts',gates_promotion=rev['no']>=(rev.get('named_yes') or 0),gates_use=rev['no']>=(rev.get('named_yes') or 0)))
        counter+=copy.deepcopy(COUNTER_KNOWN.get((r['expression'],r['place']['country'],r['place'].get('city')),[]))
        # legacy free-text counter not already structured
        for c in r.get('counter_evidence') or []:
            if isinstance(c,str) and not counter:
                counter.append(dict(kind='legacy-reported',scope='record place',status='unresolved',material=True,provenance=c,gates_promotion=True,gates_use=True))
        conflict=any(c.get('material') and c.get('status')=='unresolved' and c.get('gates_promotion') for c in counter)
        named_yes=rev.get('named_yes') or 0; no_count=rev.get('no') or 0
        if conflict: tier='conflicting'
        elif named_yes>=10 and named_yes>no_count: tier='reviewer-validated'
        elif named_yes>=3 and named_yes>no_count: tier='reviewer-corroborated'
        elif len(qstrands)>=5 and len(qtypes)>=2 and recent_q and natural_q and not counter: tier='strongly-corroborated'
        elif len(qstrands)>=3: tier='source-corroborated'
        elif len(qstrands)==2: tier='candidate'
        elif len(qstrands)==1 and natural_q: tier='candidate'
        else: tier='insufficient'
        r['tier_before_v2']=old_tier; r['strand_count_before_v2']=old_strands
        r['tier']=tier; r['qualifying_strands']=qstrands; r['qualifying_strand_count']=len(qstrands)
        r['supporting_strands']=sstrands; r['supporting_observation_count']=len(supp)
        r['strand_count']=len(qstrands); r['strands']=qstrands; r['source_types']=qtypes
        r['natural_use_evidence']=natural_q; r['recent_evidence']=recent_q; r['has_dated_recent']=recent_q
        r['counter_evidence_records']=counter; r['counter_evidence']=[c['kind'] for c in counter]
        r['conflict_gate_blocks_use']=conflict; r['conflict_gate_blocks_promotion']=conflict
        r['gates']={'quality':bool(qual),'scope_city':bool(r['place'].get('city')),'conflict_clear':not conflict,
                    'rights_aggregate_only_ok':True,'risk_clear':not rev.get('offensive'),'benchmark_passed':False}
        r['usable_in_production']=False; r['rules_version']=RULES
        if tier!=old_tier:
            reasons=[]
            if conflict: reasons.append('unresolved material counter-evidence gates promotion')
            if supp and len(qstrands)<3: reasons.append(f"{len(supp)} supporting-only obs cannot raise tier")
            if old_strands!=len(qstrands): reasons.append(f"strands {old_strands}->{len(qstrands)} qualifying after identity/provenance rules")
            changes.append(dict(expression=r['expression'],place=r['place'],tier_before=old_tier,tier_after=tier,
                                qualifying_strands=len(qstrands),supporting_observations=len(supp),reasons=reasons))
    after=collections.Counter(r['tier'] for r in records)
    # Worklist ranked by evidence quality
    work=[]
    for r in records:
        if r['tier'] in ('strongly-corroborated','reviewer-validated','reviewer-corroborated','conflicting'): continue
        # near-threshold only: within reach, not every weak record
        if not (r['qualifying_strand_count']>=2 or (r['place'].get('city') in ('Cuenca','Mendoza') and r['qualifying_strand_count']>=1)): continue
        qual=[o for o in r['observations'] if o['qualifying_for_tier']]
        dated_natural=any((o['type'] in NATURAL_TYPES or o.get('natural_use')) and o.get('recency')=='dated-recent' for o in qual)
        components={
          'first_proof_place':30 if r['place'].get('city') in ('Cuenca','Mendoza') else 0,
          'dated_natural_talk':25 if dated_natural else 0,
          'natural_talk':15 if r['natural_use_evidence'] else 0,
          'dated_recent':15 if r['recent_evidence'] else 0,
          'city_scope':15 if r['place'].get('city') else 0,
          'type_diversity':5*len(r['source_types']),
          'qualifying_strands':5*r['qualifying_strand_count'],
          'metadata_fixable':10 if any(o['match'] in ('unmatched','containment') for o in r['observations']) and r['qualifying_strand_count']>=1 else 0,
          'supporting_leads':min(10,2*r['supporting_observation_count']),
        }
        missing=[]
        if r['qualifying_strand_count']<3: missing.append(f"{3-r['qualifying_strand_count']} qualifying independent strand(s) to source-corroborated")
        if not dated_natural: missing.append('dated natural-talk strand')
        if not r['place'].get('city'): missing.append('city scope')
        if r['supporting_observation_count']: missing.append('provenance-match supporting observations or replace with qualifying sources')
        work.append(dict(sense_id=r['sense_id'],expression=r['expression'],place=r['place'],tier=r['tier'],
          qualifying_strand_count=r['qualifying_strand_count'],supporting_observation_count=r['supporting_observation_count'],
          source_types=r['source_types'],quality_score=sum(components.values()),score_components=components,missing=missing))
    work=sorted(work,key=lambda x:(-x['quality_score'],norm(x['expression']),x['place']['country']))
    for i,w in enumerate(work,1): w['rank']=i
    summary=dict(rules_version=RULES,records=len(records),tiers_before_v2=dict(sorted(before.items())),
      tiers_after_v2=dict(sorted(after.items())),usable_in_production=0,benchmark_gate='not passed',
      tier_changes=sorted(changes,key=lambda x:(x['tier_before'],x['tier_after'],norm(x['expression']))),
      observations=dict(total=sum(len(r['observations']) for r in records),
        qualifying=sum(1 for r in records for o in r['observations'] if o['qualifying_for_tier']),
        supporting_only=sum(1 for r in records for o in r['observations'] if not o['qualifying_for_tier']),
        by_match=dict(sorted(collections.Counter(o['match'] for r in records for o in r['observations']).items())),
        unknown_creator=sum(1 for r in records for o in r['observations'] if o['strand_key']=='unknown-creator')),
      conflicting_records=[dict(expression=r['expression'],place=r['place'],counter=r['counter_evidence_records']) for r in records if r['tier']=='conflicting'],
      worklist_count=len(work),worklist_top20=work[:20],inputs_sha256=inputs)
    def dump(name,obj):
        with open(os.path.join(OUT,name),'w',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,indent=1,sort_keys=True); f.write('\n')
    dump('sense-records-v2.json',dict(rules_version=RULES,records=records))
    dump('near-threshold-worklist-v2.json',dict(rules_version=RULES,ranking='evidence quality: first-proof place, dated natural talk, natural, recency, city scope, type diversity, qualifying strands, metadata fixability, supporting leads',worklist=work))
    dump('summary-v2.json',summary)
    manifest=dict(rules_version=RULES,inputs_sha256=inputs,outputs={})
    for n in ['sense-records-v2.json','near-threshold-worklist-v2.json','summary-v2.json']:
        manifest['outputs'][n]=hashlib.sha256(open(os.path.join(OUT,n),'rb').read()).hexdigest()
    dump('manifest-v2.json',manifest)
    print(json.dumps({k:summary[k] for k in ('tiers_before_v2','tiers_after_v2','observations','worklist_count','usable_in_production')},indent=1))
    print('tier changes',len(changes))
if __name__=='__main__': main()
