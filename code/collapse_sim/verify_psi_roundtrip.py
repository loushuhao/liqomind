# -*- coding: utf-8 -*-
"""从 psi 重算 pre-mask 五槽份额，回环论文 §3.6(i-ter) 的 20 个数。

依赖：torch（在数据中心上跑）。
需要的数据：四个 2.49B 臂的 allpoints 存档，DC1 上在
    data-disk/VAULT_RPLUS/<arm>/allpoints.tar.gz
    解包后每个臂有一个 allpoints/step_152000/psi_batch.pt（real/imag 各 (4,4608,5,25)）。

怎么跑：把四个臂解包到任意目录，然后
    python3 verify_psi_roundtrip.py /path/to/R+0 /path/to/R+A /path/to/R+B /path/to/R+C
（不带参数时用本轮修订的默认路径。）

算法（与论文一致）：Born 读出 p_e = sum_r (Re^2 + Im^2)，再对五个专家归一化，
然后对全部 4*4608 个 token 取均值。
"""
import sys

try:
    import torch
except ImportError:
    sys.exit('this script needs torch (run it on the data centre); '
             'sim20_top3_shares.py and prior_envelope.py are the torch-free ones')

DEFAULT = ['/tmp/ap0', '/tmp/ap_RpA', '/tmp/ap_RpB', '/tmp/ap_RpC']

NAMES = ['R+0', 'R+A', 'R+B', 'R+C']
PAPER = {
    'R+0': [0.2222, 0.2096, 0.2138, 0.1864, 0.1680],
    'R+A': [0.2220, 0.2129, 0.2157, 0.1911, 0.1583],
    'R+B': [0.2271, 0.2043, 0.2093, 0.1908, 0.1685],
    'R+C': [0.2289, 0.2038, 0.2168, 0.1902, 0.1603],
}


def recompute(arm_dir):
    p = torch.load('%s/allpoints/step_152000/psi_batch.pt' % arm_dir,
                   map_location='cpu', weights_only=False)
    pp = (p['real'] ** 2 + p['imag'] ** 2).sum(-1)
    pp = pp / pp.sum(-1, keepdim=True)
    return [round(float(v), 4) for v in pp.reshape(-1, 5).mean(0)]


def main(argv):
    dirs = argv[1:] or DEFAULT
    if len(dirs) != 4:
        print('usage: verify_psi_roundtrip.py <R+0 dir> <R+A dir> <R+B dir> <R+C dir>')
        return 2
    print('  §3.6(i-ter) 的 pre-mask 列，从存档重算：')
    ok = True
    for name, d in zip(NAMES, dirs):
        got = recompute(d)
        want = PAPER[name]
        hit = all(abs(g - w) < 6e-5 for g, w in zip(got, want))
        ok &= hit
        print('   %-4s 重算 %s' % (name, got))
        print('        论文 %s   %s' % (want, 'OK' if hit else 'MISMATCH'))
    print()
    print('  => %s' % ('四臂全部逐位一致' if ok else '有不一致'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
