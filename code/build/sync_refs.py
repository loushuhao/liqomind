#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 .bbl 生成 markdown 的 References 段，保证 md 与 pdf 的参考文献一致。"""
import re, sys, io, os

def bbl_to_md(bbl_path):
    txt = io.open(bbl_path, encoding='utf-8', errors='replace').read()
    items = []
    for m in re.finditer(r'\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}(.*?)(?=\\bibitem|\n\\end\{thebibliography\})', txt, re.S):
        key, body = m.group(1), m.group(2)
        body = re.sub(r'\\newblock\s*', ' ', body)
        body = re.sub(r'\\emph\{([^}]*)\}', r'*\1*', body)
        body = re.sub(r'\\penalty0\s*', '', body)
        body = re.sub(r'\\doi\{([^}]*)\}', r'doi:\1', body)
        body = re.sub(r'\\url\{([^}]*)\}', r'\1', body)
        body = re.sub(r'\\[a-zA-Z]+\{([^}]*)\}', r'\1', body)
        body = re.sub(r'\\[a-zA-Z]+', '', body)
        body = body.replace('~', ' ').replace('{', '').replace('}', '')
        body = re.sub(r'\s+', ' ', body).strip().rstrip('.') + '.'
        body = body.replace('--', '\u2013')
        items.append((key, body))
    return items

def replace_refs(md_path, items):
    s = io.open(md_path, encoding='utf-8').read()
    lines = ['## References', '']
    for i, (k, body) in enumerate(items, 1):
        lines.append('%d. %s <!-- %s -->' % (i, body, k))
        lines.append('')
    block = '\n'.join(lines)
    # 找到 "## References" 到下一个 "## " 之间的内容替换
    m = re.search(r'## References\n(.*?)(?=\n## )', s, re.S)
    if not m:
        print('  ⚠ 未找到 References 段:', md_path); return 0
    s = s[:m.start()] + block + '\n' + s[m.end():]
    io.open(md_path, 'w', encoding='utf-8').write(s)
    return len(items)

if __name__ == '__main__':
    bbl, md = sys.argv[1], sys.argv[2]
    items = bbl_to_md(bbl)
    n = replace_refs(md, items)
    print('  %s: 写入 %d 条参考文献' % (os.path.basename(md), n))
