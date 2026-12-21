import json,subprocess,hashlib,os
ROOT=os.path.expanduser('~/workspace/goals/bill-paying-job-search/files/anthropic-ai-outcomes-manager/write-local')
s=json.load(open(f'{ROOT}/phase2-derived/summary-phase2.json'))
assert s['tiers_after']=={'insufficient':255,'candidate':160,'source-corroborated':20,'strongly-corroborated':3}
assert s['usable_in_production']==0
assert len(s['scope_blocked'])==5
h1=hashlib.sha256(open(f'{ROOT}/phase2-derived/sense-records-phase2.json','rb').read()).hexdigest()
subprocess.run(['python3',f'{ROOT}/phase2-derived/build_phase2.py'],capture_output=True,check=True)
h2=hashlib.sha256(open(f'{ROOT}/phase2-derived/sense-records-phase2.json','rb').read()).hexdigest()
assert h1==h2
print('phase2 tests PASS reproducibility identical')
