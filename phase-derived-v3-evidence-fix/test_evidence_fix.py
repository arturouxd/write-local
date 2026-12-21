#!/usr/bin/env python3
"""Regression tests for derived-v3-evidence-fix1 (Minga 2026-12-21)."""
import json, os, collections, sys
OUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, OUT)
from build_evidence_fix import is_natural, is_dated_natural, qualifies, tier_for

rec = json.load(open(os.path.join(OUT, 'sense-records-evidence-fix.json')))['records']
summ = json.load(open(os.path.join(OUT, 'summary-evidence-fix.json')))
work = json.load(open(os.path.join(OUT, 'near-threshold-worklist-evidence-fix.json')))['worklist']
by = {(r['expression'], r['place'].get('city')): r for r in rec}
checks = []
def ck(name, cond):
    checks.append((name, bool(cond)))

# --- unit: explicit natural only ---
ck('explicit false living-video is NOT natural',
   not is_natural({'type': 'living-video', 'natural_use': False}))
ck('unknown natural living-video is NOT natural',
   not is_natural({'type': 'living-video', 'natural_use': None}))
ck('missing natural living-video is NOT natural',
   not is_natural({'type': 'living-video'}))
ck('explicit true is natural even for reference type',
   is_natural({'type': 'reference', 'natural_use': True}))
# --- unit: dated-natural needs both halves, tested separately ---
ck('dated non-natural is NOT dated-natural',
   not is_dated_natural({'type': 'living-video', 'natural_use': False, 'recency': 'dated-recent'}))
ck('dated unknown-natural is NOT dated-natural',
   not is_dated_natural({'type': 'living-video', 'natural_use': None, 'recency': 'dated-recent'}))
ck('undated natural is NOT dated-natural',
   not is_dated_natural({'type': 'living-video', 'natural_use': True, 'recency': 'unknown-undated-never-recent'}))
ck('dated natural IS dated-natural',
   is_dated_natural({'type': 'living-video', 'natural_use': True, 'recency': 'dated-recent'}))
# --- unit: metadata-only never qualifies ---
ck('public-metadata natural does not qualify',
   not qualifies({'qualifying_for_tier': True, 'inspection_basis': 'public-metadata', 'natural_use': True}))
ck('metadata does not qualify',
   not qualifies({'qualifying_for_tier': True, 'inspection_basis': 'metadata'}))
ck('summary basis keeps v3 qualifying status',
   qualifies({'qualifying_for_tier': True, 'inspection_basis': 'summary'}))
ck('supporting stays supporting',
   not qualifies({'qualifying_for_tier': False, 'inspection_basis': 'transcript'}))
# --- unit: tier gate ---
ck('5 strands without explicit natural is not strongly',
   tier_for(['a','b','c','d','e'], ['x','y'], True, False, [], False, {}) == 'source-corroborated')
ck('5 strands with explicit natural+recent is strongly',
   tier_for(['a','b','c','d','e'], ['x','y'], True, True, [], False, {}) == 'strongly-corroborated')
ck('1 strand non-natural is insufficient',
   tier_for(['a'], ['living-video'], True, False, [], False, {}) == 'insufficient')
ck('1 strand explicit natural is candidate',
   tier_for(['a'], ['living-video'], False, True, [], False, {}) == 'candidate')

# --- integration ---
ck('records 438', len(rec) == 438)
ck('tiers sum 438', sum(collections.Counter(r['tier'] for r in rec).values()) == 438)
ck('usable 0 everywhere', summ['usable_in_production'] == 0 and all(not r['usable_in_production'] for r in rec))
ck('production gate closed, not pushed', summ['production_gate'] == 'closed' and summ['pushed'] is False)
ck('no qualifying metadata-only observation remains',
   not any(o.get('qualifying_for_tier') and o.get('inspection_basis') in ('public-metadata', 'metadata')
           for r in rec for o in r['observations']))
ck('demoted count matches summary', summ['demoted_count'] == len(summ['demoted_metadata_only']) > 0)
ck('no record claims natural evidence without explicit true qualifying obs',
   all((not r['natural_use_evidence']) or
       any(o.get('qualifying_for_tier') and o.get('natural_use') is True for o in r['observations'])
       for r in rec))
ck('no record claims dated-natural without explicit true dated-recent qualifying obs',
   all((not r['dated_natural_evidence']) or
       any(o.get('qualifying_for_tier') and o.get('natural_use') is True
           and o.get('recency') == 'dated-recent' for o in r['observations'])
       for r in rec))
for expr in ('manso', 'pandito', 'topar'):
    r = by[(expr, 'Mendoza')]
    ck(f'{expr} drops to 4 strands source-corroborated (was strongly)',
       r['qualifying_strand_count'] == 4 and r['tier'] == 'source-corroborated'
       and r['tier_before_evidence_fix'] == 'strongly-corroborated')
ck('history preserved on every record',
   all('tier_before_evidence_fix' in r and
       all('qualifying_for_tier_before_evidence_fix' in o and 'evidence_classification' in o
           for o in r['observations']) for r in rec))
ck('classification separates type/basis/speech/date/locator/scope',
   all(set(o['evidence_classification']) == {'source_type', 'inspection_basis', 'metadata_only',
       'basis_debt', 'natural_use_explicit', 'speech_mode', 'date_basis', 'locator',
       'locator_status', 'scope_place_label_type'}
       for r in rec for o in r['observations']))
ck('worklist dated_natural score only with dated-natural evidence',
   all(w['score_components']['dated_natural_talk'] == 0 or
       by[(w['expression'], w['place'].get('city'))]['dated_natural_evidence'] for w in work))
ck('conflicting still 3', collections.Counter(r['tier'] for r in rec)['conflicting'] == 3)

for n, ok in checks:
    print(('PASS' if ok else 'FAIL'), n)
print(f"{sum(ok for _, ok in checks)}/{len(checks)} PASS")
print('tiers_after', summ['tiers_after'], 'worklist', summ['worklist_count'],
      'demoted', summ['demoted_count'])
raise SystemExit(0 if all(ok for _, ok in checks) else 1)
