# -*- coding: utf-8 -*-
"""Academic-grade decontamination: 13-gram, 50-token, sentence-level, on GPU.
Stream: FineWeb BIG (652k? no: 608000 x 4097) = fineweb_4096_2490M.npy, the exact C-arm training stream."""
import numpy as np, torch, json
TRAIN='data-disk/FINE/fineweb_4096_2490M.npy'
BASE=1315423911; STEP=32768; dev='cuda'
RES={}

def roll(t, n):
    B,L=t.shape; m=L-n+1
    h=torch.zeros((B,m), dtype=torch.int64, device=dev)
    for k in range(n):
        h=((h*BASE) + t[:,k:k+m]) & 0x7FFFFFFFFFFFFFFF
    return h

def uniq_h(ids, n):
    a=torch.tensor(ids, dtype=torch.int64, device=dev).unsqueeze(0)
    return torch.unique(roll(a,n).squeeze(0))

def main():
    from transformers import GPT2TokenizerFast
    tok=GPT2TokenizerFast.from_pretrained('gpt2', local_files_only=True)
    exams={'WikiText-2':open(os.path.join(os.environ.get('EXAM_DIR','EXAM'),'wt2.test.txt')).read(),
           'PTB':open(os.path.join(os.environ.get('EXAM_DIR','EXAM'),'ptb.test.txt')).read()}

    E={}
    for nm,txt in exams.items():
        ids=tok(txt)['input_ids']
        E[nm]={'ids':ids,
               'h13':uniq_h(ids,13), 'h50':uniq_h(ids,50), 'txt':txt}
        print('%s tokens %d uniq13 %d uniq50 %d' % (nm,len(ids),E[nm]['h13'].numel(),E[nm]['h50'].numel()), flush=True)

    r13,_=torch.sort(torch.unique(torch.cat([v['h13'] for v in E.values()])))
    r50,_=torch.sort(torch.unique(torch.cat([v['h50'] for v in E.values()])))
    print('ref 13gram %d 50tok %d' % (r13.numel(), r50.numel()), flush=True)

    arr=np.load(TRAIN, mmap_mode='r'); rows=arr.shape[0]
    f13=torch.zeros(0,dtype=torch.int64,device=dev); f50=torch.zeros(0,dtype=torch.int64,device=dev)
    for i in range(0, rows, STEP):
        blk=torch.from_numpy(np.asarray(arr[i:i+STEP]).astype(np.int64)).to(dev)
        h=roll(blk,13).reshape(-1)
        idx=torch.searchsorted(r13,h).clamp(max=r13.numel()-1)
        m=h[r13[idx]==h]
        if m.numel(): f13=torch.cat([f13,m])
        h5=roll(blk,50).reshape(-1)
        i5=torch.searchsorted(r50,h5).clamp(max=r50.numel()-1)
        m5=h5[r50[i5]==h5]
        if m5.numel(): f50=torch.cat([f50,m5])
        if i % 131072 == 0:
            print('  rows %6d/%d  13hit %d  50hit %d' % (i,rows,f13.numel(),f50.numel()), flush=True)
    f13=torch.unique(f13); f50=torch.unique(f50)

    print('\n== RESULTS ==', flush=True)
    for nm,v in E.items():
        a=v['h13']; b=v['h50']
        ha=torch.isin(a,f13).sum().item(); hb=torch.isin(b,f50).sum().item()
        # sentence level: fraction of sentences with >=1 hit 13-gram
        sents=[s for s in v['txt'].replace('\n',' ').split('. ') if len(s.split())>=8]
        nseg=0
        for s in sents:
            sid=tok(s)['input_ids']
            if len(sid)>=13:
                hh=uniq_h(sid,13)
                if torch.isin(hh,f13).any(): nseg+=1
            else:
                nseg+=0
        RES[nm]={'tokens':len(v['ids']),
                 'uniq13':int(a.numel()),'hit13':int(ha),'pct13':100*ha/max(1,a.numel()),
                 'uniq50':int(b.numel()),'hit50':int(hb),'pct50':100*hb/max(1,b.numel()),
                 'sentences':len(sents),'sent_with_hit':nseg,
                 'pct_sent':100*nseg/max(1,len(sents))}
        r=RES[nm]
        print('%-10s 13-gram %4d/%6d = %.4f%%  | 50-token %3d/%5d = %.4f%%  | sentences %d/%d = %.2f%%'
              % (nm, r['hit13'], r['uniq13'], r['pct13'], r['hit50'], r['uniq50'], r['pct50'],
                 r['sent_with_hit'], r['sentences'], r['pct_sent']), flush=True)
    print('\nJSON '+json.dumps(RES), flush=True)
main()
