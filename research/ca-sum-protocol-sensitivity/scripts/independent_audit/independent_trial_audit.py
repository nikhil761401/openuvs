#!/usr/bin/env python3
"""Independent audit of the random-baseline trials (N3).

Re-executes the random baseline for every one of the 75 test units with a separate implementation
(trial_kernel.c for the knapsack and F1, written from the written specification; no import of any Stage 8B or 8D
module) and compares the result with the stored arrays of the 10,000-trial run.
Only the numpy Generator stream and the registered seeds are shared with the original run.

Usage: python3 independent_trial_audit.py --h5-dir DIR --splits-dir DIR --seeds configs/seeds.csv \
         --stored STAGE9_DIR/02_random_baseline/trials_10000/trials --trials 10000 --out results/independent_trial_audit.json
"""
import argparse, csv, ctypes, json, os, subprocess, sys, tempfile, time
import numpy as np, h5py
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
for k in ('h5-dir', 'splits-dir', 'seeds', 'stored', 'out'): ap.add_argument('--' + k, required=True)
ap.add_argument('--trials', type=int, default=10000); ap.add_argument('--workers', type=int, default=4)
a = ap.parse_args()
lib = os.path.join(tempfile.gettempdir(), 'trial_kernel_n3.so')
subprocess.check_call(['gcc', '-O3', '-shared', '-fPIC', '-o', lib, os.path.join(HERE, 'trial_kernel.c')])

def ip(x): return x.ctypes.data_as(ctypes.POINTER(ctypes.c_int))
def unit(args):
    ds, k, vid, seed = args
    L = ctypes.CDLL(lib)
    L.run_trials.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int), ctypes.c_int,
                             ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int), ctypes.c_int, ctypes.POINTER(ctypes.c_double)]
    with h5py.File(os.path.join(a.h5_dir, 'eccv16_dataset_%s_google_pool5.h5' % ds.lower()), 'r') as h:
        g = h[vid]; cps = np.asarray(g['change_points'][...], dtype=np.int64); nf = int(g['n_frames'][()]); us = np.asarray(g['user_summary'][...]).astype(bool)
    n = len(cps); w = (cps[:, 1] - cps[:, 0] + 1).astype(np.int32); cap = int(nf * 0.15)
    cum = np.concatenate([np.zeros((us.shape[0], 1), np.int64), np.cumsum(us, axis=1)], axis=1)
    ov = np.ascontiguousarray((cum[:, cps[:, 1] + 1] - cum[:, cps[:, 0]]).astype(np.int32))
    truth = np.ascontiguousarray(us.sum(axis=1).astype(np.int32))
    rng = np.random.default_rng(seed)
    vals = np.ascontiguousarray((1000 * rng.random((a.trials, n))).astype(np.int64).astype(np.int32))
    out = np.zeros(a.trials); w = np.ascontiguousarray(w)
    L.run_trials(a.trials, n, ip(w), ip(vals), cap, us.shape[0], ip(ov), ip(truth), 1 if ds == 'SumMe' else 0, out.ctypes.data_as(ctypes.POINTER(ctypes.c_double)))
    return (ds, k, vid, out)

seeds = {(r['dataset'], int(r['split_index'])): int(r['algorithm1_seed']) for r in csv.DictReader(open(a.seeds))}
jobs = []
for ds in ('SumMe', 'TVSum'):
    sp = json.load(open(os.path.join(a.splits_dir, '%s_splits.json' % ds.lower())))
    for k in range(5):
        for vid in sp[k]['test_keys']: jobs.append((ds, k, vid, seeds[(ds, k)]))
t0 = time.time()
with Pool(a.workers) as p: res = p.map(unit, jobs, chunksize=1)
maxdiff = 0.0; nbad = 0; per = []
for ds, k, vid, out in res:
    st = np.load(os.path.join(a.stored, '%s_split%d.npz' % (ds, k)))[vid]
    d = float(np.max(np.abs(st - out))); maxdiff = max(maxdiff, d); nbad += int(d > 1e-12)
    per.append({'dataset': ds, 'split': k, 'video': vid, 'max_abs_diff': d, 'mean_independent': float(out.mean()), 'mean_stored': float(st.mean())})
# split-level F and PoR from independent means (S taken from stored per-video table of the 10,000-trial run)
out = {'result': 'PASS' if nbad == 0 else 'FAIL', 'units': len(res), 'trials_per_unit': a.trials, 'units_exceeding_1e-12': nbad,
       'max_abs_difference_over_all_trials': maxdiff, 'runtime_s': round(time.time() - t0, 1), 'workers': a.workers, 'per_unit': per}
json.dump(out, open(a.out, 'w'), indent=1)
print(out['result'], 'units', len(res), 'max_abs_diff', maxdiff, 'bad', nbad, 'runtime', out['runtime_s'])
sys.exit(0 if nbad == 0 else 1)
