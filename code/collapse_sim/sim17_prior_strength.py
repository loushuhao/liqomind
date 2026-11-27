# -*- coding: utf-8 -*-
"""模拟 17：metric_g 的五个数经过 softmax 后，真实先验有多强？倾向哪个专家？"""
import math
D={
 'S1_ISO_V42  (同构)': [0.0514,0.4378,0.0491,0.2317,0.2300],
 'S2_HET_V38  (异构)': [0.0889,0.0852,0.1130,0.2584,0.4545],
 'S3_HET_V39b (异构)': [0.0969,0.0920,0.1180,0.2246,0.4685],
 'B1_ISO_s43  (同构)': [0.0645,0.4608,0.0626,0.2119,0.2001],
 'B2_ISO_s44  (同构)': [0.0299,0.2785,0.0293,0.3355,0.3269],
 'B7_ISO_CODE (同构)': [0.0307,0.2927,0.0282,0.2843,0.3640],
 'B8_HET_code (异构)': [0.0707,0.0691,0.1170,0.4096,0.3336],
}
ROLE=['0窗口','1检索','2卷积','3GLU','4恒等']
def sm(v):
    e=[math.exp(x) for x in v]; s=sum(e); return [x/s for x in e]
print("  %-20s %-44s %-6s %-6s" % ("arm","softmax(metric_g) = 真实先验","max/min","max槽"))
print("  "+"-"*86)
for k,v in D.items():
    p=sm(v)
    print("  %-20s %-44s %-6.2f %-6d" % (k, '['+', '.join('%.3f'%x for x in p)+']', max(p)/min(p), p.index(max(p))))
print()
print("  ★★★ 关键：原始 metric_g 的最大/最小 = 5.1 倍，但经过 softmax 后：")
p=sm(D['S2_HET_V38  (异构)'])
print("     softmax 后的先验 =", [round(x,3) for x in p])
print("     最大/最小 = %.2f 倍（不是 5 倍）" % (max(p)/min(p)))
print("     相对均匀(0.2)：最大槽 %.3f = %.2f 倍，最小槽 %.3f = %.2f 倍" % (max(p), max(p)/0.2, min(p), min(p)/0.2))
print()
print("  ★★★ 倾向哪个专家：")
for k,v in D.items():
    p=sm(v); i=p.index(max(p))
    print("     %-20s ⇒ 最大是%s %.3f" % (k, ROLE[i], p[i]))
