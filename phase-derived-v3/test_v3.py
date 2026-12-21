#!/usr/bin/env python3
import json,os,collections
OUT=os.path.dirname(os.path.abspath(__file__))
rec=json.load(open(os.path.join(OUT,'sense-records-v3.json')))['records']
summ=json.load(open(os.path.join(OUT,'summary-v3.json')))
by={(r['expression'],r['place'].get('city')):r for r in rec}
checks=[]
def ck(name,cond): checks.append((name,bool(cond)))
ck('records 438',len(rec)==438)
ck('tiers sum',sum(collections.Counter(r['tier'] for r in rec).values())==438)
ck('usable 0',summ['usable_in_production']==0 and all(not r['usable_in_production'] for r in rec))
ck('no emails flag',summ['no_emails'] is True)
ck('manso strongly 5',by[('manso','Mendoza')]['tier']=='strongly-corroborated' and by[('manso','Mendoza')]['qualifying_strand_count']==5)
ck('pandito strongly 6',by[('pandito','Mendoza')]['qualifying_strand_count']==6)
ck('topar strongly 7',by[('topar','Mendoza')]['qualifying_strand_count']==7)
ck('lomito source 3',by[('lomito','Mendoza')]['tier']=='source-corroborated')
ck('chiflete unchanged 2 candidate',by[('chiflete','Mendoza')]['qualifying_strand_count']==2 and by[('chiflete','Mendoza')]['tier']=='candidate')
ck('gara 4 source derivative merged',by[('gara','Cuenca')]['qualifying_strand_count']==4 and by[('gara','Cuenca')]['tier']=='source-corroborated')
ck('caldoso drops candidate',by[('caldoso','Cuenca')]['tier']=='candidate' and by[('caldoso','Cuenca')]['qualifying_strand_count']==2)
ck('chendo 2 candidate',by[('chendo','Cuenca')]['qualifying_strand_count']==2)
ck('muco pacheco insufficient',by[('muco','Cuenca')]['tier']=='insufficient' and by[('pacheco','Cuenca')]['tier']=='insufficient')
ck('supporting cannot raise: manso name-use supporting',any(o['source_name'].startswith('Mansa Primavera') and not o['qualifying_for_tier'] for o in by[('manso','Mendoza')]['observations']))
ck('acequia duplicate family one strand',by[('acequia','Mendoza')]['qualifying_strand_count']==4)
ck('conflicting 3',collections.Counter(r['tier'] for r in rec)['conflicting']==3)
ck('promoted 9',len(summ['promoted_provenance'])==9)
ck('new obs 15',len(summ['new_observations'])==15)
for n,ok in checks: print(('PASS' if ok else 'FAIL'),n)
print(f"{sum(ok for _,ok in checks)}/{len(checks)} PASS")
raise SystemExit(0 if all(ok for _,ok in checks) else 1)
