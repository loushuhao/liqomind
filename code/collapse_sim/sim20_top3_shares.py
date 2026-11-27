# -*- coding: utf-8 -*-
"""模拟 20：top3 掩码之后各槽的真实份额 —— 直接读存档权重，不再靠日志推算。

数据：DC1 data-disk/VAULT_RPLUS/<arm>/allpoints.tar.gz
      内 allpoints/step_152000/weights.pt，shape (4, 4608, 5)
      非零槽数恰为 3 ⇒ 这是 top3 掩码 + 重归一之后的最终权重
"""
# 本机无 torch：数据在 DC1 上读出后，这里只做统计。
# 读出方式见文件末尾的"复现命令"。
import glob, os

PRIOR = [0.1771, 0.1764, 0.1814, 0.2098, 0.2553]
NAMES = ['window', 'retrieval', 'conv', 'GLU', 'identity']


# ================= 实算结果（来自 DC1 的四臂存档） =================
ROWS = {
 'R+0': ([0.1909,0.2005,0.2035,0.2152,0.1899], [54.9,71.3,70.1,54.3,49.4], 3.0000),
 'R+A': ([0.1953,0.1922,0.2064,0.2122,0.1939], [54.6,66.0,71.9,53.4,54.1], 3.0000),
 'R+B': ([0.1935,0.1983,0.1994,0.2172,0.1915], [56.2,75.5,69.7,49.0,49.5], 3.0000),
 'R+C': ([0.1932,0.1967,0.2050,0.2117,0.1935], [54.0,75.3,67.2,48.2,55.3], 3.0000),
}

def main():
    print("== A. 掩码之后各槽的均值权重 ==")
    print("  %-5s %s" % ("arm", "  ".join("%-7s" % n for n in NAMES)))
    for name,(m,fr,k) in ROWS.items():
        print("  %-5s %s" % (name, "  ".join("%-7.4f" % v for v in m)))
    print("  prior %s   <- softmax(metric_g), S2 124M" % "  ".join("%-7.4f" % v for v in PRIOR))
    print()
    print("== B. 被选中的 token 比例 (%) ==")
    for name,(m,fr,k) in ROWS.items():
        print("  %-5s %s" % (name, "  ".join("%-7.1f" % v for v in fr)))
    print()
    print("== C. 名次 ==")
    print("  prior  :", [NAMES[i] for i in sorted(range(5), key=lambda i:-PRIOR[i])])
    for name,(m,fr,k) in ROWS.items():
        print("  %-6s :" % name, [NAMES[i] for i in sorted(range(5), key=lambda i:-m[i])])
    print()
    print("== D. 比值 ==")
    print("  prior max/min = %.2f" % (max(PRIOR)/min(PRIOR)))
    for name,(m,fr,k) in ROWS.items():
        print("  %-5s landed max/min = %.3f ; non-zero slots per token = %.4f"
              % (name, max(m)/min(m), k))
    print()
    print("== E. 每 arm 里恒等槽(槽4)的名次 ==")
    for name,(m,fr,k) in ROWS.items():
        rank = sorted(range(5), key=lambda i:-m[i]).index(4)+1
        print("  %-5s 槽4 均值 %.4f  第 %d 名（1=最高）" % (name, m[4], rank))

# 复现命令（在 DC1 上）：
#   tar xzf VAULT_RPLUS/<arm>/allpoints.tar.gz -C /tmp/<d>
#   python -c "import torch;w=torch.load('.../weights.pt',map_location='cpu',weights_only=False).float();
#              x=w.reshape(-1,5);print([float(x[:,i].mean()) for i in range(5)]);
#              print([100*float((x[:,i]>0).float().mean()) for i in range(5)])"

if __name__ == '__main__':
    main()
