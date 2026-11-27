# -*- coding: utf-8 -*-
"""BLiMP macro-accuracy for the het arms. Minimal-pair log-prob comparison.

Paths are flags as of this release (previously three lines of fixed internal layout):

    python3 blimp.py --ckpt FILE --model-dir DIR --blimp-dir DIR [--out DIR]

The scoring logic below is unchanged; only how the three paths are resolved moved.
"""
import argparse, os, sys, json, glob
import numpy as np, torch, torch.nn.functional as F

_ap = argparse.ArgumentParser()
_ap.add_argument('--ckpt', required=True, help='checkpoint file (.pt)')
_ap.add_argument('--model-dir', default=os.environ.get('MODEL_DIR', ''),
                 help='directory holding the ten SNAP_V7OPT modules')
_ap.add_argument('--blimp-dir', default=os.environ.get('BLIMP_DIR', ''),
                 help="your copy of BLiMP's parquet files")
_ap.add_argument('--out', default=os.environ.get('OUT', '.'))
_args = _ap.parse_args()

D = _args.model_dir or os.environ.get('MODEL_DIR', '')
if not D or not os.path.isdir(D):
    raise SystemExit('  --model-dir is required: point it at code/SNAP_V7OPT')
sys.path.insert(0, D); sys.path.insert(0, os.path.dirname(D))
dev = 'cuda'; CKPT = _args.ckpt
if not os.path.exists(CKPT):
    raise SystemExit('  no such checkpoint: %s' % CKPT)
LOGS = _args.out
_B = _args.blimp_dir or os.environ.get('BLIMP_DIR', '')
TASKS = sorted(glob.glob(os.path.join(_B, '**', '*.parquet'), recursive=True)) if _B else []
if not TASKS:
    raise SystemExit('  --blimp-dir is required and must contain the benchmark\'s parquet files\n'
                     '  (BLiMP is not redistributed with this package)')

def ck_md5(p):
    import hashlib
    h=hashlib.md5()
    with open(p,'rb') as f:
        for b in iter(lambda: f.read(1<<20), b''): h.update(b)
    return h.hexdigest()

def build():
    import re
    ck=torch.load(CKPT, map_location='cpu', weights_only=False)
    sd=ck.get('model_state', ck)
    if LOGS and os.path.exists(LOGS):
        for line in open(LOGS, errors='ignore'):
            if 'CALIBER-ENV' in line or 'CONFIG-ENV' in line:
                for m in re.finditer(r'(TABBY_[A-Z0-9_]+)=([^\s|]+)', line):
                    os.environ[m.group(1)]=m.group(2)
    env=ck.get('tabby_env') or {}
    for k,v in env.items(): os.environ[str(k)]=str(v)
    import mx_build
    pool=os.environ.get('MX_POOL','het5'); arm=os.environ.get('MX_ARM','A2')
    layers=int(os.environ.get('MX_LAYERS','12')); ring=int(os.environ.get('MX_RING','1'))
    mx_build.wire(arm, layers=layers, pool=pool, ring=ring)
    m=mx_build.construct(dim=768, layers=layers, heads=12, vocab=50257, pool=pool)
    r=m.load_state_dict(sd, strict=False)
    if ck.get('tau') is not None:
        try: m.tau=float(ck['tau'])
        except Exception: pass
    print('missing=%d unexpected=%d tau=%s'%(len(r.missing_keys),len(r.unexpected_keys),
          getattr(m,'tau',None)), flush=True)
    return m.to(dev).eval()

@torch.no_grad()
def logp(m, ids):
    x=torch.tensor(ids[:-1], dtype=torch.long, device=dev).unsqueeze(0)
    y=torch.tensor(ids[1:],  dtype=torch.long, device=dev).unsqueeze(0)
    lg=m(x)
    if isinstance(lg,tuple): lg=lg[0]
    return F.cross_entropy(lg.float().reshape(-1,lg.shape[-1]), y.reshape(-1), reduction='sum').item()

def main():
    from transformers import GPT2TokenizerFast
    import pandas as pd
    tok=GPT2TokenizerFast.from_pretrained('gpt2', local_files_only=True)
    m=build()
    per={}
    for p in TASKS:
        name=os.path.basename(os.path.dirname(p))
        try: d=pd.read_parquet(p)
        except Exception: continue
        ok=0; n=0
        for _,row in d.iterrows():
            g=tok(row['sentence_good'])['input_ids'][:1024]
            b=tok(row['sentence_bad'])['input_ids'][:1024]
            if len(g)<2 or len(b)<2: continue
            if logp(m,g) < logp(m,b): ok+=1
            n+=1
        if n: per[name]=ok/n
        print('  %-28s %d pairs  acc=%.4f'%(name,n,ok/max(1,n)), flush=True)
    mac=float(np.mean(list(per.values()))) if per else 0.0
    print('MACRO %.6f  tasks=%d'%(mac,len(per)), flush=True)
    out={'macro_acc':mac,'per_task':per,'ckpt':CKPT,'ckpt_md5':ck_md5(CKPT),
         'tau':getattr(m,'tau',None),'subtasks_used':len(per),'subtasks_total':67}
    tag=os.environ.get('ARM','cur')
    json.dump(out, open(os.path.join(os.environ.get('EXAM_DIR','EXAM'),'blimp_res_%s.json'%tag),'w'), indent=1)
    print('CKPTMD5 %s' % out['ckpt_md5'], flush=True)
main()
