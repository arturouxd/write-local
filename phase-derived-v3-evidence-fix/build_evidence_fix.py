#!/usr/bin/env python3
"""Derived v3 evidence-classification fix (Minga independent check, 2026-12-21).

Candidate: derived-v3-evidence-fix1. Derived only, isolated from product/live.
No emails, no push, production gate closed, usable_in_production stays 0.

Fixes exactly the two quantified logic issues:
1. Natural use is explicit only: natural_use is True. Source type
   (e.g. living-video) never implies natural use; explicit False and
   unknown/None are both non-natural for tier and worklist scoring.
2. Metadata-only inspection (inspection_basis public-metadata or metadata)
   is supporting-only and cannot qualify a strand for a tier.

Every observation also gains an explicit evidence_classification block
separating source type from evidence actually observed, speech mode,
date basis, locator, and scope. Bases other than metadata-only keep their
v3 qualifying status for comparability, but not-recorded / not-inspected /
unknown / catalogue bases are flagged as basis debt to backfill with a
context-bearing locator/timecode before any benchmark/production use.
History is preserved: *_before_evidence_fix fields keep v3 values.
Deterministic from inputs/.
"""
import json, hashlib, os, copy, collections, re, unicodedata

OUT = os.path.dirname(os.path.abspath(__file__))
INP = os.path.join(OUT, 'inputs')
CANDIDATE = 'derived-v3-evidence-fix1'
RULES = 'derived-rules-v3+evidence-classification-fix-2026-12-21'
METADATA_ONLY = {'public-metadata', 'metadata'}
BASIS_DEBT = {'not-recorded', 'not-inspected', 'unknown', 'catalogue', None, ''}

def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).lower()
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()

def is_natural(o):
    """Explicit natural use only. Type never implies it."""
    return o.get('natural_use') is True

def is_dated_natural(o):
    """Dated-natural needs BOTH explicit natural use AND dated-recent."""
    return is_natural(o) and o.get('recency') == 'dated-recent'

def is_metadata_only(o):
    return o.get('inspection_basis') in METADATA_ONLY

def qualifies(o):
    """Qualifying after fix: was qualifying in v3 and not metadata-only."""
    return bool(o.get('qualifying_for_tier_before_evidence_fix',
                        o.get('qualifying_for_tier'))) and not is_metadata_only(o)

def speech_mode(o):
    note = (o.get('note') or '').lower()
    if 'scripted' in note:
        return 'scripted'
    if 'elicited' in note:
        return 'elicited'
    if 'list/explainer' in note or 'listicle' in note or 'guide/list' in note:
        return 'recognition-list-explainer'
    return 'unknown-not-recorded'

def classify(o):
    basis = o.get('inspection_basis')
    return {
        'source_type': o.get('type'),
        'inspection_basis': basis,
        'metadata_only': is_metadata_only(o),
        'basis_debt': basis in BASIS_DEBT,
        'natural_use_explicit': o.get('natural_use') if isinstance(o.get('natural_use'), bool) else None,
        'speech_mode': speech_mode(o),
        'date_basis': ('recorded-observed-date-published-vs-observed-not-distinguished'
                       if o.get('observed_date') else 'undated-never-recent'),
        'locator': o.get('url'),
        'locator_status': 'url-recorded' if o.get('url') else 'no-locator-recorded',
        'scope_place_label_type': o.get('place_label_type'),
    }

def tier_for(qstrands, qtypes, recent, natural, counter, conflict, reviewer):
    rev = reviewer or {}
    ny, no = rev.get('named_yes') or 0, rev.get('no') or 0
    if conflict:
        return 'conflicting'
    if ny >= 10 and ny > no:
        return 'reviewer-validated'
    if ny >= 3 and ny > no:
        return 'reviewer-corroborated'
    if len(qstrands) >= 5 and len(qtypes) >= 2 and recent and natural and not counter:
        return 'strongly-corroborated'
    if len(qstrands) >= 3:
        return 'source-corroborated'
    if len(qstrands) == 2:
        return 'candidate'
    if len(qstrands) == 1 and natural:
        return 'candidate'
    return 'insufficient'

def main():
    records = copy.deepcopy(json.load(open(os.path.join(INP, 'sense-records-v3.json'), encoding='utf-8'))['records'])
    inputs = {n: hashlib.sha256(open(os.path.join(INP, n), 'rb').read()).hexdigest()
              for n in sorted(os.listdir(INP))}
    before = collections.Counter(r['tier'] for r in records)
    demoted, changes = [], []
    for r in records:
        for o in r['observations']:
            o['qualifying_for_tier_before_evidence_fix'] = bool(o.get('qualifying_for_tier'))
            o['evidence_classification'] = classify(o)
            now = qualifies(o)
            if o['qualifying_for_tier_before_evidence_fix'] and not now:
                demoted.append(dict(expression=r['expression'],
                                    place=r['place'], source_name=o.get('source_name'),
                                    strand=o.get('strand_key'),
                                    inspection_basis=o.get('inspection_basis'),
                                    natural_use=o.get('natural_use')))
                o['tier_role'] = 'supporting-only-metadata-cannot-raise-tier'
                o['supporting_reason'] = 'metadata-only inspection basis; needs context-bearing locator/timecode to qualify'
            o['qualifying_for_tier'] = now
    for r in records:
        old, oldq = r['tier'], r['qualifying_strand_count']
        qual = [o for o in r['observations'] if o.get('qualifying_for_tier')]
        supp = [o for o in r['observations'] if not o.get('qualifying_for_tier')]
        qstrands = sorted({o['strand_key'] for o in qual})
        qtypes = sorted({o['type'] for o in qual})
        natural = any(is_natural(o) for o in qual)
        dated_natural = any(is_dated_natural(o) for o in qual)
        recent = any(o.get('recency') == 'dated-recent' for o in qual)
        counter = r.get('counter_evidence_records') or []
        conflict = any(c.get('material') and c.get('status') == 'unresolved'
                       and c.get('gates_promotion') for c in counter)
        tier = tier_for(qstrands, qtypes, recent, natural, counter, conflict, r.get('reviewer'))
        r['tier_before_evidence_fix'] = old
        r['qualifying_strands_before_evidence_fix'] = r.get('qualifying_strands')
        r['qualifying_strand_count_before_evidence_fix'] = oldq
        r['natural_use_evidence_before_evidence_fix'] = r.get('natural_use_evidence')
        r['tier'] = tier
        r['qualifying_strands'] = qstrands
        r['qualifying_strand_count'] = len(qstrands)
        r['supporting_observation_count'] = len(supp)
        r['strand_count'] = len(qstrands)
        r['strands'] = qstrands
        r['source_types'] = qtypes
        r['natural_use_evidence'] = natural
        r['dated_natural_evidence'] = dated_natural
        r['recent_evidence'] = recent
        r['has_dated_recent'] = recent
        r['usable_in_production'] = False
        r['rules_version'] = RULES
        r['candidate'] = CANDIDATE
        if tier != old or len(qstrands) != oldq:
            changes.append(dict(expression=r['expression'], place=r['place'],
                                tier_before=old, tier_after=tier,
                                strands_before=oldq, strands_after=len(qstrands),
                                qualifying_strands=qstrands))
    after = collections.Counter(r['tier'] for r in records)
    work = []
    for r in records:
        if r['tier'] in ('strongly-corroborated', 'reviewer-validated',
                         'reviewer-corroborated', 'conflicting'):
            continue
        if not (r['qualifying_strand_count'] >= 2 or
                (r['place'].get('city') in ('Cuenca', 'Mendoza') and r['qualifying_strand_count'] >= 1)):
            continue
        qual = [o for o in r['observations'] if o.get('qualifying_for_tier')]
        dated_natural = any(is_dated_natural(o) for o in qual)
        comp = {'first_proof_place': 30 if r['place'].get('city') in ('Cuenca', 'Mendoza') else 0,
                'dated_natural_talk': 25 if dated_natural else 0,
                'natural_talk': 15 if r['natural_use_evidence'] else 0,
                'dated_recent': 15 if r['recent_evidence'] else 0,
                'city_scope': 15 if r['place'].get('city') else 0,
                'type_diversity': 5 * len(r['source_types']),
                'qualifying_strands': 5 * r['qualifying_strand_count'],
                'metadata_fixable': 10 if any(o.get('match') in ('unmatched', 'containment')
                                              for o in r['observations']) and r['qualifying_strand_count'] >= 1 else 0,
                'supporting_leads': min(10, 2 * r['supporting_observation_count'])}
        missing = []
        if r['qualifying_strand_count'] < 3:
            missing.append(f"{3 - r['qualifying_strand_count']} qualifying independent strand(s) to source-corroborated")
        if not dated_natural:
            if any(is_natural(o) for o in qual):
                missing.append('dated natural-talk strand (natural evidence present but undated/not recent)')
            elif any(o.get('recency') == 'dated-recent' for o in qual):
                missing.append('dated natural-talk strand (dated evidence present but not explicit natural use)')
            else:
                missing.append('dated natural-talk strand')
        if not r['place'].get('city'):
            missing.append('city scope')
        if any(is_metadata_only(o) for o in r['observations']):
            missing.append('context-bearing locator/timecode for metadata-only supporting observations, or replace with qualifying sources')
        elif r['supporting_observation_count']:
            missing.append('provenance-match supporting observations or replace with qualifying sources')
        work.append(dict(sense_id=r['sense_id'], expression=r['expression'], place=r['place'],
                         tier=r['tier'], qualifying_strand_count=r['qualifying_strand_count'],
                         supporting_observation_count=r['supporting_observation_count'],
                         source_types=r['source_types'], quality_score=sum(comp.values()),
                         score_components=comp, missing=missing))
    work = sorted(work, key=lambda x: (-x['quality_score'], norm(x['expression']), x['place']['country']))
    for i, w in enumerate(work, 1):
        w['rank'] = i
    summary = dict(candidate=CANDIDATE, rules_version=RULES, records=len(records),
                   tiers_before=dict(sorted(before.items())),
                   tiers_after=dict(sorted(after.items())),
                   usable_in_production=0, benchmark_gate='not passed',
                   production_gate='closed',
                   demoted_metadata_only=demoted, demoted_count=len(demoted),
                   changes=sorted(changes, key=lambda x: norm(x['expression'])),
                   worklist_count=len(work), worklist_top20=work[:20],
                   inputs_sha256=inputs, no_emails=True, pushed=False)
    def dump(n, obj):
        with open(os.path.join(OUT, n), 'w', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write('\n')
    dump('sense-records-evidence-fix.json', dict(candidate=CANDIDATE, rules_version=RULES, records=records))
    dump('near-threshold-worklist-evidence-fix.json', dict(candidate=CANDIDATE, rules_version=RULES, worklist=work))
    dump('summary-evidence-fix.json', summary)
    manifest = dict(candidate=CANDIDATE, rules_version=RULES, inputs_sha256=inputs,
                    outputs={n: hashlib.sha256(open(os.path.join(OUT, n), 'rb').read()).hexdigest()
                             for n in ['sense-records-evidence-fix.json',
                                       'near-threshold-worklist-evidence-fix.json',
                                       'summary-evidence-fix.json']})
    dump('manifest-evidence-fix.json', manifest)
    print(json.dumps({k: summary[k] for k in ('candidate', 'tiers_before', 'tiers_after',
                                               'worklist_count', 'usable_in_production',
                                               'demoted_count')}, indent=1))
    print('changes', len(changes))

if __name__ == '__main__':
    main()
