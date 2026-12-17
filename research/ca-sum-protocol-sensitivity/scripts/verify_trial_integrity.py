#!/usr/bin/env python3
"""Audit the executed 100 / 1,000 / 10,000-trial random-baseline records (read-only).

Reads the Stage 9 output folder (02_random_baseline/trials_*/ with parts/*.json, trials/*.npz, per_video.csv,
per_split.csv, prefix_check.csv) and checks:
  A  completeness: 10 chunk files, 75 per-video rows, one stored trial array per unit, 10,000 trials each;
  B  array validity: finite values in [0, 1];
  C  seed continuity: the first 100 / 1,000 stored trials of the 10,000-trial run equal the stored 100 / 1,000-trial runs;
  D  stored statistics: per-video mean, SD (ddof=1), min and max recomputed from the arrays equal per_video.csv;
  E  per-split values: split F recomputed from the arrays and PoR = 100 S / F equal per_split.csv;
  F  seed registry: the seed in every per-video row equals configs/seeds.csv for its split;
  G  environment: the Python / NumPy / h5py records of all 10 chunk files agree.
Usage: python3 verify_trial_integrity.py --stage9 DIR --seeds configs/seeds.csv --out results/trial_integrity_audit.json
"""
import argparse, csv, json, os, sys
import numpy as np

ap = argparse.ArgumentParser(); ap.add_argument('--stage9', required=True); ap.add_argument('--seeds', required=True); ap.add_argument('--out', required=True)
a = ap.parse_args()
base = os.path.join(a.stage9, '02_random_baseline')
DS = ['SumMe', 'TVSum']; SP = range(5)
def rd(p): return list(csv.DictReader(open(p)))
res = {}; fail = []
def chk(name, ok, detail=''):
    res[name] = {'pass': bool(ok), 'detail': detail}
    if not ok: fail.append(name)

arr = {}
for T in (100, 1000, 10000):
    d = os.path.join(base, 'trials_%d' % T, 'trials')
    arr[T] = {}
    for ds in DS:
        for k in SP:
            z = np.load(os.path.join(d, '%s_split%d.npz' % (ds, k)))
            for v in z.files: arr[T][(ds, k, v)] = z[v]
for T in (100, 1000, 10000):
    chk('A_units_%d' % T, len(arr[T]) == 75, '%d stored arrays' % len(arr[T]))
    chk('A_trial_length_%d' % T, all(len(x) == T for x in arr[T].values()), 'every array has %d trials' % T)
    chk('B_valid_%d' % T, all(np.isfinite(x).all() and (x >= 0).all() and (x <= 1).all() for x in arr[T].values()), 'finite, within [0,1]')
parts = os.path.join(base, 'trials_10000', 'parts')
pj = [json.load(open(os.path.join(parts, '%s_split%d.json' % (ds, k)))) for ds in DS for k in SP]
chk('A_chunk_files_10000', len(pj) == 10 and sum(len(p['rows']) for p in pj) == 75, '%d chunk files, %d rows' % (len(pj), sum(len(p['rows']) for p in pj)))
keys = set(arr[10000]); chk('A_same_units_all_runs', keys == set(arr[100]) == set(arr[1000]), 'identical (dataset, split, video) keys in all three runs')
chk('C_prefix_100', all(np.array_equal(arr[10000][k][:100], arr[100][k]) for k in keys), 'first 100 of 10,000 == stored 100-trial arrays (75 of 75)')
chk('C_prefix_1000', all(np.array_equal(arr[10000][k][:1000], arr[1000][k]) for k in keys), 'first 1,000 of 10,000 == stored 1,000-trial arrays (75 of 75)')
chk('C_prefix_100_vs_1000', all(np.array_equal(arr[1000][k][:100], arr[100][k]) for k in keys), 'first 100 of 1,000 == stored 100-trial arrays')
pc = rd(os.path.join(base, 'trials_10000', 'prefix_check.csv'))
chk('C_logged_prefix_flags', len(pc) == 75 and all(r['first100_identical_to_control'] == 'True' for r in pc), 'prefix_check.csv: 75 of 75 True')
pv = rd(os.path.join(base, 'trials_10000', 'per_video.csv'))
mx = 0.0; okd = True
for r in pv:
    x = arr[10000][(r['dataset'], int(r['split_index']), r['video_id'])]
    for col, val in (('F', x.mean()), ('F_sd_trials', x.std(ddof=1)), ('F_min', x.min()), ('F_max', x.max())):
        diff = abs(float(r[col]) - float(val)); mx = max(mx, diff)
        if diff > 1e-12: okd = False
chk('D_per_video_statistics', okd and len(pv) == 75, 'max |stored - recomputed| = %.3e over 75 videos x 4 statistics' % mx)
ps = rd(os.path.join(base, 'trials_10000', 'per_split.csv')); okE = True; mxE = 0.0
for r in ps:
    ds, k = r['dataset'], int(r['split_index'])
    vids = [v for v in pv if v['dataset'] == ds and int(v['split_index']) == k]
    F = float(np.mean([arr[10000][(ds, k, v['video_id'])].mean() for v in vids]))
    S = float(np.mean([float(v['S']) for v in vids]))
    mxE = max(mxE, abs(F - float(r['F'])), abs(float(r['PoR']) - 100 * S / F)); okE &= abs(F - float(r['F'])) < 1e-12
    okE &= abs(float(r['PoR']) - 100 * S / F) < 1e-9
chk('E_per_split_F_and_PoR', okE and len(ps) == 10, 'max deviation %.3e over 10 splits' % mxE)
seeds = {(r['dataset'], int(r['split_index'])): int(r['algorithm1_seed']) for r in rd(a.seeds)}
chk('F_seed_registry', all(int(r['seed']) == seeds[(r['dataset'], int(r['split_index']))] for r in pv) and len(seeds) == 10, 'seed column matches configs/seeds.csv for all 75 rows (10 registered split seeds)')
VOL = ('argv', 'time_local')
envs = [json.dumps({k: v for k, v in p['environment'].items() if k not in VOL}, sort_keys=True) for p in pj]
groups = sorted({tuple(p['environment'].get('argv', [])[-1:]) for p in pj})
chk('G_environment_consistent', len(set(envs)) == 1 and len(groups) == 3, 'Python/NumPy/h5py/platform identical in 10 chunk files; %d chunk invocations (argv and timestamps excluded by design)' % len(groups))
out = {'result': 'PASS' if not fail else 'FAIL', 'failed': fail, 'checks': res, 'environment': pj[0]['environment']}
json.dump(out, open(a.out, 'w'), indent=2)
for k, v in res.items(): print('PASS' if v['pass'] else 'FAIL', k, '-', v['detail'])
print('OVERALL', out['result']); sys.exit(0 if not fail else 1)
