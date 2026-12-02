# -*- coding: utf-8 -*-
"""把过长的句子在安全处断开。

这个脚本被用了四轮，同一处句子被弄坏过三次：

    "…one is provably off, two leave no trace. **Two that are live but numerically inert**…"

第二句以 "Two that" 开头，没有主语。所以现在挡的不只是 `that/which/who`，
还有"限定词 + that"这种起头（Two/Three/Both/Each/Nobody 之后跟 that）。

用法：python3 split_long_sentences.py <md> [--limit 30] [--dry-run]
"""
import io, re, sys

LIST = re.compile(r'^\s*(\||#|`|!|-|\*|\+|>|\d+\.|\([a-zivx]+\))')
JOIN = re.compile(r',\s+(and|but|which|so|while|whereas|because|since)\s+')
# 后半句不能这样开头：一旦这样，它就没有主语
FRAGMENT = re.compile(r'^(that|which|who|whose|where|'
                      r'(two|three|four|five|both|each|either|neither|none|nobody|most|some)\s+that)\b', re.I)


def split_one(s, limit):
    out, cur = [], s
    while len(cur.split()) > limit:
        best = None
        for m in JOIN.finditer(cur):
            a = len(cur[:m.start()].split())
            b = len(cur[m.end():].split())
            if a < 11 or b < 9:
                continue
            if FRAGMENT.match(cur[m.end():].lstrip()):
                continue
            if best is None or abs(a - b) < best[0]:
                best = (abs(a - b), m)
        if not best:
            break
        m = best[1]
        out.append(cur[:m.start()].rstrip() + '.')
        cur = cur[m.end():].lstrip()
        cur = cur[0].upper() + cur[1:]
    out.append(cur)
    return ' '.join(out)


def run(path, limit=30, dry=False):
    E = io.open(path, encoding='utf-8').read()
    i, j = E.find('## Abstract'), E.find('## Appendix A')
    if i < 0:
        i = 0
    if j < 0:
        j = len(E)
    head, body, tail = E[:i], E[i:j], E[j:]
    res, changed = [], 0
    for para in body.split('\n\n'):
        if any(LIST.match(l) for l in para.split('\n')) or not para.strip():
            res.append(para)
            continue
        flat = ' '.join(para.split())
        new = []
        for s in re.split(r'(?<=[.!?])\s+', flat):
            x = split_one(s, limit)
            if x != s:
                changed += 1
            new.append(x)
        res.append(' '.join(new))
    out = head + '\n\n'.join(res) + tail
    out = re.sub(r',\s+(?:and|but|which|so|while|whereas|because|since)\.\s*', '. ', out)
    if not dry:
        io.open(path, 'w', encoding='utf-8').write(out)
    return changed


if __name__ == '__main__':
    args = sys.argv[1:]
    dry = '--dry-run' in args
    args = [a for a in args if not a.startswith('--')]
    lim = 30
    path = args[0]
    if '--limit' in sys.argv:
        lim = int(sys.argv[sys.argv.index('--limit') + 1])
    print('split %d sentences' % run(path, lim, dry))
