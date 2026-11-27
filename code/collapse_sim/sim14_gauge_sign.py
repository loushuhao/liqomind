# -*- coding: utf-8 -*-
"""模拟 14：规范动能项到底是拉平还是推开—— 用代码原式算。"""
import numpy as np
N=5
def gauge_kin(g, D2):
    # 代码原式：tabby8_het_train.py:339  gauge_kin_term = D2 @ g - D2.sum(dim=1) * g
    return D2 @ g - D2.sum(axis=1) * g

print("== A. 一个两步例子（只有 1、2 号之间有耦合）==")
g = np.array([0.1, 0.5, 0.1, 0.1, 0.2])
D2 = np.zeros((N,N)); D2[1,2]=D2[2,1]=1.0
k = gauge_kin(g, D2)
print("  g       =", g)
print("  gauge   =", np.round(k,4))
print("  ⇒ 低的一边(2号 0.1) 被抬 %+0.4f，高的一边(1号 0.5) 被压 %+0.4f" % (k[2], k[1]))
print("  ⇒ ★ 两项都朝 0.3 靠 ⇒ 拉平")
print()
print("== B. 等价改写（代数恒等）==")
print("  gauge_kin[i] = Σ_j D2[i,j]·(g[j] − g[i])")
k2 = np.array([sum(D2[i,j]*(g[j]-g[i]) for j in range(N)) for i in range(N)])
print("  用这个式子算 =", np.round(k2,4), " 与原式差", np.abs(k-k2).max())
print("  ⇒ 显然：比自己高的人加权多 ⇒ 自己被抬起；比自己低的加权多 ⇒ 自己被压低")
print("  ⇒ ★★★ 这就是朝加权平均靠：拉平")
print()
print("== C. 但权重 D2 越大（算子越不像）⇒ 拉得越狠 ==")
g = np.array([0.1, 0.5, 0.1, 0.1, 0.2])
for w in (0.1, 1.0, 10.0):
    D2 = np.zeros((N,N)); D2[1,2]=D2[2,1]=w
    k = gauge_kin(g, D2)
    print("  D2[1,2]=%-5.1f ⇒ gauge[1]=%+.4f  gauge[2]=%+.4f" % (w, k[1], k[2]))
print("  ⇒ ★ 算子差得越远的两个专家，被拉平得越狠")
print()
print("== D. 所以度量里拉平和推开各是哪些 ==")
print("  拉平：① 引力 (-1.00)  ③ 规范动能（本项）")
print("  推开：② 迹自由 (+0.136)  ④ 希格斯 (+0.993)")
print("  ⇒ ★★★ 度量是一个拉平 vs 推开的拔河；固定点就是两边打平的地方")
