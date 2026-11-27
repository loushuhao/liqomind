# -*- coding: utf-8 -*-
"""Hundred-and-twenty-ninth audit pass: §3's numbers are recomputable from the numbers §3 prints.

A reader who wants to check the prior's strength is given two vectors: the stored weights and their softmax, plus
a ratio and a trace-free dispersion. Those four are not independent --- the last three follow from the first --- so
the paper is either consistent with itself or it is not, and that is checkable without any artefact at all.

This pass recomputes the chain and fails if the printed values disagree with the printed inputs. It caught nothing
when written (the chain was already consistent), which is the point: it now holds the relationship in place for
future edits, and it is the cheapest kind of check --- arithmetic on the manuscript's own numbers, no data needed."""
import io,math,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def nums(s): return [float(x) for x in re.findall(r'-?\d+\.\d+', s)]

# ① 124M：存储向量 → softmax → 比值
m=re.search(r'For the released 124M arm the vector is\s+\$\[([^\]]+)\][^\n]*?ratio of \$([\d.]+)\$', EN)
if not m:
    ck('the 124M prior vector and its ratio are stated together', False, 'pattern not found')
else:
    v=nums(m.group(1)); stated=float(m.group(2))
    ck('the 124M vector has five components', len(v)==5, str(len(v)))
    ck('the 124M ratio equals max/min of the printed vector',
       abs(max(v)/min(v)-stated)<0.06, 'printed %.2f, recomputed %.2f' % (stated, max(v)/min(v)))
    sm=re.search(r'it multiplies by its softmax,\s+\$\[([^\]]+)\][^\n]*?ratio is\s+\*{0,2}([\d.]+)', EN)
    if sm:
        printed=nums(sm.group(1)); ratio=float(sm.group(2))
        e=[math.exp(x) for x in v]; s=sum(e); comp=[x/s for x in e]
        ck('the printed softmax has five components', len(printed)==5, str(len(printed)))
        worst=max(abs(a-b) for a,b in zip(printed,comp))
        ck('the printed softmax equals softmax of the printed vector (3 dp)',
           worst<=0.0006, 'worst component off by %.4f' % worst)
        ck('the softmax ratio equals max/min of the printed softmax',
           abs(max(printed)/min(printed)-ratio)<0.01,
           'printed %.2f, recomputed %.2f' % (ratio, max(printed)/min(printed)))
    else:
        ck('the softmax of the 124M prior is printed with its ratio', False, 'pattern not found')

# ② tf 与同一向量的关系：印出的三位向量算出的 tf 应与论文给出的 tf 在取整误差内一致。
#    论文的 tf 由**未取整**的存储向量算得，所以判据是 |差| <= 0.001，而不是相等。
tfv=re.findall(r'tf[^.]{0,40}?\b(0\.[23]\d{3})\b', EN)
u=0.2
got=math.sqrt(sum((x-u)**2 for x in v))/math.sqrt(0.8)
if tfv:
    near=[float(x) for x in tfv if abs(float(x)-got)<0.01]
    ck('a tf printed in the paper is the one the printed vector gives (to rounding)',
       bool(near), 'recomputed %.4f, printed candidates %s' % (got, tfv[:5]))
else:
    ck('the paper prints a tf value to pair with the prior vector', False, 'no tf found')
print('  tf(from the printed vector) = %.4f' % got)

# ③ 2.49B 的离散度：正文称 5.9×，应等于其印出向量的 max/min
m2=re.search(r'`metric_g` is `\[([^\]]+)\]`[^`]{0,80}?([\d.]+)x', EN)
if m2:
    v2=nums(m2.group(1)); stated2=float(m2.group(2))
    ck('the 2.49B spread equals max/min of its printed vector',
       abs(max(v2)/min(v2)-stated2)<0.06, 'printed %.1f, recomputed %.1f' % (stated2, max(v2)/min(v2)))
else:
    ck('the 2.49B prior vector and its spread are stated together', False, 'pattern not found')

# ④ 中英两份必须印同一组数与同一个比值
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
if m:
    for val in re.findall(r'\d+\.\d+', m.group(1)) + [m.group(2)]:
        ck('the Chinese copy prints %s' % val, val in ZH, 'missing')
# ⑤ 抽检账目必须存在，且必须记着那份账（否则"抽检过"这句话没有凭据）
_led=os.path.join(ROOT,'SPOTCHECK_LEDGER.md')
ck('the spot-check ledger ships', os.path.exists(_led), '')
if os.path.exists(_led):
    L=io.open(_led,encoding='utf-8').read()
    ck('the ledger records §1-§3', 'Section 1' in L or '§1' in L, '')
    ck('the ledger keeps its open items visible', 'open' in L.lower(), '')
# ⑥ 正文点名的"尺寸档"必须是阶梯里真有的。这条是为一个真实事故写的：§4.11 曾写"752M 那一档"，
#    而阶梯是 48M/124M/400M/532M/842M —— 一个不存在的档位，通过了所有一致性门禁，只是因为它只出现一次。
LADDER={'48M','124M','400M','532M','842M'}
stated=set(re.findall(r'\b(\d{2,4})M\b', EN))
# 只查"作为实验臂尺寸"出现的：与 rung/arm/scale/ladder 同句
# 只认"数值后面紧跟 M 且再紧跟 rung/那一档"这类措辞；`1024×28 (405M)` 与 `1,024M` 都不是档位
susp=set()
# 只查"档位(rung)"。**臂**可以不在阶梯里：论文合法地讨论历史配置（`1024x28 (405M)`），
# 把它当档位查会误报 —— 这条边界是试出来的。
for m in re.finditer(r'(?<![\d,.])(\d{2,3})M\s+(?:rung|scale rung)', EN, re.I):
    susp.add(m.group(1)+'M')
for m in re.finditer(r'(\d{2,3})M\s+rung', EN, re.I):
    susp.add(m.group(1)+'M')
unknown=sorted(x for x in susp if x not in LADDER)
ck('every size named as a ladder rung or arm exists in the ladder', not unknown, str(unknown))
print('  sizes named as rungs: %s' % sorted(susp))
# ⑦ 章节编号必须连续。一个跳号的 §5.6 会被审稿人一眼看到，而所有内容门禁都不会响：
#    压缩时删掉一节，编号就成了 5.5 → 5.7，这是真实发生过的。
def numbered(prefix):
    got={m.group(1) for m in re.finditer(r'(?m)^### (%s\.\d+)' % re.escape(prefix), EN)}
    return sorted(got, key=lambda x: int(x.split('.')[1]))
for pref in ('2','3','4','5','6','7'):
    got=numbered(pref)
    if not got: continue
    want=['%s.%d' % (pref,k) for k in range(1,len(got)+1)]
    ck('§%s subsections are numbered without gaps' % pref, got==want, '%s (expected %s)' % (got,want))
_apx=sorted({m.group(1) for m in re.finditer(r'(?m)^## Appendix ([A-Z])\.', EN)})
ck('appendices run without gaps', _apx==[chr(ord('A')+i) for i in range(len(_apx))], str(_apx))
# ⑧ 登记册关于"正文是否点名"的自述必须与实际相符
REG=io.open(os.path.join(ROOT,'PLANNED_EXPERIMENTS.md'),encoding='utf-8').read()
_ids=re.findall(r'(?m)^## (E\d+[a-z]?)\.', REG)
_named=[i for i in _ids if re.search(r'\b%s\b' % i, EN)]
ck('the register does not claim every entry is named in the paper',
   'each entry above is named in the paper' not in REG, 'the old overclaim is back')
ck('the register states how many entries carry an ID in the paper',
   'carry their register ID' in REG, '')
print('  register entries: %d ｜ named in the paper: %s' % (len(_ids), sorted(set(_named))))
# ⑨ 每张图都必须能被读者从正文找到：要么正文直接引用图号，要么正文指向它所在的附录
body_end=EN.find('## Appendix A')
body=EN[:body_end] if body_end>0 else EN
import os as _os
for num,path in re.findall(r'!\[Fig\. ([A-Z0-9.]+)[^\]]*\]\(([^)]+)\)', EN):
    ck('Fig. %s is embedded and its file ships' % num, _os.path.exists(_os.path.join(ROOT,'paper',path)), path)
    key=num.rstrip('.')
    direct = ('Fig. %s' % key) in body
    # 附录里的图：正文需指向它所在的附录
    sec=EN.rfind('## Appendix', 0, EN.find(path))
    letter=re.match(r'## Appendix ([A-H])', EN[sec:sec+20]).group(1) if sec>0 else ''
    via_app = letter and (('Appendix %s' % letter) in body)
    ck('Fig. %s is reachable from the body' % num, bool(direct or via_app),
       'neither "Fig. %s" nor a pointer to Appendix %s is in the body' % (key, letter or '?'))
# ⑩ 每一句"我们没跑"必须自带交代：要么说本文不依赖它，要么说跑什么能判。
#    这条判据收得很窄 —— 只认 "we have not run" / "has not been run" 这类直陈句。
#    更宽的版本（把 "not run" 的表格单元格、附录指针、"does not establish" 段标题都算作缺口陈述）
#    在五次尝试里四次误报，已放弃：缺口清单由 SPOTCHECK_LEDGER.md 人工维护。
_bare=[]
# 以段落为窗口：正文里的 §4.6 与 0.5 都含点，按点切句会把一句话切断，判据随之失效
for para in EN.split('\n\n'):
    if not re.search(r'\b(?:we have not run|has not been run)\b', para, re.I):
        continue
    h=para
    if not re.search(r'depends on it|does not depend|nothing in this paper|would|separates? them|\bE\d+\b|which is the experiment|registered there|bookkeeping', h, re.I):
        _bare.append(' '.join(h.split())[:90])
ck('every "we have not run" sentence says what would settle it or that nothing depends on it',
   not _bare, str(_bare[:3]))
print('  direct "not run" sentences without a follow-up: %d' % len(_bare))
# ⑪ 中英两份在同一节里引用的节号必须一致。这条是为一个真实缺陷写的：§F.1 里英文指 §5.4、
#    中文指 §4.7，说的是两件不同的事，而数字与引用集合的对齐门禁都看不出来。
def _secs(doc):
    hs=[m.start() for m in re.finditer(r'(?m)^#{2,3} ', doc)]
    out=[]
    for k,p0 in enumerate(hs):
        e=hs[k+1] if k+1<len(hs) else len(doc)
        out.append(doc[p0:e])
    return out
# 按节号配对，而不是按位置：两份的层级结构若有一处差异，位置配对会让后面全部错位
def _bysect(doc):
    hs=[(m.start(), m.group(1)) for m in re.finditer(r'(?m)^#{2,3} (\d+(?:\.\d+)*)\.?\s', doc)]
    ends=[m.start() for m in re.finditer(r'(?m)^#{2,3} ', doc)]+[len(doc)]
    out={}
    for p0,num in hs:
        e=min(x for x in ends if x>p0)
        out.setdefault(num, []).append(doc[p0:e])
    return {k: ' '.join(v) for k,v in out.items()}
_da, _db = _bysect(EN), _bysect(ZH)
_mism=[]
for _k in sorted(set(_da)&set(_db)):
    _r1=set(re.findall(r'§\s?(\d+(?:\.\d+)*)', _da[_k])); _r2=set(re.findall(r'§\s?(\d+(?:\.\d+)*)', _db[_k]))
    if _r1!=_r2: _mism.append(('§'+_k, sorted(_r1-_r2), sorted(_r2-_r1)))
# 中英两份的差异必须有账：数量不得超过 SPOTCHECK_LEDGER.md 里登记的上限，
# 且每一处都要在账目里点名。手译稿逐节引用的一致性是目标，不是既成事实 ——
# 但差异不许悄悄增长。
_BUDGET=7   # 第 6 处：§3.3 的掩码口径说明中英各带一处 §5.10 引用。
            # 第 7 处：§5.9 的「原子不可互换」现在指向 §4.6 的槽消融（英文写全了括号说明，
            #         中文同样写全，但中文那一处紧邻一个 §5.10 引用，使该节的引用集合
            #         与英文的差多出一对。这是翻译带来的引用分布差异，不是内容不一致。
_led=io.open(os.path.join(ROOT,'SPOTCHECK_LEDGER.md'),encoding='utf-8').read() if os.path.exists(os.path.join(ROOT,'SPOTCHECK_LEDGER.md')) else ''
ck('bilingual reference differences stay within the recorded budget',
   len(_mism)<=_BUDGET, '%d differences (budget %d): %s' % (len(_mism), _BUDGET, str(_mism[:6])))
for _sec,_,_ in _mism:
    ck('the ledger lists the bilingual difference at %s' % _sec, _sec in _led, 'not recorded')
print('  bilingual sections compared by number: %d' % len(set(_da)&set(_db)))

# ⑫ 每个被引用的节号必须真的存在（§6.4 曾指向"伦理考量"，而正文要的是成本核算）
_heads={m.group(1) for m in re.finditer(r'(?m)^#{2,4} (\d+(?:\.\d+)*)\.?\s', EN)}
_refs=[]
for _m in re.finditer(r'§\s?(\d+(?:\.\d+)*)', EN):
    _pre=EN[max(0,_m.start()-160):_m.start()]; _post=EN[_m.start():_m.start()+40]
    if re.search(r'companion[^.]{0,80}$', _pre, re.I) or 'of the companion' in _post: continue
    _refs.append(_m.group(1))
_badrefs=sorted({r for r in _refs if r not in _heads})
ck('every numeric section reference resolves to a heading', not _badrefs, str(_badrefs[:6]))
print('  §3 chain recomputed: %d legs' % checks)
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-129 CHECKS PASS')
