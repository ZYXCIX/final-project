"""Figures for the political core, family change and later persistence."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ART = r"artifacts"
FIG = r"figures"
os.makedirs(FIG, exist_ok=True)

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False})

order = ["450-579", "580-617", "618-689", "690-780"]
pc = pd.read_csv(os.path.join(ART, "political_core.csv")).set_index("period").reindex(order)
C = pd.read_csv(os.path.join(ART, "family_overlap_counts.csv"), index_col=0).reindex(index=order, columns=order)
later = pd.read_csv(os.path.join(ART, "later_distinct_families.csv"))

# ---------------------------------------------------------------- fig 7
fig, axes = plt.subplots(1, 2, figsize=(11, 4.3))

ax = axes[0]
bottom = np.zeros(len(order))
colors = {"guanlong": "#b2182b", "east": "#2166ac", "jiangnan": "#1b7837", "unknown": "#c8c8c8"}
labels = {"guanlong": "Guanlong", "east": "East", "jiangnan": "Jiangnan", "unknown": "Unknown"}
for k in ["guanlong", "east", "jiangnan", "unknown"]:
    vals = pc[k].values
    ax.bar(order, vals, bottom=bottom, color=colors[k], label=labels[k])
    bottom += vals
ax.set_ylim(0, 1)
ax.set_ylabel("Share of top-office holders")
ax.set_title("(a) Regional composition of the political core")
ax.set_xticks(range(len(order)))
ax.set_xticklabels([f"{p}\n(n={int(n)})" for p, n in zip(order, pc["n_top"])], fontsize=8)
ax.legend(ncol=4, fontsize=7.5, frameon=False, loc="upper center",
          bbox_to_anchor=(0.5, -0.18))

ax = axes[1]
ax.plot(order, pc["old_clan_share"], marker="o", color="#4d4d4d", label="Old elite surname")
ax.plot(order, pc["non_han_share"], marker="s", color="#b2182b", label="Distinctive non-Han surname")
ax.set_ylim(0, 0.8)
ax.set_ylabel("Share of top-office holders")
ax.set_title("(b) Old elite and non-Han surnames")
ax.legend(frameon=False, fontsize=8)
ax.set_xticks(range(len(order)))
ax.set_xticklabels([f"{p}\n(n={int(n)})" for p, n in zip(order, pc["n_top"])], fontsize=8)

fig.suptitle("Figure 1. The political core: composition, not a closed kinship group", y=1.02)
plt.tight_layout()
plt.savefig(os.path.join(FIG, "fig1_political_core.png"), dpi=300, bbox_inches="tight")
plt.close()

# ---------------------------------------------------------------- fig 8
fig, axes = plt.subplots(1, 2, figsize=(11, 4.3))

ax = axes[0]
im = ax.imshow(C.values.astype(float), cmap="Blues", vmin=0, vmax=45)
ax.set_xticks(range(len(order)))
ax.set_xticklabels(order, rotation=20)
ax.set_yticks(range(len(order)))
ax.set_yticklabels(order)
for i in range(len(order)):
    for j in range(len(order)):
        ax.text(j, i, f"{int(round(C.values[i, j]))}", ha="center", va="center", fontsize=9,
                color="white" if C.values[i, j] > 24 else "black")
ax.set_title("(a) Shared families holding top offices")
fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02, label="Number of families")

ax = axes[1]
PY = {"宇文": "Yuwen", "獨孤": "Dugu", "長孫": "Zhangsun", "尉遲": "Yuchi",
      "豆盧": "Doulu", "侯莫陳": "Houmo Chen", "賀蘭": "Helan", "慕容": "Murong",
      "元": "Yuan", "韋": "Wei", "杜": "Du", "裴": "Pei", "柳": "Liu", "薛": "Xue",
      "楊": "Yang", "李": "Li", "崔": "Cui", "盧": "Lu", "鄭": "Zheng", "王": "Wang"}
later = later[later["persons_781_960"] > 0].copy()
later["label"] = later["surname"].map(PY).fillna(later["surname"])
later = later.sort_values("persons_781_960", ascending=True)
is_non_han = later["surname"].isin(["宇文", "獨孤", "長孫", "尉遲", "豆盧", "侯莫陳", "賀蘭", "慕容", "元"])
colors = ["#b2182b" if x else "#4393c3" for x in is_non_han]
ax.barh(later["label"], later["persons_781_960"], color=colors)
ax.set_xscale("log")
ax.set_xlabel("Persons in CBDB, 781–960 (log scale)")
ax.set_title("(b) Later persistence by family surname")
ax.tick_params(axis="y", labelsize=8)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color="#b2182b", label="Distinctive non-Han"),
                   Patch(color="#4393c3", label="Han / other")],
          frameon=False, fontsize=8, loc="lower right")

fig.suptitle("Figure 5. Core families change, and the military families fade", y=1.02)
plt.tight_layout()
plt.savefig(os.path.join(FIG, "fig5_family_change.png"), dpi=300, bbox_inches="tight")
plt.close()

print("saved fig1, fig5")
