# -*- coding: utf-8 -*-
"""Fourteenth audit pass: do the cited external works actually exist?

Offline by default: verifies that every arXiv id in refs.bib has a recorded verification in
results/cited_sources/arxiv_verify.json, and that the recorded title agrees with the bib title.
With LIQO_ONLINE=1 it re-queries arxiv.org and refreshes the record."""
import io, json, os, re, sys
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
B=io.open(os.path.join(ROOT,'paper/refs.bib'),encoding='utf-8').read()
REC=os.path.join(ROOT,'results/cited_sources/arxiv_verify.json')
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

ids=sorted(set(re.findall(r'arXiv[: ]*(?:preprint )?arXiv:(\d{4}\.\d{4,5})', B)))
ck('the bibliography cites arXiv preprints', len(ids)>=10, '%d' % len(ids))

if os.environ.get('LIQO_ONLINE')=='1':
    import urllib.request
    rows=[]
    for a in ids:
        try:
            with urllib.request.urlopen('https://arxiv.org/abs/%s'%a, timeout=20) as r:
                h=r.read().decode('utf-8','ignore')
            t=re.search(r'<title>(.*?)</title>', h, re.S)
            title=re.sub(r'<[^>]*>','',t.group(1)).strip() if t else ''
            title=re.sub(r'^\[\S+\]\s*','',title).replace('&#39;',"'").replace('&amp;','&')
            rows.append({'arxiv':a,'title':title,'ok':bool(title)})
        except Exception as e:
            rows.append({'arxiv':a,'title':'','ok':False,'err':str(e)[:60]})
    json.dump(rows, open(REC,'w'), indent=1, ensure_ascii=False)
    print('  refreshed %d arxiv lookups' % len(rows))

ck('a verification record ships', os.path.exists(REC), 'missing %s' % REC)
if os.path.exists(REC):
    V={r['arxiv']: r for r in json.load(open(REC))}
    missing=[a for a in ids if a not in V]
    ck('every arXiv id has a verification record', not missing, str(missing[:5]))
    dead=[a for a in ids if a in V and not V[a].get('ok')]
    ck('no arXiv id is dead', not dead, str(dead[:5]))
    def norm(x): return re.sub(r'[^a-z0-9]+',' ', x.lower()).strip()
    bad=[]
    for a in ids:
        m=None
        for k in re.findall(r'@\w+\{([^,]+),', B):
            mm=re.search(r'@\w+\{'+re.escape(k)+r',(.*?)\n\}', B, re.S)
            if mm and a in mm.group(1): m=mm; key=k; break
        if not m: continue
        t=re.search(r'title\s*=\s*\{(.*?)\},\s*\n', m.group(1), re.S)
        if not t: continue
        bt=norm(re.sub(r'[{}]','',t.group(1)))
        at=norm(V[a]['title'])
        words=[w for w in bt.split() if len(w)>3][:4]
        hit=sum(1 for w in words if w in at)
        if words and hit < max(1,len(words)//2): bad.append((a,key,bt[:40],at[:40]))
    ck('every bib title agrees with the live arXiv title', not bad, str(bad[:3]))

# non-arXiv entries: they must at least name a venue or a publisher
for k in re.findall(r'@\w+\{([^,]+),', B):
    m=re.search(r'@\w+\{'+re.escape(k)+r',(.*?)\n\}', B, re.S)
    if not m: continue
    ent=m.group(1)
    if re.search(r'arXiv', ent): continue
    # 预印本用 howpublished 也可以（本系列的三篇自引就是这种）
    ck('%s names a venue, publisher or howpublished' % k,
       re.search(r'(booktitle|journal|publisher|school|institution|howpublished)\s*=', ent) is not None,
       'no venue field')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-56s %s' % (n,d))
else:
    print('  ALL AUDIT-14 CHECKS PASS')
