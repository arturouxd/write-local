"""Private source intake and speaker/utterance lineage for the v86 preview."""
import hashlib, json, re, sys
from datetime import date
from pathlib import Path
from collections import Counter, defaultdict
from urllib.parse import urlsplit
from review import norm
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'automation'))
from policy import vet, family_key, classify_context, contains_expression, blind_reserved
from transcript import parse_cues

def token(x):
    return hashlib.sha256(str(x).encode()).hexdigest()[:20]

def gate(meta):
    # Only metadata is passed before the gate. No default approval or default split.
    # AI output can never corroborate itself (strategy exclusion guard).
    if meta.get('ai_output') is True or meta.get('origin_type') in (
            'ai_output','ai-generated','synthetic_speech'):
        return 'ai_output_not_evidence'
    if meta.get('split')!='research' or meta.get('holdout') is not False:
        return 'not_cleared_for_research'
    if meta.get('rights')!='aggregate-only' or meta.get('rights_status')!='cleared':
        return 'rights_unconfirmed'
    if meta.get('visibility')!='public' or meta.get('access_ok') is not True:
        return 'access_unconfirmed'
    if meta.get('consent') not in ('verified','not_required'):
        return 'consent_unconfirmed'
    if meta.get('contribution') and meta.get('consent')!='verified':
        return 'contribution_consent_missing'
    if not all(isinstance(meta.get(k),str) and meta[k].strip()
               for k in ('creator_family','url','city','country','id','platform','rights_ref')):
        return 'metadata_missing'
    url=urlsplit(meta['url'])
    if url.scheme!='https' or not url.hostname or url.username or url.password:
        return 'invalid_source_url'
    if any(blind_reserved(family_key(f)) for f in meta.get('linked_families',[])):
        return 'reserved_origin'
    ok,why=vet(dict(meta,expression='intake'),set())
    return 'admitted' if ok else why.split(':')[0]

def inventory():
    sources=json.loads((ROOT/'data/sources-registry.json').read_text())['sources']
    rows=[]
    for n,s in enumerate(sources,1):
        p=s.get('place') or {}
        rows.append(dict(row=n,kind=s.get('type'),medium=s.get('format'),
            scope='city' if p.get('city') else 'no_city_tag',
            access_note_present=bool(s.get('licensing_access')),has_link=bool(s.get('url')),
            inspection=s.get('inspection_basis'),status=s.get('evidence_state'),
            automated_clearance='not_inferred'))
    config={}
    for name in ('routes','targets','transcript-targets'):
        entries=json.loads((ROOT/'automation'/(name+'.json')).read_text())
        config[name]=[dict(id=x['id'],gate=gate(x),caption_link=bool(x.get('caption_url'))) for x in entries]
    return dict(total=len(rows),missing_access_notes=sum(not r['access_note_present'] for r in rows),
                formats=dict(Counter(r['medium'] for r in rows)),registry=rows,configured_inputs=config)

def lineage(rows,aliases=None):
    """Source, speaker and shared work have different meanings. IDs are opaque."""
    aliases=aliases or {}
    def resolve(k):
        visited=set()
        while k and k in aliases:
            if k in visited: raise ValueError('Alias cycle')
            visited.add(k)
            k=aliases[k]
        return k
    byid={}
    for row in rows:
        if row['id'] in byid and row!=byid[row['id']]:
            raise ValueError('Version corrections under a new event ID')
        byid[row['id']]=row
    rows=[byid[k] for k in sorted(byid)]
    parent=list(range(len(rows)))
    def find(i):
        while i!=parent[i]:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    seen={}
    edges=[]
    speakers=set()
    unknown=0
    for i,r in enumerate(rows):
        who=resolve(r.get('speaker_id'))
        if who: speakers.add(who)
        if not who or not r.get('origin_id'): unknown+=1
        for typ,key in [('voice',who),('original',r.get('origin_id')),('script',r.get('script_id')),
                        ('copy',r.get('duplicate_group'))]:
            if not key:continue
            if (typ,key) in seen:
                j=seen[typ,key]
                edges.append([token(rows[j]['id']),token(r['id']),typ])
                parent[find(i)]=find(j)
            else:seen[typ,key]=i
    def count(k):
        return len({x[k] for x in rows if x.get(k)})
    groups=defaultdict(list)
    for i,r in enumerate(rows):groups[find(i)].append(r)
    complete=sum(all(resolve(x.get('speaker_id')) and x.get('origin_id') and
                     x.get('origin_checked') is True for x in g) for g in groups.values())
    return dict(observations=len(rows),speakers=len(speakers),creators=count('creator_id'),
        publishers=count('publisher_id'),platforms=count('platform'),channels=count('channel_id'),
        original_utterances=count('origin_id'),distinct_dates=count('observed_date'),
        audiences=count('audience'),missing_identity=unknown,traceable_clusters=complete,
        edges=edges,independence='unverified',qualifying_for_tier=False)

def signals(text,term):
    if not contains_expression(text,term):return []
    t=norm(text)
    flags={classify_context(text,term)}
    if re.search(r'\b(don|doña|señor|señora)\s+'+re.escape(norm(term))+r'\b',t):
        flags.add('possible_name')
    for label,rx in [('teasing',r'\b(broma|chiste|burla|bromeando)\b'),
                     ('negative_reception',r'\b(dolió|hiriente|molestó|ofensa)\b'),
                     ('commercial',r'\b(marca|oferta|compre|negocio)\b'),
                     ('alternate_food_sense',r'\b(arroz|sopa) caldos[oa]\b'),
                     ('direct_address',r'\b(ñaño|usted|tú|vos)\b')]:
        if re.search(rx,t):flags.add(label)
    if flags-{'possible_natural_use_needs_review','direct_address'}:
        flags.discard('possible_natural_use_needs_review')
    return sorted(flags)

def mine(text, known):
    """Ephemeral phrase candidates only. Emit opaque markers, never dialogue."""
    found=set()
    for sentence in re.split(r'[.!?¿¡,;:\n]',norm(text)):
        words=re.findall(r"[^\W\d_]+",sentence)
        for size in (2,3,4):
            for i in range(len(words)-size+1):
                phrase=' '.join(words[i:i+size])
                if phrase not in known:found.add(token(phrase))
    return found


def inspect(meta, read, forms):
    why=gate(meta)
    if why!='admitted': return dict(status=why,hits=[])
    try:
        body=read()
    except (OSError,UnicodeError):
        return dict(status='unavailable',hits=[])
    if not body.strip():return dict(status='empty',hits=[])
    timed=meta.get('medium') in ('video','short','podcast','radio','film','music','tv','audio','music-video','audio-archive','transcript')
    if timed:
        try:
            cues=parse_cues(body.replace('\r\n','\n'))
        except (ValueError,OverflowError):
            return dict(status='invalid_timing',hits=[])
        if not cues:return dict(status='missing_timed_captions',hits=[])
    else:cues=list(enumerate(body.splitlines(),1))
    phrases=defaultdict(list)
    known={norm(x) for x in forms}
    turns=meta.get('turns',{})
    out=[]
    for i,(pos,text) in enumerate(cues):
        if pos is None or pos<0 or (i and pos<cues[i-1][0]):
            return dict(status='invalid_timing',hits=[])
        loc=('ms:'+str(round(pos*1000))) if timed else ('line:'+str(pos))
        turn=turns.get(loc,{})
        if (meta.get('phrase_mining_allowed') is True and meta.get('scripted') is False
                and meta.get('medium') not in ('film','music','music-video','tv') and turn.get('origin_checked') is True
                and turn.get('origin_id') and turn.get('speaker_id') and turn.get('verified_city')==meta['city']):
            for ph in mine(text,known):
                phrases[ph].append(dict(id=token([meta['id'],loc,ph]),locator=loc,source_id=token(meta['id']),
                    speaker_id=token(turn['speaker_id']), origin_id=token(turn['origin_id']),
                    duplicate_group=token(turn['duplicate_group']) if turn.get('duplicate_group') else None,
                    script_id=token(meta['script_id']) if meta.get('script_id') else None,origin_checked=True))
        for form in sorted(set(forms)):
            flags=signals(text,form)
            if not flags:continue
            if meta.get('medium') in ('film','music','tv','music-video') or meta.get('scripted'):
                flags=sorted((set(flags)-{'possible_natural_use_needs_review'})|{'scripted_or_performed'})
            event=dict(id=token([meta['id'],loc,i,form,token(text)]),form=form,
                source_id=token(meta['id']),locator=loc,flags=flags,
                source_city=meta['city'],speaker_city=turn.get('verified_city'),
                observed_date=turn.get('observed_date'),published=meta.get('published'),
                audience=turn.get('audience'),origin_checked=turn.get('origin_checked') is True,
                register=turn.get('register'),purpose=turn.get('purpose'),platform=meta['platform'],
                speech_verified=False,meaning='unresolved',appropriateness='unknown',
                qualifying_for_tier=False,production_use=False)
            for field in ('speaker_id','origin_id','script_id','duplicate_group','creator_id','publisher_id','channel_id'):
                value=turn.get(field) if field in ('speaker_id','origin_id') else turn.get(field,meta.get(field))
                event[field]=token(value) if value else None
            out.append(event)
    return dict(status='inspected',hits=out,phrases=phrases)

def intake(manifest,loader,forms,aliases=None):
    """Apply restrictions before opening a specific local media sidecar."""
    events=defaultdict(list)
    phrases=defaultdict(list)
    access=Counter()
    for meta in manifest:
        r=inspect(meta,lambda:loader(meta['id']),forms)
        access[r['status']]+=1
        for ph,occurrences in r.get('phrases',{}).items():
            phrases[meta['country'],meta['city'],ph].extend(occurrences)
        for e in r['hits']:
            k=(norm(e['form']),meta['country'],e['speaker_city'] or 'unknown')
            events[k].append(e)
    unknown=[]
    for (country,city,ph),occurrences in sorted(phrases.items()):
        g=lineage(occurrences,aliases)
        if g['traceable_clusters']>=2:
            unknown.append(dict(phrase_id=ph,city=city,country=country,
                references=sorted(set(e['source_id']+' / '+e['locator'] for e in occurrences)),
                status='candidate_for_reinspection',qualifying_for_tier=False))
    return dict(access=dict(access),unknown_phrases=unknown,results=[dict(form=k[0],source_country=k[1],speaker_city=k[2],
        observations=list({e['id']:e for e in group}.values()),lineage=lineage(group,aliases))
        for k,group in sorted(events.items())],production_use=False)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('manifest',type=Path)
    a=p.parse_args()
    bundle=json.loads(a.manifest.read_text())
    def load_one(k):
        if not re.fullmatch('[a-zA-Z0-9_-]{1,90}',k):
            raise ValueError('Expected a local source ID')
        path=a.manifest.parent/(k+'.txt')
        if path.is_symlink() or path.stat().st_size>2000000:raise ValueError('Invalid input')
        return path.read_text(encoding='utf8')
    print(json.dumps(intake(bundle['items'],load_one,bundle['forms'],bundle.get('aliases')),indent=2))
