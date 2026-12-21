#!/usr/bin/env python3
import json,os,hashlib,subprocess,sys
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from build_v2 import canonical_strand
def load(n): return json.load(open(os.path.join(D,n)))
rec=load('sense-records-v2.json')['records']; summ=load('summary-v2.json'); work=load('near-threshold-worklist-v2.json')['worklist']
checks=[]
def ck(n,c): checks.append((n,bool(c)))
ck('438 records',len(rec)==438)
ck('tiers sum',sum(summ['tiers_after_v2'].values())==438)
ck('usable 0 benchmark gate',summ['usable_in_production']==0 and all(not r['usable_in_production'] for r in rec))
# 1 supporting cannot raise tier
ck('no source-corr without 3 qualifying strands',all(r['qualifying_strand_count']>=3 for r in rec if r['tier']=='source-corroborated'))
ck('no strongly without 5 qualifying+recent+natural',all(r['qualifying_strand_count']>=5 and r['recent_evidence'] and r['natural_use_evidence'] for r in rec if r['tier']=='strongly-corroborated'))
ck('supporting flagged cannot-raise',all(o['tier_role']=='supporting-only-cannot-raise-tier' for r in rec for o in r['observations'] if o['match'] in ('unmatched','quorum-evidence','containment')))
ck('qualifying only exact/phase2',all(o['match'] in ('exact','phase2-targeted') for r in rec for o in r['observations'] if o['qualifying_for_tier']))
# 2 strand identity
ck('distinct creators same platform not merged',canonical_strand({'source_name':'Instagram @alice reel','strand_key':'creator:instagram.com/alice'})[0]!=canonical_strand({'source_name':'Instagram @bob reel','strand_key':'creator:instagram.com/bob'})[0])
ck('same creator across platforms one strand',canonical_strand({'source_name':'Instagram @alice reel','strand_key':'creator:instagram.com/alice'})[0]==canonical_strand({'source_name':'TikTok @alice video','strand_key':'creator:tiktok.com/alice'})[0])
ck('generic reel segment not identity',canonical_strand({'source_name':'Some reel','strand_key':'creator:instagram.com/reel'})[0]=='unknown-creator')
ck('marcelo ginart alias one strand',canonical_strand({'source_name':'Mendoza words Marcelo Ginart reel','strand_key':'creator:instagram.com/reel'})[0]==canonical_strand({'source_name':'quorum video: Marcelo Ginart','strand_key':'creator:marcelo ginart'})[0])
ck('el nueve family one strand',canonical_strand({'source_name':'Mendocinos El Nueve','strand_key':'domain:elnueve.com'})[0]==canonical_strand({'source_name':'quorum video: El Nueve / Feli Nobili','strand_key':'creator:el nueve feli nobili'})[0])
ck('unknown creator uncertain flagged',all(o['strand_identity_uncertain'] for r in rec for o in r['observations'] if o['strand_key']=='unknown-creator'))
ck('manso qualifying strands 4 not 9',any(r['expression']=='manso' and r['qualifying_strand_count']==4 and r['tier']=='source-corroborated' for r in rec))
# 3 conflict gate
ck('dunny conflicting gated',any(r['expression']=='dunny' and r['tier']=='conflicting' and r['conflict_gate_blocks_promotion'] and r['counter_evidence_records'] for r in rec))
ck('all conflicting gated not usable',all(r['conflict_gate_blocks_use'] and not r['usable_in_production'] for r in rec if r['tier']=='conflicting'))
ck('counter records structured',all(set(c)>={'kind','scope','status','material','provenance','gates_promotion'} for r in rec for c in r['counter_evidence_records']))
# 4 worklist quality ranking
ck('worklist sorted by quality score',all(work[i]['quality_score']>=work[i+1]['quality_score'] for i in range(len(work)-1)))
ck('worklist components recorded',all('dated_natural_talk' in w['score_components'] and 'first_proof_place' in w['score_components'] for w in work))
ck('worklist top Cuenca/Mendoza',all(w['place'].get('city') in ('Cuenca','Mendoza') for w in work[:10]))
ck('no percentages', '%' not in json.dumps(summ))
# reproducibility
def hashes(): return {n:hashlib.sha256(open(os.path.join(D,n),'rb').read()).hexdigest() for n in ['sense-records-v2.json','near-threshold-worklist-v2.json','summary-v2.json','manifest-v2.json']}
h1=hashes(); subprocess.run([sys.executable,os.path.join(D,'build_v2.py')],capture_output=True,check=True); ck('reproducible rerun identical',hashes()==h1)
failed=[n for n,ok in checks if not ok]
print(f"{len(checks)-len(failed)}/{len(checks)} PASS"); [print('FAIL',n) for n in failed]
sys.exit(1 if failed else 0)
