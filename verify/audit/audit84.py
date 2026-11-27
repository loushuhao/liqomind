# -*- coding: utf-8 -*-
"""Eighty-fourth audit pass: a table sits in the same chapter in both copies.

The parameter-family table and the source-file md5 table live in §3.2 of the English manuscript. In the
Chinese they had migrated to §7 (the reproducibility statement), which is a different place for a reader to
look: someone reading the architecture chapter of the Chinese copy would not find the parameter accounting
at all, and someone reading its §7 would find two tables the English §7 does not have.

Content was identical; location was not. This pass compares the *shape* of each chapter --- table
separators and table rows --- between the two copies, so a table that moves is caught even when nothing is
lost."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
E=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
Z=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def chapter(doc, start, end):
    i=doc.find(start); j=doc.find(end, i)
    return doc[i:j] if i>=0 and j>i else ''
SEP=re.compile(r'(?m)^\|:?[-|: ]+\|$')
def shape(seg):
    return (len(SEP.findall(seg)),
            sum(1 for l in seg.split('\n') if l.startswith('|') and not SEP.match(l.strip())))

PAIRS=[('3. Method','## 3. Method','## 4. Experiments','## 3. 方法','## 4. 实验'),
       ('7. Reproducibility','## 7. Reproducibility statement','## Author contributions',
        '## 7. 可复现性声明','## 作者贡献'),
       ('Appendix A','## Appendix A','## Appendix B','## 附录 A','## 附录 B'),
       ('Appendix B','## Appendix B','## Appendix C','## 附录 B','## 附录 C'),
       ('Appendix D','## Appendix D','## References','## 附录 D','## 参考文献')]
for label, ea, eb, za, zb in PAIRS:
    a=shape(chapter(E,ea,eb)); b=shape(chapter(Z,za,zb))
    ck('%s carries the same tables in both copies' % label, a==b, 'EN %s ｜ ZH %s' % (a,b))

# 那两张具体的表必须在 §3 里，不在 §7 里
s3e=chapter(E,'## 3. Method','## 4. Experiments'); s3z=chapter(Z,'## 3. 方法','## 4. 实验')
s7e=chapter(E,'## 7. Reproducibility statement','## Author contributions')
s7z=chapter(Z,'## 7. 可复现性声明','## 作者贡献')
for name, probe_en, probe_zh in (('the parameter-family table','| family | total | live','| 家族 | total | live'),
                                 ('the source-file md5 table','| file | `R+0`','| 文件 | `R+0`')):
    ck('%s is in chapter 3 in English' % name, probe_en in s3e, '')
    ck('%s is in chapter 3 in Chinese' % name, probe_zh in s3z, '')
    ck('%s is not in chapter 7 in Chinese' % name, probe_zh not in s7z, '')

print('  chapters compared: %d' % len(PAIRS))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-84 CHECKS PASS')
