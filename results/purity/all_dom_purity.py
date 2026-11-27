import numpy as np, os
END=50256; SEG=256
paths={
 'c4(V50B)':'data-disk/V50B_DATA/data_c4/train_4096.npy',
 'arxiv':'data-disk/V50_DATA/arxiv_train_4096.npy',
 'code':'data-disk/V50_DATA/code_train_4096.npy',
 'pedia':'data-disk/V50_DATA/pedia_train_4096.npy',
 'C4BIG后段':'data-disk/C4BIG_BIN/train_4096.npy',
}
print("=== 四个域语料的段纯度（滑动窗 200 必须全部 ≥0.65 才满足要求3）===")
print(f"{'语料':>12} | {'单窗均值':>8} | {'rolling min':>11} | {'rolling均值':>10} | {'<0.65占比':>9}")
for nm,p in paths.items():
    if not os.path.exists(p): print(f"{nm:>12} | 缺文件"); continue
    arr=np.load(p, mmap_mode='r')
    lo = 110546 if 'C4BIG' in nm else 0
    n=min(600, arr.shape[0]-lo-1)
    idx=np.linspace(lo, arr.shape[0]-1, n).astype(int)
    pur=[]
    for i in idx:
        x=np.asarray(arr[i])[:4096]
        pure=sum(1 for s in range(0,4096,SEG) if not (x[s:s+SEG]==END).any())
        pur.append(pure/16)
    pur=np.array(pur)
    w=min(200,len(pur))
    roll=np.convolve(pur,np.ones(w)/w,mode='valid')
    print(f"{nm:>12} | {pur.mean():>8.4f} | {roll.min():>11.4f} | {roll.mean():>10.4f} | {(roll<0.65).mean()*100:>8.1f}%")
