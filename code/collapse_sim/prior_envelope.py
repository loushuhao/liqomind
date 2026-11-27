# -*- coding: utf-8 -*-
"""先验强度硬界：expert_mod = softmax(metric_g + 0.1*tanh(info_curvature(h)))

论文 §3.5（主）与 §4.5（理论篇）引用的那个区间 [1.19, 1.77] 就出自这里。

依赖：纯 Python，无需 torch，任何机器可直接跑：
    python3 prior_envelope.py

数据来源：metric_g 的五个值读自 S2_HET_V38 的 ckpt（`metric.metric_g`），
    [0.0889, 0.0852, 0.1130, 0.2584, 0.4545]，在论文 §3.5 里印着。
"""
import itertools
import math

METRIC_G = [0.0889, 0.0852, 0.1130, 0.2584, 0.4545]
COEF = 0.1          # tabby8_het_train.py:291 的硬编码系数


def softmax(v):
    e = [math.exp(x) for x in v]
    z = sum(e)
    return [x / z for x in e]


def main():
    base = softmax(METRIC_G)
    print("  softmax(metric_g) = [%s]" % ", ".join("%.4f" % x for x in base))
    print("  max/min = %.4f" % (max(base) / min(base)))
    print()
    print("  tanh 逐元素作用 ⇒ 每个分量的 logit 偏移独立落在 [-%.1f, +%.1f]" % (COEF, COEF))
    print("  在 2^%d = %d 个角点上枚举 max/min 比：" % (len(METRIC_G), 2 ** len(METRIC_G)))
    ratios = []
    for c in itertools.product((-COEF, COEF), repeat=len(METRIC_G)):
        p = softmax([METRIC_G[i] + c[i] for i in range(len(METRIC_G))])
        ratios.append(max(p) / min(p))
    print("   %d. 最小 %.4f   最大 %.4f" % (len(ratios), min(ratios), max(ratios)))
    print()
    print("  ⇒ 无论 token 与隐藏状态如何，先验强度必在 [%.2f×, %.2f×]" % (min(ratios), max(ratios)))
    print("  ⇒ 存储向量里的 5.3 倍在任何输入下都不可达（softmax 先把它消掉了）")


if __name__ == '__main__':
    main()
