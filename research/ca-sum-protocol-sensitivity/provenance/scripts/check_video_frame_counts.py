#!/usr/bin/env python3
"""Compare the frame count stored in each HDF5 entry with the frame count of the local video file.

Informational only: the Stage 8 and Stage 9 scoring uses the stored predictions and the HDF5
references and never reads the video files. Requires opencv-python only (h5_nframes.json holds the HDF5 values).
Usage: python3 check_video_frame_counts.py --nframes-json JSON --videos DIR --out CSV
 (--videos contains 'SumMeFrames/videos/*.mp4' and 'TVSum videos/*.mp4')
"""
import argparse, collections, csv, glob, os
import json
import cv2

def frames(path):
    c = cv2.VideoCapture(path); n = int(c.get(cv2.CAP_PROP_FRAME_COUNT)); c.release(); return n

ap = argparse.ArgumentParser(); ap.add_argument('--nframes-json', required=True, help='h5_nframes.json: n_frames and video_name read from the HDF5 files (see provenance/results/)'); ap.add_argument('--videos', required=True); ap.add_argument('--out', required=True)
a = ap.parse_args()
rows = []
H = json.load(open(a.nframes_json))
cnt = {os.path.basename(f)[:-4]: frames(f) for f in sorted(glob.glob(os.path.join(a.videos, 'TVSum videos', '*.mp4')))}
byn = collections.defaultdict(list)
for k, v in cnt.items(): byn[v].append(k)
for i in range(1, 51):
    n = H['TVSum']['video_%d' % i]['n_frames']; m = byn.get(n, [])
    rows.append(['TVSum', 'video_%d' % i, n, ';'.join(m) if m else 'NO_FILE_WITH_EQUAL_FRAME_COUNT', 'equal' if m else 'differs'])
sv = {os.path.basename(f)[:-4].replace('_', ' ').lower(): (os.path.basename(f), frames(f)) for f in glob.glob(os.path.join(a.videos, 'SumMeFrames', 'videos', '*.mp4'))}
for i in range(1, 26):
    g = H['SumMe']['video_%d' % i]; name = g['video_name']; n = g['n_frames']
    fn, c = sv.get(name.replace('_', ' ').lower(), (None, None))
    rows.append(['SumMe', 'video_%d' % i, n, '%s:%s' % (fn, c), 'equal' if c == n else 'differs'])
with open(a.out, 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['dataset', 'h5_key', 'h5_n_frames', 'video_file(frame_count)', 'status']); w.writerows(rows)
for ds in ('SumMe', 'TVSum'):
    r = [x for x in rows if x[0] == ds]; print(ds, sum(x[4] == 'equal' for x in r), 'of', len(r), 'equal')
