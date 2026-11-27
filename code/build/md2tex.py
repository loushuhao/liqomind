#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把这两篇论文的 markdown 方言转换成 LaTeX（保留数学、表格、图、列表）。

用途：md 是唯一事实源，tex/pdf 由本脚本生成，避免手改两边不同步。
"""
import re, sys, io, os

SPECIALS = {'%': r'\%', '&': r'\&', '#': r'\#', '^': r'\textasciicircum{}',
            '~': r'\textasciitilde{}'}

def protect_math(text):
    """把 $...$ / $$...$$ 换成占位符，返回 (text, store)"""
    store = []
    def repl(m):
        store.append(m.group(0))
        return f'\x00MATH{len(store)-1}\x00'
    # 先 $$..$$ 再 $..$
    text = re.sub(r'\$\$(.+?)\$\$', repl, text, flags=re.S)
    text = re.sub(r'(?<!\\)\$(.+?)(?<!\\)\$', repl, text, flags=re.S)
    return text, store

def restore_math(text, store):
    def repl(m):
        return store[int(m.group(1))]
    return re.sub(r'\x00MATH(\d+)\x00', repl, text)


UNICODE_MAP = {
    # 希腊字母（正文里出现时需要进数学模式）
    'ρ': r'$\rho$', 'ψ': r'$\psi$', 'Σ': r'$\Sigma$', 'Δ': r'$\Delta$',
    'Φ': r'$\Phi$', 'α': r'$\alpha$', 'β': r'$\beta$', 'γ': r'$\gamma$',
    'δ': r'$\delta$', 'ε': r'$\varepsilon$', 'θ': r'$\theta$', 'κ': r'$\kappa$',
    'λ': r'$\lambda$', 'μ': r'$\mu$', 'ν': r'$\nu$', 'π': r'$\pi$',
    'σ': r'$\sigma$', 'τ': r'$\tau$', 'φ': r'$\varphi$', 'ω': r'$\omega$',
    'Γ': r'$\Gamma$', 'Λ': r'$\Lambda$', 'Ω': r'$\Omega$',
    # 数学关系与运算符
    '→': r'$\to$', '←': r'$\leftarrow$', '↔': r'$\leftrightarrow$',
    '≤': r'$\le$', '≥': r'$\ge$', '≠': r'$\ne$', '≈': r'$\approx$',
    '≡': r'$\equiv$', '∝': r'$\propto$', '∞': r'$\infty$',
    '∈': r'$\in$', '∉': r'$\notin$', '⊂': r'$\subset$', '⊆': r'$\subseteq$',
    '∪': r'$\cup$', '∩': r'$\cap$', '∀': r'$\forall$', '∃': r'$\exists$',
    '∑': r'$\sum$', '∏': r'$\prod$', '√': r'$\surd$', '∂': r'$\partial$',
    '∇': r'$\nabla$', '⊥': r'$\perp$', '∥': r'$\parallel$',
    '×': r'$\times$', '·': r'$\cdot$', '±': r'$\pm$', '∘': r'$\circ$',
    '−': r'$-$', '∼': r'$\sim$', '≪': r'$\ll$', '≫': r'$\gg$',
    # 排版符号（文本模式，pdflatex/xelatex 都有）
    '—': '---', '–': '--', '§': r'\S{}', '†': r'\textdagger{}',
    '‖': r'$\Vert$', 'ℓ': r'$\ell$', '⟨': r'$\langle$', '⟩': r'$\rangle$',
    '′': r"$'$", '″': r"$''$", '…': r'\ldots{}',
    '²': r'$^2$', '³': r'$^3$', '½': r'$1/2$', '¼': r'$1/4$', '¾': r'$3/4$',
    '°': r'$^\circ$', '‰': r'\textperthousand{}', '≥': r'$\ge$',
    '∩': r'$\cap$', '⊤': r'$\top$', '⋆': r'$\star$', '⊗': r'$\otimes$',
    '∎': r'$\blacksquare$', '⇒': r'$\Rightarrow$', '⇐': r'$\Leftarrow$',
    '⇔': r'$\Leftrightarrow$', '⟺': r'$\Longleftrightarrow$', '↦': r'$\mapsto$',
    'η': r'$\eta$', '⁴': r'$^{4}$', '⁵': r'$^{5}$', '₂': r'$_2$', '₁': r'$_1$', '₀': r'$_0$', '₃': r'$_3$', 'ḡ': r'$\bar{g}$', '⁻': r'$^{-}$', '⁺': r'$^{+}$',
    '⊃': r'$\supset$', '⊇': r'$\supseteq$', '⊕': r'$\oplus$', '≈≈': r'$\approx$',
    '⌈': r'$\lceil$', '⌉': r'$\rceil$', '⌊': r'$\lfloor$', '⌋': r'$\rfloor$',

    '\u2009': r'\,', '\u00a0': '~', '\u2011': '-', '\u2212': r'$-$',
}

def unicode_to_latex(s):
    """把 md 里的 Unicode 数学符号换成 LaTeX（须在 esc 之前调用）"""
    for k, v in UNICODE_MAP.items():
        if k in s:
            s = s.replace(k, v)
    return s

def esc(s):
    """转义 LaTeX 特殊字符（数学已被占位保护）"""
    for k, v in SPECIALS.items():
        s = s.replace(k, v)
    s = s.replace('_', r'\_')
    return s

def _join_citation_groups(text):
    """Join a [@k1,...] citation group that was wrapped across lines -- the inline()
    regexes do not cross newlines and would otherwise drop the whole group silently."""
    return re.sub(r'\[@[A-Za-z0-9_\-]+(?:\s*,\s*\n?\s*@[A-Za-z0-9_\-]+)*\]',
                  lambda m: re.sub(r'\s*\n\s*', ' ', m.group(0)), text)

def inline(s):
    """行内格式：引用/code/bold/italic/link；Unicode 符号先转 LaTeX"""
    s = _join_citation_groups(s)
    s = unicode_to_latex(s)
    # 引用：[@k1, @k2] -> \cite{k1,k2}
    def _cite(m):
        keys = re.findall(r'@([A-Za-z0-9_\-]+)', m.group(0))
        return r'\cite{' + ','.join(keys) + '}'
    s = re.sub(r'(?<=\S)\[@[A-Za-z0-9_\-]+(?:\s*,\s*@[A-Za-z0-9_\-]+)*\]',
               lambda m: r' \cite{' + ','.join(re.findall(r'@([A-Za-z0-9_\-]+)', m.group(0))) + '}', s)
    s = re.sub(r'\[@[A-Za-z0-9_\-]+(?:\s*,\s*@[A-Za-z0-9_\-]+)*\]', _cite, s)
    s = re.sub(r'`([^`]+)`', lambda m: r'\texttt{' + m.group(1) + '}', s)
    s = re.sub(r'\*\*(.+?)\*\*', lambda m: r'\textbf{' + m.group(1) + '}', s, flags=re.S)
    # 注意：Python 的 \w 在 Unicode 下包含汉字，所以 (?<![\w*]) 会让 *中文强调* 永不匹配，
    # 星号原样漏进 PDF（第 172 轮实测：`本预算*之后*`、`尺子*低*` 都渲染成字面星号）。
    # 这里把边界限定为 ASCII 词字符，与 Markdown 的语义一致。
    s = re.sub(r'(?<![A-Za-z0-9_*])\*([^*\n]+)\*(?![A-Za-z0-9_*])',
               lambda m: r'\emph{' + m.group(1) + '}', s)
    s = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', lambda m: r'\href{' + m.group(2) + '}{' + m.group(1) + '}', s)
    return s

def split_row(line):
    line = line.strip()
    if line.startswith('|'): line = line[1:]
    if line.endswith('|'): line = line[:-1]
    return [c.strip() for c in line.split('|')]

def is_sep(line):
    return bool(re.match(r'^\s*\|?[\s:|-]+\|[\s:|-]*$', line)) and '-' in line

def convert(md, title=None, author=None, docclass_opts=''):
    lines = md.split('\n')
    out = []
    i = 0
    in_code = False
    code_buf = []
    in_table = False
    tbl = []
    list_stack = []

    def close_lists():
        while list_stack:
            out.append(r'\end{%s}' % list_stack.pop())

    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()

        # 代码块
        if line.startswith('```'):
            if in_code:
                out.append(r'{\small')
                out.append(r'\begin{verbatim}')
                out.extend(code_buf)
                out.append(r'\end{verbatim}')
                out.append(r'}')
                code_buf = []; in_code = False
            else:
                close_lists(); in_code = True
            i += 1; continue
        if in_code:
            code_buf.append(raw); i += 1; continue

        # 表格检测
        if line.strip().startswith('|') and i + 1 < len(lines) and is_sep(lines[i+1]):
            close_lists()
            header = split_row(line)
            i += 2
            body = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                body.append(split_row(lines[i])); i += 1
            ncol = len(header)
            rows_all = [header] + body
            cols = list(zip(*rows_all))
            # 每列的最大内容长度（决定是否过宽）
            maxlen = [max(len(str(c)) for c in col) for col in cols]
            # 保守估算宽度。中日韩字符是全角，约占两个西文字符的宽度，
            # 只按字符个数算会把中文表格低估一半，于是它悄悄溢出页面。
            def _w(t):
                return sum(2 if ord(ch) > 0x2E80 else 1 for ch in str(t))
            maxw = [max(_w(c) for c in col) for col in cols]
            est = sum(maxw) * 5.5 + ncol * 10
            maxlen = maxw
            wide = est > 420 or any(m > 55 for m in maxlen)
            spec = 'l' * ncol
            out.append(r'\begin{center}')
            if wide:
                out.append(r'\resizebox{\textwidth}{!}{%')
                out.append(r'\begin{tabular}{%s}' % spec)
            else:
                out.append(r'\begin{tabular}{%s}' % spec)
            out.append(r'\toprule')
            out.append(' & '.join(inline(esc(c)) for c in header) + r' \\')
            out.append(r'\midrule')
            for r in body:
                r = (r + [''] * ncol)[:ncol]
                out.append(' & '.join(inline(esc(c)) for c in r) + r' \\')
            out.append(r'\bottomrule')
            out.append(r'\end{tabular}')
            if wide:
                out.append(r'}')
            out.append(r'\end{center}')
            continue

        # 标题
        m = re.match(r'^(#{1,4})\s+(.*)$', line)
        if m:
            close_lists()
            lvl = len(m.group(1)); txt = m.group(2).strip()
            txt = re.sub(r'^\d+(\.\d+)*\.?\s*', '', txt)  # 去掉手写编号
            t = inline(esc(txt))
            if lvl == 1:
                out.append(r'\section*{%s}' % t)
            elif lvl == 2:
                out.append(r'\section{%s}' % t)
            elif lvl == 3:
                out.append(r'\subsection{%s}' % t)
            else:
                out.append(r'\subsubsection{%s}' % t)
            i += 1; continue

        # 图
        m = re.match(r'^!\[([^\]]*)\]\(([^)]+)\)\s*$', line)
        if m:
            close_lists()
            cap, path = m.group(1), m.group(2)
            out.append(r'\begin{figure}[htbp]')   # [h] alone is promoted to [ht] and can strand a float
            out.append(r'\centering')
            out.append(r'\includegraphics[width=0.9\linewidth]{%s}' % path)
            out.append(r'\caption{%s}' % inline(esc(cap)))
            out.append(r'\end{figure}')
            i += 1; continue

        # 分隔线
        if re.match(r'^\s*(---|\*\*\*|___)\s*$', line):
            close_lists(); out.append(r'\medskip'); i += 1; continue

        # 引用块
        if line.startswith('>'):
            close_lists()
            buf = []
            while i < len(lines) and (lines[i].startswith('>') or lines[i].strip() == ''):
                if lines[i].startswith('>'):
                    buf.append(lines[i][1:].lstrip())
                i += 1
            txt = ' '.join(buf).strip()
            if txt:
                out.append(r'\begin{quote}\small %s\end{quote}' % inline(esc(txt)))
            continue

        # 列表
        m = re.match(r'^(\s*)([-*+]|\d+\.)\s+(.*)$', line)
        if m:
            indent, marker, content = m.group(1), m.group(2), m.group(3)
            want = 'enumerate' if re.match(r'\d+\.', marker) else 'itemize'
            if not list_stack or list_stack[-1] != want:
                close_lists()
                out.append(r'\begin{%s}' % want); list_stack.append(want)
            # 吸收缩进的续行，直到遇到新列表项/空行/标题
            i += 1
            cont = []
            while i < len(lines):
                nxt = lines[i]
                if not nxt.strip():
                    # 空行后若仍是更深缩进，仍是同一项
                    j = i + 1
                    while j < len(lines) and not lines[j].strip():
                        j += 1
                    if j < len(lines) and re.match(r'^\s{2,}\S', lines[j]) \
                       and not re.match(r'^\s*([-*+]|\d+\.)\s+', lines[j]):
                        i = j
                        continue
                    break
                if re.match(r'^\s*([-*+]|\d+\.)\s+', nxt) or nxt.lstrip().startswith('#') \
                   or nxt.lstrip().startswith('|') or nxt.lstrip().startswith('```'):
                    break
                cont.append(nxt.strip())
                i += 1
            body = content
            if cont:
                body = body + ' ' + ' '.join(cont)
            out.append(r'\item %s' % inline(esc(body)))
            continue

        # 空行
        if not line.strip():
            close_lists(); out.append(''); i += 1; continue

        # 普通段落：把连续的非空、非结构行合成一段再 inline
        #  ★ 关键：Markdown 的 bold / *italic* 可以跨行，逐行 inline 会把它们拆断，
        #    生成物里就会漏出字面 '**'。这里先收集整段再转换。
        close_lists()
        buf = [line]
        i += 1
        while i < len(lines):
            nxt = lines[i]
            if not nxt.strip():
                break
            if re.match(r'^\s*([-*+]|\d+\.)\s+', nxt) or nxt.lstrip().startswith('#') \
               or nxt.lstrip().startswith('|') or nxt.lstrip().startswith('```') \
               or nxt.lstrip().startswith('>') or re.match(r'^!\[', nxt.lstrip()):
                break
            buf.append(nxt.rstrip())
            i += 1
        out.append(inline(esc(' '.join(buf))) + '\n')

    close_lists()
    body = '\n'.join(out)
    body = re.sub(r'\n{3,}', '\n\n', body)

    zh = '--zh' in sys.argv
    if zh:
        # 中文版使用 ctex 的 article 类：它负责字体、断行、标点挤压与首行缩进。
        # 版面参数与英文版一致（A4、同样的页边距、同样的 sections 层级），
        # 这样两版逐节对得上。
        head = r'''\documentclass[UTF8,a4paper,11pt]{ctexart}
\usepackage[margin=1in]{geometry}
\usepackage{amsmath,amssymb}
\usepackage{unicode-math}
%% unicode-math 让数学符号带上 ToUnicode。没有它时 xelatex 用 OT1/cmr 这类 TFM
%% 字体排数学，减号等没有 ToUnicode 映射，从 PDF 抽出的文本会变成控制字符——
%% 肉眼看不见，但复制、检索、屏幕阅读器全都不对。
\newcommand{\textinfinity}{\ensuremath{\infty}}
\usepackage{graphicx}
\usepackage{longtable,array,tabularx}
\usepackage{booktabs}
\usepackage[numbers,sort&compress]{natbib}
\usepackage{hyperref}
%% 2026-11-19：中文标题写入 .aux 的目录行会在 CJK 处被截断（\@writefile 溢出），
%% 导致编译报 "File ended while scanning use of \@writefile" 且文献表不绑定。
%% 关掉书签与目录的 hyperref 增强；正文链接仍保留。
%% hyperref 默认给每个链接画一个 1pt 的彩色边框（引用是绿色、URL 是红色）。
%% 打印出来像给每个引用套了个花框，非常刺眼。hidelinks 关掉边框、也不改文字颜色。
\hypersetup{hidelinks,bookmarks=false,bookmarksopen=false}
\setlength{\emergencystretch}{6em}
\usepackage{xurl}
\usepackage[htt]{hyphenat}   %% 让 \texttt 里的长标识符可以断行，否则溢出右侧
%% 让 XeTeX 按中文断行：汉字之间可以断，长粗体串与长 URL 才不会溢出页面。
\XeTeXlinebreaklocale "zh"
\XeTeXlinebreakskip = 0pt plus 1pt minus 0.1pt
%% 汉字之间允许更多伸缩：长行内含不可断的行内数学时，靠这点余量把行塞进版心。
\xeCJKsetup{CJKglue={\hskip 0pt plus 0.12\baselineskip}}
\newcommand{\todo}[1]{\textbf{[#1]}}
\bibliographystyle{plainnat}
\ctexset{section/format=\Large\bfseries\raggedright,
         subsection/format=\large\bfseries\raggedright,
         subsubsection/format=\normalsize\bfseries\raggedright}
\title{%s}
\author{%s}
\begin{document}
\maketitle
''' % (title or '', author or '')
        # \texttt 里的长标识符（blocks.<i>.router.U.weight 之类）没有任何断开点，
        # 在中文版里会把行推到页外。在标点后插 \allowbreak，只在需要时才断。
        body_zh = re.sub(
            r'\\texttt\{([^{}]*)\}',
            lambda m: r'\texttt{' + re.sub(r'([._/])', r'\1\\allowbreak{}', m.group(1)) + '}',
            body)
        body_zh = re.sub(r'\\allowbreak\{\}\}', '}', body_zh)
        return head + body_zh + '\n\\end{document}\n'

    head = r'''\documentclass{article}
\usepackage[preprint,nonatbib]{neurips_2023}
\usepackage{fontspec}
\usepackage{amsmath,amssymb}
\usepackage{unicode-math}
%% unicode-math 让数学符号带上 ToUnicode。没有它时 xelatex 用 OT1/cmr 这类 TFM
%% 字体排数学，减号等没有 ToUnicode 映射，从 PDF 抽出的文本会变成控制字符——
%% 肉眼看不见，但复制、检索、屏幕阅读器全都不对。
\newcommand{\textinfinity}{\ensuremath{\infty}}
\usepackage{graphicx}
\usepackage{longtable,array,tabularx}
\usepackage{booktabs}
\usepackage[numbers,sort&compress]{natbib}
\usepackage{hyperref}
%% hyperref 默认给每个链接画一个 1pt 的彩色边框（引用是绿色、URL 是红色）。
%% 打印出来像给每个引用套了个花框，非常刺眼。hidelinks 关掉边框、也不改文字颜色。
\hypersetup{hidelinks}
\setlength{\emergencystretch}{2em}
\newcommand{\todo}[1]{\textbf{[#1]}}
\bibliographystyle{plainnat}
\title{%s}
\author{%s}
\begin{document}
\maketitle
''' % (title or '', author or '')
    # The markdown carries a References section, regenerated from refs.bib by sync_refs.py,
    # so a reader who never runs LaTeX still sees the list. We turn *that* list into the
    # bibliography rather than also emitting \bibliography: two sources printed every
    # reference twice, and the markdown form renders as one enumerate per entry, so the
    # second copy came out numbered 1..1..1.
    tail = '\n\\end{document}\n'
    return head + body + tail

def refs_to_bibitems(md):
    """把 markdown 的 References 编号列表转成 LaTeX 的 thebibliography。

    每个条目末尾带一个 `<!-- key -->` 注释，正是 sync_refs.py 从 .bbl 写回时留下的键。
    这样只有一份文献表：GitHub 上读 markdown 看到它，编译 PDF 时 \cite 也绑定到它，
    不会出现两份、也不会出现每条都重新从 1 编号的情况。
    """
    # 中文副本身用 "## 参考文献"；两个标题都要认，否则中文 PDF 会没有参考文献表
    _HDR = '## References' if '## References' in md else ('## 参考文献' if '## 参考文献' in md else None)
    if _HDR is None:
        return md
    head, tail = md.split(_HDR, 1)
    # 附录标题中英文都认，否则中文会把整个附录的编号列表吞进参考文献表
    m = re.search(r'(?m)^## (?:Appendix|附录)', tail)
    refs, rest = (tail[:m.start()], tail[m.start():]) if m else (tail, '')
    items = []
    for line in refs.split('\n'):
        line = line.strip()
        if not re.match(r'^\d+\.\s', line):
            continue
        mm = re.search(r'<!--\s*([A-Za-z0-9_:-]+)\s*-->\s*$', line)
        key = mm.group(1) if mm else 'ref%d' % (len(items) + 1)
        body = re.sub(r'<!--.*?-->', '', line)
        body = re.sub(r'^\d+\.\s+', '', body).strip()
        items.append((key, body))
    if not items:
        return md
    _title = 'References' if _HDR == '## References' else '参考答案'.replace('参考答案', '参考文献')
    out = [r'\section{%s}' % _title, '', r'\begin{thebibliography}{%d}' % len(items)]
    for i, (key, body) in enumerate(items, 1):
        out.append(r'\bibitem[{%d}]{%s} %s' % (i, key, body))
    out.append(r'\end{thebibliography}')
    out.append('')
    return head + '\n'.join(out) + rest


def main():
    src, dst = sys.argv[1], sys.argv[2]
    # 标题以源文件第一行的 H1 为准：命令行给的只是兜底。
    # 之前的写法只认命令行，于是重建时把标题覆盖成了旧名，而源文件里根本查不到标题，
    # 任何门禁也就无从核对。
    _src = io.open(src, encoding='utf-8').read().split('\n')
    _h1 = ''
    for _l in _src:
        if _l.startswith('# '):
            _h1 = _l[2:].strip(); break
        if _l.startswith('## '):
            break
    title = _h1 or (sys.argv[3] if len(sys.argv) > 3 else '')
    author = sys.argv[4] if len(sys.argv) > 4 else 'Shuhao Lou'
    md = io.open(src, encoding='utf-8').read()
    md = refs_to_bibitems(md)
    protected, store = protect_math(md)
    tex = convert(protected, title, author)
    tex = restore_math(tex, store)
    # 数学块与表格里可能残留 Unicode ⇒ 最终全局清扫一遍。
    # 但 verbatim（代码块）必须原样保留：全局清扫会把 `·` 变成 $\cdot$、
    # `ρ` 变成 $\rho$，而 verbatim 里这些会**字面**印进 PDF（第 174 轮实测：
    # 算法 1 的伪码里出现了 `z = W_r $\cdot$ h`）。先摘出，扫完再放回。
    _vb = []
    def _stash_vb(m):
        _vb.append(m.group(0))
        return '\x00VERBATIM%d\x00' % (len(_vb) - 1)
    tex = re.sub(r'\\begin\{verbatim\}.*?\\end\{verbatim\}', _stash_vb, tex, flags=re.S)
    tex = unicode_to_latex(tex)
    tex = re.sub(r'\x00VERBATIM(\d+)\x00', lambda m: _vb[int(m.group(1))], tex)
    # 中文待填标记在英文论文里换成可见的英文占位符
    tex = tex.replace('〔待填〕', r'\todo{TBD}')
    import re as _re
    tex = _re.sub(r'〔待填[^〕]*〕', r'\\todo{TBD}', tex)
    tex = _re.sub(r'〔[^〕]*〕', '', tex)
    io.open(dst, 'w', encoding='utf-8').write(tex)
    print('  -> %s (%d 行)' % (dst, tex.count('\n')))

if __name__ == '__main__':
    main()
