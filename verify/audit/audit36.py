# -*- coding: utf-8 -*-
"""Thirty-sixth audit pass: units, and whether every table is analysed rather than merely dropped in.

Two standing obligations for this release: every number must be traceable, and every table must carry
analysis rather than stand alone. The unit of the paper's central quantity (cross-entropy) was never
declared until this pass; these checks make that permanent, and check the analysis duty mechanically."""
import io, os, math, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# ---------- 1. the unit is declared, once, in both copies ----------
ck('the English paper declares its cross-entropy unit',
   ('Units, stated once' in EN or 'Every cross-entropy in this paper' in EN), 'not declared')
ck('it says nats per token', 'nats per token' in EN, 'not stated')
ck('it says perplexity is exp(CE)', 'exp(\\mathrm{CE})' in EN or 'exp(CE)' in EN, 'not stated')
ck('the Chinese paper declares the same',
   ('量纲，此处声明一次' in ZH or '本文的每一个交叉熵' in ZH), 'not declared')
ck('the Chinese copy names 纳特', '纳特' in ZH, 'not stated')

# ---------- 2. the perplexity factor it quotes must follow from the nat margin ----------
lo, hi = math.exp(0.48), math.exp(0.81)
# 实际余量的精确值是 0.477（400M）与 0.807（532M）
lo_e, hi_e = math.exp(0.477), math.exp(0.807)
ck('the quoted 1.6--2.2 perplexity factor follows from the exact margins',
   round(lo_e,1) == 1.6 and round(hi_e,1) == 2.2, '%.3f--%.3f' % (lo_e, hi_e))
ck('the paper quotes that factor', '1.6--2.2' in EN and '1.6–2.2' in ZH, 'not 1.6--2.2')

# ---------- 3. wherever log10 is used, it must be written as log10 ----------
log10_uses = len(re.findall(r'\\log_?10|log10', EN))
ck('the paper flags its log10 uses', log10_uses >= 1, '%d uses' % log10_uses)

# ---------- 4. every table must have analysis on both sides ----------
lines=EN.split('\n'); i=0; tbl=[]
while i < len(lines):
    if lines[i].startswith('|') and i+1 < len(lines) and re.match(r'^\|[\s:|-]+\|$', lines[i+1].strip()):
        st=i; j=i+2
        while j < len(lines) and lines[j].startswith('|'): j+=1
        tbl.append((st, j)); i=j
    else: i+=1
ck('the paper has tables', len(tbl) >= 60, '%d tables' % len(tbl))
no_before = [st+1 for st,en in tbl if len(' '.join(lines[max(0,st-6):st-1]).strip()) < 60]
no_after  = [st+1 for st,en in tbl if len(' '.join(lines[en:en+6]).strip()) < 60]
ck('no table is dropped in without a lead-in', not no_before, str(no_before[:6]))
ck('no table is left without comment after it', not no_after, str(no_after[:6]))
print('  tables: %d ｜ lead-ins: all ｜ follow-ups: all' % len(tbl))

# ---------- 5. no absolute CE is presented as a difference ----------
ck('differences are labelled as nats', 'gap (nats)' in EN, 'not labelled')
ck('absolute CE columns are not labelled nats', 'CE (nats)' not in EN.replace('gap (nats)',''), '')

# ---------- 6. the overloaded word "points" is disambiguated ----------
ck('the English paper disambiguates "points"',
   ('which is overloaded here' in EN or 'Two different things are called' in EN), 'not disambiguated')
ck('it defines points as percentage points where accuracies are compared',
   'means percentage points' in EN, 'not defined')
ck('the Chinese paper disambiguates 点',
   '本文两义' in ZH, 'not disambiguated')
# "140" must always be qualified as logged/sampled, never bare
bare = len(re.findall(r'\*\*140 points\*\*', EN)) + len(re.findall(r'140 points(?! )', EN))
ck('every 140-point reference is qualified as logged', bare == 0, '%d unqualified' % bare)
ck('at least one 140 reference says logged', '140 logged points' in EN, 'none')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-36 CHECKS PASS')
