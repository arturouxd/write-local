#!/usr/bin/env python3
"""Derived v4 iteration 2026-12-21. NO EMAILS, derived only, no push.
Targeted Cuenca+Mendoza evidence, provenance self-correction (Pilo original/
Ginart derivative, Encalada single-strand flag, scope honesty), re-qualify
under v2 tier rules. List/mention strands count as before but are flagged
list_only when a record has zero natural-use qualifying evidence.
Deterministic from inputs/ + additions below."""
import json,hashlib,os,copy,collections,re,unicodedata
OUT=os.path.dirname(os.path.abspath(__file__)); INP=os.path.join(OUT,'inputs')
RULES='derived-rules-v2+targeted-v4-2026-12-21'
NATURAL={'living-video','living-radio-podcast','living','living-oral-history','oral-archive','forum','living-ads'}
def norm(s):
 s=unicodedata.normalize('NFKD',str(s or '')).lower(); s=''.join(c for c in s if not unicodedata.combining(c))
 return re.sub(r'[^a-z0-9]+',' ',s).strip()
def obs(name,url,date,creator,place_label,typ,strand,natural,note,qualifying=True):
 return dict(source_name=name,url=url,observed_date=date,recorded_date='2026-12-21',creator=creator,
  place_label_type=place_label,type=typ,strand_key=strand,natural_use=natural,note=note,
  match='targeted-v4-2026-12-21' if qualifying else 'targeted-v4-supporting',
  qualifying_for_tier=qualifying,tier_role='qualifying' if qualifying else 'supporting-only-cannot-raise-tier',
  evidence_state='checked',inspection_basis='public-metadata',rights='unknown-aggregate-only',
  recency='dated-recent' if date and date>='2024-01-01' else ('dated-not-recent' if date else 'unknown-undated-never-recent'),
  register=None,age_generation=None,counter_evidence=False,source_id=None,
  strand_identity_basis='creator-publisher-explicit',strand_identity_uncertain=False)
NEW=[
 # Cuenca provenance matches / new list strands (natural talk still missing)
 ('chendo','Cuenca',obs('ECUASUR Cuenca guide chendo','https://ecuasurfmradio.com/2024/10/30/no-vayas-a-cuenca-sin-saber-esto/','2024-10-30','ECUASUR 102.1 FM','creator-from','living-radio-podcast','family:ecuasurfmradio.com',False,'provenance-match: exact joke-reveal example in guide/list; mention, not natural talk')),
 ('caldoso','Cuenca',obs('Matador 30 senales Cuenca caldoso','https://matadornetwork.com/es/senales-de-que-creciste-en-cuenca/','2015-07-17','Matador Network','set-in','reference','family:matadornetwork',False,'listicle embedded assertion; Goraymi copy same strand; not natural talk')),
 ('gara','Cuenca',obs('ECUASUR Cuenca guide gara','https://ecuasurfmradio.com/2024/10/30/no-vayas-a-cuenca-sin-saber-esto/','2024-10-30','ECUASUR 102.1 FM','creator-from','living-radio-podcast','family:ecuasurfmradio.com',False,'provenance-match list mention')),
 ('gara','Cuenca',obs('Ricardo Andrade Malo Cuenca caption gara','https://www.instagram.com/reel/DfxRGSai7NF/','2026-11-15','Ricardo Andrade Malo','set-in','living-video','creator:ricardo-andrade-malo',True,'caption natural use; creator-from unproven, supporting only',qualifying=False)),
 ('chendo','Cuenca',obs('Banco Central Cuenca explainer chendo','https://www.instagram.com/reel/DfSUskeh_tX/','2026-11-03','Banco Central del Ecuador','set-in','living-video','family:banco-central-ecuador',False,'scripted mention, not joke-reveal; supporting only',qualifying=False)),
 # Mendoza targeted
 ('chiflete','Mendoza',obs('DeMendozaSoy identity reel chiflete','https://www.instagram.com/reel/DezysF4FL4Q/','2026-10-22','DeMendozaSoy @demendozasoyok','creator-from','living-video','creator:demendozasoyok',True,'elicited identity scene, draft sense; province scope')),
 ('chiflete','Mendoza',obs('WineTourFun frases tipicas Mendoza','https://winetourfun.com/es/frases-tipicas-de-mendoza/','2024-07-27','WineTourFun / Maipu Bikes','about','reference','family:winetourfun.com',False,'phrase guide reference, Maipu context')),
 ('acequia','Mendoza',obs('617 News acequia accident','https://617.news/un-conductor-de-aplicacion-se-emborracho-y-cayo-con-su-auto-a-una-acequia/','2026-11-18','617 News FM 91.9 Mendoza','set-in','living','family:617.news',True,'routine accident reporting ordinary use')),
 ('acequia','Mendoza',obs('Mendoza Viva acequias litter law','https://mendozaviva.com/2026/09/03/ciudad-impulsa-ley-agravar-multas-residuos-cauces/','2026-09-03','Mendoza Viva','set-in','living','family:mendozaviva.com',True,'Ciudad civic reporting; municipal-release derivatives same family')),
 ('zonda','Mendoza',obs('Gobierno Mendoza Defensa Civil zonda','https://www.mendoza.gov.ar/prensa/defensa-civil-recomienda-precauciones-ante-la-posibilidad-de-viento-zonda-en-mendoza/','2025-08-21','Gobierno de Mendoza / Defensa Civil','about','living','family:mendoza.gov.ar',True,'official alert province scope; date via linked gov post, page undated')),
 ('zonda','Mendoza',obs('Diario UNO zonda alert Threads','https://www.threads.com/@diariounocomar/post/DgkMkWyDUvz','2026-12-05','Diario UNO','about','living','family:diariouno',True,'alert publisher strand; underlying alert derivative of Defensa Civil/SMN')),
 ('lomito','Mendoza',obs('Mike Duarte lomito Las Heras','https://www.instagram.com/reel/DOhpW_jjGr5/','2025-09-13','Mike Duarte @mikeduarteok','set-in','living-video','creator:mikeduarteok',True,'food review evaluative talk Gran Mendoza')),
 ('manso','Mendoza',obs('Emetur Mendoza Manso Destino','https://www.mendoza.gov.ar/prensa/mendoza-lanza-su-nueva-campana-mendoza-manso-destino-una-apuesta-estrategica-para-captar-al-turismo-nacional-e-internacional/','2025-05-15','Gobierno de Mendoza / Emetur','about','living-ads','family:mendoza.gov.ar/emetur',False,'scripted campaign explicit sense; derivatives same strand')),
 ('manso','Mendoza',obs('DeMendozaSoy Manso Zonda scene','https://www.instagram.com/reel/DezysF4FL4Q/','2026-10-22','DeMendozaSoy @demendozasoyok','creator-from','living-video','creator:demendozasoyok',True,'elicited identity scene intensifier')),
 ('pandito','Mendoza',obs('WineTourFun frases pandito','https://winetourfun.com/es/frases-tipicas-de-mendoza/','2024-07-27','WineTourFun / Maipu Bikes','about','reference','family:winetourfun.com',False,'phrase guide reference')),
 ('pandito','Mendoza',obs('Sub Triforifai expresiones mendocinas','https://www.instagram.com/reel/DH9NmjBSDYL/','2025-04-02','Sub Triforifai @sub.triforifai','creator-from','living-video','creator:sub-triforifai',True,'elicited skit; provenance fix for supporting quorum strand')),
 ('topar','Mendoza',obs('El Medio Mendoza topar narration','https://www.elmedio.com/sociedad/2025/11/7/el-dia-que-un-falso-paralitico-un-guitarrista-asaltaron-un-camion-blindado-en-mendoza-8827.html','2025-11-07','El Medio / Rolando Lopez','set-in','living','family:elmedio.com',True,'ordinary location narration Ciudad')),
 ('topar','Mendoza',obs('WineTourFun frases topar','https://winetourfun.com/es/frases-tipicas-de-mendoza/','2024-07-27','WineTourFun / Maipu Bikes','about','reference','family:winetourfun.com',False,'phrase guide reference')),
]
SCOPE_FLAGS={'guambra':'Andean/Ecuador-wide, Cuenca-specificity unproven','achachay':'Sierra/inter-Andean wide','pacheco':'Ecuador/Venezuela/Costa Rica wide, Cuenca-specificity weak','hacer vaca':'pan-Latin-American','acequia':'general Spanish, Mendoza salience cultural','zonda':'province/Cuyo scope, alerts often outside Gran Mendoza','chiflete':'Ar/Ur general per ASALE/RAE'}
def main():
 records=copy.deepcopy(json.load(open(os.path.join(INP,'sense-records-v3.json'),encoding='utf-8'))['records'])
 inputs={n:hashlib.sha256(open(os.path.join(INP,n),'rb').read()).hexdigest() for n in sorted(os.listdir(INP))}
 before=collections.Counter(r['tier'] for r in records); added=[]; corrections=[]
 # Self-correction 1: Pilo original / Ginart derivative, date strand
 for r in records:
  for o in r['observations']:
   if o.get('strand_key')=='creator:marcelo-ginart':
    o['strand_key_before_v4_correction']=o['strand_key']; o['strand_key']='creator:pilo-mendozia'
    o['creator_before_v4_correction']=o.get('creator'); o['creator']='Pilo (Octavio) @pilo.mendozia; Marcelo Ginart repost derivative'
    o['url_before_v4_correction']=o.get('url'); o['url']='https://www.instagram.com/reel/DY2KDwHoCPw/'
    o['observed_date']='2026-05-27'; o['recency']='dated-recent'
    o['provenance_correction']='original 2026-05-27, Ginart 2026-05-29 repost same strand, no new strand'
    corrections.append(dict(expression=r['expression'],correction='pilo-original-ginart-derivative'))
 # Self-correction 2: Encalada hidden single strand flag (no tier change alone)
 for r in records:
  if r['place'].get('city')=='Cuenca':
   keys={o['strand_key'] for o in r['observations']}
   if keys & {'family:ecuador-travel-notimercio-derivative','family:uazuay.edu.ec'}:
    r['independence_flag']='Encalada derivative root may link EcuadorTravel/Notimercio/Uazuay/Prolipa; treat as one strand where derivative'
 for expr,city,o in NEW:
  for r in records:
   if r['expression']==expr and r['place'].get('city')==city:
    if not any(x.get('url')==o['url'] and x.get('strand_key')==o['strand_key'] for x in r['observations']):
     r['observations'].append(copy.deepcopy(o)); added.append(dict(expression=expr,city=city,url=o['url'],date=o['observed_date'],creator=o['creator'],strand=o['strand_key'],qualifying=o['qualifying_for_tier'],natural=o['natural_use']))
    break
 changes=[]
 for r in records:
  old=r['tier']; oldq=r['qualifying_strand_count']
  qual=[o for o in r['observations'] if o.get('qualifying_for_tier')]
  supp=[o for o in r['observations'] if not o.get('qualifying_for_tier')]
  qstrands=sorted({o['strand_key'] for o in qual}); qtypes=sorted({o['type'] for o in qual})
  natural=any(o.get('natural_use') for o in qual)
  natural_type=any(o['type'] in NATURAL or o.get('natural_use') for o in qual)
  recent=any(o.get('recency')=='dated-recent' for o in qual)
  counter=r.get('counter_evidence_records') or []
  conflict=any(c.get('material') and c.get('status')=='unresolved' and c.get('gates_promotion') for c in counter)
  rev=r.get('reviewer') or {}; ny=rev.get('named_yes') or 0; no=rev.get('no') or 0
  if conflict: tier='conflicting'
  elif ny>=10 and ny>no: tier='reviewer-validated'
  elif ny>=3 and ny>no: tier='reviewer-corroborated'
  elif len(qstrands)>=5 and len(qtypes)>=2 and recent and natural_type and not counter and 'unknown-creator' not in qstrands: tier='strongly-corroborated'
  elif len(qstrands)>=3: tier='source-corroborated'
  elif len(qstrands)==2: tier='candidate'
  elif len(qstrands)==1 and natural_type: tier='candidate'
  else: tier='insufficient'
  r['tier_before_v4']=old; r['qualifying_strands_before_v4']=oldq; r['tier']=tier
  r['qualifying_strands']=qstrands; r['qualifying_strand_count']=len(qstrands)
  r['supporting_observation_count']=len(supp); r['strand_count']=len(qstrands); r['strands']=qstrands
  r['source_types']=qtypes; r['natural_use_evidence']=natural_type; r['natural_talk_evidence']=natural
  r['list_only']=bool(qstrands) and not natural
  r['recent_evidence']=recent; r['has_dated_recent']=recent
  if r['expression'] in SCOPE_FLAGS: r['scope_flag']=SCOPE_FLAGS[r['expression']]
  r['usable_in_production']=False; r['rules_version']=RULES
  if tier!=old or len(qstrands)!=oldq:
   changes.append(dict(expression=r['expression'],place=r['place'],tier_before=old,tier_after=tier,strands_before=oldq,strands_after=len(qstrands),list_only=r['list_only'],qualifying_strands=qstrands))
 after=collections.Counter(r['tier'] for r in records)
 work=[]
 for r in records:
  if r['tier'] in ('strongly-corroborated','reviewer-validated','reviewer-corroborated','conflicting'): continue
  if not (r['qualifying_strand_count']>=2 or (r['place'].get('city') in ('Cuenca','Mendoza') and r['qualifying_strand_count']>=1)): continue
  qual=[o for o in r['observations'] if o.get('qualifying_for_tier')]
  dated_natural=any(o.get('natural_use') and o.get('recency')=='dated-recent' for o in qual)
  comp={'first_proof_place':30 if r['place'].get('city') in ('Cuenca','Mendoza') else 0,'dated_natural_talk':25 if dated_natural else 0,'natural_talk':15 if r['natural_talk_evidence'] else 0,'dated_recent':15 if r['recent_evidence'] else 0,'city_scope':15 if r['place'].get('city') else 0,'type_diversity':5*len(r['source_types']),'qualifying_strands':5*r['qualifying_strand_count'],'metadata_fixable':10 if any(o.get('match') in ('unmatched','containment') for o in r['observations']) and r['qualifying_strand_count']>=1 else 0,'supporting_leads':min(10,2*r['supporting_observation_count'])}
  missing=[]
  if r['qualifying_strand_count']<3: missing.append(f"{3-r['qualifying_strand_count']} qualifying independent strand(s) to source-corroborated")
  if r['qualifying_strand_count']<5: missing.append(f"{5-r['qualifying_strand_count']} strand(s) to strongly threshold")
  if not dated_natural: missing.append('dated natural-talk strand')
  if r.get('list_only'): missing.append('natural talk: currently list/mention only')
  if not r['place'].get('city'): missing.append('city scope')
  work.append(dict(sense_id=r['sense_id'],expression=r['expression'],place=r['place'],tier=r['tier'],qualifying_strand_count=r['qualifying_strand_count'],supporting_observation_count=r['supporting_observation_count'],source_types=r['source_types'],list_only=r['list_only'],quality_score=sum(comp.values()),score_components=comp,missing=missing))
 work=sorted(work,key=lambda x:(-x['quality_score'],norm(x['expression']),x['place']['country']))
 for i,w in enumerate(work,1): w['rank']=i
 summary=dict(rules_version=RULES,records=len(records),tiers_before=dict(sorted(before.items())),tiers_after=dict(sorted(after.items())),usable_in_production=0,benchmark_gate='not passed',corrections=corrections,new_observations=added,changes=sorted(changes,key=lambda x:norm(x['expression'])),worklist_count=len(work),worklist_top20=work[:20],inputs_sha256=inputs,no_emails=True)
 def dump(n,obj):
  with open(os.path.join(OUT,n),'w',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,indent=1,sort_keys=True); f.write('\n')
 dump('sense-records-v4.json',dict(rules_version=RULES,records=records))
 dump('near-threshold-worklist-v4.json',dict(rules_version=RULES,worklist=work))
 dump('summary-v4.json',summary)
 manifest=dict(rules_version=RULES,inputs_sha256=inputs,outputs={n:hashlib.sha256(open(os.path.join(OUT,n),'rb').read()).hexdigest() for n in ['sense-records-v4.json','near-threshold-worklist-v4.json','summary-v4.json']})
 dump('manifest-v4.json',manifest)
 print(json.dumps({k:summary[k] for k in ('tiers_before','tiers_after','worklist_count','usable_in_production')},indent=1))
 print('added',len(added),'corrections',len(corrections),'changes',json.dumps(changes,ensure_ascii=False))
if __name__=='__main__': main()
