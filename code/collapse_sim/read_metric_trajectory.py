# -*- coding: utf-8 -*-
"""读出 R+B 十五个 checkpoint 的 metric_g，算 softmax 先验与 max/min。

论文 §3.5（主）与 §4.5（理论篇）引用的 "先验 1.40–1.45 且 15 个点里恒等始终最大"
出自这里。

依赖：torch（在这些 checkpoint 所在的数据中心上跑）。
数据：data-disk/VAULT_RPLUS/R+B/ 下的 15 个 step_*.pt。
输出：mg_traj_RpB.json（随包发布的是它的副本，
    results/metric_g_trajectory_RpB.json）。

用法：
    python3 read_metric_trajectory.py
"""
import glob
import json
import math
import os
import re

import torch

D = 'data-disk/VAULT_RPLUS/R+B'
NAMES = ['window', 'retrieval', 'conv', 'GLU', 'identity']


def softmax(v):
    e = [math.exp(x) for x in v]
    z = sum(e)
    return [x / z for x in e]


def main():
    fs = sorted(glob.glob(D + '/*.pt') + glob.glob(D + '/checkpoints/*.pt'),
                key=lambda f: int(re.search(r'step_(\d+)', f).group(1)))
    out = []
    for f in fs:
        ck = torch.load(f, map_location='cpu', weights_only=False, mmap=True)
        g = [round(float(x), 6) for x in ck['model_state']['metric.metric_g']]
        out.append({'step': int(re.search(r'step_(\d+)', f).group(1)), 'metric_g': g})
        del ck
    json.dump(out, open(os.environ.get('MG_OUT','mg_traj_RpB.json'), 'w'), indent=1)
    print("  %d 个点" % len(out))
    for r in out:
        p = softmax(r['metric_g'])
        print("   %7d  %s  max/min %.3f  最大=%s"
              % (r['step'], ["%.3f" % x for x in p],
                 max(p) / min(p), NAMES[p.index(max(p))]))


if __name__ == '__main__':
    main()
