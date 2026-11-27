import math
'mem_ts.py —— V9 最终方案（金字塔单路叠加 + 学生）\n\n设计方案（CPU 实测最优）：\n  mem = 金字塔单路（段级外积 + 上卷叠加，零参数）\n      + 学生（gated MLP + N 段偏置）\n\n三层分工（大白话）：\n  ① win  = 窗口内 512 个位置逐位置精确看\n  ② 金字塔 = 把窗口压成结构摘要 ⇒ 单步全局印象（query 无关、可上卷、零参数）\n  ③ 学生 = 按段来看 —— 给每段一套自己的"读法"（段偏置），\n           让同样的窗口在不同段里被读出不同的东西\n\nCPU 实测（Δ vs 无mem）：\n  金字塔单路叠加 + 学生 = -0.7455（最好）\n  学生 + 蒸馏           = -0.7224\n  大 MLP（4倍参数）      = -0.5081（追不上学生 ⇒ 学生不可替代）\n\n关键教训（已否证，不再试）：\n  · 只学蒸馏不学 CE ⇒ -0.05（无效 ⇒ 学生必须受 CE 梯度）\n  · 读出用"下降落到一段" ⇒ 比"层层叠加"差\n  · FiLM 加 bias / 多层 / 层级 / 统计信息 ⇒ 全部无增益\n  · teacher（softmax 或外积）⇒ 蒸馏贡献只 0.005，可省\n\n因果保证：段内因果（位置 i 只看段内 j<=i）+ 位置只取自己段 ⇒ CLEAN\nNC 可配：TABBY_MEM_NC（默认 16）\n'
import os, math
import torch
import torch.nn as nn
import torch.nn.functional as F
EPS = 1e-08
_MEM_INSTANCES = []
_WCNT = [0]
_LOG768 = 6.6437897330712

class Pyramid(nn.Module):

    def __init__(self, dim, heads=6, nc=16, levels=3):
        super().__init__()
        self.dim = int(dim)
        self.h = int(heads)
        self.hd = max(1, self.dim // self.h)
        self.da = self.hd * self.h
        self.nc = int(os.environ.get('TABBY_MEM_NC', str(nc)))
        self.levels = int(os.environ.get('TABBY_MEM_LEVELS', str(levels)))
        self.n_ext = 0

    def forward(self, x, ids=None):
        (B, T, D) = x.shape
        (H, HD, nc) = (self.h, self.hd, self.nc)
        _ext = int(getattr(self, 'n_ext', 0))
        _Twin = T - _ext
        if _ext > 0 and _Twin > 0:
            o_ext = self._seg_sign(x[:, :_ext], 1, _ext)
            o_win = self._seg_sign(x[:, _ext:], nc, None)
            _P2 = int(os.environ.get('TABBY_MEM_P', '8'))
            _ns2 = nc
            for _lv2 in range(1, self.levels):
                _ns2 = max(1, _ns2 // _P2)
                o_win = o_win + self._seg_sign(x[:, _ext:], _ns2, None)
                if _ns2 <= 1:
                    break
            _sig_ext = o_ext.mean(dim=1, keepdim=True)
            o_win = o_win + _sig_ext
            o = torch.cat([o_ext, o_win], dim=1)
        else:
            _P = int(os.environ.get('TABBY_MEM_P', '8'))
            try:
                self._cumG = torch.cumsum(x, dim=1) if os.environ.get('TABBY_CUMMERGE', '0') == '1' else None
            except Exception:
                self._cumG = None
            o = self._seg_sign(x, nc, None)
            _ns = nc
            for _lv in range(1, self.levels):
                _ns = max(1, _ns // _P)
                o = o + self._seg_sign(x, _ns, None)
                if _ns <= 1:
                    break
        return F.normalize(o, dim=-1)

    def _seg_sign(self, x, nseg, seglen=None):
        (B, T, D) = x.shape
        da = self.da
        ch = int(seglen) if seglen else max(1, (T + nseg - 1) // nseg)
        pad = nseg * ch - T
        _cmg = getattr(self, '_cumG', None)
        if os.environ.get('TABBY_CUMMERGE', '0') == '1' and _cmg is not None and (_cmg.shape[1] >= T) and (_cmg.dtype == x.dtype):
            Gt = _cmg[:, :T]
            _si = torch.arange(nseg, device=x.device, dtype=torch.long) * ch
            _off = torch.zeros(nseg, da, device=x.device, dtype=x.dtype)
            for _s in range(1, nseg):
                _p = int(_si[_s]) - 1
                if _p < T:
                    _off[_s] = Gt[:, _p].mean(dim=0)
            _segof = torch.arange(T, device=x.device, dtype=torch.long) // ch
            _cnt = (torch.arange(T, device=x.device, dtype=torch.long) % ch + 1).to(x.dtype)
            sig = (Gt - _off[_segof]) / _cnt.reshape(1, T, 1)
            return sig
        xp = x if pad == 0 else F.pad(x, (0, 0, 0, pad))
        vs = xp.reshape(B, nseg, ch, da)
        cum = torch.cumsum(vs, dim=2)
        if os.environ.get('TABBY_ARANGEDT', '1') == '1':
            _n = torch.arange(1, ch + 1, device=x.device, dtype=x.dtype).reshape(1, 1, ch, 1)
        else:
            _n = torch.arange(1, ch + 1, device=x.device).to(x.dtype).reshape(1, 1, ch, 1)
        sig = cum / _n
        return sig.reshape(B, nseg * ch, da)[:, :T]

class MemTS(nn.Module):

    def __init__(self, dim, heads=6, hidden=1066, nc=16, use_idf=True):
        super().__init__()
        self.dim = int(dim)
        self.pyramid = Pyramid(dim, heads=heads, nc=nc)
        h = int(hidden)
        self.s1 = nn.Linear(dim, h)
        self.sg = nn.Linear(dim, h)
        self.s2 = nn.Linear(h, dim)
        self.nc_seg = int(os.environ.get('TABBY_MEM_NC', str(nc)))
        self.n_ext_seg = int(os.environ.get('TABBY_EXT_SEG', '2'))
        self.seg_bias = nn.Parameter(torch.zeros(self.nc_seg + 1, h))
        self.out_scale = nn.Parameter(torch.tensor(float(dim) ** 0.5))
        global _LOG768
        _LOG768 = max(1e-06, math.log(max(2.0, float(dim))))
        try:
            _R = globals().setdefault('_STU_REGS', [])
            _R.append({'s1': self.s1, 'sg': self.sg, 's2': self.s2})
            if globals().get('_STU_REF', [None])[0] is None:
                globals()['_STU_REF'] = [_R[0]]
        except Exception:
            pass
        self.stu_scale = nn.Parameter(torch.zeros(1))
        self.w_stu = nn.Linear(dim, 1)
        self.skip = nn.Linear(dim, 1)
        if os.environ.get('TABBY_GEN5_FAST', '1') == '1':
            self.wskip = nn.Linear(dim, 2)
        else:
            self.wskip = None
        if os.environ.get('TABBY_STU_ZEROINIT', '1') == '1':
            nn.init.zeros_(self.s2.weight)
            nn.init.zeros_(self.s2.bias)
            self.w_proj = nn.Linear(dim, 1)
            if os.environ.get('TABBY_GEN5', '0') == '1':
                _wb = float(os.environ.get('TABBY_GEN5_BIAS', '1.5'))
                nn.init.zeros_(self.w_proj.weight)
                nn.init.constant_(self.w_proj.bias, _wb)
        nn.init.zeros_(self.skip.weight)
        nn.init.constant_(self.skip.bias, 3.0)
        if getattr(self, 'wskip', None) is not None:
            with torch.no_grad():
                self.wskip.weight.zero_()
                _wb9 = 1.5
                try:
                    if getattr(self, 'w_proj', None) is not None:
                        _wb9 = float(self.w_proj.bias.detach().reshape(-1)[0])
                    else:
                        _wb9 = float(os.environ.get('TABBY_GEN5_WBIAS', '1.5'))
                except Exception:
                    pass
                self.wskip.bias.copy_(torch.tensor([_wb9, 3.0], dtype=self.wskip.bias.dtype, device=self.wskip.bias.device))
        _MEM_INSTANCES.append(self)

    def forward(self, x, ids=None, token_ids=None, **kw):
        _ids = ids if ids is not None else token_ids
        _T_orig = x.shape[1]
        _ext = 0
        try:
            import local_softmax as _LS10
            _bx = _LS10.__dict__.get('_DYN_BUFX9', {})
            _ri = _LS10.__dict__.get('_ROW_IDX', None)
            if _bx and _ri is not None and (len(_ri) == x.shape[0]):
                _tal = []
                _ok = True
                for _b in range(x.shape[0]):
                    _t = _bx.get(int(_ri[_b]) - 1, None)
                    if _t is None:
                        _ok = False
                        break
                    _tal.append(_t)
                if _ok:
                    _xe = torch.cat(_tal, dim=0).to(x.dtype)
                    x = torch.cat([_xe, x], dim=1)
                    _ext = _xe.shape[1]
        except Exception:
            _ext = 0
        _ids2 = None
        if _ids is not None and _ext > 0:
            _pad_ids = torch.zeros(x.shape[0], _ext, dtype=_ids.dtype, device=_ids.device)
            _ids2 = torch.cat([_pad_ids, _ids], dim=1)
        else:
            _ids2 = _ids
        self.pyramid.n_ext = _ext
        (B_, T_, D_) = x.shape
        with torch.no_grad():
            p_out = self.pyramid(x, ids=_ids2)
        p_out = p_out.detach()
        _Twin = T_ - _ext
        _chw = max(1, _Twin // self.nc_seg)
        if _ext > 0:
            _seg_ext = torch.zeros(_ext, dtype=torch.long, device=x.device)
            _seg_win = 1 + (torch.arange(_Twin, device=x.device, dtype=torch.long) // _chw).clamp(max=self.nc_seg - 1)
            _seg = torch.cat([_seg_ext, _seg_win], dim=0)
        else:
            _seg = (torch.arange(T_, device=x.device, dtype=torch.long) // _chw).clamp(max=self.nc_seg - 1) + 1
        _seg = _seg.clamp(max=self.seg_bias.shape[0] - 1)
        _b = self.seg_bias[_seg].unsqueeze(0)
        if _ext > 0:
            _bext = self.seg_bias[0].reshape(1, 1, -1)
            _mask_ext = torch.zeros(1, T_, 1, device=x.device, dtype=x.dtype)
            _mask_ext[:, :_ext, :] = 1.0
            _b = _b + _bext * (1.0 - _mask_ext)
        _x_stu = x if _ext == 0 else x[:, _ext:, :]
        _b_stu = _b if _ext == 0 else _b[:, _ext:, :]
        _so = globals().get('_STU_OUT', None)
        _use_so = _so is not None and isinstance(_so, tuple) and (len(_so) >= 1) and (_so[0].shape[1] == _x_stu.shape[1])
        if _use_so:
            s_raw_win = self.s2(_so[0] * (1.0 + _b_stu))
            globals()['_STU_OUT'] = None
        else:
            s_raw_win = self.s2(F.gelu(self.s1(_x_stu)) * torch.sigmoid(self.sg(_x_stu)) * (1.0 + _b_stu))
        _sm = os.environ.get('TABBY_SCALE_MODE', 'both_unit')
        if _sm == 't_unit':
            s_out_win = s_raw_win
        elif _sm == 'n_free':
            _cap = float(os.environ.get('TABBY_STU_VOL_MAX', '0'))
            _vpen = None
            _vlam = float(os.environ.get('TABBY_STU_VOL_LAM', '0'))
            if _vlam > 0.0:
                _bar = float(os.environ.get('TABBY_STU_VOL_BAR', '1.3'))
                _s_cur = self.stu_scale.reshape(())
                _s_bar = torch.log(torch.as_tensor(_bar, dtype=_s_cur.dtype, device=_s_cur.device))
                _excess = torch.clamp(_s_cur - _s_bar, min=0.0)
                _vpen = _vlam * _excess * _excess
                globals()['_STUVOL_PEN'] = _vpen
            if _cap > 0.0:
                _sv = torch.exp(self.stu_scale).clamp(max=_cap)
            else:
                _sv = torch.exp(self.stu_scale)
            if str(os.environ.get('TABBY_SCALE_MODE', '')) == 'raw':
                s_out_win = s_raw_win
            else:
                s_out_win = F.normalize(s_raw_win, dim=-1) * _sv
        else:
            s_out_win = F.normalize(s_raw_win, dim=-1)
        if os.environ.get('TABBY_STU_AUTOSCALE', '0') == '1':
            try:
                _braw = self.w_proj(x)
                _b = _braw - _braw.mean()
                globals()['_AUTOSC'] = (float(_b.std()), float(_b.abs().max()))
                s_out_win = F.normalize(s_raw_win, dim=-1) * torch.exp(_b)
            except Exception as _ase:
                print('[AUTOSCALE] 失败回退: %r' % (_ase,), flush=True)
        if _ext > 0:
            s_out = torch.cat([torch.zeros(x.shape[0], _ext, s_out_win.shape[-1], device=x.device, dtype=s_out_win.dtype), s_out_win], dim=1)
        else:
            s_out = s_out_win
        if os.environ.get('TABBY_MEM_NO_STU', '0') == '1':
            m = p_out
        else:
            if os.environ.get('TABBY_WSTU_SIGMOID', '0') == '1':
                _w = torch.sigmoid(self.w_stu(x))
            else:
                _w = torch.exp(self.w_stu(x).clamp(-3.0, 3.0))
            _sk5_g = None
            if os.environ.get('TABBY_WSTU_OFF', '0') == '1':
                if os.environ.get('TABBY_GEN5', '0') == '1' and hasattr(self, 'w_proj'):
                    if os.environ.get('TABBY_GEN5_FAST', '1') == '1':
                        _lg5 = p_out
                        _pr5 = torch.softmax(_lg5, dim=-1)
                        _H5 = torch.logsumexp(_lg5, dim=-1, keepdim=True) - (_pr5 * _lg5).sum(-1, keepdim=True)
                        _H5 = (_H5 / _LOG768).clamp(0.0, 1.0)
                        if getattr(self, 'wskip', None) is not None:
                            _ws2 = self.wskip(x)
                            _wv5 = torch.sigmoid(_ws2[..., 0:1])
                            _sk5_g = torch.sigmoid(_ws2[..., 1:2])
                        else:
                            _wv5 = torch.sigmoid(self.w_proj(x))
                            _sk5_g = torch.sigmoid(self.skip(x))
                        if os.environ.get('TABBY_ALGFUSE', '1') == '1':
                            _gate5 = _wv5 * (1.0 + _H5)
                            try:
                                if str(os.environ.get('TABBY_GATE5LOG', '0')) == '1':
                                    globals().setdefault('_G5N', [0])[0] += 1
                                    if globals()['_G5N'][0] % 100 == 1:
                                        _g = _gate5.detach().float()
                                        _wv = _wv5.detach().float()
                                        _hv = _H5.detach().float()
                                        _av = torch.exp(self.stu_scale.detach()).float() if hasattr(self, 'stu_scale') else torch.ones(1)
                                        print('[GATE5] w.mean=%.4f H.mean=%.4f gate=%.4f  exp(a)=%.4f  有效强度=%.4f' % (float(_wv.mean()), float(_hv.mean()), float(_g.mean()), float(_av), float(_g.mean()) * float(_av)), flush=True)
                            except Exception:
                                pass
                            m = torch.addcmul(p_out, _gate5, s_out)
                            try:
                                if str(os.environ.get('TABBY_GATE5LOG', '0')) == '1':
                                    globals().setdefault('_BRN', {})
                                    globals()['_BRN']['A_addcmul'] = globals()['_BRN'].get('A_addcmul', 0) + 1
                                    if globals()['_BRN']['A_addcmul'] == 1:
                                        print('[BRANCH] A_addcmul（GEN5+ALGFUSE，有 w·(1+H)）', flush=True)
                            except Exception:
                                pass
                        else:
                            m = p_out + _wv5 * (1.0 + _H5) * s_out
                            try:
                                if str(os.environ.get('TABBY_GATE5LOG', '0')) == '1':
                                    globals().setdefault('_BRN', {})
                                    globals()['_BRN']['B_gen5'] = globals()['_BRN'].get('B_gen5', 0) + 1
                                    if globals()['_BRN']['B_gen5'] == 1:
                                        print('[BRANCH] B_gen5（有 w·(1+H)）', flush=True)
                            except Exception:
                                pass
                    else:
                        _lg5 = p_out.float()
                        _pr5 = torch.softmax(_lg5, dim=-1)
                        _H5 = -(_pr5 * torch.log(_pr5.clamp(min=1e-08))).sum(-1, keepdim=True)
                        _H5 = (_H5 / max(1e-06, math.log(max(2.0, float(_lg5.shape[-1]))))).clamp(0.0, 1.0)
                        _wv5 = torch.sigmoid(self.w_proj(x))
                        _sk5_g = torch.sigmoid(self.skip(x))
                        m = p_out + _wv5 * (1.0 + _H5) * s_out
                else:
                    m = p_out + s_out
                    try:
                        if str(os.environ.get('TABBY_GATE5LOG', '0')) == '1':
                            globals().setdefault('_BRN', {})
                            globals()['_BRN']['D_nogate'] = globals()['_BRN'].get('D_nogate', 0) + 1
                            if globals()['_BRN']['D_nogate'] == 1:
                                print('[BRANCH] D_nogate（无 w、无 (1+H)学生全量）', flush=True)
                    except Exception:
                        pass
            else:
                m = p_out + _w * s_out
                try:
                    if str(os.environ.get('TABBY_GATE5LOG', '0')) == '1':
                        globals().setdefault('_BRN', {})
                        globals()['_BRN']['E_wstu'] = globals()['_BRN'].get('E_wstu', 0) + 1
                        if globals()['_BRN']['E_wstu'] == 1:
                            print('[BRANCH] E_wstu（用 w_stu 门）', flush=True)
                except Exception:
                    pass
        if os.environ.get('TABBY_ALGFUSE', '1') == '1':
            _sk_final = _sk5_g if _sk5_g is not None else torch.sigmoid(self.skip(x))
            m = m * (self.out_scale * _sk_final)
        else:
            m = m * self.out_scale
            if _sk5_g is not None:
                m = m * _sk5_g
            else:
                m = m * torch.sigmoid(self.skip(x))
        if m.shape[1] > _T_orig:
            m = m[:, -_T_orig:, :]
        _WCNT[0] += 1
        if _WCNT[0] % 2400 == 0:
            print('[MEM-V10] ext=%d p_norm=%.3f s_norm=%.3f b_norm=%.4f nseg=%d' % (_ext, float(p_out.norm(dim=-1).mean()), float(s_out.norm(dim=-1).mean()), float(self.seg_bias.norm()), self.seg_bias.shape[0]), flush=True)
        return m

class ZeroMem(nn.Module):

    def __init__(self, dim):
        super().__init__()
        self.dim = int(dim)

    def forward(self, x, **kw):
        return torch.zeros_like(x)

def collect_distill_loss():
    return None

def reset_distill():
    pass
