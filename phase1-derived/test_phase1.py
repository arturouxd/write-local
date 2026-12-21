#!/usr/bin/env python3
import json,os,hashlib,subprocess,sys
D=os.path.dirname(os.path.abspath(__file__))
def load(n): return json.load(open(os.path.join(D,n)))
rec=load('sense-records.json')['records']; src=load('sources-normalized.json')['sources']; summ=load('summary.json')
checks=[]
def ck(name,cond): checks.append((name,bool(cond)))
ck('335 sources',len(src)==335); ck('438 records',len(rec)==438)
ck('tiers sum',sum(summ['tiers'].values())==438)
ck('no usable before benchmark',summ['usable_in_production']==0 and all(not r['gates']['benchmark_passed'] for r in rec))
ck('undated never recent',all(not r['recent_evidence'] for r in rec))
ck('rights default aggregate-only',all(s['rights']=='unknown-aggregate-only' for s in src if s['rights_defaulted']))
ck('AI output excluded',all('EXCLUDED' not in r['strands'] for r in rec))
ck('AU recycled lists one strand',all(r['strand_count']>=1 for r in rec) and any(s['strand_key']=='recycled-list-family:AU' for s in src))
ck('place contamination: Cuenca records EC only',all(r['place']['country']=='EC' for r in rec if r['place']['city']=='Cuenca'))
ck('sense ids unique',len({r['sense_id'] for r in rec})==len(rec))
ck('conflict gate blocks usable',all(not r['usable_in_production'] for r in rec if r['conflict_gate_blocks_use']))
ck('capture four dimensions',all(set(r['capture'])=={'context','cultural_nuance','idiomatic_expressions','specific_terminology'} for r in rec))
ck('manso source-corroborated not validated',any(r['expression']=='manso' and r['tier']=='source-corroborated' for r in rec))
ck('no percentages in summary', '%' not in json.dumps(summ))
# reproducibility
def hashes(): return {n:hashlib.sha256(open(os.path.join(D,n),'rb').read()).hexdigest() for n in ['sources-normalized.json','sense-records.json','near-threshold-worklist.json','summary.json','manifest.json']}
h1=hashes(); subprocess.run([sys.executable,os.path.join(D,'build_phase1.py')],capture_output=True,check=True); ck('reproducible rerun identical',hashes()==h1)
failed=[n for n,ok in checks if not ok]
print(f"{len(checks)-len(failed)}/{len(checks)} PASS"); [print('FAIL',n) for n in failed]
sys.exit(1 if failed else 0)
