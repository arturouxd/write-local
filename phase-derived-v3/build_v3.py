#!/usr/bin/env python3
"""Derived v3 targeted digestion round 2026-12-21. No emails, derived only.
Adds provenance-matched supporting obs (exact registry source_id) and new dated
independent natural strands with full provenance. Weak name-use / sense-drift /
partial-sense items recorded supporting-only, cannot raise tier.
Re-qualifies under v2 tier rules. Deterministic from inputs/ + additions below."""
import json,hashlib,os,copy,collections,re,unicodedata
OUT=os.path.dirname(os.path.abspath(__file__)); INP=os.path.join(OUT,'inputs')
RULES='derived-rules-v2+targeted-2026-12-21'
NATURAL={'living-video','living-radio-podcast','living','living-oral-history','oral-archive','forum','living-ads'}
def norm(s):
 s=unicodedata.normalize('NFKD',str(s or '')).lower(); s=''.join(c for c in s if not unicodedata.combining(c))
 return re.sub(r'[^a-z0-9]+',' ',s).strip()
# provenance promotions: (expression, supporting source_name) -> source_id,url,observed_date
PROMOTE={
 ('manso','quorum video: El Nueve / Feli Nobili'):('src-211','https://www.elnueve.com/dijo-que-los-mendocinos-hablan-raro-y-estallo-en-las-redes-sociales','2024-06-07'),
 ('manso','quorum video: Marcelo Ginart'):('src-212','https://www.instagram.com/reel/DY6viX-IRYd/',None),
 ('manso','quorum video: Turismo Mendoza'):('src-237','https://www.instagram.com/reel/DPole6jjQ8h/',None),
 ('pandito','quorum video: El Nueve / Feli Nobili'):('src-211','https://www.elnueve.com/dijo-que-los-mendocinos-hablan-raro-y-estallo-en-las-redes-sociales','2024-06-07'),
 ('pandito','quorum video: Marcelo Ginart'):('src-212','https://www.instagram.com/reel/DY6viX-IRYd/',None),
 ('pandito','quorum video: Turismo Mendoza'):('src-237','https://www.instagram.com/reel/DPole6jjQ8h/',None),
 ('topar','quorum video: Marcelo Ginart'):('src-212','https://www.instagram.com/reel/DY6viX-IRYd/',None),
 ('topar','quorum video: Turismo Mendoza'):('src-237','https://www.instagram.com/reel/DPole6jjQ8h/',None),
 ('chendo','Matador Network, cosas que los cuencanos explican'):('src-001','https://matadornetwork.com/es/cosas-que-los-cuencanos-les-tenemos-que-explicar-los-de-afuera/','2018-02-09'),
}
# new observations: expression, city, dict
def obs(name,url,date,creator,place_label,typ,strand,natural,note,qualifying=True):
 return dict(source_name=name,url=url,observed_date=date,recorded_date='2026-12-21',creator=creator,
  place_label_type=place_label,type=typ,strand_key=strand,natural_use=natural,note=note,
  match='targeted-2026-12-21' if qualifying else 'targeted-supporting',
  qualifying_for_tier=qualifying,tier_role='qualifying' if qualifying else 'supporting-only-cannot-raise-tier',
  evidence_state='checked',inspection_basis='public-metadata',rights='unknown-aggregate-only',
  recency='dated-recent' if date and date>='2024-01-01' else ('dated-not-recent' if date else 'unknown-undated-never-recent'),
  register=None,age_generation=None,counter_evidence=False,source_id=None,
  strand_identity_basis='creator-publisher-explicit',strand_identity_uncertain=False)
NEW=[
 ('pandito','Mendoza',obs('Irrigación Mendoza Verano sin muertos de calor PSA','https://www.mendoza.gov.ar/prensa/irrigacion-lanzo-otra-edicion-de-su-campana-verano-sin-muertos-de-calor-para-concientizar-sobre-el-peligro-de-banarse-en-cauces-de-riego/','2024-12-19','Departamento General de Irrigación / Gobierno de Mendoza','about','living-ads','family:irrigacion-mendoza',True,'scripted testimonial PSA, shallow sense exact; campaign date via repost, gov page undated; copies same strand')),
 ('topar','Mendoza',obs('Concejo Deliberante Guaymallén audiencia pública','https://cdguaymallen.gob.ar/digesto/uploads/shorthand/135d73df82160d364900771229b98f2399e7670f.pdf','2025-09-24','Honorable Concejo Deliberante de Guaymallén; Colonia Segovia resident','creator-from','living','family:cdguaymallen.gob.ar',True,'unscripted resident speech, street ends sense; transcript not copied')),
 ('topar','Mendoza',obs('Gold Group Argentina lote Av San Martín InmoUP','https://inmoup.com.ar/17636-gold-group-argentina/inmuebles/11358/ficha/lote-en-venta-en-gran-propiedad-a-demoler-lote-av-san-martin-2192-la-alameda','2026-06-01','Gold Group Argentina via InmoUP','about','living-ads','creator:gold-group-argentina',True,'ordinary listing location description; aggregator copies derivative')),
 ('acequia','Mendoza',obs('Ruta 7 Digital Maipú acequia','https://ruta7digital.com.ar/nota.php?slug=dolor-en-maipU-muriO-un','2026-12-05','Ruta 7 Digital','set-in','living','family:ruta7digital.com.ar',True,'routine accident reporting, roadside irrigation ditch')),
 ('acequia','Mendoza',obs('Mendoza Post La Puntilla acequia','https://www.mendozapost.com/policiales/chofer-aplicacion-choco-acequia-lujan-la-puntilla/','2026-12-11','Deborah Puebla, Mendoza Post','set-in','living','family:mendozapost.com',True,'routine news; SAME family as existing Mendoza Post strand, duplicate no new strand')),
 ('zonda','Mendoza',obs('Mendoza Times alerta viento zonda','https://mendozatimes.com.ar/contenido/3142/alerta-amarilla-por-tormentas-y-viento-zonda-en-mendoza-las-zonas-afectadas','2026-11-19','Redacción Mendoza Times','about','living','family:mendozatimes.com.ar',True,'weather alert, sense exact')),
 ('lomito','Mendoza',obs('Ramitagram lomito Mendoza reel','https://www.instagram.com/reel/DYiUHhQP3eU/','2026-05-19','Ramitagram (@ramitagram)','set-in','living-video','creator:ramitagram',True,'food review, loaded steak sandwich sense exact')),
 ('lomito','Mendoza',obs('3copas lomito mendocino','https://3copas.com.ar/lomito-mendocino-cultura-foodie-en-crecimiento-y-expansion/','2024-11-07','3copas','about','living','family:3copas.com.ar',True,'festival reporting + tasting, sense exact')),
 ('gara','Cuenca',obs('Pablo Control Cuenca street vox-pop gara','https://www.facebook.com/reel/1101003475949553/','2026-09-19','Pablo Control','set-in','living-video','creator:pablo-control',True,'elicited street talk, cool/great sense; cheap gloss not imported')),
 ('achachay','Cuenca',obs('Telerama Noticias Cuenca achachay','https://www.facebook.com/reel/1880525086652049/','2026-10-30','Telerama Noticias','set-in','living-video','family:telerama',True,'elicited explanation cold sense; Sierra-wide scope flag; chendo mislabel in clip rejected')),
 # supporting only: weak name-use / partial sense / sense drift
 ('manso','Mendoza',obs('Mansa Primavera Godoy Cruz','https://www.godoycruz.gob.ar/listo-recibir-la-primavera-godoy-cruz-musica-sabores-del-mundo/','2026-09-25','Municipalidad de Godoy Cruz','set-in','living-ads','family:godoycruz.gob.ar',False,'event name-use, sense inferred not glossed',qualifying=False)),
 ('manso','Mendoza',obs('Manso Baile Charly Sosa','https://www.instagram.com/p/DXfNOolkWJl/','2026-04-23','Charly Sosa (@charlysosaoficial)','set-in','living-ads','creator:charlysosaoficial',False,'event name-use, sense inferred',qualifying=False)),
 ('chendo','Cuenca',obs('La Locro Banda chendo','https://www.youtube.com/watch?v=f7On9zeEowg','2013-01-01','La Locro Banda; Nando Romero','creator-from','living-music-video','creator:la-locro-banda',False,'partial sense negated lie, not joke-reveal; lyrics not copied',qualifying=False)),
 ('chendo','Cuenca',obs('No es Chendo podcast','https://www.instagram.com/reel/DdP0hJ5OCfY/','2026-09-13','No es Chendo podcast','set-in','living-radio-podcast','creator:no-es-chendo',False,'name-use branding, partial sense',qualifying=False)),
 ('caldoso','Cuenca',obs('LOL Cuenca caldoso comments','https://www.facebook.com/reel/1715319796599199/','2026-11-05','LOL Cuenca','unknown','living-video','creator:lol-cuenca',False,'sense drift crass content, place unproven',qualifying=False)),
]
def main():
 records=copy.deepcopy(json.load(open(os.path.join(INP,'sense-records-v2.json'),encoding='utf-8'))['records'])
 inputs={n:hashlib.sha256(open(os.path.join(INP,n),'rb').read()).hexdigest() for n in sorted(os.listdir(INP))}
 before=collections.Counter(r['tier'] for r in records); promoted=[]; added=[]
 for r in records:
  for o in r['observations']:
   k=(r['expression'],o.get('source_name'))
   if k in PROMOTE and not o.get('qualifying_for_tier'):
    sid,url,date=PROMOTE[k]; o['source_id']=sid; o['url']=url
    if date: o['observed_date']=date; o['recency']='dated-recent' if date>='2024-01-01' else 'dated-not-recent'
    o['match']='provenance-matched'; o['qualifying_for_tier']=True; o['tier_role']='qualifying'
    o.pop('supporting_reason',None); o['natural_use']=False
    o['note']='provenance-matched exact registry source; list/explainer format, not natural talk'
    promoted.append(dict(expression=r['expression'],source_name=o['source_name'],source_id=sid,url=url,observed_date=date,strand=o['strand_key']))
 for expr,city,o in NEW:
  for r in records:
   if r['expression']==expr and r['place'].get('city')==city:
    if not any(x.get('url')==o['url'] for x in r['observations']):
     r['observations'].append(copy.deepcopy(o)); added.append(dict(expression=expr,city=city,url=o['url'],date=o['observed_date'],creator=o['creator'],strand=o['strand_key'],qualifying=o['qualifying_for_tier'],natural=o['natural_use']))
    break
 changes=[]
 # derivative merge: Notimercio Cuenca identity piece leans on Ecuador Travel/Encalada; same strand
 for r in records:
  if r['place'].get('city')=='Cuenca':
   fams={o['strand_key'] for o in r['observations']}
   if 'family:notimercio.ec' in fams and 'family:ecuador.travel' in fams:
    for o in r['observations']:
     if o['strand_key'] in ('family:notimercio.ec','family:ecuador.travel'):
      o['strand_key_before_derivative_merge']=o['strand_key']; o['strand_key']='family:ecuador-travel-notimercio-derivative'
      o['derivative_note']='Notimercio leans on Ecuador Travel/Encalada; one strand'
 for r in records:
  old=r['tier']; oldq=r['qualifying_strand_count']
  qual=[o for o in r['observations'] if o.get('qualifying_for_tier')]
  supp=[o for o in r['observations'] if not o.get('qualifying_for_tier')]
  qstrands=sorted({o['strand_key'] for o in qual}); qtypes=sorted({o['type'] for o in qual})
  natural=any(o['type'] in NATURAL or o.get('natural_use') for o in qual)
  # natural evidence must be actual natural_use or natural type with dated recent? keep v2: type-based
  recent=any(o.get('recency')=='dated-recent' for o in qual)
  counter=r.get('counter_evidence_records') or []
  conflict=any(c.get('material') and c.get('status')=='unresolved' and c.get('gates_promotion') for c in counter)
  rev=r.get('reviewer') or {}; ny=rev.get('named_yes') or 0; no=rev.get('no') or 0
  if conflict: tier='conflicting'
  elif ny>=10 and ny>no: tier='reviewer-validated'
  elif ny>=3 and ny>no: tier='reviewer-corroborated'
  elif len(qstrands)>=5 and len(qtypes)>=2 and recent and natural and not counter: tier='strongly-corroborated'
  elif len(qstrands)>=3: tier='source-corroborated'
  elif len(qstrands)==2: tier='candidate'
  elif len(qstrands)==1 and natural: tier='candidate'
  else: tier='insufficient'
  r['tier_before_v3']=old; r['qualifying_strands_before_v3']=oldq; r['tier']=tier
  r['qualifying_strands']=qstrands; r['qualifying_strand_count']=len(qstrands)
  r['supporting_observation_count']=len(supp); r['strand_count']=len(qstrands); r['strands']=qstrands
  r['source_types']=qtypes; r['natural_use_evidence']=natural; r['recent_evidence']=recent; r['has_dated_recent']=recent
  r['usable_in_production']=False; r['rules_version']=RULES
  if tier!=old or len(qstrands)!=oldq:
   changes.append(dict(expression=r['expression'],place=r['place'],tier_before=old,tier_after=tier,strands_before=oldq,strands_after=len(qstrands),qualifying_strands=qstrands))
 after=collections.Counter(r['tier'] for r in records)
 # worklist same quality ranking as v2
 work=[]
 for r in records:
  if r['tier'] in ('strongly-corroborated','reviewer-validated','reviewer-corroborated','conflicting'): continue
  if not (r['qualifying_strand_count']>=2 or (r['place'].get('city') in ('Cuenca','Mendoza') and r['qualifying_strand_count']>=1)): continue
  qual=[o for o in r['observations'] if o.get('qualifying_for_tier')]
  dated_natural=any((o['type'] in NATURAL or o.get('natural_use')) and o.get('recency')=='dated-recent' for o in qual)
  comp={'first_proof_place':30 if r['place'].get('city') in ('Cuenca','Mendoza') else 0,'dated_natural_talk':25 if dated_natural else 0,'natural_talk':15 if r['natural_use_evidence'] else 0,'dated_recent':15 if r['recent_evidence'] else 0,'city_scope':15 if r['place'].get('city') else 0,'type_diversity':5*len(r['source_types']),'qualifying_strands':5*r['qualifying_strand_count'],'metadata_fixable':10 if any(o.get('match') in ('unmatched','containment') for o in r['observations']) and r['qualifying_strand_count']>=1 else 0,'supporting_leads':min(10,2*r['supporting_observation_count'])}
  missing=[]
  if r['qualifying_strand_count']<3: missing.append(f"{3-r['qualifying_strand_count']} qualifying independent strand(s) to source-corroborated")
  if not dated_natural: missing.append('dated natural-talk strand')
  if not r['place'].get('city'): missing.append('city scope')
  if r['supporting_observation_count']: missing.append('provenance-match supporting observations or replace with qualifying sources')
  work.append(dict(sense_id=r['sense_id'],expression=r['expression'],place=r['place'],tier=r['tier'],qualifying_strand_count=r['qualifying_strand_count'],supporting_observation_count=r['supporting_observation_count'],source_types=r['source_types'],quality_score=sum(comp.values()),score_components=comp,missing=missing))
 work=sorted(work,key=lambda x:(-x['quality_score'],norm(x['expression']),x['place']['country']))
 for i,w in enumerate(work,1): w['rank']=i
 summary=dict(rules_version=RULES,records=len(records),tiers_before=dict(sorted(before.items())),tiers_after=dict(sorted(after.items())),usable_in_production=0,benchmark_gate='not passed',promoted_provenance=promoted,new_observations=added,changes=sorted(changes,key=lambda x:norm(x['expression'])),worklist_count=len(work),worklist_top20=work[:20],inputs_sha256=inputs,no_emails=True)
 def dump(n,obj):
  with open(os.path.join(OUT,n),'w',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,indent=1,sort_keys=True); f.write('\n')
 dump('sense-records-v3.json',dict(rules_version=RULES,records=records))
 dump('near-threshold-worklist-v3.json',dict(rules_version=RULES,worklist=work))
 dump('summary-v3.json',summary)
 manifest=dict(rules_version=RULES,inputs_sha256=inputs,outputs={n:hashlib.sha256(open(os.path.join(OUT,n),'rb').read()).hexdigest() for n in ['sense-records-v3.json','near-threshold-worklist-v3.json','summary-v3.json']})
 dump('manifest-v3.json',manifest)
 print(json.dumps({k:summary[k] for k in ('tiers_before','tiers_after','worklist_count','usable_in_production')},indent=1))
 print('promoted',len(promoted),'added',len(added),'changes',json.dumps(changes,ensure_ascii=False))
if __name__=='__main__': main()
