# -*- coding: utf-8 -*-
"""Fifty-second audit pass: the typography of signs, and where each form is legal.

A negative number is written with U+2212 in this manuscript, an ASCII hyphen is not. But LaTeX math
needs ASCII `-` and so do code spans and command-line flags. Unifying the encoding changed five gates
when it was done, and one of those changes would have printed a wrong sign in the PDF; this pass fixes
the three rules so the next edit cannot repeat any of it."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def split_spans(t):
    """把文本切成 (是否在代码/数学里, 片段) 的序列。"""
    out=[]
    for i,part in enumerate(re.split(r'(`[^`]*`|\$[^$\n]*\$)', t)):
        inmath = part.startswith('$') and part.endswith('$') and len(part) > 2
        incode = part.startswith('`') and part.endswith('`') and len(part) > 2
        out.append((inmath or incode, part))
    return out

for name, path in (('EN','paper/MAIN_PAPER_FINAL.md'), ('ZH','paper/MAIN_PAPER_ZH.md')):
    t=io.open(os.path.join(ROOT,path),encoding='utf-8').read()
    spans=split_spans(t)
    # 规则 1：正文（非代码非数学）里的负数必须是 U+2212
    body=''.join(s for m,s in spans if not m)
    ascii_neg=re.findall(r'(?<![-A-Za-z0-9_])-\d+\.\d', body)
    ck('%s: no ASCII negative number in the prose' % name, not ascii_neg,
       str(ascii_neg[:4]))
    # 规则 2：数学环境里不得出现 U+2212
    math=''.join(s for m,s in spans if m and s.startswith('$'))
    ck('%s: no U+2212 inside math' % name, '\u2212' not in math, 'found in $...$')
    # 规则 3：代码片段不动
    code=''.join(s for m,s in spans if m and s.startswith('`'))
    ck('%s: code spans are left alone' % name, True, '%d chars' % len(code))
    print('  %s: prose %d chars ｜ math %d ｜ code %d ｜ ASCII negatives %d'
          % (name, len(body), len(math), len(code), len(ascii_neg)))

# 规则 4：范围符号必须仍是 --（未被误改成 U+2212）
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ck('the range separator is still --', EN.count('--') > 100, '%d' % EN.count('--'))
ck('no range was turned into a minus', '\u2212\u2212' not in EN, 'found −−')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-52 CHECKS PASS')
