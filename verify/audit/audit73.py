# -*- coding: utf-8 -*-
"""Seventy-third audit pass: a defect the ledger records as fixed has not come back.

`AUDIT_LEDGER.md` records 200-odd defects with their "before" and "after" text. It is a history, so its
quoted before-text is supposed to be *gone* from the manuscript --- that is what "fixed" means. A later
edit that reintroduces one of those passages would leave the ledger claiming a repair that no longer holds,
and nothing would notice, because the ledger is append-only and nothing reads it back.

This pass reads it back. For every row whose "before" column quotes English prose of 30 characters or
more, that passage must not appear in either manuscript. It also checks that the ledger is internally
well-formed, since a record that cannot be parsed cannot be trusted."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
LED=os.path.join(ROOT,'AUDIT_LEDGER.md')
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

ck('the ledger ships', os.path.exists(LED), '')
T=io.open(LED,encoding='utf-8').read()
# 台账里有多个表格区块（主台账五列、开放项三列）；只取主台账那一段
_main=T.find('| # | 瑕疵 | 严重性 | 改前 | 改后 |')
_end=T.find('\n## ', _main+10)
_block=T[_main:_end if _end>0 else len(T)]
rows=[l for l in _block.split('\n') if re.match(r'^\| \d+ \|', l)]

def _cells(line):
    """按未转义的竖线切单元格；台账的"改前"列里出现过 `\\|` 这样的代码片段。"""
    body=line.strip()
    if body.startswith('|'): body=body[1:]
    if body.endswith('|'): body=body[:-1]
    out=[]; cur=''
    i=0
    while i < len(body):
        ch=body[i]
        if ch=='\\' and i+1 < len(body) and body[i+1]=='|':
            cur+='|'; i+=2; continue
        if ch=='|':
            out.append(cur.strip()); cur=''; i+=1; continue
        cur+=ch; i+=1
    out.append(cur.strip())
    return out
ck('the ledger records defects', len(rows) >= 150, '%d rows' % len(rows))

# 1. 编号连续
nums=[int(re.match(r'^\| (\d+) \|', l).group(1)) for l in rows]
ck('the ledger is numbered without gaps', nums == list(range(1, len(nums)+1)),
   'first %d, last %d, count %d' % (nums[0], nums[-1], len(nums)))

# 2. 每行五列、改后非空、严重性是声明过的等级
# 严重性列除了四级缺陷，还承载"状态"条目（通过/校验/时程更新）——它们也是声明过的取值
LEVELS={'🔴','🟠','🟡','🟢','⚠️','—','✅'}
bad_shape=[]; bad_level=[]; empty_after=[]
for l in rows:
    cells=_cells(l)
    if len(cells) != 5: bad_shape.append(cells[0]); continue
    if not cells[4]: empty_after.append(cells[0])
    if not any(cells[2].startswith(x) for x in LEVELS): bad_level.append((cells[0], cells[2][:12]))
ck('every row has five columns', not bad_shape, str(bad_shape[:5]))
ck('every row states what was done', not empty_after, str(empty_after[:5]))
# 严重性是主台账的列；开放项表没有这一列，因此只对五列行生效
ck('every severity is one of the declared levels', not bad_level, str(bad_level[:5]))

# 3. 核心：改前引文不得回到论文
regressions=[]
scanned=0
for l in rows:
    cells=_cells(l)
    if len(cells) != 5: continue
    for q in re.findall(r'"([^"]{30,120})"', cells[3]):
        q=q.strip()
        if not re.search(r'[A-Za-z]{5}', q): continue
        scanned+=1
        if q in EN or q in ZH:
            regressions.append((cells[0], q[:70]))
ck('no corrected passage has returned to either manuscript', not regressions, str(regressions[:4]))
ck('the check actually looked at quoted passages', scanned >= 5, '%d quoted' % scanned)

print('  ledger rows: %d ｜ before-quotes scanned: %d ｜ regressions: %d'
      % (len(rows), scanned, len(regressions)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-73 CHECKS PASS')
