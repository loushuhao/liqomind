#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""★微基准五维标定（照 MICROBENCH_RECORD.md 2026-10-22 配方原样重写）
   D1 matmul TFLOPS = 2·N³/t ｜ D2 elemwise ｜ D3 12xGEMM ｜ D4 softmax ｜ D5 sync100
"""
import torch, time, json, os, sys

def sync(): torch.cuda.synchronize()

def bench(fn, warmup=5, iters=20):
    for _ in range(warmup): fn()
    sync()
    t0 = time.perf_counter()
    for _ in range(iters): fn()
    sync()
    return (time.perf_counter() - t0) / iters

def main():
    dev = 'cuda'
    name = torch.cuda.get_device_name(0)
    cap = torch.cuda.get_device_capability(0)
    print('  GPU: %s  cap=%s' % (name, cap), flush=True)

    # D1 matmul (2048,2048)@(2048,2048)
    N = 2048
    a = torch.randn(N, N, device=dev, dtype=torch.float32)
    b = torch.randn(N, N, device=dev, dtype=torch.float32)
    t1 = bench(lambda: a @ b)
    d1 = 2.0 * N**3 / t1 / 1e12
    print('  D1 matmul  %.2f TFLOPS  (%.3f ms)' % (d1, t1*1e3), flush=True)

    # D2 elemwise (4,4608,768) x*2+x
    x2 = torch.randn(4, 4608, 768, device=dev)
    t2 = bench(lambda: x2 * 2 + x2)
    print('  D2 elemwise %.3f ms' % (t2*1e3), flush=True)

    # D3 12xGEMM: 6×(4,4608,768)@(768,768)，重复 12 次
    xs = torch.randn(4, 4608, 768, device=dev)
    ws = torch.randn(768, 768, device=dev)
    def d3():
        for _ in range(12):
            for _ in range(6):
                xs @ ws
    t3 = bench(d3, warmup=2, iters=5)
    print('  D3 12GEMM  %.3f ms' % (t3*1e3), flush=True)

    # D4 softmax (4,1024,50257) dim=-1
    x4 = torch.randn(4, 1024, 50257, device=dev)
    t4 = bench(lambda: torch.softmax(x4, dim=-1), warmup=2, iters=5)
    print('  D4 softmax %.3f ms' % (t4*1e3), flush=True)
    del x4

    # D5 sync100: 100 次 cuda.synchronize
    t0 = time.perf_counter()
    for _ in range(100): sync()
    t5 = (time.perf_counter() - t0) / 100
    print('  D5 sync100 %.3f ms' % (t5*1e3), flush=True)

    out = {'gpu': name, 'cap': list(cap), 'D1_TFLOPS': round(d1, 2),
           'D2_ms': round(t2*1e3, 3), 'D3_ms': round(t3*1e3, 3),
           'D4_ms': round(t4*1e3, 3), 'D5_ms': round(t5*1e3, 3),
           'torch': torch.__version__, 'cuda': torch.version.cuda}
    print('  JSON ' + json.dumps(out), flush=True)
    with open('data-disk/MICROBENCH_THIS.json', 'w') as f:
        json.dump(out, f, indent=1)

if __name__ == '__main__':
    main()
