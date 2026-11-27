# -*- coding: utf-8 -*-
"""Thirty-eighth audit pass: every subsection that prints a measured number says where it came from.

The standing discipline is that each number must trace to a file, a log, a checkpoint md5 or a table.
Sources are declared per subsection, not per sentence, so the check is per subsection: a section that
quotes three-decimal measurements must name at least one artefact it drew them from."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

SRC=re.compile(r'Source|来源|§\d|Table|表\s*\d|\.json|\.jsonl|\.log|\.csv|\.tgz|\.pt\b|md5|results/|Fig\.|图\s*\d')
NUM=re.compile(r'(?<![\d.])\d+\.\d{3,}(?![\d])')

def subsections(txt, start_marker, end_marker):
    i=txt.find(start_marker); j=txt.find(end_marker, i) if end_marker else len(txt)
    sec=txt[i:j] if i >= 0 else ''
    parts=re.split(r'(?m)^(#{3,4} .*)$', sec)
    return [(parts[k], parts[k+1]) for k in range(1, len(parts), 2)]

for label, txt, a, b in (('EN', EN, '## 4. Experiments', '## 5.'),
                         ('ZH', ZH, '## 4.', '## 5.')):
    subs=subsections(txt, a, b)
    ck('%s: the results section has subsections' % label, len(subs) >= 20, '%d' % len(subs))
    miss=[h[:52] for h, body in subs if NUM.search(body) and not SRC.search(body)]
    ck('%s: every numeric subsection names an artefact' % label, not miss, str(miss[:4]))
    print('  %s subsections: %d ｜ unsourced: %d' % (label, len(subs), len(miss)))

# the source table itself must be complete for the sections it claims to cover
ck('the paper ships a source table', 'ORDERS/V60_ARMS' in EN or 'VAULT_V50B' in EN, 'no source table')
for path in ('results/cited_sources', 'VAULT_RPLUS', 'EVAL_R2'):
    ck('the source table names %s' % path, path in EN, 'missing')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-38 CHECKS PASS')
