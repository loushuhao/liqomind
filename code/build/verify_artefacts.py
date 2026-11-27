#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每个该随包发布的文件名，在磁盘上都得真的存在。

起因：附录 A 一度让读者去看 ehe_arm.py、E_GROUP_RESULT.md、V60_FULL_STATUS.md
和 FIVE_SIZE_LAW_EVIDENCE.md，其中第一个在整台机器上都不存在，后三个没随包发布。
审稿人最会抓这一类。这个脚本把它变成机器可查。
"""
import io, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))       # liqomind/
GH   = os.path.abspath(os.path.join(ROOT, '..'))             # gh_release/

# 论文里允许出现、但故意不随包的名字：数据中心的路径、包外的历史文档
ALLOWED = {
    'RELEASE_MANIFEST.md',      # 已复制进两个仓库
    'eval_per_1k.jsonl',        # 数据中心每臂的训练曲线
    'monitor.jsonl',            # 同上
    'cross_T4096.json',         # 同上
    'cross_domain_4000.log',    # 同上
    'events.jsonl',             # 同上
    'run.log', 'train.log',
    'FIVE_SIZE_LAW_EVIDENCE.md',   # 理论篇正文里已注明不在本仓
    'TOKEN_SNAPSHOT_COMPLETE.md',
    'GPT2_SCALE_CE_ANOMALY.md',    # 数据中心 ORDERS/ 下的一份工作记录，论文引用它作证据出处
    'config.txt',                  # 每臂在数据中心的配置记录；论文只说明它存在与位置，不复制
}

# 数据源三档清单里"不随包"的条目，逐条带 md5 或明确去向
DECLARED_OUTSIDE = {
    'fineweb_4096_2490M.npy': '37725bba1d7396b5195fad67ec6bb5b1',
    'train_4096.npy': '4b91a25d66ac7d0aba6306d145704e78',
    'step_152000.pt': 'md5 in RELEASE_ASSETS.md',
    'step_45062.pt': 'md5 in RELEASE_ASSETS.md',
    'caliber.json': 'per arm, on the data centre',
    'config.txt': 'per arm, on the data centre',
    'eval_per_1k.jsonl': 'per arm, on the data centre',
    'monitor.jsonl': 'per arm, on the data centre',
    'cross_T4096.json': 'per arm, on the data centre',
    'psi_batch.pt': 'inside results/routing_tensors/*.tar.gz',
    'weights.pt': 'inside results/routing_tensors/*.tar.gz',
    # 代码版本矩阵里点名的源文件；随包的只有一份（code/SNAP_V7OPT/），
    # 矩阵里的是各臂训练时的历史 md5，不可能逐份随包
    'mx_build.py': 'per-arm historical md5s in the code-version matrix (§3.2)',
    'cascade_memory_fast.py': 'per-arm historical md5s in the code-version matrix (§3.2)',
    'local_softmax.py': 'per-arm historical md5s in the code-version matrix (§3.2)',
    'tabby8_het_train.py': 'ships in code/SNAP_V7OPT/; the matrix quotes per-arm historical md5s',

}


def shipped(base):
    out = set()
    for dp, dn, fn in os.walk(base):
        if '.git' in dp:
            continue
        for f in fn:
            out.add(f)
    return out

def check(paper, base_dir, label):
    t = io.open(paper, encoding='utf-8').read()
    cands = set(re.findall(r'`([A-Za-z0-9_./-]+\.(?:py|md|csv|jsonl|txt|cff|sty|bib))`', t))
    have = shipped(base_dir)
    # 理论篇的 router 与 memory 分支按设计放在姊妹包里（README 已写明）。
    # 两包一起发布时，这些文件名应当在姊妹包中也算「随包」——否则门禁会因为
    # 「按设计放在别处」而报缺，把一个正确安排判成缺陷。
    sibling = os.path.join(os.path.dirname(base_dir.rstrip(os.sep)), 'liqomind')
    if os.path.isdir(sibling):
        for f in ('mem_ts.py', 'qrouter_v35_ext.py', 'tabby8_pool_mx.py'):
            if any(f == x for x in shipped(sibling)):
                have.add(f)
    missing, allowed = [], []
    for c in sorted(cands):
        name = os.path.basename(c)
        if name in have:
            continue
        if name in ALLOWED or name in DECLARED_OUTSIDE:
            allowed.append(name)
        else:
            missing.append(c)
    print("  %-10s 引用 %2d 个文件名；缺 %d 个（另有 %d 个已声明为包外）"
          % (label, len(cands), len(missing), len(set(allowed))))
    for m in missing:
        print("     MISSING:", m)
    return len(missing)

bad = 0
bad += check(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), ROOT, 'liqomind')
bad += check(os.path.join(GH, 'lhe', 'paper', 'THEORY_FINAL.md'),
             os.path.join(GH, 'lhe'), 'lhe')
print()
if bad:
    print("  %d 处引用指向不存在的文件" % bad)
    sys.exit(1)
print("  all cited artefacts resolve")
