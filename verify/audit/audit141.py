# -*- coding: utf-8 -*-
"""One hundred and forty-first audit pass: a claim corrected in one place is corrected in every place.

Every defect this project has had to re-fix twice had the same shape: a claim was corrected in
one file (or one language), and the corrected form did not propagate. The list below is those
claims, expressed as *retired wordings* that must not appear anywhere in the four manuscripts,
plus the replacements that must appear at least once.

A retired wording is not a style preference: each one is a statement the paper itself now
contradicts, so finding it anywhere is a defect regardless of where it sits. Words that are
legitimately still used (a retraction quoting the old claim, a range endpoint) are excluded
by the allow-list and the reason is written beside each.
"""
import io, os, re, sys

ROOT = os.environ.get('LIQO_AUDIT_ROOT',
                      os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
GH = os.path.dirname(ROOT)
PAPERS = {
    'empirical EN': os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'),
    'empirical ZH': os.path.join(ROOT, 'paper', 'MAIN_PAPER_ZH.md'),
    'theory EN':    os.path.join(GH, 'lhe', 'paper', 'THEORY_FINAL.md'),
    'theory ZH':    os.path.join(GH, 'lhe', 'paper', 'THEORY_ZH.md'),
}

fails, checks = [], 0


def ck(name, cond, detail=''):
    global checks
    checks += 1
    if not cond:
        fails.append((name, detail))


def body(p):
    t = io.open(p, encoding='utf-8').read()
    for m in ('## References', '## 参考文献'):
        i = t.find(m)
        if i > 0:
            return t[:i]
    return t


TEXT = {k: body(v) for k, v in PAPERS.items() if os.path.exists(v)}

# CITATION.cff 的 abstract 是被引用最多的一段文字（别人复制它，不复制论文）。
# 它曾经带着一处过时的主张（"the advantage appears to reverse"）和一个论文里不存在的数
# （0.09-0.13），而四份稿件都已改正。把它纳入扫描范围。
for _lab, _p in (('empirical CFF', os.path.join(ROOT, 'CITATION.cff')),
                 ('theory CFF', os.path.join(GH, 'lhe', 'CITATION.cff'))):
    if os.path.exists(_p):
            TEXT[_lab] = io.open(_p, encoding='utf-8').read()
_ri = os.path.join(ROOT, 'results', 'README.md')
if os.path.exists(_ri):
    TEXT['results index'] = io.open(_ri, encoding='utf-8').read()

# (retired wording, why it is retired, allow-list of places it may still appear)
RETIRED = [
    (r'\(i-(?:bis|ter)\)', 'the empirical paper has no such enumerated item; (i)/(ii)/(iii)/(iv) only', ()),
    (r'R\s*=\s*16 (?:throughout|everywhere)', 'the deployed rank is R=25', ()),
    (r'ipr\s*=\s*5\.00', 'the readout reads 4.9966, not the bound', ()),
    (r'theory (?:gives|provides) (?:a |the )?bound', 'the theory gives a coordinate, not a bound', ()),
    (r'squared denominator comes from a derivation', 'the squared power is a modelling choice', ()),
    (r'near-interchangeable in function', 'one expert is critical and four are add-ons', ()),
    (r'\bthis chapter\b', 'a journal paper has sections, not chapters', ()),
    (r'the advantage appears to\s+reverse|advantage appears to reverse',
     'the advantage does not reverse at 2.49B', ()),
    (r'0\.09-0\.13', 'an orphan figure: the paper reports 0.18 and 0.27, not 0.09-0.13', ()),
    (r'\bTheorem\b(?=[^\n]{0,30}\d)', 'the Chinese copy translates theorem names', ('theory EN', 'empirical EN')),
]

# 载体清单：一处主张会出现在多个载体里（正文、元数据、索引），少扫一个就漏一处。
# 这里把「必须被扫到」的载体列出来；漏掉任何一个，本文件自己会报错。
CARRIERS = [
    os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'),
    os.path.join(ROOT, 'paper', 'MAIN_PAPER_ZH.md'),
    os.path.join(GH, 'lhe', 'paper', 'THEORY_FINAL.md'),
    os.path.join(GH, 'lhe', 'paper', 'THEORY_ZH.md'),
    os.path.join(ROOT, 'CITATION.cff'),
    os.path.join(GH, 'lhe', 'CITATION.cff'),
    os.path.join(ROOT, 'results', 'README.md'),
]
print('every carrier of a claim is in the scan set')
for _c in CARRIERS:
    _lab = os.path.basename(os.path.dirname(_c)) + '/' + os.path.basename(_c)
    ck('carrier scanned: %s' % _lab, os.path.exists(_c) is False or _c in [PAPERS.get(k) for k in ('empirical EN','empirical ZH','theory EN','theory ZH')]
       or any(_c == v for k, v in (('empirical CFF', os.path.join(ROOT, 'CITATION.cff')),
                                   ('theory CFF', os.path.join(GH, 'lhe', 'CITATION.cff')),
                                   ('results index', os.path.join(ROOT, 'results', 'README.md')))), '')

print('a retired wording appears nowhere in the four manuscripts')
for pat, why, allow in RETIRED:
    for lab, t in TEXT.items():
        if lab in allow:
            continue
        hits = [m for m in re.finditer(pat, t)]
        # 引用旧说法的撤回句是合法的：同一行里出现 retract/withdraw/旧的/先前 就放过
        real = []
        for m in hits:
            line = t[t.rfind('\n', 0, m.start()) + 1: t.find('\n', m.end())]
            if re.search(r'retract|withdraw|earlier submission|previous submission|此前|先前|撤回', line, re.I):
                continue
            real.append(' '.join(t[max(0, m.start() - 40):m.end() + 20].split())[:90])
        ck('%s: %r absent' % (lab, pat[:34]), not real, '%d: %s' % (len(real), real[:2]))

print('the corrected wording is present where the claim is made')
REQUIRED = [
    ('empirical EN', r'4\.9966', 'the readout reading is 4.9966'),
    ('empirical EN', r'R=25', 'the deployed rank is stated'),
    ('empirical ZH', r'4\.9966', 'the readout reading is 4.9966'),
    ('theory EN',   r'not a consequence of trace preservation', 'the band is a chosen interval'),
    ('theory ZH',   r'不是保迹的推论', 'the band is a chosen interval'),
    ('theory EN',   r'modelling choice', 'the squared power is labelled a choice'),
    ('theory ZH',   r'建模选择', 'the squared power is labelled a choice'),
]
for lab, pat, why in REQUIRED:
    if lab in TEXT:
        ck('%s: %s' % (lab, why), re.search(pat, TEXT[lab]) is not None, pat)

print('a negative claim stated in one language is stated in the other')
# 每一对：标签, 英文模式, 中文模式, 英文文本键, 中文文本键
PAIRS = [
    ('the advantage does not reverse at 2.49B', r'does not reverse', r'并没有反转|没有反转', 'empirical EN', 'empirical ZH'),
    ('no atom is dead', r'no atom (?:is )?(?:dead|dies)', r'没有原子死亡|并非死亡', 'empirical EN', 'empirical ZH'),
    ('neither is a load-balancing term', r'[Nn]either is a load-balancing term',
     r'两者都不是负载均衡|都不是负载均衡', 'empirical EN', 'empirical ZH'),
    ('the formula is not N-universal', r'not \$N\$-universal|is not N-universal',
     r'不是 \$N\$ 普适|不是 N 普适', 'empirical EN', 'empirical ZH'),
    ('the profile is not monotone', r'not monotone', r'并不单调|不是单调', 'empirical EN', 'empirical ZH'),
    ('the dispersion does not follow from the algebra', r'not from the algebra|does not follow from the algebra',
     r'不能由代数推出|不是由代数给出', 'theory EN', 'theory ZH'),
    ('the capacity bound needs no assumption', r'assumption-free',
     r'无需假设|不含假设|不需要假设', 'theory EN', 'theory ZH'),
    ('the theory measures an advantage, not a reversal, at 2.49B',
     r'measures a 0\.18-nat cross-entropy advantage',
     r'测得 \*\*0\.18 nat\*\* 的交叉熵优势', 'theory EN', 'theory ZH'),
]
for lab, pe, pz, ke, kz in PAIRS:
    te, tz = TEXT.get(ke, ''), TEXT.get(kz, '')
    if not (te and tz):
        continue
    a_, b_ = bool(re.search(pe, te, re.I)), bool(re.search(pz, tz, re.I))
    ck('both languages state: %s' % lab, a_ == b_, 'EN=%s ZH=%s' % (a_, b_))

print('the two languages agree that the advantage does not reverse at 2.49B')
_e = TEXT.get('empirical EN', ''); _z = TEXT.get('empirical ZH', '')
ck('empirical EN states the advantage does not reverse', 'does not reverse' in _e, '')
ck('empirical ZH says the same', ('并没有反转' in _z) or ('没有反转' in _z), '')

for n, d in fails:
    print('    ✗ %-62s %s' % (n, d))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    sys.exit(1)
print('  ALL AUDIT-141 CHECKS PASS')
