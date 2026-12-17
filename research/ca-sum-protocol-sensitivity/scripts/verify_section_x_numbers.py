#!/usr/bin/env python3
"""Check every Stage 9 number quoted in Sections X-C to X-G of the manuscript against the stored CSV and JSON files.
Read-only. Usage: python3 verify_section_x_numbers.py --results ../results   (exit 1 on any FAIL)"""
import argparse, csv, json, math, os, sys
import numpy as np
ap = argparse.ArgumentParser(); ap.add_argument('--results', required=True); ap.add_argument('--out')
a = ap.parse_args(); R = a.results
rd = lambda p: list(csv.DictReader(open(os.path.join(R, p))))
fl = float
fails = []; log = []
def chk(label, got, want, tol):
    ok = abs(got - want) <= tol
    log.append(('PASS ' if ok else 'FAIL ') + '%s: stored %.6g, manuscript %s' % (label, got, want))
    if not ok: fails.append(label)
D = ('SumMe', 'TVSum'); m = lambda v: float(np.mean(v)); sd = lambda v: float(np.std(v, ddof=1))
def col(rows, ds, k): return [fl(r[k]) for r in rows if r['dataset'] == ds]
# Experiment 3
bs = rd('benchmark_segmentation/per_split.csv'); fx = rd('fixed_length/per_split.csv')
for ds, S0, S1, F0, F1, P0, P1, H0, H1 in (('SumMe', .511, .405, .415, .347, 123.2, 117.2, 93.0, 73.4), ('TVSum', .613, .162, .464, .142, 132.3, 113.9, 111.5, 29.3)):
    chk(ds + ' S bench', m(col(bs, ds, 'S')), S0, 5e-4); chk(ds + ' S fixed', m(col(fx, ds, 'S')), S1, 5e-4)
    chk(ds + ' F bench', m(col(bs, ds, 'F')), F0, 5e-4); chk(ds + ' F fixed', m(col(fx, ds, 'F')), F1, 5e-4)
    chk(ds + ' PoR bench', m(col(bs, ds, 'PoR')), P0, 0.05); chk(ds + ' PoR fixed', m(col(fx, ds, 'PoR')), P1, 0.05)
    chk(ds + ' PoH bench', m(col(bs, ds, 'PoH')), H0, 0.05); chk(ds + ' PoH fixed', m(col(fx, ds, 'PoH')), H1, 0.05)
chk('SumMe S rel decrease %', 100 * (1 - m(col(fx, 'SumMe', 'S')) / m(col(bs, 'SumMe', 'S'))), 20.7, 0.05)
chk('TVSum S rel decrease %', 100 * (1 - m(col(fx, 'TVSum', 'S')) / m(col(bs, 'TVSum', 'S'))), 73.6, 0.05)
chk('SumMe fixed PoR min', min(col(fx, 'SumMe', 'PoR')), 71.9, 0.05); chk('SumMe fixed PoR max', max(col(fx, 'SumMe', 'PoR')), 135.4, 0.05)
chk('TVSum fixed PoR min', min(col(fx, 'TVSum', 'PoR')), 87.6, 0.05); chk('TVSum fixed PoR max', max(col(fx, 'TVSum', 'PoR')), 160.4, 0.05)
chk('SumMe bench PoR min', min(col(bs, 'SumMe', 'PoR')), 119.4, 0.05); chk('SumMe bench PoR max', max(col(bs, 'SumMe', 'PoR')), 132.7, 0.05)
chk('TVSum bench PoR min', min(col(bs, 'TVSum', 'PoR')), 129.1, 0.05); chk('TVSum bench PoR max', max(col(bs, 'TVSum', 'PoR')), 134.6, 0.05)
chk('fixed splits PoR<100 (SumMe)', sum(v < 100 for v in col(fx, 'SumMe', 'PoR')), 1, 0); chk('fixed splits PoR<100 (TVSum)', sum(v < 100 for v in col(fx, 'TVSum', 'PoR')), 1, 0)
chk('mean S diff SumMe', m(col(bs, 'SumMe', 'S')) - m(col(fx, 'SumMe', 'S')), 0.106, 5e-4); chk('mean S diff TVSum', m(col(bs, 'TVSum', 'S')) - m(col(fx, 'TVSum', 'S')), 0.451, 5e-4)
chk('mean PoR diff SumMe', m(col(bs, 'SumMe', 'PoR')) - m(col(fx, 'SumMe', 'PoR')), 6.0, 0.05); chk('mean PoR diff TVSum', m(col(bs, 'TVSum', 'PoR')) - m(col(fx, 'TVSum', 'PoR')), 18.3, 0.05)
cv = rd('fixed_length/comparison_per_video.csv'); cb = {}
for r in cv:
    cb.setdefault(r['dataset'], []).append((fl(r['S_fixed']) > fl(r['F_fixed']), fl(r['S_benchmark']) > fl(r['F_benchmark'])))
chk('SumMe units S>F fixed', sum(x for x, _ in cb['SumMe']), 12, 0); chk('TVSum units S>F fixed', sum(x for x, _ in cb['TVSum']), 22, 0)
chk('SumMe units S>F bench', sum(y for _, y in cb['SumMe']), 20, 0); chk('TVSum units S>F bench', sum(y for _, y in cb['TVSum']), 50, 0)
chk('TVSum S/F fixed ratio', m(col(fx, 'TVSum', 'S')) / m(col(fx, 'TVSum', 'F')), 1.14, 0.01)
jj = rd('jaccard_vs_control_per_video.csv')
for ds, w in (('SumMe', 0.11), ('TVSum', 0.12)): chk(ds + ' Jaccard bench vs fixed', m([fl(r['jaccard_vs_15pct_control']) for r in jj if r['condition'] == 'fixed_length' and r['dataset'] == ds]), w, 0.005)
di = json.load(open(os.path.join(R, 'reference_alignment_diagnostics.json')))
chk('TVSum transitions', di['transitions_TVSum']['transitions'], 16894, 0); chk('TVSum on segment start', di['transitions_TVSum']['on_segment_start'], 16894, 0)
chk('TVSum annotator-segment pairs', di['transitions_TVSum']['annotator_segment_pairs'], 47460, 0); chk('TVSum mixed pairs', di['transitions_TVSum']['pairs_not_constant'], 0, 0)
chk('SumMe transitions', di['transitions_SumMe']['transitions'], 3860, 0); chk('SumMe on start', di['transitions_SumMe']['on_segment_start'], 32, 0)
chk('SumMe expected', di['transitions_SumMe']['expected_if_unrelated'], 25, 0.5); chk('SumMe pairs', di['transitions_SumMe']['annotator_segment_pairs'], 11517, 0); chk('SumMe mixed pairs', di['transitions_SumMe']['pairs_not_constant'], 2878, 0)
chk('analytic chance F TVSum low', di['independent_chance_F_TVSum']['p_equals_capacity_0.15'] and 2*0.15*di['independent_chance_F_TVSum']['mean_annotator_density']/(0.15+di['independent_chance_F_TVSum']['mean_annotator_density']), 0.149, 0.0015)
chk('analytic chance F TVSum model p', 2*di['independent_chance_F_TVSum']['p_equals_model_selected_fraction']*di['independent_chance_F_TVSum']['mean_annotator_density']/(di['independent_chance_F_TVSum']['p_equals_model_selected_fraction']+di['independent_chance_F_TVSum']['mean_annotator_density']), 0.1455, 0.0005)  # manuscript: 0.145 (lower end of the 0.145 to 0.149 range; corrected in N3, was 0.143)
chk('benchmark TVSum F / 0.1455 ratio (upper, text: 3.2)', m(col(bs, 'TVSum', 'F')) / 0.1455, 3.19, 0.02)
chk('benchmark TVSum F / 0.149 ratio', m(col(bs, 'TVSum', 'F')) / 0.149, 3.1, 0.05)
# Experiment 4
rows15 = None
for b, SS, SP, TS, TP in ((10, .425, 107.2, .556, 128.4), (15, .511, 123.2, .613, 132.3), (20, .480, 115.5, .623, 134.2), (30, .449, 111.2, .576, 133.0)):
    sp = rd('budget_%d/per_split.csv' % b)
    chk('S SumMe %d' % b, m(col(sp, 'SumMe', 'S')), SS, 5e-4); chk('S TVSum %d' % b, m(col(sp, 'TVSum', 'S')), TS, 5e-4)
    chk('PoR SumMe %d' % b, m(col(sp, 'SumMe', 'PoR')), SP, 0.05); chk('PoR TVSum %d' % b, m(col(sp, 'TVSum', 'PoR')), TP, 0.05)
sp10 = rd('budget_10/per_split.csv'); chk('PoR SD SumMe 10%', sd(col(sp10, 'SumMe', 'PoR')), 15.2, 0.05); chk('PoR SD SumMe 15%', sd(col(rd('budget_15/per_split.csv'), 'SumMe', 'PoR')), 5.4, 0.05)
low = sorted(v for b in (10, 15, 20, 30) for ds in D for v in col(rd('budget_%d/per_split.csv' % b), ds, 'PoR') if v <= 100)
chk('splits with PoR<=100 across all budgets', len(low), 2, 0); chk('lowest PoR', low[0], 88.8, 0.05); chk('second lowest PoR', low[1], 96.4, 0.05)
for ds, w in (('SumMe', .085), ('TVSum', .068)):
    s = [m(col(rd('budget_%d/per_split.csv' % b), ds, 'S')) for b in (10, 15, 20, 30)]; chk(ds + ' S range over budgets', max(s) - min(s), w, 5e-4)
for ds, lst in (('SumMe', (9.5, 14.7, 19.8, 29.7)), ('TVSum', (9.9, 14.8, 19.9, 29.8))):
    for b, w in zip((10, 15, 20, 30), lst):
        pv = [r for r in rd('budget_%d/per_video.csv' % b) if r['dataset'] == ds]; chk('selected fraction %s %d' % (ds, b), 100 * m([fl(r['n_selected_frames']) / fl(r['n_frames']) for r in pv]), w, 0.05)
for ds, lst in (('SumMe', (0.60, 0.62, 0.49)), ('TVSum', (0.62, 0.70, 0.49))):
    for b, w in zip((10, 20, 30), lst): chk('Jaccard %s budget %d vs 15' % (ds, b), m([fl(r['jaccard_vs_15pct_control']) for r in jj if r['condition'] == 'budget_%d' % b and r['dataset'] == ds]), w, 0.005)
chk('annotator density SumMe', di['independent_chance_F_SumMe']['mean_annotator_density'], 0.128, 5e-4); chk('annotator density TVSum', di['independent_chance_F_TVSum']['mean_annotator_density'], 0.148, 5e-4)
# Experiment 5
T = {t: rd('trials_%d/per_split.csv' % t) for t in (100, 1000, 10000)}; V = {t: rd('trials_%d/per_video.csv' % t) for t in (100, 1000, 10000)}
for ds, vals in (('SumMe', {100: (.415, 123.16, 5.43, .096), 1000: (.415, 123.13, 3.83, .097), 10000: (.415, 122.96, 3.85, .097)}), ('TVSum', {100: (.464, 132.28, 2.42, .077), 1000: (.466, 131.55, 2.99, .076), 10000: (.467, 131.48, 2.86, .076)})):
    for t, (F, P, S_, tsd) in vals.items():
        chk('%s %d F' % (ds, t), m(col(T[t], ds, 'F')), F, 5.5e-4); chk('%s %d PoR' % (ds, t), m(col(T[t], ds, 'PoR')), P, 0.005)
        chk('%s %d SD PoR' % (ds, t), sd(col(T[t], ds, 'PoR')), S_, 0.005); chk('%s %d trial SD' % (ds, t), m(col(V[t], ds, 'F_sd_trials')), tsd, 5.5e-4)
chk('max split dF 100 vs 10000', max(abs(fl(x['F']) - fl(y['F'])) for x, y in zip(T[100], T[10000])), 0.0095, 5e-5)
chk('SumMe mean PoR change', abs(m(col(T[100], 'SumMe', 'PoR')) - m(col(T[10000], 'SumMe', 'PoR'))), 0.20, 0.005); chk('TVSum mean PoR change', abs(m(col(T[100], 'TVSum', 'PoR')) - m(col(T[10000], 'TVSum', 'PoR'))), 0.80, 0.005)
d = [(x['dataset'], x['split_index'], fl(y['PoR']) - fl(x['PoR'])) for x, y in zip(T[100], T[10000])]
big = max(d, key=lambda z: abs(z[2])); chk('largest split-level PoR change 100 to 10,000 (SumMe split 3)', abs(big[2]), 2.96, 0.005)
chk('split-level PoR changes above 1 point', sum(abs(z[2]) > 1 for z in d), 3, 0)
chk('min PoR over all splits at 10,000 trials', min(fl(r['PoR']) for r in T[10000]), 120.64, 0.005)
for ds, lo, hi in (('SumMe', 120.64, 129.74), ('TVSum', 127.18, 134.18)): chk(ds + ' PoR range at 10,000', min(col(T[10000], ds, 'PoR')), lo, 0.005); chk(ds + ' PoR range max at 10,000', max(col(T[10000], ds, 'PoR')), hi, 0.005)
# split consistency
sc = rd('split_consistency_table.csv')
def g(e, ds, met, b=None, nt=None):
    for r in sc:
        if r['experiment'] == e and r['dataset'] == ds and r['metric'] == met and (b is None or abs(fl(r['budget']) - b) < 1e-9) and (nt is None or r['n_trials'] == str(nt)): return r
for ds, w in (('SumMe', .038), ('TVSum', .023)):
    r = g('segmentation:benchmark', ds, 'S') or g('budget', ds, 'S', 0.15); chk('SD of S ' + ds, fl(r['sd']), w, 5e-4)
for ds, w in (('SumMe', 5.4), ('TVSum', 2.4)): chk('SD of PoR ' + ds, sd(col(bs, ds, 'PoR')), w, 0.05)
cs = rd('cross_split_same_video_jaccard.csv')
for ds, n, mj, mn, ones in (('SumMe', 8, .76, .40, 3), ('TVSum', 19, .82, .51, 6)):
    v = [fl(r['jaccard_15pct_summaries']) for r in cs if r['dataset'] == ds]
    chk(ds + ' pairs', len(v), n, 0); chk(ds + ' mean Jaccard', m(v), mj, 0.005); chk(ds + ' min Jaccard', min(v), mn, 0.005); chk(ds + ' pairs equal 1', sum(x == 1.0 for x in v), ones, 0)
dj = rd('test_set_disjointness.csv')
for r in dj: log.append('INFO disjointness %s: units %s distinct %s repeated %s' % (r['dataset'], r['test_slots'], r['unique_videos'], r['videos_in_more_than_one_split']))
print('\n'.join(log)); print('FAILED:', fails if fails else 'none', '| checks:', sum(l.startswith(('PASS', 'FAIL')) for l in log))
if a.out: open(a.out, 'w').write('\n'.join(log) + '\nFAILED: %s\n' % (fails or 'none'))
sys.exit(1 if fails else 0)
