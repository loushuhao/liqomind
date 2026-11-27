# -*- coding: utf-8 -*-
"""Eighty-fifth audit pass: the §3.2 block and the §7 block stay where the English has them.

Round 18 moved two tables out of the Chinese §7 and back into §3.2. Three further paragraphs --- "what that
means for which comparison", "all six 2.49B arms report the same two numbers", and "the dense arm is fully
live" --- were still in the Chinese §7 after that move, because the move stopped at the first paragraph
boundary it found.

This pass pins the specific placement, and records why a general bold-paragraph-parity gate is **not** used:
the Chinese bolds more often in prose (version labels, single-word verdicts), so a count comparison across
every chapter measures translation style rather than content. The structural comparisons --- tables, code
blocks, figures, identifiers --- are the ones that carry evidence."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
E=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
Z=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def chapter(doc,a,b):
    i=doc.find(a); j=doc.find(b,i)
    return doc[i:j] if i>=0 and j>i else ''
SE=chapter(E,'## 3. Method','## 4. Experiments'); SZ=chapter(Z,'## 3. 方法','## 4. 实验')
# 注意：§7 是 "## 7. Reproducibility statement"，中文是 "## 7. 可复现性声明"；两章正文里都会出现 "## 7."
SEVEN_E=chapter(E,'### 7.','## 8.') or chapter(E,'## 7. Reproducibility','## Author contributions')
SEVEN_Z=chapter(Z,'## 7. 可复现性声明','## 作者贡献')

# §3.2 里必须有这三段（英文已在，中文应已搬回）
BLOCKS=[
 ('what that means for which comparison', 'What that means for which comparison', '这对哪些对比意味着什么'),
 ('all six 2.49B arms', 'All six 2.49B arms report the same two numbers', '六条臂报的是同一对数'),
 ('the dense arm is fully live', 'The dense arm is fully live', '稠密臂是全活的'),
]
for name, en_probe, zh_probe in BLOCKS:
    ck('%s is in chapter 3 in English' % name, en_probe in SE, '')
    ck('%s is in chapter 3 in Chinese' % name, zh_probe in SZ, '')
    ck('%s is not left behind in the Chinese chapter 7' % name, zh_probe not in SEVEN_Z, '')

# 中文 §7 现在只剩英文 §7 的那些段
for name, zh_probe in (('parameter counting', '如何统计参数量'),
                       ('the fast window path', '快速窗口路径')):
    ck('%s stays in the Chinese chapter 7' % name, zh_probe in SEVEN_Z, '')

# 更细一层：这两段还必须在同一个子节里。上一轮把它们搬进了 §3.2，
# 但落在了 §3.2.2 之前而不是 §3.2.1 之前 —— 章对了、节错了。
def subsection(doc, head):
    i=doc.find(head)
    if i < 0: return ''
    nxt = doc.find('\n### ', i+len(head))
    return doc[i:nxt] if nxt > 0 else doc[i:]
for zh_head, zh_probe in (('### 3.2 异构专家','总参数与可训练参数在这里是两个数'),
                          ('### 3.2 异构专家','六条臂报的是同一对数'),
                          ('### 3.2 异构专家','稠密臂是全活的')):
    ck('%r is inside the Chinese 3.2 subsection (not 3.2.1/3.2.2)' % zh_probe[:16],
       zh_probe in subsection(Z, zh_head), '')
for zh_probe in ('ExWinW（槽 0，窗口）',):
    ck('the five slots stay in 3.2.2', zh_probe in subsection(Z,'### 3.2.2'), '')

ck('the two chapters differ in length by less than 4x',
   max(len(SE),len(SZ))/max(1,min(len(SE),len(SZ))) < 4.0, 'EN %d ｜ ZH %d' % (len(SE),len(SZ)))

print('  §3: EN %d chars ｜ ZH %d chars ｜ §7: EN %d ｜ ZH %d' % (len(SE),len(SZ),len(SEVEN_E),len(SEVEN_Z)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-85 CHECKS PASS')
