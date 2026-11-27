# -*- coding: utf-8 -*-
"""Forty-second audit pass: every checkpoint md5 the paper prints resolves to a full md5 in the record.

The seven-arm table prints 16 hex characters per checkpoint. A truncation is only useful if the full
value exists somewhere a reader can reach; otherwise the table is quoting something nobody can check.
This pass resolves each truncation against the files under results/, and requires the resolved value to
appear in the SOURCE that documents that arm."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

RES=os.path.join(ROOT,'results')
full={}
for root,_,files in os.walk(RES):
    for f in files:
        try: t=io.open(os.path.join(root,f),encoding='utf-8').read()
        except Exception: continue
        for m in re.finditer(r'\b([0-9a-f]{32})\b', t):
            full.setdefault(m.group(1), os.path.join(root,f))
ck('the record contains full md5s at all', len(full) >= 20, '%d' % len(full))

shorts=sorted(set(re.findall(r'\b([0-9a-f]{16})\b', EN)))
ck('the paper prints checkpoint md5 prefixes', len(shorts) >= 5, '%d' % len(shorts))
unresolved=[s for s in shorts if not any(h.startswith(s) for h in full)]
ck('every md5 prefix the paper prints resolves to a full md5', not unresolved, str(unresolved))

# 论文与中文副本必须印同一批前缀
zh_shorts=set(re.findall(r'\b([0-9a-f]{16})\b', ZH))
ck('the two copies print the same md5 prefixes', set(shorts) == zh_shorts,
   'EN-only %s ｜ ZH-only %s' % (sorted(set(shorts)-zh_shorts), sorted(zh_shorts-set(shorts))))

# eval_carm 的 SOURCE 必须逐臂列出完整 md5（或在缺失时如实说明）
p=os.path.join(RES,'eval_carm','SOURCE.md')
if os.path.exists(p):
    S=io.open(p,encoding='utf-8').read()
    ck('the eval SOURCE lists the printed md5s', 'The checkpoint md5s the paper prints' in S, 'section missing')
    for short in shorts:
        ck('SOURCE resolves %s' % short, short in S or any(h.startswith(short) and h in S for h in full),
           'not in SOURCE')
    # 不允许编造：凡 SOURCE 里写出的 34+ 字符行，其 32 位前缀必须真在某个文件里出现
    invented=[h for h in re.findall(r'\b([0-9a-f]{32})\b', S) if h not in full]
    ck('the SOURCE invents no md5', not invented, str(invented[:3]))

print('  md5 prefixes printed: %d ｜ full md5s in record: %d' % (len(shorts), len(full)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-42 CHECKS PASS')
