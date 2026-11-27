"""The warmup-stable-decay learning-rate schedule."""
import math

def wsd_lr(step, steps, peak, eta_min, warm_steps, decay_frac):
    """WSD in step space; because steps map linearly to tokens inside one arm, the fractions are
    token fractions too.

    VERBATIM COPY of gpt2_matrix.wsd_lr (md5 of that file is recorded with the arms).  Do not
    "improve" this function: it is the control's definition, and the whole point is identity.
    """
    decay = max(int(round(steps * decay_frac)), 1)
    stable_end = max(steps - decay, warm_steps + 1)
    if step < warm_steps:
        return peak * (step + 1) / warm_steps
    if step < stable_end:
        return peak
    frac = (step - stable_end) / max(decay, 1)
    return eta_min + (peak - eta_min) * 0.5 * (1.0 + math.cos(math.pi * min(frac, 1.0)))
MATRIX_STEPS = {512: 40032, 1024: 20016, 2048: 10008, 4096: 5004}
WARM_TOKENS = 1024000
BATCH = 4
PEAK = 0.0003
ETA_MIN = 1e-05
DECAY_FRAC = 0.1

def warm_steps_for(seq, batch=BATCH, warm_tokens=WARM_TOKENS):
    """Warmup is declared in TOKENS, so it is the same amount of data at every T even though the
    step count differs.  1,024,000 tokens = 500 steps at T=512 but 125 steps at T=4096."""
    return max(int(round(warm_tokens / (batch * seq))), 1)

def lr_at(step, seq):
    return wsd_lr(step, MATRIX_STEPS[seq], PEAK, ETA_MIN, warm_steps_for(seq), DECAY_FRAC)

def selftest():
    """Prove (by running, not by claiming) that this copy == the control's implementation."""
    import importlib.util
    import os
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    gm = os.path.join(here, 'gpt2_matrix.py')
    if not os.path.exists(gm):
        print('[MX-WSD] gpt2_matrix.py not next to me -- parity cannot be proven here; run this on the box that has both.')
        return None
    spec = importlib.util.spec_from_file_location('_gm_parity', gm)
    m = importlib.util.module_from_spec(spec)
    sys.modules['_gm_parity'] = m
    spec.loader.exec_module(m)
    worst = 0.0
    total = 0
    for (seq, steps) in sorted(MATRIX_STEPS.items()):
        ws = warm_steps_for(seq)
        for step in range(steps):
            a = wsd_lr(step, steps, PEAK, ETA_MIN, ws, DECAY_FRAC)
            b = m.wsd_lr(step, steps, PEAK, ETA_MIN, ws, DECAY_FRAC)
            worst = max(worst, abs(a - b))
            total += 1
        print('[MX-WSD] T=%-5d steps=%-6d warm_steps=%-4d  lr[0]=%.6e lr[warm-1]=%.6e lr[stable]=%.6e lr[last]=%.6e' % (seq, steps, ws, lr_at(0, seq), lr_at(ws - 1, seq), lr_at(min(steps - 1, steps - max(int(round(steps * DECAY_FRAC)), 1)), seq), lr_at(steps - 1, seq)))
    print('[MX-WSD] compared %d steps against gpt2_matrix.wsd_lr ; max |diff| = %.3e  %s' % (total, worst, 'IDENTICAL' if worst == 0.0 else 'DIVERGENT'))
    return worst
if __name__ == '__main__':
    selftest()
