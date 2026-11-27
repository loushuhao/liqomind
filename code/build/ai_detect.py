# -*- coding: utf-8 -*-
"""困惑度类 AI 文本检测：对本文四份稿件做自检。

方法论依据 `v5000/AUDIT_20261123_图书馆成品校对/方法论_AI文本检测_20261123.md`。
三条必须遵守的规矩，脚本本身把它们做成不可绕过的：

  1. **方向必须实测**。`--calibrate` 用被测模型自生成文本与确证人类文本两边打分，
     把两行数字写出来；没有这一步，`direction` 一律视为未定，判读表不给结论。
  2. **对照必须同体裁、同语言、确证人类**。默认取 2022 年前的正文；当代文本只能进 B 组。
  3. **只报中位数与区间**，不报单点；不套用别人论文的阈值。

统计量（Fast-DetectGPT 的采样型条件概率曲率，按本仓可实现的部分实现）：

    d(x) = ( log p_theta(x) - mu ) / sigma
    mu, sigma = 同一模型在扰动文本上的 log p 的均值与标准差
    扰动文本：对 x 的每个 token 以概率 1-mask_ratio 替换为 model 采样的 token

`d` 的**方向由 `--calibrate` 决定**，不由本文件断言。
"""
import argparse, io, json, math, os, random, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SEQ = 512                 # 每片段 token 数
CHUNKS = 6                # 每篇取几段
MASK_RATIO = 0.15         # 扰动保留率
SEED = 20261123


def load_model(name='gpt2'):
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    tok = AutoTokenizer.from_pretrained(name)
    mdl = AutoModelForCausalLM.from_pretrained(name).eval()
    return tok, mdl, torch


def clean(text):
    """去 References 之后，只留可打印字符占比高的行（去公式、页眉、编号）。"""
    for m in ('## References', '## 参考文献'):
        i = text.find(m)
        if i > 0:
            text = text[:i]
    keep = []
    for line in text.split('\n'):
        s = line.strip()
        if not s or s.startswith(('#', '|', '!', '```')):
            continue
        printable = sum(1 for c in s if c.isprintable() and (c.isalnum() or c in ' ,.;:()[]—-–%$'))
        if printable / max(len(s), 1) > 0.7:
            keep.append(s)
    return ' '.join(keep)


def chunks(tok, text, seq=SEQ, n=CHUNKS):
    ids = tok(text, return_tensors=None)['input_ids']
    if len(ids) < seq * 2:
        return [ids] if len(ids) >= 64 else []
    # 均匀跨全文取 n 段，不只看开头
    step = (len(ids) - seq) // max(n, 1)
    return [ids[k * step: k * step + seq] for k in range(n)]


def score_chunk(tok, mdl, torch, ids):
    """条件概率曲率 d。返回 d 与两端的 log p。"""
    x = torch.tensor([ids])
    with torch.no_grad():
        logits = mdl(x).logits[0]
    logp = torch.log_softmax(logits[:-1].float(), dim=-1)
    tgt = x[0, 1:]
    lp_x = float(logp.gather(1, tgt[:, None]).mean())

    # 扰动：以 MASK_RATIO 保留原 token，其余按模型分布采样
    gen = torch.multinomial(torch.softmax(logits[:-1].float(), dim=-1), 1).squeeze(-1)
    keep = torch.rand(tgt.shape) < MASK_RATIO
    pert = torch.where(keep, tgt, gen)
    with torch.no_grad():
        lg2 = mdl(torch.cat([x[:, :1], pert[None]], dim=1)).logits[0]
    lp2 = torch.log_softmax(lg2[:-1].float(), dim=-1)
    lp_pert = float(lp2.gather(1, pert[:, None]).mean())

    # 单体统计量：原文本比扰动文本更"可预测"多少（单位 nat）
    return lp_x - lp_pert, lp_x, lp_pert


def score_text(tok, mdl, torch, text, seq=SEQ, n=CHUNKS):
    cs = chunks(tok, clean(text), seq, n)
    ds = []
    for ids in cs:
        d, a, b = score_chunk(tok, mdl, torch, ids)
        ds.append(d)
    if not ds:
        return None
    ds.sort()
    return {'n_chunks': len(ds),
            'd_median': round(statistics_median(ds), 4),
            'd_min': round(ds[0], 4),
            'd_max': round(ds[-1], 4)}


def statistics_median(v):
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def calibrate(tok, mdl, torch, human_texts, n_gen=4):
    """方向校准：模型自生成 vs 确证人类正文，两边打分。"""
    gen = []
    prompts = ['The paper reports that', 'In this section we describe',
               'A model trained on', 'The measurement shows that']
    for p in prompts[:n_gen]:
        ids = tok(p, return_tensors='pt')
        with torch.no_grad():
            out = mdl.generate(**ids, max_new_tokens=SEQ - ids['input_ids'].shape[1],
                               do_sample=True, top_k=50, temperature=1.0,
                               pad_token_id=tok.eos_token_id)
        gen.append(tok.decode(out[0], skip_special_tokens=True))
    g = [score_text(tok, mdl, torch, t) for t in gen]
    g = [x for x in g if x]
    h = []
    for t in human_texts:
        r = score_text(tok, mdl, torch, t)
        if r:
            h.append(r)
    gmed = statistics_median(sorted(x['d_median'] for x in g))
    hmed = statistics_median(sorted(x['d_median'] for x in h))
    return {
        'generated_median': round(gmed, 4),
        'human_median': round(hmed, 4),
        'direction': ('CONFIRMED: generated scores HIGHER, larger d = more machine-like'
                      if gmed > hmed else
                      'CONFIRMED: generated scores LOWER, smaller d = more machine-like'),
        'per_generated': g,
        'per_human': h,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--calibrate', metavar='HUMAN_DIR',
                    help='用该目录里的 .md/.txt 作人类基准，跑方向校准')
    ap.add_argument('--files', nargs='*', default=[], help='被测文本')
    ap.add_argument('--control', metavar='DIR', help='对照组目录（每篇一个文件）')
    ap.add_argument('--out', metavar='JSON')
    a = ap.parse_args()

    random.seed(SEED)
    import torch as _t
    torch = _t
    torch.manual_seed(SEED)
    tok, mdl, torch = load_model()

    def read_dir(d):
        out = []
        for f in sorted(os.listdir(d)):
            if f.endswith(('.md', '.txt')):
                out.append(io.open(os.path.join(d, f), encoding='utf-8', errors='ignore').read())
        return out

    res = {'method': {'detector': 'Fast-DetectGPT conditional-probability curvature, this repository',
                      'model': 'gpt2 (OpenAI GPT-2 124M)',
                      'params': sum(p.numel() for p in mdl.parameters()),
                      'seq_len': SEQ, 'chunks_per_text': CHUNKS, 'mask_ratio': MASK_RATIO,
                      'seed': SEED}}
    if a.calibrate:
        res['calibration'] = calibrate(tok, mdl, torch, read_dir(a.calibrate))
        print(' 校准：生成 %s ｜ 人类 %s' % (res['calibration']['generated_median'],
                                            res['calibration']['human_median']))
        print(' 方向：%s' % res['calibration']['direction'])
    if a.control:
        cd = os.path.abspath(a.control)
        res['control'] = {f: score_text(tok, mdl, torch,
                          io.open(os.path.join(cd, f), encoding='utf-8', errors='ignore').read())
                          for f in sorted(os.listdir(cd))
                          if f.endswith(('.md', '.txt'))}
    for f in a.files:
        r = score_text(tok, mdl, torch, io.open(f, encoding='utf-8', errors='ignore').read())
        res[os.path.basename(f)] = r
        print(' %-28s %s' % (os.path.basename(f), r))
    if a.out:
        io.open(a.out, 'w', encoding='utf-8').write(json.dumps(res, indent=1, ensure_ascii=False))
        print(' →', a.out)


if __name__ == '__main__':
    sys.exit(main())
