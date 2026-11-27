# -*- coding: utf-8 -*-
"""Hundred-and-twenty-eighth audit pass: the release can be started by someone who has never seen it.

Tested the honest way on 2026-11-17: the package was copied to a clean directory on a fresh machine and run
following only `README.md`. It died at line 12 of the launcher (`S2_HET_V38_REPRO: unbound variable`) and the
README told the reader to point `CODE_DIR` at a directory the release no longer ships. Two defects, both fatal,
neither visible from reading the code that wrote them.

This pass holds the fixes in place, and holds the contract a stranger needs:

  * one entry point, documented in the README, that works without being told which variables to set;
  * the arm's environment in one file per arm, which the launcher and the entry point both read --- two sources
    of truth for 60 variables is how a launch silently differs from the paper;
  * a requirements record per arm, so the entry point can refuse on a machine that cannot run it instead of
    failing an hour in;
  * every script passes `bash -n`.

It does not check that a run completes: that needs the hardware, and is recorded in the paper's own cost table."""
import os,re,subprocess
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))
def rd(*p):
    with open(os.path.join(ROOT,*p),encoding='utf-8') as f: return f.read()

RUN=os.path.join(ROOT,'run.sh')
ck('run.sh ships', os.path.exists(RUN))
ck('run.sh is executable', os.access(RUN,os.X_OK) if os.path.exists(RUN) else False)
for f in ('run.sh','launch/launch_s2_het.sh','launch/launch_s1_iso.sh','launch/launch_g1_gpt2.sh'):
    r=subprocess.run(['bash','-n',os.path.join(ROOT,f)],capture_output=True,text=True)
    ck('%s parses' % f, r.returncode==0, r.stderr.strip()[:80])

ARMS=('s2_het','s1_iso','g1_gpt2')
for a in ARMS:
    envp=os.path.join(ROOT,'launch','arms','%s.env' % a)
    metap=os.path.join(ROOT,'launch','arms','%s.meta' % a)
    ck('%s: environment file ships' % a, os.path.exists(envp))
    ck('%s: requirements record ships' % a, os.path.exists(metap))
    if os.path.exists(envp):
        n=len(re.findall(r'(?m)^[A-Z][A-Z0-9_]*=', rd('launch','arms','%s.env' % a)))
        ck('%s: the environment file is not empty' % a, n>=14, '%d vars' % n)
    if os.path.exists(metap):
        m=rd('launch','arms','%s.meta' % a)
        for k in ('name','params','min_vram_gb','ckpt_bytes','steps','batch','seq','hours'):
            ck('%s: the requirements record states %s' % (a,k), re.search(r'(?m)^%s=' % k, m) is not None, '')

# 启动脚本必须 source 那个 env 文件：两处真相就会走样
for a,f in (('s2_het','launch/launch_s2_het.sh'),('s1_iso','launch/launch_s1_iso.sh'),('g1_gpt2','launch/launch_g1_gpt2.sh')):
    ck('%s reads arms/%s.env rather than carrying its own copy' % (f,a), 'arms/%s.env' % a in rd(f), '')
# 曾经致死的未定义变量，现在必须有默认值
for f in ('launch/launch_s2_het.sh','launch/launch_s1_iso.sh','launch/launch_g1_gpt2.sh'):
    s=rd(f)
    ck('%s gives every OUT_DIR subdirectory a default' % f,
       all(':-' in m for m in re.findall(r'\$\{[A-Z0-9_]+_REPRO[^}]*\}', s)) and '_REPRO' in s, '')

# README 必须告诉读者从哪开始，且不得再指向未随包发布的树
R=rd('README.md')
ck('the README documents the one-command entry point', 'bash run.sh' in R, '')
ck('the README does not point CODE_DIR at the unshipped archived tree', 'code/SNAP_V7OPT' not in R, '')
ck('the README says a smoke test is not a result', 'not a result' in R, '')
# 输出默认不得落在代码目录：租来的机器上那通常是小的系统盘，一个 1.75 GB 检查点就写满
RS=rd('run.sh')
ck('run.sh does not default the output into the package directory',
   'runs/$ARM' not in RS or 'pick_out_root' in RS, 'default still points beside the code')
ck('run.sh prefers a data disk for the output', 'pick_out_root' in RS and 'data-disk' in RS, '')
ck('run.sh says which disk it chose', 'output root:' in RS, '')
ck('the README warns that a run writes a large checkpoint', 'checkpoint' in R and 'GB' in R, '')
# 两个只在真机上才会暴露的接线问题
for f in ('launch/launch_s2_het.sh','launch/launch_s1_iso.sh','launch/launch_g1_gpt2.sh'):
    s2=rd(f)
    ck('%s exports MX_DATA_DIR (the runner resolves its shards there)' % f, 'MX_DATA_DIR' in s2, '')
    ck('%s applies a step override after the arm environment is sourced' % f,
       'MX_STEPS_OVERRIDE' in s2, '')
ck('the README records the end-to-end test and its first-step numbers',
   'Verified end to end' in R and 'ce=9.785' in R, '')

# 无残留契约：每种退出方式都必须走同一个清理，且拒绝时不留目录
for needle,why in (('trap cleanup EXIT INT TERM HUP','every exit path runs the cleanup'),
                   ('CREATED_DIRS','the script records what it created'),
                   ('left nothing behind','a failed attempt says so'),
                   ('RESUME','an existing output directory is not overwritten silently'),
                   ('--fresh','the user can clear it deliberately'),
                   ('ALREADY=','a second copy of the run is refused'),
                   ('no process owns it','orphaned GPU memory is named rather than misread as "does not fit"'),
                   ('trainer_pids','the trainer is found by its output directory, not by a process group the platform may not report'),
                   ('still alive after cleanup','a trainer that survives the cleanup is reported, not hidden')):
    ck('run.sh: %s' % why, needle in rd('run.sh'), needle)
ck('run.sh can test its own refusal paths', '--selftest' in rd('run.sh'), '')
ck('a runnable adverse-condition test ships', os.path.exists(os.path.join(ROOT,'launch','adverse_test.sh')), '')
_at=rd('launch','adverse_test.sh') if os.path.exists(os.path.join(ROOT,'launch','adverse_test.sh')) else ''
ck('the adverse test writes a timeline rather than a verdict only', 'timeline' in _at or 'OUT=' in _at, '')
ck('the adverse test can fill the disk under a live run', '--with-disk' in _at, '')
# --resume 不得假装实现：它必须明确拒绝
ck('run.sh refuses --resume instead of pretending', '--resume is not implemented' in rd('run.sh'), '')
ck('the resume gap is registered with a falsifiable test',
   'E13. Resume training' in rd('PLANNED_EXPERIMENTS.md')
   and 'falsifiable' in rd('PLANNED_EXPERIMENTS.md').split('E13. Resume training')[1][:2500].lower(), '')
ck('the dense arm records why its early CE is high',
   '26' in rd('launch','arms','g1_gpt2.meta'), 'expectation missing')
# 96 GB 的稠密臂不在这个发布件的验证范围内：它必须被标成 documented 而不是 verified
_g1=rd('launch','arms','g1_gpt2.meta')
ck('the dense arm is marked documented, not verified', 'status=documented' in _g1, '')
ck('the dense arm says no claim depends on reproducing it',
   'depends on reproducing it' in _g1, '')
ck('run.sh surfaces that status before it looks at the GPU', 'status_note' in rd('run.sh'), '')
ck('the evidence records what this release does not claim',
   'what this release does not claim' in rd('LAUNCH_EVIDENCE.md').lower(), '')

print('  arms: %d ｜ entry point: run.sh ｜ launcher/env pairs checked: %d' % (len(ARMS), len(ARMS)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-128 CHECKS PASS')
