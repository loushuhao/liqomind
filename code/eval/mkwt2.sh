#!/bin/bash
export HF_ENDPOINT=https://hf-mirror.com
export HF_HUB_DISABLE_TELEMETRY=1
cd "${EXAM_DIR:-EXAM}"
${PYTHON:-python3} - <<'PY'
import os
os.environ['HF_ENDPOINT']='https://hf-mirror.com'
from datasets import load_dataset
d = load_dataset('wikitext','wikitext-2-raw-v1',split='test')
t = ''.join(x['text'] for x in d)
open(os.path.join(os.environ.get('EXAM_DIR','EXAM'),'wt2.test.txt'),'w').write(t)
print('WT2CHARS', len(t))
PY
