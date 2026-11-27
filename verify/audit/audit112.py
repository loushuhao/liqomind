# -*- coding: utf-8 -*-
"""Hundred-and-twelfth audit pass: the tables appear in the same order in both copies.

Round 41 fixed the *order of code blocks*; this pass applies the same test to tables. §4.10.2 holds four
tables whose content is identical in both copies but whose sequence was not: the Chinese opened with the
two-arm gap table and closed with the two-perplexity-exam table, while the English has them second and last
respectively. Row counts per table matched, so the per-subsection check passed.

A table is read in the context of the sentence introducing it. Reordering them changes which comparison a
reader meets first, which is why this is worth a gate rather than a tolerance."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def tables(doc):
    lines=doc.split('\n'); out=[]; i=0
    while i<len(lines):
        if lines[i].startswith('|') and i+1<len(lines) and re.match(r'^\|:?[-|: ]+\|$', lines[i+1].strip()):
            j=i+2; rows=0
            while j<len(lines) and lines[j].startswith('|'): rows+=1; j+=1
            out.append(rows); i=j
        else: i+=1
    return out
TE, TZ = tables(EN), tables(ZH)
ck('both copies carry the same number of tables', len(TE)==len(TZ), 'EN %d ｜ ZH %d' % (len(TE),len(TZ)))
ck('every table has the same row count in both copies', TE==TZ,
   str([(k+1,a,b) for k,(a,b) in enumerate(zip(TE,TZ)) if a!=b][:5]))

# 具体那一处：四张表的行数序列必须一致
# 段落的终点要停在 4.10.2 之后的小节之前：4.10.3（每字节比特数）是 #### 级标题，
# 用 '### 4.11' 当终点会把它连同它新增的两张表一起算进 4.10.2。
_i=EN.find('### 4.10.2'); _j=EN.find('#### 4.10.3', _i)
if _j < 0: _j = EN.find('### 4.11', _i)
_zi=ZH.find('### 4.10.2'); _zj=ZH.find('#### 4.10.3', _zi)
if _zj < 0: _zj = ZH.find('### 4.11', _zi)
def rowcounts(doc, a, b):
    lines=doc.split('\n'); out=[]; i=0; pos=0
    while i<len(lines):
        if lines[i].startswith('|') and i+1<len(lines) and re.match(r'^\|:?[-|: ]+\|$', lines[i+1].strip()):
            j=i+2; r=0
            while j<len(lines) and lines[j].startswith('|'): r+=1; j+=1
            if a <= _off(doc, i) < b: out.append(r)
            i=j
        else: i+=1
    return out
def _off(doc, lineidx):
    return sum(len(x)+1 for x in doc.split('\n')[:lineidx])
seg_e=rowcounts(EN,_i,_j); seg_z=rowcounts(ZH,_zi,_zj)
ck('the §4.10.2 tables are in the same order in both copies', seg_e==seg_z,
   'EN %s ｜ ZH %s' % (seg_e, seg_z))
ck('§4.10.2 no longer repeats the per-arm tables (they moved to Appendix H.3)',
   len(seg_e)<=1, 'EN %s' % seg_e)
_h=EN.find('### H.3'); _hz=ZH.find('### H.3')
ck('Appendix H.3 carries the tables that left §4.10.2',
   _h>0 and _hz>0 and len(rowcounts(EN,_h,len(EN)))>=4,
   'EN H.3 rows %s' % (rowcounts(EN,_h,len(EN)) if _h>0 else []))

print('  tables: EN %d ｜ ZH %d ｜ row-count mismatches: %d'
      % (len(TE), len(TZ), sum(1 for a,b in zip(TE,TZ) if a!=b)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-112 CHECKS PASS')
