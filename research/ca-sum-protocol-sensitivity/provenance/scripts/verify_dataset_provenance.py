#!/usr/bin/env python3
"""Verify the provenance of the SumMe/TVSum HDF5 reference files used in the study.

Checks (all read-only):
 1. SHA-256 of the two HDF5 files used in the experiments.
 2. SHA-256 of the same files extracted from the RAR archives shipped in the CERTH-ITI
    CA-SUM and XAI-SUM repositories (data/SumMe, data/TVSum), and byte equality.
 3. Structural integrity of every video entry.
 4. Reconstruction of all 1,000 TVSum user summaries from the original TVSum annotation
    file (ydata-anno.tsv, shipped in the CA-SUM repository): per-annotator frame scores,
    mean score per benchmark change-point segment, 0/1 knapsack at 15% of n_frames.

Usage: python3 verify_dataset_provenance.py --h5-dir DIR --casum-data DIR --xai-data DIR --out DIR
Requires: numpy, h5py, unrar-cffi (pip install unrar-cffi).
"""
import argparse, collections, csv, hashlib, json, os, sys, tempfile
import numpy as np, h5py
from unrar.cffi import rarfile

def sha(path_or_bytes):
    h = hashlib.sha256()
    if isinstance(path_or_bytes, (bytes, bytearray)):
        h.update(path_or_bytes)
    else:
        with open(path_or_bytes, 'rb') as f:
            for b in iter(lambda: f.read(1 << 20), b''):
                h.update(b)
    return h.hexdigest()

def rar_member(rar_path, member):
    r = rarfile.RarFile(rar_path)
    return r.read(member)

def knapsack(vals, wts, cap):
    n = len(vals); dp = np.zeros((n + 1, cap + 1))
    for i in range(1, n + 1):
        w, v = wts[i - 1], vals[i - 1]
        dp[i] = dp[i - 1]
        if w <= cap:
            dp[i, w:] = np.maximum(dp[i - 1, w:], dp[i - 1, :cap + 1 - w] + v)
    sel, c = [], cap
    for i in range(n, 0, -1):
        if dp[i, c] != dp[i - 1, c]:
            sel.append(i - 1); c -= wts[i - 1]
    return sel

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--h5-dir', required=True)
    ap.add_argument('--casum-data', required=True)
    ap.add_argument('--xai-data', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    names = {'SumMe': 'eccv16_dataset_summe_google_pool5', 'TVSum': 'eccv16_dataset_tvsum_google_pool5'}
    rec = {'files': {}, 'checks': {}}
    rows = []
    for ds, stem in names.items():
        used = os.path.join(a.h5_dir, stem + '.h5')
        s_used = sha(used)
        entry = {'used_file': stem + '.h5', 'bytes': os.path.getsize(used), 'sha256_used': s_used}
        for tag, base in (('casum_repo', a.casum_data), ('xaisum_repo', a.xai_data)):
            rp = os.path.join(base, ds, stem + '.rar')
            data = rar_member(rp, stem + '.h5')
            entry[tag] = {'rar_sha256': sha(rp), 'rar_bytes': os.path.getsize(rp),
                          'member_sha256': sha(data), 'member_bytes': len(data),
                          'identical_to_used_file': sha(data) == s_used}
            rows.append([ds, tag, entry[tag]['rar_sha256'], entry[tag]['member_sha256'], s_used, entry[tag]['identical_to_used_file']])
        rec['files'][ds] = entry
        # structure
        h = h5py.File(used, 'r'); bad = []
        for k in h.keys():
            g = h[k]; n = int(g['n_frames'][()]); cp = g['change_points'][()]; pk = g['picks'][()]; us = g['user_summary'][()]
            ok = (cp[0, 0] == 0 and cp[-1, 1] == n - 1 and bool(np.all(cp[1:, 0] == cp[:-1, 1] + 1))
                  and bool(np.all(np.diff(pk) == 15)) and bool(np.isin(us, [0, 1]).all()) and us.shape[1] == n)
            if not ok: bad.append(k)
        rec['checks'][ds + '_structure'] = {'videos': len(list(h.keys())), 'failed': bad}
    with open(os.path.join(a.out, 'h5_hash_comparison.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['dataset', 'archive_source', 'rar_sha256', 'extracted_member_sha256', 'used_file_sha256', 'byte_identical']); w.writerows(rows)

    # TVSum reconstruction
    tsv = os.path.join(a.casum_data, 'TVSum', 'ydata-anno.rar')
    raw = rar_member(tsv, 'ydata-anno.tsv')
    rec['files']['TVSum_annotations'] = {'name': 'ydata-anno.tsv', 'rar_sha256': sha(tsv), 'tsv_sha256': sha(raw), 'tsv_bytes': len(raw)}
    scores = collections.OrderedDict()
    for line in raw.decode().splitlines():
        r = line.split('\t')
        scores.setdefault(r[0], []).append(np.array([float(x) for x in r[2].split(',')]))
    by_n = collections.defaultdict(list)
    for k, v in scores.items(): by_n[len(v[0])].append(k)
    h = h5py.File(os.path.join(a.h5_dir, names['TVSum'] + '.h5'), 'r')
    out = [['h5_key', 'youtube_id', 'n_frames', 'annotators', 'summaries_reproduced']]
    exact = tot = 0
    for i in range(1, 51):
        g = h['video_%d' % i]; n = int(g['n_frames'][()]); cp = g['change_points'][()]; us = g['user_summary'][()]
        ids = by_n[n]; assert len(ids) == 1, (i, ids)
        A = scores[ids[0]]; eq = 0
        wts = [int(b - a_ + 1) for a_, b in cp]
        for u in range(len(A)):
            seg = [A[u][a_:b + 1].mean() for a_, b in cp]
            sel = knapsack(seg, wts, int(0.15 * n))
            m = np.zeros(n, dtype=np.float32)
            for j in sel: m[cp[j][0]:cp[j][1] + 1] = 1
            eq += int(np.array_equal(m, us[u]))
        exact += eq; tot += len(A)
        out.append(['video_%d' % i, ids[0], n, len(A), eq])
    with open(os.path.join(a.out, 'tvsum_user_summary_reconstruction.csv'), 'w', newline='') as f:
        csv.writer(f).writerows(out)
    rec['checks']['tvsum_user_summary_reconstruction'] = {'reproduced_exactly': exact, 'total': tot,
        'method': 'per-annotator frame scores -> mean per change_points segment -> 0/1 knapsack at int(0.15*n_frames) -> binary frame mask'}
    json.dump(rec, open(os.path.join(a.out, 'dataset_provenance_verification.json'), 'w'), indent=2)
    print(json.dumps({k: v for k, v in rec['checks'].items()}, indent=1))
    for ds in names:
        e = rec['files'][ds]
        print(ds, e['sha256_used'], 'identical to CA-SUM repo:', e['casum_repo']['identical_to_used_file'], '| XAI-SUM repo:', e['xaisum_repo']['identical_to_used_file'])
    sys.exit(0 if exact == tot and all(rec['files'][d][t]['identical_to_used_file'] for d in names for t in ('casum_repo', 'xaisum_repo')) else 1)

if __name__ == '__main__':
    main()
