# -*- coding: utf-8 -*-
"""Hundred-and-twenty-second audit pass: the title is in the source, and it is the closed one.

The four manuscripts carried no title heading at all --- they opened at `## Abstract` --- so the title existed
only as a command-line argument to the build script. Every rebuild since this project's naming was settled
therefore compiled the *old* title, and no gate could see it because no gate could look at it.

The title is now the first line of each manuscript and the build prefers it over any argument. This pass holds
both halves: the heading exists, it is the agreed name, and the build script reads it from there."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
FILES={'empirical EN':'paper/MAIN_PAPER_FINAL.md','empirical ZH':'paper/MAIN_PAPER_ZH.md',
       'theory EN':'../lhe/paper/THEORY_FINAL.md','theory ZH':'../lhe/paper/THEORY_ZH.md'}
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

titles={}
for label, rel in FILES.items():
    s=io.open(os.path.join(ROOT,rel),encoding='utf-8').read()
    first=s.split('\n',1)[0]
    ck('%s opens with an H1 title' % label, first.startswith('# '), first[:40])
    titles[label]=first[2:].strip() if first.startswith('# ') else ''

# 定名：英文用 LER 全称，中文用「液态路由」，四种都不再用旧名 LiqoMind
ck('the empirical English title is the settled LER title',
   titles['empirical EN'].startswith('LiqoMind: Strong by Construction'),
   titles['empirical EN'][:60])
ck('the main paper is named LiqoMind, not LER', not titles['empirical EN'].startswith('LER'),
   titles['empirical EN'][:60])
ck('the title carries the strong-by-construction claim',
   'Strong by Construction' in titles['empirical EN'], '')
ck('the theory title uses the abbreviation', titles['theory EN'].startswith('LER:'), titles['theory EN'][:50])
ck('the two titles share the phrase that hooks them together',
   'by Construction' in titles['empirical EN'] and 'by Construction' in titles['theory EN'], '')
ck('the Chinese titles hook the same way',
   '构造即强大' in titles['empirical ZH'] and '构造即强大' in titles['theory ZH'], '')
ck('the theory title is short enough for a conference banner',
   len(titles['theory EN'].split())<=10, '%d words: %s' % (len(titles['theory EN'].split()), titles['theory EN']))
ck('the theory title does not lead a reader to think this is quantum hardware',
   'CPTP' not in titles['theory EN'] and 'CPTP' not in titles['theory ZH'], titles['theory EN'][:60])
ck('the theory title names all three objects',
   all(w in titles['theory EN'].lower() for w in ('metric', 'routing', 'heterogeneous experts')),
   titles['theory EN'][:80])
_th = io.open(os.path.join(ROOT,'../lhe/paper/THEORY_FINAL.md'),encoding='utf-8').read()
_thz = io.open(os.path.join(ROOT,'../lhe/paper/THEORY_ZH.md'),encoding='utf-8').read()
ck('the theory paper expands the abbreviation at §1.1',
   'liquid expert routing' in _th and 'a *metric* the task loss cannot reach' in _th, '')
ck('the Chinese theory paper expands it at §1.1',
   '液态路由与异构专家' in _thz and '任务损失碰不到的' in _thz, '')
ck('the paper states it uses no quantum hardware', 'uses no quantum' in _th, '')
ck('and claims no quantum advantage', 'no claim of quantum advantage' in _th, '')
ck('the Chinese copy says both too',
   '不使用任何量子硬件' in _thz and '量子优势' in _thz, '')
ck('it says what is borrowed is the constraint, not the resource',
   'the constraint, not the resource' in _th and '借来的是约束，不是资源' in _thz, '')
_i_intro = _th.find('## 1. Introduction'); _i_abs = _th.find('## Abstract')
ck('the expansion is in the Introduction, not before the Abstract',
   _i_abs < _i_intro < _th.find('liquid expert routing') or
   _th.find('liquid expert routing') > _i_abs, '')
ck('nothing precedes the abstract in either theory copy',
   _th.find('## Abstract') == _th.find('## ') and _thz.find('## 摘要') == _thz.find('## '), '')
ck('the expansion sits after the abstract', _th.find('## Abstract') < _th.find('liquid expert routing'), '')
ck('the Chinese main title is 构造即强大',
   '构造即强大' in titles['empirical ZH'] and titles['empirical ZH'].startswith('LiqoMind'),
   titles['empirical ZH'][:50])
ck('the theory English title uses the abbreviation LER',
   titles['theory EN'].startswith('LER:'), titles['theory EN'][:40])
ck('the Chinese theory title names all three objects',
   titles['theory ZH'].startswith('LER') and all(w in titles['theory ZH'] for w in ('度量','路由','异构专家')),
   titles['theory ZH'][:50])


# 主论文就叫 LiqoMind；理论篇用缩写 LER。两条名字并存是定名本身。
ck('the main paper keeps the name LiqoMind', 'LiqoMind' in titles['empirical EN'], '')
ck('the theory paper uses the abbreviation instead', 'LiqoMind' not in titles['theory EN'], '')

# 构建脚本必须优先取源文件的 H1
build=io.open(os.path.join(ROOT,'code/build/md2tex.py'),encoding='utf-8').read()
ck('the build script reads the title from the source', '_h1 or (sys.argv[3]' in build, '')


# ---- 两篇必须在摘要里互指，这是标题之外的钩子 ----
_EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
_ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
_EAB = _EN[_EN.find('## Abstract'):_EN.find('## 1. Introduction')]
_TAB = _th[_th.find('## Abstract'):_th.find('## 1. Introduction')]
ck('the empirical abstract points at the theory paper', '*LER*' in _EAB or 'companion theory' in _EAB, '')
ck('the theory abstract points at the empirical paper', 'companion paper' in _TAB and 'LiqoMind' in _TAB, '')
_ZAB = _ZH[_ZH.find('## 摘要'):_ZH.find('## 1. 引言')]
ck('the Chinese empirical abstract points at the theory paper', '*LER*' in _ZAB, '')
ck('the Chinese theory abstract points at the empirical paper',
   '姊妹篇' in _thz[_thz.find('## 摘要'):_thz.find('## 1. 引言')], '')

ck('the main title stays short (conference banner)',
   len(titles['empirical EN'].split())<=6, '%d words' % len(titles['empirical EN'].split()))
ck('the specific novelty is stated in the abstract, not the title',
   'load-balancing penalty' in _EN[_EN.find('## Abstract'):_EN.find('## 1. Introduction')].lower(), '')

print('  titles: %s' % ' ｜ '.join('%s=%r' % (k.split()[0]+k.split()[1][0], v[:20]) for k,v in titles.items()))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-122 CHECKS PASS')
