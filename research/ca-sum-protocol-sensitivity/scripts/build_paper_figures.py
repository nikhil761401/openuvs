"""Draw the two paper figures from the stored Stage 9 CSVs (no values are typed in).
Fig. A: segmentation sensitivity (benchmark vs fixed-length), Fig. B: summary-budget sensitivity.
Usage: python build_paper_figures.py --results ../results --out ../figures
Research reproduction script, not part of the general-purpose OpenUVS package."""
import argparse, csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ap = argparse.ArgumentParser(); ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args(); R, O = Path(a.results), Path(a.out); O.mkdir(parents=True, exist_ok=True)
def rd(p):
    with open(R / p, newline="") as f: return list(csv.DictReader(f))
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 6.5, "axes.linewidth": 0.6, "axes.labelsize": 6.5,
                     "xtick.labelsize": 6, "ytick.labelsize": 6, "legend.fontsize": 5.8, "lines.linewidth": 0.9,
                     "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})
COL = {"SumMe": "#0072B2", "TVSum": "#D55E00"}
DS = ("SumMe", "TVSum")

# ---------- Fig. A: segmentation ----------
cs = rd("fixed_length/comparison_per_split.csv")
fig, axes = plt.subplots(2, 2, figsize=(3.5, 3.9), sharey="row")
rows = (("S", "F-measure S (mean of videos)", (0, 0.8)), ("PoR", "PoR (S / F x 100)", (0, 180)))
for j, d in enumerate(DS):
    s = [r for r in cs if r["dataset"] == d]
    for i, (k, lab, yl) in enumerate(rows):
        ax = axes[i, j]
        b = np.array([float(r[k + "_benchmark"]) for r in s]); f = np.array([float(r[k + "_fixed"]) for r in s])
        for bb, ff in zip(b, f): ax.plot([0, 1], [bb, ff], color=COL[d], alpha=0.35, lw=0.7)
        ax.scatter(np.zeros(5), b, s=9, color=COL[d], zorder=3, label="split")
        ax.scatter(np.ones(5), f, s=9, color=COL[d], zorder=3, marker="s")
        for x, v in ((0, b), (1, f)):
            ax.hlines(v.mean(), x - 0.22, x + 0.22, color="black", lw=1.4, zorder=4, label="mean of 5 splits" if (x == 0 and i == 0 and j == 0) else None)
        if k == "S":
            fb = np.array([float(r["F_benchmark"]) for r in s]).mean(); ff_ = np.array([float(r["F_fixed"]) for r in s]).mean()
            ax.scatter([0, 1], [fb, ff_], s=16, facecolors="white", edgecolors="black", marker="D", lw=0.7, zorder=5,
                       label="random baseline F (mean)" if j == 0 else None)
        if k == "PoR": ax.axhline(100, color="grey", ls="--", lw=0.6)
        ax.set_xlim(-0.5, 1.5); ax.set_ylim(*yl)
        ax.set_xticks([0, 1]); ax.set_xticklabels(["benchmark\nchange points", "fixed\nlength"] if i == 1 else ["", ""])
        if j == 0: ax.set_ylabel(lab)
        if i == 0: ax.set_title(d, fontsize=7, color=COL[d], fontweight="bold")
        ax.text(0.5, 0.97, f"mean {b.mean():.3g} to {f.mean():.3g}", transform=ax.transAxes, ha="center", va="top", fontsize=5.6)
h, l = axes[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.005), fontsize=5.6, handletextpad=0.3, columnspacing=1.0)
fig.tight_layout(rect=(0, 0.04, 1, 1), h_pad=0.6, w_pad=0.6)
fig.savefig(O / "fig_segmentation_sensitivity.png", dpi=600); fig.savefig(O / "fig_segmentation_sensitivity.pdf"); plt.close(fig)

# ---------- Fig. B: budget ----------
BUD = (10, 15, 20, 30)
data = {b: rd(f"budget_{b}/per_split.csv") for b in BUD}
fig, axes = plt.subplots(1, 2, figsize=(3.5, 2.35))
for i, (k, lab, yl) in enumerate((("S", "F-measure S", (0, 0.8)), ("PoR", "PoR (S / F x 100)", (0, 160)))):
    ax = axes[i]
    ax.axvspan(13.5, 16.5, color="#E8E8E8", zorder=0)
    for d in DS:
        means = []
        for b in BUD:
            v = np.array([float(r[k]) for r in data[b] if r["dataset"] == d]); means.append(v.mean())
            ax.scatter(np.full(5, b) + (-0.35 if d == "SumMe" else 0.35), v, s=5, color=COL[d], alpha=0.45, zorder=2, lw=0)
        ax.plot(BUD, means, color=COL[d], marker="o", ms=3.2, zorder=3, label=d + " (mean of 5 splits)")
    if k == "PoR": ax.axhline(100, color="grey", ls="--", lw=0.6)
    ax.set_xticks(BUD); ax.set_xticklabels([f"{b}%" for b in BUD]); ax.set_xlim(8, 32); ax.set_ylim(*yl)
    ax.set_xlabel("summary budget"); ax.set_ylabel(lab)
    ax.text(15, yl[1] * 0.985, "15% control", ha="center", va="top", fontsize=5.4, color="#444444")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.005), fontsize=5.6)
fig.tight_layout(rect=(0, 0.07, 1, 1), w_pad=0.8)
fig.savefig(O / "fig_budget_sensitivity.png", dpi=600); fig.savefig(O / "fig_budget_sensitivity.pdf"); plt.close(fig)
print("figures written to", O)
