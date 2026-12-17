# Third-Party Notices

**Status: review in progress, not complete.** This file records which third-party projects OpenUVS relates to, under what terms, what notices apply, and which provenance questions are still open. It is not a completed legal review and not legal advice. The MIT licence on this repository covers OpenUVS's own original code. Nothing in this repository states or implies that commercial use is permitted.

Last inspected: 2026-12-15.

## 1. What this repository contains

Checked by inspecting the repository tree, the package source and the authors' own earlier scripts:

- No source files from DSNet, CA-SUM, VASNet or XAI-SUM are included.
- No pretrained model weights, checkpoints, prediction files or datasets are included. The only research output shipped is `Phase 2 (Video Evaluation and CLI Scoring)/examples/example_results/video_22_DSNet_SumMe_result.json`, a result record produced by OpenUVS (metrics, hashes and settings only) from one DSNet prediction on one SumMe video.
- No upstream copyright headers appear in `src/openuvs/`.
- OpenUVS does not implement change-point detection (KTS). It reads the `change_points` already stored in the user's HDF5 reference file.
- **Derived from DSNet (MIT).** The authors' own scoring script (`stage8d_experiment1/scripts/real_data_scoring.py`, not in this repository) states in its header and docstrings that it reimplements DSNet's `src/helpers/vsumm_helper.py` (`get_keyshot_summ`, the segment-value step and the F1 aggregation) "inline and exactly". The corresponding OpenUVS functions are listed in section 2, and a line comparison found the same loop structure in both. Those functions are therefore treated as derived from DSNet, and DSNet's copyright notice and MIT licence text (section 4) apply to them.
- No derivation from CA-SUM, XAI-SUM or VASNet was found. The line comparison against their Python files found only generic idioms (for example `if __name__ == "__main__":`). A mechanical comparison cannot prove independence, so this is stated as "none found", not "none exists".
- The 0/1 knapsack routine is a vectorised NumPy implementation. DSNet calls the OR-Tools solver and VASNet's knapsack file (credited there to Kaiyang Zhou) uses nested lists, so no textual similarity was found.

## 2. Component attribution

| Component | Author or holder | Source | Licence | Status in OpenUVS |
|---|---|---|---|---|
| OpenUVS original code | Nikhil (copyright 2026) | this repository | MIT, see `LICENSE` | Original work |
| Prediction upsampling (`prediction_import._upsample_scores`), segment scoring (`_frame_scores_to_seg_scores`) and keyshot summary construction (`random_baseline_engine.select_keyshot_summary`) | Jiahao Li (DSNet, copyright 2020) | https://github.com/li-plus/DSNet, `src/helpers/vsumm_helper.py` | MIT (text in section 4) | **Derived** (per the authors' own script). The DSNet notice applies. |
| F1 scoring (`human_reference_aggregation._f1_score_binary`) and 0/1 knapsack (`_knapsack_select`) | Stage 8B scripts (project-internal) | not in this repository | Not applicable (project-internal) | **Project-internal.** Implementation of the preregistered Stage 7 Revision 2 specification. Development and verification records are kept in the project (`TEST_REPORT.md`) and are left unaltered; no third-party source was identified (section 6 item 1). Checked against an independent pure-Python brute-force reference implementation, dedicated tests and a native run. A function-level comparison against 451 Python files from the locally held upstream repositories found no matching third-party implementation; this bounds the examined corpus and does not prove originality beyond it. The F1 formula and 0/1 dynamic programming are standard methods, and DSNet's `f1_score` is mathematically equivalent but textually different. Stage 8D, which is the DSNet-derived row above, calls these Stage 8B functions without modifying them. |
| PoR, PoH, nested bootstrap, random-baseline mechanics, aggregation rule | The authors | the project's own protocol document (Stage 7 Revision 2) and Stage 8B specification | Not applicable | Traced to the project's own documents, not to upstream repositories |
| DSNet | Jiahao Li (copyright 2020) | https://github.com/li-plus/DSNet | MIT (text in section 4) | Not bundled. OpenUVS reads DSNet prediction files. |
| DSNet `src/kts/` (KTS) | LEAR / INRIA, modified by the DSNet author | https://github.com/li-plus/DSNet | Separate LEAR licence. DSNet's MIT licence does not automatically apply to it. | Not bundled and not used |
| VASNet | Jiri Fajtl (copyright 2018) | https://github.com/ok1zjf/VASNet | MIT (text in section 4) | Not bundled. OpenUVS reads VASNet-XAI-SUM prediction files. |
| CA-SUM | E. Apostolidis, G. Balaouras, V. Mezaris, I. Patras / CERTH-ITI (copyright 2022) | https://github.com/e-apostolidis/CA-SUM | Academic, non-commercial use only (text in section 4) | Not bundled. OpenUVS reads CA-SUM prediction files. |
| XAI-SUM (VASNet-XAI-SUM) | Same authors / CERTH-ITI (copyright 2022-2023) | https://github.com/e-apostolidis/XAI-SUM | Academic, non-commercial use only (text in section 4) | Not bundled. Its pretrained weights are not bundled or redistributed. |
| DR-DSN / pytorch-vsumm-reinforce | Kaiyang Zhou et al. | https://github.com/KaiyangZhou/pytorch-vsumm-reinforce | MIT according to repository metadata; the licence file itself was not read | No code used. The HDF5 files OpenUVS reads follow the format distributed with that project (DSNet's README credits it for the pre-processed datasets). |
| TVSum | Song et al., CVPR 2015 | https://github.com/yalesong/tvsum | Videos: CC-BY 3.0 as stated in that README. No licence is stated for the annotations and the repository has no LICENSE file. | Not bundled. The authors' copies came from the Kaggle pages in section 7. |
| SumMe | Gygli et al., ECCV 2014 | the dataset authors | Official terms not retrieved. A third-party listing describes it as non-commercial; this is unverified. | Not bundled. The authors' copies came from the Kaggle pages in section 7. |

"Not bundled" means OpenUVS consumes the output of that project and does not copy its code, weights or data. Using a tool's output file does not by itself make OpenUVS a derivative of that tool.

## 2.1 CA-SUM (dedicated entry)

| Item | Record |
|---|---|
| Component | CA-SUM |
| Authors | Evlampios Apostolidis, Georgios Balaouras, Vasileios Mezaris and Ioannis Patras |
| Copyright | (c) 2022, the authors / CERTH-ITI. All rights reserved. |
| Licence | Academic, non-commercial use only (the authors' own licence, not MIT, Apache-2.0 or BSD) |
| Original repository | https://github.com/e-apostolidis/CA-SUM |
| Publication | ACM ICMR 2022, pages 407-415 |
| DOI | https://doi.org/10.1145/3512527.3531404 |
| Licence text | Reproduced verbatim in section 4 (CA-SUM) from the `LICENSE.md` of the upstream repository. It is not shortened or replaced by an MIT-style notice. |

**Not covered by the OpenUVS MIT licence.** The MIT licence in this repository covers OpenUVS's own original code only. CA-SUM stays under its original academic, non-commercial licence. Nothing in this repository relicenses CA-SUM or any CA-SUM-derived material under MIT, and the CA-SUM restriction does not apply to unrelated OpenUVS components.

**Current academic use.** The author has reviewed the applicable CA-SUM terms for the current academic, non-commercial research use and provides credit and licence disclosure here. This work does not commercialise or redistribute CA-SUM code, weights, features or annotations. Citing the CA-SUM paper does not grant any commercial right, and nothing here makes a new claim about redistribution permissions.

**What OpenUVS actually does with CA-SUM (checked by inspecting the repository tree and the package source).**

- No CA-SUM source file is copied or modified in this repository, and the OpenUVS package does not import or call a CA-SUM implementation.
- No CA-SUM pretrained weights, checkpoints, features, annotations or prediction files are included in the repository or in the packaged release.
- The CA-SUM adapter only reads the file `{video_id}_importance_scores.npy` that a user produces with their own, separately obtained CA-SUM installation. The adapter code is OpenUVS's own. A line comparison found no CA-SUM code in it (a comparison cannot prove independence, so this is stated as "none found").
- The authors of OpenUVS used CA-SUM's released checkpoint and its prediction outputs for their own academic research. Those files are not part of this repository.

**Separate assets, not assumed to share the code licence.** The upstream README says the trained models are released on Zenodo (https://doi.org/10.5281/zenodo.6562992) and asks users to cite the paper when they use its code or pretrained models. The upstream `LICENSE.md` refers to "this code" and states no separate terms for the pretrained models, the HDF5 feature files or the dataset annotations. Their terms have not been verified here and are not claimed. Treat them as non-commercial and check the original sources. For the dataset files see section 7.

**Use and redistribution.** Anyone who uses or redistributes CA-SUM code must comply with its original terms, including retaining the copyright notice, the conditions and the disclaimer. Commercial use requires separate permission from the relevant rights holders (the authors / CERTH-ITI). Citing the CA-SUM paper is a scholarly courtesy that the authors request. It does not grant any commercial software right.

## 3. Required notices

- **OpenUVS original code.** Keep the `LICENSE` file with any copy.
- **DSNet.** The functions marked "Derived" in section 2 carry DSNet's copyright notice and MIT permission notice, which are reproduced in full in section 4 and must stay with any copy or substantial portion of those functions.
- **VASNet.** If a component derived from VASNet is ever identified, it must carry its copyright notice and the MIT text in section 4.
- **CA-SUM and XAI-SUM.** Their licence allows academic, non-commercial use only. Redistribution requires retaining the copyright notice, the conditions and the disclaimer (section 4). Commercial use would need separate permission from the authors, which has not been requested or granted. Do not copy their code or pretrained weights into this repository. Citing the CA-SUM paper does not grant any commercial right. See section 2.1.
- **KTS.** If a future version adds change-point detection, the original LEAR licence must be obtained and followed first.
- **TVSum.** Its authors ask that the CVPR 2015 paper be cited when the dataset is used.

## 4. Upstream licence texts

Reproduced unchanged from local copies of each upstream repository.

### DSNet (MIT)

    MIT License

    Copyright (c) 2020 Jiahao Li

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.

### VASNet (MIT)

    MIT License

    Copyright (c) 2018 Jiri Fajtl

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.

### CA-SUM (CERTH-ITI, academic non-commercial)

    Copyright (c) 2022, Evlampios Apostolidis, Georgios Balaouras, Vasileios Mezaris, Ioannis Patras / CERTH-ITI. All rights reserved. This code is provided for academic, non-commercial use only. Redistribution and use in source and binary forms, with or without modification, are permitted for academic non-commercial use provided that the following conditions are met:

    1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.
    2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation provided with the distribution.

    This software is provided by the authors "as is" and any express or implied warranties, including, but not limited to, the implied warranties of merchantability and fitness for a particular purpose are disclaimed. In no event shall the authors be liable for any direct, indirect, incidental, special, exemplary, or consequential damages (including, but not limited to, procurement of substitute goods or services; loss of use, data, or profits; or business interruption) however caused and on any theory of liability, whether in contract, strict liability, or tort (including negligence or otherwise) arising in any way out of the use of this software, even if advised of the possibility of such damage.

### XAI-SUM (CERTH-ITI, academic non-commercial)

    Copyright (c) 2022-2023, Evlampios Apostolidis, Georgios Balaouras, Vasileios Mezaris, Ioannis Patras / CERTH-ITI. All rights reserved. This code is provided for academic, non-commercial use only. Redistribution and use in source and binary forms, with or without modification, are permitted for academic non-commercial use provided that the following conditions are met:

    1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.
    2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation provided with the distribution.

    This software is provided by the authors "as is" and any express or implied warranties, including, but not limited to, the implied warranties of merchantability and fitness for a particular purpose are disclaimed. In no event shall the authors be liable for any direct, indirect, incidental, special, exemplary, or consequential damages (including, but not limited to, procurement of substitute goods or services; loss of use, data, or profits; or business interruption) however caused and on any theory of liability, whether in contract, strict liability, or tort (including negligence or otherwise) arising in any way out of the use of this software, even if advised of the possibility of such damage.

### DSNet `src/kts/` notice (LEAR)

The file `src/kts/LICENSE` in the DSNet repository reads, in full:

    #### DISCLAIMER
    This kts library is downloaded from:
    - http://lear.inrialpes.fr/software
    - http://pascal.inrialpes.fr/data2/potapov/med_summaries/kts_ver1.1.tar.gz

    I just modified the original code to remove weave dependecy. Please follow the
    original LICENSE from LEAR if you are using kts.

The original LEAR licence text was not present in the local copy and is not reproduced here.

## 5. Where each ported function comes from

Per this project's own `ARCHITECTURE.md`, `STAGE2_FINAL_REPORT.md`, and `OPENUVS_M5_M6_CLOSURE_REPORT.md`, the following functions are disclosed as **ported (reimplemented against a verified equivalence standard), not imported as a library dependency**, from this project's own earlier research-pipeline source files (not part of this repository):

| OpenUVS function(s) | Ported from (project-internal path) |
|---|---|
| `_upsample_scores` / `_frame_scores_to_seg_scores` (prediction normalization) | `outputs/stage8d_experiment1/scripts/real_data_scoring.py`, which replicates DSNet `vsumm_helper.get_keyshot_summ` |
| F1 scoring (method score **S**, random-baseline score **F**) | `outputs/stage8d_experiment1/scripts/real_data_scoring.py`'s `get_summ_f1score_real()` and related functions |
| PoR / PoH computation (`_por()` / `_poh()`) | `outputs/stage8b_por_poh/por_poh.py` |
| Nested-bootstrap PoR uncertainty estimation | `outputs/stage8b_por_poh/por_poh.py`'s `_nested_bootstrap_por()` |
| 0/1 knapsack solver (`_knapsack_select`) | `outputs/stage8b_por_poh/random_baseline.py`'s `knapsack_select()` |

Each port is accompanied, in this project's own stage reports, by an equivalence check against its source. Those checks establish that the port behaves identically to its source, not that the source's own upstream licensing has been cleared.

## 6. Open items and status

1. **Authorship of the Stage 8B scripts.** Resolved as a provenance statement, not as an authorship claim. The Stage 8B binary F1 scoring, vectorised NumPy 0/1 knapsack, keyshot generation and Algorithm 1 random-baseline execution are a project-internal implementation of the preregistered mathematical specification. Their development and native verification are documented in the Stage 8B records (`TEST_REPORT.md`), which are kept unaltered; this notice makes no further claim about how the individual routines were first written. Supporting records: an independent pure-Python brute-force reference implementation, dedicated test coverage, native execution and verification, and a source-comparison audit of 451 Python files from the locally available upstream repositories, which identified no matching third-party implementation. The audit is limited to that examined corpus and does not show originality across the public internet. No Stage 8B code is attributed to DSNet or any other project. Stage 8D keeps its separately established DSNet derivation (sections 2 to 4) and calls the Stage 8B functions without modifying them. Earlier status, kept as history: "partly resolved, needs confirmation from the authors" (before the provenance audit of 2026-12-17). Intermediate wordings of this item were replaced by the neutral wording above.
2. **Upstream terms if any further adaptation exists.** If a component were found to adapt CA-SUM or XAI-SUM code, it could not be offered under MIT terms without that holder's permission. No such component was found.
3. **K. Zhou's repository.** Resolved on present evidence. No code from it was found in OpenUVS. Its licence is reported as MIT by repository metadata; the licence file itself was not read. VASNet's `knapsack.py` credits Kaiyang Zhou, and VASNet's README says two of its files were copied from that repository, but OpenUVS uses none of them.
4. **XAI-SUM pretrained weights.** Not resolvable from here. The XAI-SUM repository page and the local copy show no separate terms for the `pretrained_models/` folder, so only the repository's non-commercial licence is on record. Treat the weights as non-commercial. Only the authors (CERTH-ITI) can clarify. OpenUVS neither bundles nor redistributes them.
5. **KTS / LEAR.** Not applicable to OpenUVS, which does not use or bundle KTS. The original LEAR licence text could not be found online and is not in the local copies. It would be needed only if KTS is added later.
6. **Dataset rights.** Partly resolved. The sources the authors used are documented in section 7. Kaggle shows the licence of both pages as Unknown, the official SumMe terms are still unconfirmed and no licence is stated for the TVSum annotations. This repository states no dataset licence and redistributes no dataset files.
7. **XAI-SUM repository URL.** Resolved: https://github.com/e-apostolidis/XAI-SUM.

## 7. Dataset sources used by the authors

The two sources below are public Kaggle dataset pages that could be downloaded without any request. The authors downloaded them and used them for academic research and for evaluating OpenUVS. This repository does not contain or redistribute any of these files.

### 7.1 HDF5 benchmark files (reference data)

| Item | Record |
|---|---|
| Kaggle page | https://www.kaggle.com/datasets/georgelifinrell/summe-video-summarization |
| Title shown | Video Summarization Dataset - (SumMe,TVSum,OVP,YT) |
| Uploader | Kaggle user GeorgeLifinRell |
| Kaggle licence field | Unknown |
| Contents listed on the page | Four HDF5 files, `eccv16_dataset_summe_google_pool5.h5`, `eccv16_dataset_tvsum_google_pool5.h5`, `eccv16_dataset_ovp_google_pool5.h5` and `eccv16_dataset_youtube_google_pool5.h5`, and a `readme.txt` describing the per-video layout (features, ground-truth scores, user summaries, change points, frame counts and sampled-frame positions). |
| Used by the authors | The SumMe and TVSum files only |
| SumMe file | 37,099,544 bytes, SHA-256 `db3816d2504f322c1107fd5e4d8d612380b1f3ca9cb1e5ce06a113f6515ab278` |
| TVSum file | 125,126,256 bytes, SHA-256 `ec9cbcc715887d30ba2ad46764cb810f07eb6d6241e96c0eac5fca51d398228b` |

The file names refer to ECCV 2016 and to GoogLeNet pool5 features. The same layout is used by the DR-DSN project and read by DSNet. The OVP and YouTube files are on the page but were not used.

### 7.2 Original videos

| Item | Record |
|---|---|
| Kaggle page | https://www.kaggle.com/datasets/python16/summe-videos-and-tvsum-videos |
| Title shown | SumMe videos And TVSum videos |
| Uploader | Kaggle user python16 (from the page address) |
| Kaggle licence field | Unknown |
| Description on the page | A merged collection of the SumMe and TVSum benchmark video datasets, 75 videos in total (SumMe 25, TVSum 50). |
| Contents listed on the page | Two folders, `SumMeFrames` and `TVSum videos` (50 files) |
| The authors' copy | 25 SumMe videos (`.mp4`) with an annotation spreadsheet `_annotation_with_label.xlsx` in the same folder, and 50 TVSum `.mp4` videos |

### 7.3 Uploader acknowledgements

Kaggle credits the uploaders by account name (GeorgeLifinRell and python16), and OpenUVS credits them here. In the page text the maintainers reviewed, neither uploader states an acknowledgement, citation request or licence of their own. The `readme.txt` of the first page was seen only in part. If either page does state an acknowledgement or citation request, it should be followed and added here.

### 7.4 What the Kaggle licence field means here

Kaggle's licence field reads Unknown for both pages. This file records exactly that. Public availability does not make the data public domain, and it does not show that either uploader, or the original rights holders, granted any permission. Individual permission from the uploaders was not obtained and is not claimed. The pages are recorded as the sources the authors used, not as grants of rights. The maintainers are not asking the uploaders for permission for this use. Anyone who plans to redistribute these files or use them commercially should check the original terms in section 7.5 first.

### 7.5 Original dataset terms (known, separate from Kaggle)

- **TVSum.** The authors' repository (https://github.com/yalesong/tvsum) states that the videos come with the Creative Commons CC-BY 3.0 licence, so attribution to the original video creators is expected. It states no licence for the annotations, has no LICENSE file, and asks that the CVPR 2015 paper be cited.
- **SumMe.** The official terms were not retrieved. A third-party dataset listing describes SumMe as non-commercial; this is unverified. SumMe videos are personal videos taken from YouTube, so the copyright in the video content stays with their original creators.

### 7.6 Original research to cite

- Gygli, M., Grabner, H., Riemenschneider, H., Van Gool, L. "Creating Summaries from User Videos." ECCV 2014 (SumMe).
- Song, Y., Vallmitjana, J., Stent, A., Jaimes, A. "TVSum: Summarizing Web Videos Using Titles." CVPR 2015, pp. 5179-5187 (TVSum).
- Zhou, K., Qiao, Y., Xiang, T. "Deep Reinforcement Learning for Unsupervised Video Summarization with Diversity-Representativeness Reward." AAAI 2018 (the DR-DSN project whose data layout the HDF5 files follow).
- De Avila, S. E. F., Lopes, A. P. B., da Luz, A., de Albuquerque Araujo, A. "VSUMM: A mechanism designed to produce static video summaries and a novel evaluation method." Pattern Recognition Letters 32(1), 2011 (OVP and YouTube data on the first page).

### 7.7 Remaining uncertainties

- The Kaggle licence is Unknown for both pages, and whether the uploaders were entitled to redistribute the data is not established.
- The official SumMe terms are unconfirmed, and no licence is stated for the TVSum annotations. No permission has been requested or obtained; drafts are in `research/ca-sum-protocol-sensitivity/provenance/PERMISSION_REQUEST_DRAFTS.md` (not sent).
- The LEAR licence text for KTS could not be located. OpenUVS does not contain or run KTS.
- The XAI-SUM checkpoints are covered by the XAI-SUM `LICENSE.md` (academic, non-commercial use only), and the CA-SUM models on Zenodo carry the same statement. They are not redistributed here.
- Resolved in N2: the HDF5 files are byte-identical to the files packed in the CA-SUM and XAI-SUM repositories (SHA-256 in `research/ca-sum-protocol-sensitivity/provenance/DATASET_PROVENANCE.md`). The SumMe reference summaries have not been compared with the original ETH ground truth.
- The origin of the annotation spreadsheet in the SumMe video folder is not recorded.

### 7.8 Repository scan

A scan of the 274 tracked files found no dataset, video, feature, weight, archive or annotation file and no KTS source. The asset-by-asset record is `research/ca-sum-protocol-sensitivity/provenance/LICENSING_RECORD.md`.

## How to help close this

If you can clarify the terms of the XAI-SUM weights or the SumMe data, please open a GitHub issue or pull request referencing this file.
