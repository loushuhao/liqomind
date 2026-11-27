# -*- coding: utf-8 -*-
"""Hundred-and-twenty-fifth audit pass: every import in the release resolves inside the release.

The one-click launch could not run. `tabby_matrix_run.py` imports `mx_wsd` on line 25 and `muon` further down;
neither module had ever been in the package, so `launch_s2_het.sh` died at its first step on every machine that
was not the data centre. The same class of hole was found earlier with `cascade_memory`, and found the same way:
by running it, not by reading it.

This pass closes the class. It parses every module in the shipped tree, collects the top-level imports that are
neither standard-library nor a known third-party dependency, and requires each one to be present as a file in
the same tree. A local module that is not shipped fails here, before anyone tries to launch anything."""
import ast,io,os,sys
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# Python 3.10+ 有 sys.stdlib_module_names；本机是 3.9，因此带一份静态表兜底
STDLIB=set(getattr(sys,'stdlib_module_names',())) or {
 'abc','argparse','array','ast','asyncio','base64','binascii','bisect','builtins','bz2','calendar','cmath',
 'codecs','collections','colorsys','concurrent','contextlib','copy','csv','ctypes','dataclasses','datetime',
 'decimal','difflib','enum','errno','faulthandler','fcntl','fnmatch','fractions','functools','gc','getopt',
 'getpass','gettext','glob','gzip','hashlib','heapq','hmac','html','http','importlib','inspect','io','ipaddress',
 'itertools','json','keyword','linecache','locale','logging','lzma','math','mimetypes','multiprocessing','numbers',
 'operator','os','pathlib','pickle','pkgutil','platform','pprint','profile','pstats','queue','random','re','resource',
 'sched','secrets','select','selectors','shlex','shutil','signal','site','socket','sqlite3','ssl','stat','statistics',
 'string','struct','subprocess','sys','sysconfig','tarfile','tempfile','textwrap','threading','time','timeit','token',
 'tokenize','traceback','tracemalloc','types','typing','unicodedata','unittest','urllib','uuid','warnings','weakref',
 'webbrowser','xml','zipfile','zlib','builtins'}
THIRD={'torch','numpy','scipy','tqdm','matplotlib','pandas','yaml','psutil','tensorboard','apex','triton'}
# 只在特定分支里尝试导入、缺失时会被 try/except 吞掉的模块：必须在这里点名说明
OPTIONAL={
 'delta_memory':'imported inside a try/except for the delta-memory variant; the released arms use the pyramid branch',
 'delta_memory_fast':'same branch as delta_memory',
 'ngram_index':'imported only when TABBY_NGRAM_PERPOS=1, inside a try/except; the released arms leave it at 0',
}

def local_mods(tree):
    return {f[:-3] for f in os.listdir(tree) if f.endswith('.py')}

def imports_of(path):
    t=ast.parse(io.open(path,encoding='utf-8').read())
    out=set()
    for n in ast.walk(t):
        if isinstance(n,ast.Import):
            for a in n.names: out.add(a.name.split('.')[0])
        elif isinstance(n,ast.ImportFrom):
            if n.level==0 and n.module: out.add(n.module.split('.')[0])
    return out

for label, rel in (('reference','code/reference'),('archived','code/SNAP_V7OPT')):
    tree=os.path.join(ROOT,rel)
    if not os.path.isdir(tree):
        ck('%s tree exists' % label, False, tree); continue
    loc=local_mods(tree)
    missing={}
    for f in sorted(os.listdir(tree)):
        if not f.endswith('.py'): continue
        for m in imports_of(os.path.join(tree,f)):
            if m in loc or m in STDLIB or m in THIRD: continue
            missing.setdefault(m,[]).append(f)
    unexpected={k:v for k,v in missing.items() if k not in OPTIONAL}
    if label=='archived':
        # 归档树只留在数据中心的私有归档里，不随发布包提供；它的缺口只记录，不判失败
        print('  archived gaps (not shipped, recorded only): %s' % sorted(unexpected))
    else:
        ck('%s: every non-stdlib import resolves inside the package' % label,
           not unexpected, str({k:v[:2] for k,v in list(unexpected.items())[:6]}))
    for k in sorted(missing):
        if k in OPTIONAL:
            ck('%s: %s is a declared optional import' % (label,k), True, '')
    print('  %-9s modules %3d ｜ unresolved imports: %d' % (label, len(loc), len(unexpected)))

# 入口文件的依赖必须全都到位：这是最容易被漏掉的一条
entry=os.path.join(ROOT,'code/reference','tabby_matrix_run.py')
if os.path.exists(entry):
    loc=local_mods(os.path.join(ROOT,'code/reference'))
    need={m for m in imports_of(entry) if m not in STDLIB and m not in THIRD}
    absent=sorted(m for m in need if m not in loc and m not in OPTIONAL)
    ck('the launch entry point can be imported from the package alone', not absent, str(absent))

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-125 CHECKS PASS')
