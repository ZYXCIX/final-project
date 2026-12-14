"""Final figures for the source-critical paper."""
import os
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

OUT = r"data/processed"
ART = r"artifacts"
FIG = r"figures"
os.makedirs(FIG, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

nodes = pd.read_csv(os.path.join(OUT, "nodes.csv"))
edges = pd.read_csv(os.path.join(OUT, "edges.csv"))
kin = edges[edges["kind"] == "kin"]
order = ["450-579", "580-617", "618-689", "690-780"]
nodes["period"] = pd.cut(nodes["index_year"], bins=[449, 579, 617, 689, 780], labels=order)

COMPOUND = ["宇文", "獨孤", "長孫", "侯莫陳", "豆盧", "賀蘭", "尉遲", "公孫", "司馬",
            "上官", "皇甫", "令狐", "夏侯", "諸葛", "歐陽", "慕容", "拓跋", "乞伏",
            "沮渠", "禿髮", "万俟", "赫連", "爾朱", "斛斯", "庫狄"]


def surname(name):
    if not isinstance(name, str) or not name:
        return "?"
    for s in COMPOUND:
        if name.startswith(s):
            return s
    return name[0]


# ---------------------------------------------------------------- fig 1 shares
piv = (nodes.groupby(["period", "macro_region"], observed=True).size()
       .unstack(fill_value=0)
       .reindex(columns=["Guanlong", "East", "Jiangnan", "Bashu", "Lingnan", "Other", "Unknown"],
                fill_value=0)
       .reindex(order))
share = piv.div(piv.sum(axis=1), axis=0)
ax = share.plot(kind="bar", stacked=True, figsize=(8, 4.2),
                color=["#b2182b", "#2166ac", "#4daf4a", "#984ea3", "#ff7f00", "#999999", "#dddddd"])
ax.set_ylabel("Share of persons")
ax.set_xlabel("Period (index year)")
ax.set_ylim(0, 1)
ax.set_title("Figure A1. Regional composition of the cohort (shares)")
ax.legend(title="Region", ncol=4, fontsize=8, loc="lower left")
ax.set_xticklabels(order, rotation=0)
plt.tight_layout()
plt.savefig(os.path.join(FIG, "appendix_composition.png"), dpi=300)
plt.close()

# ---------------------------------------------------------------- kin communities
G = nx.Graph()
for r in kin.itertuples():
    G.add_edge(int(r.source), int(r.target))
comps = sorted(nx.connected_components(G), key=len, reverse=True)
H = G.subgraph(comps[0]).copy()
parts = nx.community.louvain_communities(H, weight="weight", seed=42)
parts = sorted(parts, key=len, reverse=True)
print("giant", H.number_of_nodes(), "communities", len(parts),
      "Q", nx.community.modularity(H, parts, weight="weight"))

top_comms = parts[:15]
all_sur = Counter(surname(n) for n in nodes["name_chn"])
top_sur_names = [s for s, _ in all_sur.most_common(12)]
PINYIN = {"李": "Li", "王": "Wang", "張": "Zhang", "鄭": "Zheng", "崔": "Cui",
          "盧": "Lu", "韋": "Wei", "裴": "Pei", "劉": "Liu", "楊": "Yang",
          "竇": "Dou", "薛": "Xue", "唐": "Tang", "趙": "Zhao", "陳": "Chen",
          "高": "Gao", "元": "Yuan", "蕭": "Xiao", "武": "Wu", "蘇": "Su",
          "長孫": "Zhangsun", "宇文": "Yuwen", "獨孤": "Dugu", "豆盧": "Doulu"}
top_sur_labels = [PINYIN.get(s, s) for s in top_sur_names]

mat = np.zeros((len(top_comms), len(top_sur_names)))
meta = []
for i, p in enumerate(top_comms):
    sub = nodes[nodes["id"].isin(p)]
    c = Counter(surname(n) for n in sub["name_chn"])
    tot = len(sub)
    for j, s in enumerate(top_sur_names):
        mat[i, j] = c.get(s, 0) / tot
    top1 = c.most_common(1)[0]
    meta.append((len(sub), top1[0], top1[1] / tot))

fig, ax = plt.subplots(figsize=(9, 5.5))
im = ax.imshow(mat, cmap="Reds", aspect="auto", vmin=0, vmax=1)
ax.set_xticks(range(len(top_sur_names)))
ax.set_xticklabels(top_sur_labels, rotation=0)
ax.set_yticks(range(len(top_comms)))
ax.set_yticklabels([f"C{i+1} (n={meta[i][0]})" for i in range(len(top_comms))])
for i in range(mat.shape[0]):
    for j in range(mat.shape[1]):
        if mat[i, j] >= 0.02:
            ax.text(j, i, f"{mat[i,j]:.0%}", ha="center", va="center",
                    fontsize=7, color="black" if mat[i, j] < 0.5 else "white")
ax.set_xlabel("Surname")
ax.set_title("Figure 2. Kinship communities are surname lineages\n"
             "share of each community carrying a given surname (top 15 communities)")
fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02, label="share")
plt.tight_layout()
plt.savefig(os.path.join(FIG, "fig2_lineages.png"), dpi=300)
plt.close()

# ---------------------------------------------------------------- fig 3 marriage
mar = kin[kin["layer"].str.contains("marriage")]
vals = []
for label, sub in [("All\n450–780", nodes), ("Pre-Tang\n450–617", nodes[nodes.index_year <= 617]),
                   ("Tang\n618–780", nodes[nodes.index_year >= 618])]:
    ids = set(sub["id"])
    e = mar[mar["source"].isin(ids) & mar["target"].isin(ids)]
    g = nx.Graph()
    for r in e.itertuples():
        g.add_edge(int(r.source), int(r.target))
    comps = sorted(nx.connected_components(g), key=len, reverse=True) if g.number_of_nodes() else []
    vals.append({"cohort": label, "nodes": g.number_of_nodes(), "edges": g.number_of_edges(),
                 "giant": len(comps[0]) if comps else 0,
                 "share": (len(comps[0]) / g.number_of_nodes()) if g.number_of_nodes() else 0})
mv = pd.DataFrame(vals)
fig, ax = plt.subplots(figsize=(6, 4))
bars = ax.bar(mv["cohort"], mv["share"], color="#999999")
for b, g, n in zip(bars, mv["giant"], mv["nodes"]):
    ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.005,
            f"{g}/{n}", ha="center", fontsize=9)
ax.set_ylabel("Share of nodes in the largest component")
ax.set_ylim(0, 0.1)
ax.set_title("Figure 3. The marriage network does not connect")
plt.tight_layout()
plt.savefig(os.path.join(FIG, "fig3_marriage.png"), dpi=300)
plt.close()

print("done")
