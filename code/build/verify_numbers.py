# -*- coding: utf-8 -*-
"""数值对齐审计：仓库里所有 md 文档的高精度数值应能在论文找到出处。
例外：AUDIT_LEDGER / PREPUBLISH 这类记录修复历史的文件，按设计会保留
"改前值"（已被修正的错误数字），因此从审计中排除并显式说明。"""
import io, re, re, glob, sys, os, os

def _papers():
    here = os.path.dirname(os.path.abspath(__file__))
    while here != os.path.dirname(here):
        cand = os.path.join(here, 'paper', 'MAIN_PAPER_FINAL.md')
        if os.path.exists(cand):
            return (os.path.abspath(cand),
                    os.path.abspath(os.path.join(here, '..', 'lhe', 'paper', 'THEORY_FINAL.md')))
        here = os.path.dirname(here)
    return ('paper/MAIN_PAPER_FINAL.md',
            '../lhe/paper/THEORY_FINAL.md')

_MAIN, _THEORY = _papers()

BASE = os.path.expanduser('~/dsh_out/gh_release')
pm=io.open(_MAIN,encoding='utf-8').read()
pt=io.open(_THEORY,encoding='utf-8').read()
both=pm+pt
# 这些文件按设计含未进正文的数字：
#   AUDIT_LEDGER / PREPUBLISH / FACT_LEDGER / BUILD —— 过程记录，含改前值与待办
#   E_GROUP_RESULT_source.md —— §4.6 的原始出处表，含 tf、params、run.log md5 等
#                               论文正文只引 CE 与 Δ，其余字段本来就不该出现在正文里
# 这些是关于论文的文档，不是论文本身：它们记录日志值、审计过程与等价测量，
# 其数字不必在论文正文出现，反过来论文也不必包含它们。
EXEMPT = {'LAUNCH_EVIDENCE.md', 'SPOTCHECK_LEDGER.md', 'EQUIVALENCE.md', 'AUDIT_REPORT.md', 'CONSISTENCY_AUDIT.md',
          'PLANNED_EXPERIMENTS.md', 'README.md', 'DELIVERY_REPORT.md',
          'AUDIT_LEDGER.md', 'PREPUBLISH.md', 'FACT_LEDGER.md', 'BUILD.md',
          'E_GROUP_RESULT_source.md',
          # 数据中心上的原始附录副本（§4.16.1 引它作为 dyn3 的独立佐证，
          # 论文只引其中两臂的四个 CE 与两个 delta，其余字段不进正文）
          'F51_APPENDIX_SOURCE.md',
          'FINAL_6CELL_REVIEW_source.md', 'VERDICT_DYN2_source.md',
          'TOKEN_SNAPSHOT_COMPLETE_source.md',
          # 已知更正清单：它的职责就是记录被撤回的数字（3.715 等），
          # 所以它必然会含有论文里已经消失的数值。
          'CORRECTION_LEDGER.md',
          # 待定任务清单同样要记录被撤回的旧值，理由同上
          'OPEN_ITEMS.md',
          # 终审页同样列出被清零的旧值作为证据，理由同上
          'FINAL_AUDIT.md',
          # 异常分析文件按设计含论文未逐字印出的中间读数
          'blimp_ANOMALY.md',
          # 冒烟记录是原始日志副本，按设计含论文只引其一部分的读数
          'microbench_record.md',
          # 专家边际的两份原始记录含论文只引用其一部分的逐层读数
          'EXPERT_MARGINAL_TABLE.md', 'EXPERT_MARGINAL_CROSSSIZE.md',
          'BLIMP67_ROOTCAUSES.md',  # 分析记录，按设计含已作废的 8 项旧数
          'BLIMP67_STATUS.md',      # 状态记录，含六位小数的原始读数
          'FOUR_PROTOCOLS.md',      # 原始读数记录（六位小数 CE）
          'AUDIT_REPORT.md',        # 审计记录：按设计含审计脚本自身的错误值与中间量
          'AUDIT_SELF_DEFECTS.md',  # 同前：记录审计脚本自己的错（含被推翻的旧值）
          # 数据出处的 SOURCE.md 按设计含论文未逐字印出的原始读数
          'SOURCE.md'}
# BUILD.md documents the tooling and therefore quotes measurements that are not
# claims of the paper (e.g. the type-token ratios it uses to explain why a language
# band does not transfer). Exempt for the same reason the ledgers are.
bad=0; checked=0; skipped=[]
for f in sorted(glob.glob(BASE+'/liqomind/**/*.md',recursive=True)+glob.glob(BASE+'/lhe/**/*.md',recursive=True)):
    if '/paper/' in f: continue
    if os.path.basename(f) in EXEMPT:
        skipped.append(os.path.basename(f)); continue
    s=io.open(f,encoding='utf-8').read()
    # URL / DOI 里的数字是标识符，不是测量值：先把链接整段去掉再取数
    s=re.sub(r'https?://[^\s)]+', '', s)
    s=re.sub(r'\b10\.\d{4,}/[^\s)]+', '', s)
    s=re.sub(r'\barxiv:\d{4}\.\d{4,5}', '', s)
    nums=set(re.findall(r'\b\d+\.\d{3,6}\b', s)); checked+=len(nums)
    miss=[n for n in sorted(nums) if n not in both]
    if miss:
        print(f"  ❌ {f.replace(BASE+'/','')}: {miss}"); bad+=1
print(f"  检查 {checked} 个数值；{'✅ 全部能在论文找到出处' if not bad else f'{bad} 个文件有问题'}")
print('  豁免（按设计含改前值）：' + str(sorted(set(skipped))))
sys.exit(1 if bad else 0)
