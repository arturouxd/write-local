#!/usr/bin/env python3
"""Sync candidate queue into reviewer page PLACES data without changing design.
Updates reviewer.html and approved visual source identically."""
import json,pathlib,re
root=pathlib.Path(__file__).resolve().parent.parent
queue=json.load(open(root/'data/candidate-queue.json'))['candidates']
names={'EC':'Ecuador','MX':'Mexico','AR':'Argentina','AU':'Australia'}
for fname in ['reviewer.html','reviewer-visual-v47.html']:
    p=root/fname; s=p.read_text(encoding='utf-8')
    m=re.search(r'const PLACES=(\{.*?\});const EXAM=',s,re.S)
    places=json.loads(m.group(1))
    for c in queue:
        country=names[c['place']['country']]
        if c['term'].lower() not in {e['term'].lower() for e in places[country]}:
            places[country].append({'term':c['term'],'meaning':c['meaning'],'example':c.get('example',''),
                'place':c['place'],'source':c.get('sources',[{}])[0] if c.get('sources') else {},
                'status':'candidate','reviewer':'pending'})
    s=s[:m.start(1)]+json.dumps(places,ensure_ascii=False)+s[m.end(1):]
    p.write_text(s,encoding='utf-8')
    print(fname,{k:len(v) for k,v in places.items()})
