# -*- coding: utf-8 -*-
"""Dense-arm exam on the text rulers. dyn0 only: per §4.7 the dense arm's best-conditioned
reading is dyn0 (it has no prefix branch)."""
import os, sys, re, numpy as np, torch, torch.nn.functional as F
D='data-disk/V8_PKG/code/SNAP_V7OPT'
sys.path.insert(0,D); sys.path.insert(0,'/root')
CKPT=os.environ['CKPT']; CTX=4096; dev='cuda'
ck=torch.load(CKPT, map_location='cpu', weights_only=False)
sd=ck.get('model_state', ck); step=ck.get('step')
dim=int(sd['blocks.0.attn.qkv.weight'].shape[1]) if 'blocks.0.attn.qkv.weight' in sd else 768
blk=[k for k in sd if re.match(r'blocks\.\d+\.', k)]
layers=max(int(re.match(r'blocks\.(\d+)\.',k).group(1)) for k in blk)+1
heads=12
_rope = 'wpe.weight' not in sd
_ffn=0
for k in sd:
    if k.endswith('blocks.0.fc.weight'): _ffn=int(sd[k].shape[0]); break
if _ffn<=0:
    for k in sd:
        if '.fc.weight' in k and sd[k].dim()==2: _ffn=int(sd[k].shape[0]); break
fr=_ffn/float(dim) if _ffn>0 else 4.0
print('geom dim=%d layers=%d heads=%d rope=%s ffn_ratio=%.4f step=%s'%(dim,layers,heads,_rope,fr,step), flush=True)
spec=__import__('importlib').util.spec_from_file_location('g2', D+'/gpt2_matrix.py')
g2=__import__('importlib').util.module_from_spec(spec)
sys.argv=['g2','--steps','1','--data','x','--val','x','--out','/tmp']
try: spec.loader.exec_module(g2)
except SystemExit: pass
M=None
for nm in dir(g2):
    o=getattr(g2,nm)
    if isinstance(o,type) and hasattr(o,'forward') and ('GPT' in nm or 'Matrix' in nm or nm=='G'):
        M=o; print('class %s'%nm, flush=True); break
assert M is not None
m=None
for kw in (dict(dim=dim,layers=layers,heads=heads,vocab=50257,ctx=CTX,ffn_ratio=fr,rope=_rope),
           dict(dim=dim,layers=layers,heads=heads,vocab=50257,ctx=CTX,ffn_ratio=fr),
           dict(dim=dim,layers=layers,heads=heads,vocab=50257,ctx=CTX)):
    try: m=M(**kw); break
    except TypeError: continue
r=m.load_state_dict(sd, strict=False)
m=m.to(dev).eval()
print('missing=%d unexpected=%d'%(len(r.missing_keys),len(r.unexpected_keys)), flush=True)
for nm,rows in (('ptb',26),('wt2',70)):
    a=np.load(os.path.join(os.environ.get('EXAM_DIR','EXAM'), '%s_4096.npy'%nm), mmap_mode='r')[:rows]
    tot=0.0; cnt=0
    with torch.no_grad():
        for i in range(0, rows, 4):
            b=torch.from_numpy(np.asarray(a[i:i+4]).astype(np.int64)).to(dev)
            lg=m(b[:, :-1])
            if isinstance(lg,tuple): lg=lg[0]
            tot+=F.cross_entropy(lg.reshape(-1,lg.shape[-1]).float(), b[:,1:].reshape(-1), reduction='sum').item()
            cnt+=b.shape[0]*(b.shape[1]-1)
    ce=tot/cnt
    print('RESULT %s dyn0 CE=%.6f PPL=%.4f'%(nm,ce,np.exp(ce)), flush=True)
