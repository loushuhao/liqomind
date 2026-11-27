import torch
ck = torch.load('data-disk/VAULT_V50B/S2_HET_V38/step_final.pt',
                map_location='cpu', weights_only=False, mmap=True)
ms = ck['model_state']
keep = {}
for k, v in ms.items():
    if not k.startswith('blocks.'):
        keep[k] = v.clone()
    else:
        try: idx = int(k.split('.')[1])
        except Exception: continue
        if idx < 8: keep[k] = v.clone()
torch.save(keep, 'data-disk/V50B_ML8.pt')
print("  抽出 %d 张量" % len(keep))
import os; print("  %.1f MB" % (os.path.getsize('data-disk/V50B_ML8.pt')/1048576))
