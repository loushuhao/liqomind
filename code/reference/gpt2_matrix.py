"""Dense GPT-2 control arm at matched depth and width. No router, no experts, no memory branch."""
import argparse
import hashlib
import json
import math
import os
import time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

class Attn(nn.Module):

    def __init__(self, dim, heads, rope=False):
        super().__init__()
        self.h = heads
        self.rope = rope
        self.qkv = nn.Linear(dim, 3 * dim, bias=True)
        self.proj = nn.Linear(dim, dim, bias=True)

    def forward(self, x):
        (B, T, D) = x.shape
        (q, k, v) = self.qkv(x).reshape(B, T, 3, self.h, D // self.h).permute(2, 0, 3, 1, 4)
        if self.rope:
            (q, k) = _rope(q, k, T)
        o = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        return self.proj(o.transpose(1, 2).reshape(B, T, D))

def _rope_cache(T, hd, device, dtype, base=10000.0):
    inv = 1.0 / base ** (torch.arange(0, hd, 2, device=device, dtype=torch.float32) / hd)
    t = torch.arange(T, device=device, dtype=torch.float32)
    f = torch.outer(t, inv)
    return (torch.cos(f).to(dtype), torch.sin(f).to(dtype))

def _rope(q, k, T):
    """Rotate q and k in place-of-use.  q,k are (B, H, T, hd).  Split-half (GPT-NeoX) convention."""
    hd = q.shape[-1]
    (cos, sin) = _rope_cache(T, hd, q.device, q.dtype)
    cos = cos.view(1, 1, T, hd // 2)
    sin = sin.view(1, 1, T, hd // 2)

    def rot(t):
        (a, b) = (t[..., :hd // 2], t[..., hd // 2:])
        return torch.cat([a * cos - b * sin, a * sin + b * cos], dim=-1)
    return (rot(q), rot(k))

class Block(nn.Module):

    def __init__(self, dim, heads, ffn_ratio=4.0, rope=False):
        super().__init__()
        self.ln1 = nn.LayerNorm(dim)
        self.attn = Attn(dim, heads, rope=rope)
        self.ln2 = nn.LayerNorm(dim)
        h = int(dim * ffn_ratio)
        self.fc = nn.Linear(dim, h, bias=True)
        self.fcp = nn.Linear(h, dim, bias=True)

    def forward(self, x):
        x = x + self.attn(self.ln1(x))
        return x + self.fcp(F.gelu(self.fc(self.ln2(x))))

class GPT2(nn.Module):

    def __init__(self, vocab=50257, dim=768, layers=12, heads=12, ctx=4096, ffn_ratio=4.0, rope=False, no_pe=False):
        super().__init__()
        self.rope = rope
        self.no_pe = no_pe
        self.wte = nn.Embedding(vocab, dim)
        self.wpe = None if rope or no_pe else nn.Embedding(ctx, dim)
        self.blocks = nn.ModuleList([Block(dim, heads, ffn_ratio, rope=rope) for _ in range(layers)])
        self.ln_f = nn.LayerNorm(dim)
        self.lm_head = nn.Linear(dim, vocab, bias=False)
        self.lm_head.weight = self.wte.weight

    def forward(self, ids):
        T = ids.shape[1]
        if self.rope:
            x = self.wte(ids)
        elif self.no_pe:
            x = self.wte(ids)
        else:
            pos = torch.arange(T, device=ids.device).clamp(max=self.wpe.num_embeddings - 1)
            x = self.wte(ids) + self.wpe(pos)[None]
        for b in self.blocks:
            x = b(x)
        return self.lm_head(self.ln_f(x))

def wsd_lr(step, steps, peak, eta_min, warm_steps, decay_frac):
    """WSD in step space; because steps map linearly to tokens inside one arm, the fractions are
    token fractions too."""
    decay = max(int(round(steps * decay_frac)), 1)
    stable_end = max(steps - decay, warm_steps + 1)
    if step < warm_steps:
        return peak * (step + 1) / warm_steps
    if step < stable_end:
        return peak
    frac = (step - stable_end) / max(decay, 1)
    return eta_min + (peak - eta_min) * 0.5 * (1.0 + math.cos(math.pi * min(frac, 1.0)))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dim', type=int, default=768)
    ap.add_argument('--layers', type=int, default=12)
    ap.add_argument('--heads', type=int, default=12)
    ap.add_argument('--seq', type=int, default=512)
    ap.add_argument('--batch', type=int, default=4)
    ap.add_argument('--steps', type=int, required=True)
    ap.add_argument('--data', required=True)
    ap.add_argument('--val', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--tag', default='G')
    ap.add_argument('--peak', type=float, default=0.0003)
    ap.add_argument('--eta-min', type=float, default=1e-05)
    ap.add_argument('--warm-tokens', type=int, default=1024000)
    ap.add_argument('--decay-frac', type=float, default=0.1)
    ap.add_argument('--wd', type=float, default=0.1)
    ap.add_argument('--clip', type=float, default=1.0)
    ap.add_argument('--seed', type=int, default=42)
    ap.add_argument('--eval-tokens', default='5000000,10000000,20000000,40000000,60000000,82000000')
    ap.add_argument('--log-every', type=int, default=200)
    ap.add_argument('--freeze-wpe', action='store_true')
    ap.add_argument('--rope', action='store_true')
    ap.add_argument('--no-pe', dest='no_pe', action='store_true')
    ap.add_argument('--ffn-h', dest='ffn_h', type=int, default=0, help='FFN width in units of h; overrides ffn_ratio and the --rope default')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    dev = 'cuda'
    torch.manual_seed(a.seed)
    torch.cuda.manual_seed_all(a.seed)
    np.random.seed(a.seed)
    data = np.load(a.data, mmap_mode='r')
    val = np.load(a.val, mmap_mode='r')
    rows = data.shape[0]
    assert rows >= a.steps * a.batch, 'corpus too small: rows(%d) < steps*batch(%d) would repeat the data' % (rows, a.steps * a.batch)
    _posfree = bool(a.rope or a.no_pe)
    if a.ffn_h:
        _ffr = float(a.ffn_h) / a.dim
        _want_h = a.ffn_h
    else:
        _ffr = 3115.0 / a.dim if _posfree else 4.0
        _want_h = int(a.dim * _ffr)
    m = GPT2(vocab=50257, dim=a.dim, layers=a.layers, heads=a.heads, ctx=1024, ffn_ratio=_ffr, rope=a.rope, no_pe=a.no_pe).to(dev)
    _got_h = m.blocks[0].fc.out_features
    if _got_h != _want_h:
        raise SystemExit('[FFN-H] asked for h=%d but Block built h=%d (ffn_ratio=%.8f) -- refusing to train a model whose width is not the one the spec solved' % (_want_h, _got_h, _ffr))
    print('[CONFIG-FFN] h=%d (ffn_ratio=%.8f, dim=%d layers=%d heads=%d)' % (_got_h, _ffr, a.dim, a.layers, a.heads), flush=True)
    if _posfree:
        print('[POSMODE] %s; wpe retired; FFN h = %d (ffn_ratio=%.6f)' % ('ROPE' if a.rope else 'NoPE (no table, no rotary)', int(a.dim * _ffr), _ffr), flush=True)
    if a.freeze_wpe:
        m.wpe.weight.requires_grad_(False)
        n_frozen = m.wpe.weight.numel()
        print('[FREEZE-WPE] frozen %d position-table parameters at their random init (the ONLY difference from the control arm)' % n_frozen, flush=True)
    n_par = sum((p.numel() for p in m.parameters()))
    md5 = lambda p: hashlib.md5(open(p, 'rb').read()).hexdigest()
    warm_steps = max(int(round(a.warm_tokens / (a.batch * a.seq))), 1)
    cfg = dict(model='gpt2-public-config', params=n_par, dim=a.dim, layers=a.layers, heads=a.heads, seq=a.seq, batch=a.batch, steps=a.steps, tokens=a.steps * a.batch * a.seq, schedule='WSD', peak=a.peak, eta_min=a.eta_min, warm_tokens=a.warm_tokens, warm_steps=warm_steps, decay_frac=a.decay_frac, wd=a.wd, clip=a.clip, seed=a.seed, precision='fp32', data=a.data, data_md5=md5(a.data), data_rows=int(rows), val=a.val, val_md5=md5(a.val), val_rows=int(val.shape[0]), tag=a.tag)
    print('[CONFIG-ENV] ' + ' '.join(('%s=%s' % (k, v) for (k, v) in cfg.items() if k != 'data' and k != 'val')), flush=True)
    print('[CONFIG-PATH] data=%s val=%s' % (a.data, a.val), flush=True)
    print('[params] %d (OpenAI gpt2 = 124,439,808, diff %+.4f%%)' % (n_par, 100.0 * (n_par - 124439808) / 124439808), flush=True)
    opt = torch.optim.AdamW(m.parameters(), lr=a.peak, weight_decay=a.wd, betas=(0.9, 0.95))
    ev = [int(x) for x in a.eval_tokens.split(',') if x.strip()]
    ev = sorted(set((e for e in ev if e <= cfg['tokens'])))
    if ev[-1] != cfg['tokens']:
        ev.append(cfg['tokens'])
    eval_path = os.path.join(a.out, 'eval_per_1k.jsonl')
    ev_log = open(eval_path, 'w', encoding='utf-8')
    _tl_path = os.path.join(a.out, 'train_ce_per_step.jsonl')
    _tl = open(_tl_path, 'w', encoding='utf-8')

    def evaluate():
        m.eval()
        (tot, n) = (0.0, 0)
        with torch.no_grad():
            for i in range(0, val.shape[0], 8):
                b = torch.from_numpy(np.asarray(val[i:i + 8]).astype(np.int64)).to(dev)
                lg = m(b[:, :-1])
                tot += F.cross_entropy(lg.reshape(-1, lg.shape[-1]), b[:, 1:].reshape(-1), reduction='sum').item()
                n += b.shape[0] * a.seq
        m.train()
        return tot / n
    (pos, t0) = (0, time.time())
    m.train()
    for step in range(a.steps):
        lr = wsd_lr(step, a.steps, a.peak, a.eta_min, warm_steps, a.decay_frac)
        for pg in opt.param_groups:
            pg['lr'] = lr
        ids = torch.from_numpy(np.asarray(data[pos:pos + a.batch]).astype(np.int64)).to(dev)
        pos += a.batch
        lg = m(ids[:, :-1])
        ce = F.cross_entropy(lg.reshape(-1, lg.shape[-1]), ids[:, 1:].reshape(-1))
        ce.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(), a.clip)
        opt.step()
        opt.zero_grad(set_to_none=True)
        seen = (step + 1) * a.batch * a.seq
        _tl.write(json.dumps({'step': step + 1, 'tokens': seen, 'train_ce': float(ce.detach().item())}) + '\n')
        if (step + 1) % 200 == 0:
            _tl.flush()
        if (step + 1) % a.log_every == 0 or step == a.steps - 1:
            el = time.time() - t0
            print('  step %7d/%d | train_ce=%.4f | lr=%.3e | %d tok/s | seen=%.1fM' % (step + 1, a.steps, float(ce.item()), lr, int(seen / max(el, 1e-09)), seen / 1000000.0), flush=True)
        while ev and seen >= ev[0]:
            tgt = ev.pop(0)
            c = evaluate()
            rec = {'step': step + 1, 'tokens': seen, 'ce': c, 'ppl': math.exp(c)}
            ev_log.write(json.dumps(rec) + '\n')
            ev_log.flush()
            print('    [EVAL] tokens=%.1fM step=%d CE=%.6f PPL=%.3f' % (seen / 1000000.0, step + 1, c, math.exp(c)), flush=True)
    _tl.close()
    print('[TRAINCE] wrote %d lines to %s' % (sum((1 for _ in open(_tl_path))), _tl_path), flush=True)
    ev_log.close()
    ck = os.path.join(a.out, 'step_final.pt')
    torch.save({'model_state': {k: v.cpu() for (k, v) in m.state_dict().items()}, 'step': a.steps, 'config': cfg}, ck)
    print('[DONE] %s  ckpt=%s md5=%s  eval=%s md5=%s' % (a.tag, ck, md5(ck), eval_path, md5(eval_path)), flush=True)
if __name__ == '__main__':
    main()
