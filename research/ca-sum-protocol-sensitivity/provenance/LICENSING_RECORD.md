# Licence and redistribution record (N2)

Not legal advice. This record states what was found, what the repository does about it, and what
remains open. "Open" means that an outside party must decide; it is not marked resolved here.

## Repository scan (read-only, branch `stage9-research-artifacts`, 39ec7d5)

- 274 tracked files. None has an extension of a dataset, weight, archive, feature or video type
  (h5, hdf5, pt, pth, ckpt, rar, zip, tar, npy, npz, mp4, avi, mkv, mat, pkl, safetensors, onnx, bin).
- No tracked file is larger than 1 MB.
- No KTS source file is tracked.
- `_to_delete/` is not tracked and is listed in `.gitignore`.
- The only licence-bearing files are `LICENSE` (MIT, OpenUVS) and `THIRD_PARTY_NOTICES.md`.
- The research folder stores per-video score tables and arrays derived from the experiments; it holds
  no copy of any dataset file, video, feature, annotation file or model weight.

Conclusion: the repository does not redistribute restricted assets.

## Asset by asset

| Asset | Licence or terms found | Where found | Used by | In repository | Status |
|---|---|---|---|---|---|
| OpenUVS code | MIT | `LICENSE` | public | yes | Resolved |
| DSNet (logic ported for keyshot and upsampling) | MIT, copyright 2020 Jiahao Li | DSNet `LICENSE` (local copy) | scoring path | notice preserved in `THIRD_PARTY_NOTICES.md` | Resolved |
| VASNet | MIT, copyright 2018 Jiri Fajtl | VASNet `LICENSE` (local copy) | prediction format only | no code | Resolved |
| CA-SUM code | Academic, non-commercial use only, with BSD-style redistribution conditions (CERTH-ITI, 2022) | CA-SUM `LICENSE.md` (local copy) | read-only use | no code | Resolved for academic research use; commercial use needs permission from the holders |
| CA-SUM pretrained models | Record states "provided for academic, non-commercial use only" | Zenodo 10.5281/zenodo.6562992 | not used (experiments used the XAI-SUM copies) | no | Resolved: academic, non-commercial |
| XAI-SUM code and checkpoints | Academic, non-commercial use only (CERTH-ITI, 2022-2023); checkpoints sit inside the repository under this licence | XAI-SUM `LICENSE.md` | checkpoints used for scoring, outside the repo | no | Resolved for academic research use; no redistribution by this project |
| HDF5 files (Zhang et al. features, Zhou packaging) | No licence stated by CA-SUM or XAI-SUM for the data; inherits SumMe and TVSum terms | READMEs of the distributing repos | all experiments | no | Open (derived from SumMe and TVSum) |
| SumMe videos, annotations | No licence text could be retrieved; a third-party listing says non-commercial (unverified) | official page not reachable here | local copy for frame checks | no | Open: no written permission obtained |
| TVSum videos | Creative Commons CC BY 3.0 (videos, per the authors' repository page) | github.com/yalesong/tvsum | local copy | no | Videos: CC BY 3.0, attribute the creators (not redistributed) |
| TVSum annotations | No licence stated; no LICENSE file; earlier distribution through Yahoo Webscope required a research-purpose request | same | HDF5 content, `ydata-anno.tsv` | no | Open: no written permission obtained |
| KTS (LEAR) | The local KTS `LICENSE` files only say to follow the original LEAR licence; the LEAR text was not found locally or online | DSNet and CSTA `kts/LICENSE` | not run; change points are read from the HDF5 files | no | Open: licence text not located |
| Kaggle packages (videos, HDF5) | Kaggle licence field: Unknown | Kaggle pages | source of the local copies | no | Open: uploader entitlement not established |
| Zenodo 10.5281/zenodo.4884870 | CC BY 4.0 on the record (third-party package) | Zenodo | cited as provenance reference only | no | Not relied on; a third party's label does not override the dataset owners' terms |

## What the repository does

1. Ships no restricted asset (scan above).
2. Preserves the DSNet MIT notice and keeps CA-SUM and XAI-SUM outside the MIT licence.
3. States the open items on the website (`licensing.html`, `research-artifacts.html`) and in
   `THIRD_PARTY_NOTICES.md`.
4. Gives users instructions to obtain datasets from their authors.

## Open items and who can close them

| Item | Needed from | Draft prepared |
|---|---|---|
| SumMe redistribution and use terms | M. Gygli / ETH CVL | `PERMISSION_REQUEST_DRAFTS.md` (not sent) |
| TVSum annotation terms | Y. Song | `PERMISSION_REQUEST_DRAFTS.md` (not sent) |
| LEAR KTS licence | LEAR / Inria (D. Potapov, Z. Harchaoui) | `PERMISSION_REQUEST_DRAFTS.md` (not sent) |
| Kaggle uploaders | Uploaders | not requested (not needed if the data is obtained from the authors) |

No permission has been requested or obtained. Until the holders answer, the project makes no claim
of clearance for redistribution or commercial use, and redistributes nothing from these sources.
