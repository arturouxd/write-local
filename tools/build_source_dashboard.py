#!/usr/bin/env python3
"""Build sources-dashboard.html from registry/queue/quorum evidence.
Counts are derived, never hand-entered. Checked = status/checked field says
checked/extracted/processed; registered pending is shown separately."""
import json, pathlib, collections, html
root=pathlib.Path(__file__).resolve().parent.parent
reg=json.load(open(root/'data/sources-registry.json'))['sources']
queue=json.load(open(root/'data/candidate-queue.json'))['candidates']
quorum=json.load(open(root/'data/quorum-evidence.json'))['evidence']
def countries(s):
 c=s.get('place',{}).get('country','?')
 return [x.strip() for x in c.split('/')]
def fmt(s):
 if s.get('format'): return s['format']
 u=(s.get('url') or '').lower(); t=s.get('type','')
 if u.endswith('.pdf') or '.pdf' in u: return 'pdf'
 if t=='living-video': return 'video'
 if t=='reference': return 'doc'
 return t or 'other'
def checked(s):
 st=(str(s.get('status',''))+' '+str(s.get('checked',''))).lower()
 return any(x in st for x in ['checked','extracted','processed','transcript public','fragment public'])
by_country=collections.Counter(); by_type=collections.Counter(); by_format=collections.Counter(); by_status=collections.Counter()
rows=[]
for s in reg:
 for c in countries(s): by_country[c]+=1
 by_type[s.get('type','?')]+=1; by_format[fmt(s)]+=1; by_status['checked' if checked(s) else 'registered pending']+=1
 rows.append(s)
qby=collections.Counter(c['place']['country'] for c in queue)
videos=sum(1 for s in reg if fmt(s)=='video'); processed=sum(json.load(open(f)).get('videos',0) for f in sorted((root/'data').glob('reels-evidence*.json'))); videos_checked=max(processed,sum(1 for s in reg if fmt(s)=='video' and checked(s)))
pdfs=sum(1 for s in reg if fmt(s)=='pdf'); docs=sum(1 for s in reg if fmt(s) in ('doc','pdf'))
cards=[('Sources registered',len(reg)),('Checked / extracted',by_status['checked']),('Registered pending',by_status['registered pending']),('Videos',f"{videos_checked} checked / {videos} registered"),('Docs + PDFs',docs),('PDFs',pdfs),('Candidate words queued',len(queue)),('Video-quorum words',len(quorum))]
def table(counter,title):
 return f"<section><h2>{title}</h2>"+"".join(f"<div class=row><span>{html.escape(str(k))}</span><b>{v}</b><i style='width:{max(4,100*v/max(counter.values())) if counter else 0}%'></i></div>" for k,v in counter.most_common())+"</section>"
trs="".join(f"<tr><td>{html.escape(s.get('place',{}).get('country',''))}</td><td>{html.escape(s.get('place',{}).get('city',''))}</td><td>{html.escape(fmt(s))}</td><td>{'checked' if checked(s) else 'pending'}</td><td><a href='{html.escape(s.get('url',''),quote=True)}'>{html.escape(s.get('name',''))}</a></td><td>{html.escape(str(s.get('status','')))}</td></tr>" for s in sorted(rows,key=lambda x:(x.get('place',{}).get('country',''),fmt(x),x.get('name',''))))
out=f"""<!DOCTYPE html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Write Local — Source Hunt Dashboard</title><style>
:root{{--ink:#172b25;--paper:#f7f5ef;--accent:#176b58;--line:#dcdDD5}}*{{box-sizing:border-box}}body{{margin:0;font-family:system-ui;background:var(--paper);color:var(--ink)}}main{{max-width:1180px;margin:auto;padding:36px 22px 64px}}h1{{font-size:clamp(34px,6vw,64px);letter-spacing:-.05em;margin:0}}.sub{{color:#5c6b62}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin:28px 0}}.card,section{{background:#fff;border:1px solid var(--line);border-radius:16px;padding:20px}}.card b{{font-size:34px;display:block;color:var(--accent)}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}}.row{{display:grid;grid-template-columns:1fr auto;gap:8px;margin:12px 0}}.row i{{grid-column:1/-1;height:8px;background:var(--accent);border-radius:99px}}table{{width:100%;border-collapse:collapse;background:#fff}}th,td{{text-align:left;padding:10px;border-bottom:1px solid var(--line);vertical-align:top}}a{{color:var(--accent)}}.wrap{{overflow:auto;border:1px solid var(--line);border-radius:16px;margin-top:18px}}</style></head><body><main>
<p>WRITE LOCAL / EVIDENCE</p><h1>Source hunt dashboard</h1><p class=sub>What we have collected, what we have actually checked, and what is still pending. Evidence first — nothing here is auto-validated. Generated from the registry, candidate queue and quorum evidence.</p>
<div class=cards>{''.join(f'<div class=card><b>{v}</b>{k}</div>' for k,v in cards)}</div>
<div class=grid>{table(by_country,'By country')}{table(by_format,'By format')}{table(by_type,'By type')}{table(by_status,'By status')}{table(qby,'Candidate queue by country')}</div>
<h2>All registered sources</h2><div class=wrap><table><thead><tr><th>Country</th><th>City</th><th>Format</th><th>Status</th><th>Source</th><th>Notes</th></tr></thead><tbody>{trs}</tbody></table></div>
<p class=sub>Video quorum rule: 3+ independent videos, 2+ creators, same place = corroborated living use. Split places stay candidate. Words are data; creators' scripts are not republished.</p>
</main></body></html>"""
(root/'sources-dashboard.html').write_text(out,encoding='utf-8')
summary={'sources':len(reg),'checked':by_status['checked'],'pending':by_status['registered pending'],'videos':videos,'videos_checked':videos_checked,'docs_pdfs':docs,'pdfs':pdfs,'queue':len(queue),'quorum_words':len(quorum),'by_country':dict(by_country),'by_format':dict(by_format),'by_type':dict(by_type),'queue_by_country':dict(qby)}
json.dump(summary,open(root/'data/source-dashboard-summary.json','w'),ensure_ascii=False,indent=1)
print(json.dumps(summary,ensure_ascii=False))
