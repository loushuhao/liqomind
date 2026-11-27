# -*- coding: utf-8 -*-
"""Collect the six verified BLiMP result files into one table + a consistency check."""
import json, glob, os, sys
rows=[]
for p in sorted(glob.glob(os.path.join(os.environ.get('EXAM_DIR','.'),'blimp_res_*.json'))):
    d=json.load(open(p))
    rows.append({'arm':os.path.basename(p)[len('blimp_res_'):-5],
                 'macro':d['macro_acc'],'md5':d.get('ckpt_md5'),'tau':d.get('tau')})
print('  %-16s %8s  %s' % ('arm','macro','ckpt_md5'))
for r in rows:
    print('  %-16s %8.5f  %s' % (r['arm'], r['macro'], (r['md5'] or '')[:16]))
md5s=[r['md5'] for r in rows]
taus=[r['tau'] for r in rows]
print('\n  臂数 %d' % len(rows))
print('  md5 全部互不相同: %s' % (len(set(md5s))==len(md5s)))
print('  tau 全部互不相同: %s' % (len(set(taus))==len(taus)))
if len(set(taus))!=len(taus):
    print('  ⚠ 有重复 tau，需核查:')
    for r in rows: print('     %s tau=%r' % (r['arm'], r['tau']))
json.dump(rows, open(os.path.join(os.environ.get('EXAM_DIR','.'),'blimp_verified_all.json'),'w'), indent=1)
