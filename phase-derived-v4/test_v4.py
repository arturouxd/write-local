import json,collections
r=json.load(open('phase-derived-v4/sense-records-v4.json'))['records']
c=collections.Counter(x['tier'] for x in r)
assert c=={'insufficient':313,'candidate':108,'source-corroborated':9,'strongly-corroborated':5,'conflicting':3},c
by={(x['expression'],x['place'].get('city')):x for x in r}
assert by[('chendo','Cuenca')]['list_only'] and by[('caldoso','Cuenca')]['list_only']
assert by[('gara','Cuenca')]['tier']=='source-corroborated'
assert by[('acequia','Mendoza')]['tier']=='strongly-corroborated'
assert all(not x['usable_in_production'] for x in r)
assert not any(o.get('strand_key')=='creator:marcelo-ginart' for x in r for o in x['observations'])
print('v4 tests PASS',dict(c))
