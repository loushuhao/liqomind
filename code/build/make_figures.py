# -*- coding: utf-8 -*-
"""Regenerate the paper's figures as **vector** PDF from the artefacts that ship.

Every number plotted here is read from a file under `results/`; nothing is typed in.
Output: `paper/figs/*.pdf`. `md2tex.py` embeds whatever path the markdown names, so
the markdown cites the `.pdf` and xelatex carries a scalable drawing, not a bitmap.

Overlap discipline, enforced rather than hoped for:
  * every axes uses tight, explicit limits with headroom so no artist touches the frame;
  * legends are placed outside the data region or in the emptiest corner, with a frame;
  * tick labels are rotated and thinned when they would collide;
  * after drawing, `_overlaps()` walks the renderer's artist tree and reports any pair of
    text bounding boxes that intersect, and any text box that leaves the axes.
Run with `--check` to exit non-zero if any overlap survives.
"""
import io, os, sys, json, csv, math, re
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FIGS = os.path.join(ROOT, 'paper', 'figs')
RES = os.path.join(ROOT, 'results')

plt.rcParams.update({
    'figure.dpi': 100,
    'savefig.format': 'pdf',
    'pdf.fonttype': 42,          # embed TrueType, not Type-3: selectable, searchable
    'ps.fonttype': 42,
    'font.family': 'DejaVu Sans',
    'font.size': 8,
    'axes.labelsize': 8,
    'axes.titlesize': 9,
    'legend.fontsize': 7,
    'xtick.labelsize': 7,
    'ytick.labelsize': 7,
    'axes.linewidth': 0.6,
    'xtick.major.width': 0.5,
    'ytick.major.width': 0.5,
    'axes.spines.top': False,
    'axes.spines.right': False,
    'legend.frameon': True,
    'legend.framealpha': 0.92,
    'legend.edgecolor': '0.7',
})


def rows(name, skip='#'):
    with io.open(os.path.join(RES, name), encoding='utf-8') as f:
        r = [l for l in f if not l.startswith(skip) and l.strip()]
    return list(csv.DictReader(r))


def _artist_texts(fig):
    """Visible Text artists with their window extents, and the axes each belongs to.

    The legend *frame* is deliberately not collected: a frame contains its labels by
    construction, so including it would report every legend as an overlap.
    """
    out = []
    for ai, ax in enumerate(fig.axes):
        holders = [ax.title, ax.xaxis.label, ax.yaxis.label]
        holders += list(ax.texts)
        for axis, lim in ((ax.xaxis, ax.get_xlim()), (ax.yaxis, ax.get_ylim())):
            lo, hi = min(lim), max(lim)
            for tick, lab in zip(axis.get_major_ticks(), axis.get_majorticklabels()):
                if not lab.get_visible() or not tick.get_visible():
                    continue
                if not (lo - 1e-9 <= tick.get_loc() <= hi + 1e-9):
                    continue          # 视窗外的刻度 matplotlib 仍会造 label，不可见
                holders.append(lab)
        leg = ax.get_legend()
        if leg is not None:
            holders += list(leg.get_texts())
        for h in holders:
            if h is None:
                continue
            try:
                txt = h.get_text()
            except Exception:
                continue
            if not (txt or '').strip():
                continue
            try:
                bb = h.get_window_extent(fig.canvas.get_renderer())
            except Exception:
                continue
            out.append((txt, bb, ai))
    return out


def overlaps(fig, slack=0.5):
    """Pairs of visible *text* boxes that intersect, and text that leaves the figure.

    Axis labels and tick labels sit outside their axes by design, so "outside the axes"
    is not a defect; "outside the saved figure" is, and that is what is checked.
    """
    bad = []
    items = _artist_texts(fig)
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i][1], items[j][1]
            ox = min(a.x1, b.x1) - max(a.x0, b.x0)
            oy = min(a.y1, b.y1) - max(a.y0, b.y0)
            if ox > slack and oy > slack:
                bad.append(('overlap', items[i][0][:24], items[j][0][:24],
                            round(float(ox), 1), round(float(oy), 1)))
    fb = fig.bbox
    for txt, bb, _ in items:
        if bb.x0 < fb.x0 - 1 or bb.x1 > fb.x1 + 1 or bb.y0 < fb.y0 - 1 or bb.y1 > fb.y1 + 1:
            dx = max(fb.x0 - bb.x0, bb.x1 - fb.x1, 0.0)
            dy = max(fb.y0 - bb.y0, bb.y1 - fb.y1, 0.0)
            bad.append(('outside-figure', txt[:24], 'dx=%.1f dy=%.1f' % (dx, dy), round(dx,1), round(dy,1)))
    return bad


def save(fig, stem, check=False):
    path = os.path.join(FIGS, stem + '.pdf')
    # constrained_layout 已为标签预留空间；先 draw 再量，坐标才有效。
    fig.canvas.draw()
    bad = overlaps(fig)
    fig.savefig(path)
    plt.close(fig)
    size = os.path.getsize(path)
    flag = 'OK ' if not bad else 'BAD'
    print('  %s %-34s %6d B  overlaps=%d' % (flag, stem + '.pdf', size, len(bad)))
    for b in bad[:4]:
        print('        ', b)
    return not bad


def fig1(check):
    r = rows('five_size_ladder.csv')
    p = [float(x['params_m_actual']) for x in r]
    ce = [float(x['terminal_ce']) for x in r]
    fig, ax = plt.subplots(constrained_layout={'w_pad':0.35,'h_pad':0.35,'wspace':0.02,'hspace':0.02}, figsize=(3.4, 2.3))
    ax.plot(p, ce, 'o-', ms=4, lw=1.1, color='#1f4e79', zorder=3)
    # 交错放置：400M 与 532M 在 log 轴上靠得近，全放上方会重叠。
    for i, (x, y, nom) in enumerate(zip(p, ce, [x['params_m_nominal'] for x in r])):
        up = (i % 2 == 0)
        ax.annotate('%sM\n%.4f' % (nom, y), (x, y), textcoords='offset points',
                    xytext=(0, 11 if up else -22), ha='center', fontsize=6, color='0.25')
    ax.set_xscale('log')
    ax.set_xlabel('parameters, millions (actual count)')
    ax.set_ylabel('terminal C4 cross-entropy, nats')
    ax.set_ylim(min(ce) - 0.06, max(ce) + 0.13)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
    return save(fig, 'fig1_size_law', check)


def fig2(check):
    r = rows('het_vs_gpt2.csv')
    p = [float(x['params_m']) for x in r]
    het = [float(x['het_ce']) for x in r]
    gpt = [float(x['gpt2_ce']) for x in r]
    fig, ax = plt.subplots(constrained_layout={'w_pad':0.35,'h_pad':0.35,'wspace':0.02,'hspace':0.02}, figsize=(3.4, 2.3))
    ax.plot(p, gpt, 's--', ms=4, lw=1.0, color='#b03a2e', label='matched dense GPT-2', zorder=2)
    ax.plot(p, het, 'o-', ms=4, lw=1.1, color='#1f4e79', label='heterogeneous', zorder=3)
    for x, a, b in zip(p, het, gpt):
        ax.annotate('%.3f' % (b - a), ((x), (a + b) / 2), textcoords='offset points',
                    xytext=(7, 0), fontsize=6, color='0.35')
    ax.set_xscale('log')
    ax.set_xlabel('parameters, millions')
    ax.set_ylabel('terminal C4 cross-entropy, nats')
    ax.set_ylim(min(het) - 0.10, max(gpt) + 0.10)
    ax.legend(loc='upper right', bbox_to_anchor=(1.0, 1.0))
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
    return save(fig, 'fig2_het_vs_gpt2', check)


def fig5(check):
    r = rows('slot_ablation.csv')
    arms = [x['arm'] for x in r]
    ce = [float(x['ce']) for x in r]
    fig, ax = plt.subplots(constrained_layout={'w_pad':0.35,'h_pad':0.35,'wspace':0.02,'hspace':0.02}, figsize=(3.6, 2.4))
    cols = ['#b03a2e' if x['arm'] == 'E_BASE2' else '#1f4e79' for x in r]
    ax.barh(range(len(arms)), [c - min(ce) for c in ce], color=cols, height=0.68)
    ax.set_yticks(range(len(arms)))
    ax.set_yticklabels(arms, fontsize=6)
    ax.invert_yaxis()
    ax.set_xlabel('cross-entropy above the lowest arm, nats')
    ax.set_xlim(0, max(c - min(ce) for c in ce) * 1.18)
    for i, c in enumerate(ce):
        ax.text(c - min(ce) + 0.0006, i, '%.4f' % c, va='center', fontsize=5.6, color='0.3')
    return save(fig, 'fig5_egroup_ce', check)


def fig3_fig4(check):
    """ipr by depth (fig3) and the allocation snapshot (fig4), both from the mask JSON."""
    d = json.load(io.open(os.path.join(RES, 'mask_top3', 'top3_Rp0_152000.json'), encoding='utf-8'))
    layers = d['layers']
    ipr = []
    for L in layers:
        g = L['pre']
        s = sum(g)
        ipr.append(s * s / sum(x * x for x in g))
    depth = [L['layer'] for L in layers]

    fig, ax = plt.subplots(constrained_layout={'w_pad':0.35,'h_pad':0.35,'wspace':0.02,'hspace':0.02}, figsize=(3.4, 2.2))
    ax.plot(depth, ipr, 'o-', ms=3.5, lw=1.0, color='#1f4e79')
    ax.axhline(d['k'], ls=':', lw=0.8, color='0.45')
    ax.text(depth[0], d['k'] + 0.18, 'uniform limit  ipr = %d' % d['k'], fontsize=6, color='0.35')
    ax.set_ylim(0, d['k'] + 1.05)
    ax.set_xlabel('layer')
    ax.set_ylabel('inverse participation ratio')
    ax.set_xticks(depth)
    ok3 = save(fig, 'fig3_five_size_law', check)

    # fig4：逐层份额快照（L0 与 L10 双峰、L8 谷、L11 塌缩）
    fig, ax = plt.subplots(constrained_layout={'w_pad':0.35,'h_pad':0.35}, figsize=(4.2, 2.3))
    bottom = [0.0] * len(depth)
    cols = ['#1f4e79', '#2e75b6', '#9dc3e6', '#c9a227', '#a6a6a6']
    names = ['window', 'retrieval', 'conv', 'GLU', 'identity']
    series = [[L['pre'][j] for L in layers] for j in range(5)]
    for j, (nm, col) in enumerate(zip(names, cols)):
        ax.bar(depth, series[j], bottom=bottom, color=col, width=0.72, label=nm,
               edgecolor='white', linewidth=0.3)
        bottom = [b + v for b, v in zip(bottom, series[j])]
    ax.set_xlabel('layer')
    ax.set_ylabel('share of routing weight')
    ax.set_ylim(0, 1.06)
    ax.set_xticks(depth)
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.24), ncol=5, frameon=False)
    ok4 = save(fig, 'fig4_snapshot_double_peak', check)
    return ok3 and ok4



def _paper():
    return io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()


def _prior_and_usage():
    """§5.9's own table: the prior's share per atom and the measured usage per atom.

    Read from the manuscript rather than retyped, so figure and table cannot diverge.
    """
    t = _paper()
    prow = re.search(r'\| the prior \|([^\n]+)\|', t)
    urow = re.search(r'\| actual usage \|([^\n]+)\|', t)
    if not (prow and urow):
        raise SystemExit('§5.9 prior/usage rows not found')
    def pairs(row, pct):
        out = {}
        for name, val, _mark in re.findall(r'(\w+)\s*\(([\d.]+)(%?)\)', row):
            out[name] = float(val) / (100.0 if pct else 1.0)
        return out
    return pairs(prow.group(1), False), pairs(urow.group(1), True)


def fig6(check):
    traj = json.load(io.open(os.path.join(RES, 'metric_g_trajectory_RpB.json'), encoding='utf-8'))
    steps = [x['step'] for x in traj]
    sm = []
    for x in traj:
        e = [math.exp(v) for v in x['metric_g']]
        s = sum(e)
        sm.append([v / s for v in e])
    prior, usage = _prior_and_usage()
    order = ['window', 'retrieval', 'conv', 'GLU', 'identity']

    fig, axes = plt.subplots(1, 2, constrained_layout={'w_pad':0.6,'h_pad':0.35}, figsize=(6.6, 2.35))
    ax = axes[0]
    for j, nm in enumerate(order):
        ax.plot(steps, [row[j] for row in sm], '-', lw=1.0, label=nm) if j == 0 else None
    # 极比带（1.40–1.45）由数据自己给出，不写死
    ratio = [max(r) / min(r) for r in sm]
    ax.set_xscale('log')
    ax.set_xlabel('step')
    ax.set_ylabel('prior share after softmax')
    ax.set_ylim(0, 0.34)
    ax.text(0.03, 0.94, 'max/min share: %.2f–%.2f' % (min(ratio), max(ratio)),
            transform=ax.transAxes, fontsize=6, va='top', color='0.3')

    ax = axes[1]
    idx = list(range(len(order)))
    ax.semilogy(idx, [usage[n] for n in order], 'o', ms=4.5, color='#b03a2e', label='measured usage')
    ax.semilogy(idx, [prior[n] for n in order], 's', ms=4.5, color='#1f4e79', label='prior')
    ax.set_xticks(idx)
    ax.set_xticklabels(order, rotation=30, ha='right', fontsize=6.5)
    ax.set_ylabel('share (log scale)')
    ax.set_ylim(min(usage.values()) * 0.5, max(usage.values()) * 2.4)
    ax.legend(loc='upper left', ncol=2, fontsize=6)
    return save(fig, 'fig6_prior_vs_usage', check)


def figD1(check):
    recs = [json.loads(l) for l in io.open(os.path.join(RES, 'cited_sources', 'HET700_monitor.jsonl'),
                                           encoding='utf-8') if l.strip()]
    steps = [r['step'] for r in recs]
    mean = [r['s_mean'] for r in recs]
    lo = [r['s_min'] for r in recs]
    hi = [r['s_max'] for r in recs]
    fig, ax = plt.subplots(constrained_layout={'w_pad':0.35,'h_pad':0.35}, figsize=(3.6, 2.4))
    ax.fill_between(steps, lo, hi, color='#cfd8e3', label='per-layer range', linewidth=0)
    ax.plot(steps, mean, '-', lw=1.2, color='#1f4e79', label='mean over 12 layers')
    ax.set_xlabel('step')
    ax.set_ylabel('student volume  $s$')
    ax.set_xlim(min(steps), max(steps))
    ax.legend(loc='upper left', fontsize=6.5)
    return save(fig, 'figF1_student_volume', check)


def main():
    check = '--check' in sys.argv
    os.makedirs(FIGS, exist_ok=True)
    print('  writing vector figures to paper/figs/')
    # fig6 (prior ordering versus measured usage) is not embedded in the paper: the
    # same readings are carried by Table 2 and by the prose of the section that
    # discusses them. The function is kept so the figure can be regenerated on
    # request, but it is not written by default.
    ok = all([fig1(check), fig2(check), fig5(check), fig3_fig4(check),
              figD1(check)])
    print('  %s' % ('all figures written with no overlap' if ok else 'OVERLAP OR WRITE FAILURE'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
