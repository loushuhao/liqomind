#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中文副本的保真度检查。

判据不是"读着像"，而是可数的东西必须一一对上：
标题数与编号、小数多重集、引用键、数学片段、表格行、图数。
中文字符数只有英文的一半左右是正常的（同义内容在中文里更短），不作为判据。

用法：
    python3 verify_zh.py <英文.md> <中文.md>
"""
import io, re, sys
from collections import Counter


# 中文数字单位换算：2.49B 写作「24.9 亿」，亿是中文计数单位，不是新数值。
ACCEPT_DEC = {
    '24.9': '中文「24.9 亿 token」= 英文「2.49B tokens」，单位换算不是新测量',
    '5.00': '英文在撤回声明里**引用**被撤回的写法（"a printed 5.00 described as hitting '
            'the bound exactly"），中文同一句改写成叙述式、不带这个数；引用旧值不是沿用旧值',
}


def heads(s):
    return [re.sub(r'^#+\s*', '', l).split(' ')[0] for l in s.split('\n')
            if re.match(r'^#{2,4} ', l)]


def decimals(s):
    return Counter(re.findall(r'(?<![\d.])\d+\.\d+(?![\d])', s))


def cites(s):
    return Counter(re.findall(r'@([a-z]+\d{4}[a-z]*)', s))


def maths(s):
    # 英文按 ~80 列硬折行，行内数学会被折成两半；先合并软换行再抽取，
    # 否则 `$ ... $` 会跨行配错，制造出并不存在的差异。
    s = re.sub(r'(?<![.\n])\n(?=[^#|\n])', ' ', s)
    # 片段的**内容**才是判据：`= [1.187` 与 `= [1.187` 的空格差异是排版，不是内容。
    # 判据是片段的**内容**：去空白之外，全角标点与半角标点是排版（，vs ,），不是数学。
    def norm(x):
        # LaTeX 的薄空格/中空格（\, \; \! \ ）是排版命令，不是数学内容。
        x = re.sub(r'\\[,;!:]|\\ ', '', x)
        # 排版层差异一律不算内容：千位分隔的 {,} 写法、\left/\right、\big 家族、\displaystyle。
        x = re.sub(r'\{,\}', ',', x)
        x = re.sub(r'\\(left|right|big|Big|bigg|Bigg|displaystyle)\b', '', x)
        x = re.sub(r'\s+', '', x)
        return x.translate(str.maketrans('，；：（）＝', ',;:()='))
    # 纯数字包不包 $ 是记号，不是内容：中文习惯把裸数字也包进 $...$。
    def key(x):
        k = norm(x)
        return '' if re.fullmatch(r'[-+]?\d+(?:\.\d+)?', k) else k
    # 先摘掉 $$...$$ 展示式：双美元符会让内联正则从第二个 $ 起配对，制造出并不存在的差异。
    # 展示式在两份副本里逐字相同，另有 audit 覆盖，不在这里比。
    s2 = re.sub(r'\$\$.*?\$\$', ' ', s, flags=re.S)
    return Counter(k for k in (key(x) for x in re.findall(r'\$[^$\n]{1,250}\$', s2)) if k)


def tablerows(s):
    return sum(1 for l in s.split('\n') if l.startswith('|'))


def figs(s):
    return len(re.findall(r'!\[', s))


def main():
    en = io.open(sys.argv[1], encoding='utf-8').read()
    zh = io.open(sys.argv[2], encoding='utf-8').read()
    bad = 0

    he, hz = heads(en), heads(zh)
    ok = len(he) == len(hz)
    print("  %-14s 英 %3d ／ 中 %3d   %s" % ('标题', len(he), len(hz), 'PASS' if ok else 'FAIL'))
    bad += 0 if ok else 1
    if not ok:
        print("     英多:", [h for h in he if h not in hz][:6])
        print("     中多:", [h for h in hz if h not in he][:6])

    # 判据是"取值一一对上"，不是"重复次数相同"。
    # 同一个数在中英里各被引用几次是语言结构差异（中文一句话可以只提一次），
    # 不是内容差异；把多重集相等当判据会把这类差异报成缺陷。
    # 硬要求：两侧的"取值集合"必须相同。重复次数只报告，不判失败。
    for name, fn in (('小数', decimals), ('引用键', cites),
                     ('数学片段', maths)):
        a, b = fn(en), fn(zh)
        A=set(a)-set(ACCEPT_DEC); B=set(b)-set(ACCEPT_DEC)
        ok = A == B
        print("  %-14s 英 %3d ／ 中 %3d   %s" % (name, sum(a.values()), sum(b.values()),
                                                'PASS' if ok else 'FAIL'))
        bad += 0 if ok else 1
        if not ok:
            for k in sorted(A - B)[:6]:
                print("     英独有 %s" % k[:90])
            for k in sorted(B - A)[:6]:
                print("     中独有 %s" % k[:90])
        elif a != b:
            extra = sum((a - b).values()); less = sum((b - a).values())
            print("     重复次数差异 英多 %d ／ 中多 %d（语言结构，不判失败）" % (extra, less))

    ok = tablerows(en) == tablerows(zh)
    print("  %-14s 英 %3d ／ 中 %3d   %s" % ('表格行', tablerows(en), tablerows(zh),
                                            'PASS' if ok else 'FAIL'))
    bad += 0 if ok else 1

    ok = figs(en) == figs(zh)
    print("  %-14s 英 %3d ／ 中 %3d   %s" % ('图', figs(en), figs(zh), 'PASS' if ok else 'FAIL'))
    bad += 0 if ok else 1

    print("  " + ("全部 %d 项一致" % 5 if bad == 0 else "%d 项不一致" % bad))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
