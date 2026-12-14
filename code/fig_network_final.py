"""Final PPT-style figure: one layout, two colourings (community vs region)."""
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
import networkx as nx
import numpy as np
import pandas as pd
import sqlite3

OUT = r"data/processed"
FIG = r"figures"
DB = r"data/raw/cbdb/cbdb_20261128.sqlite3"

nodes = pd.read_csv(os.path.join(OUT, "nodes.csv")).set_index("id")
plt.rcParams.update({"font.family": "Microsoft YaHei", "font.size": 9})

REGION_COLOR = {"Guanlong": "#b2182b", "East": "#2166ac", "Jiangnan": "#1b7837",
                "Bashu": "#762a83", "Lingnan": "#e08214", "Other": "#666666",
                "Unknown": "#c8c8c8"}


def central_office_graph(max_holders=40):
    con = sqlite3.connect(DB)
    post = pd.read_sql_query(
        """
        SELECT p.c_personid AS pid, p.c_office_id AS oid, o.c_office_chn AS office
        FROM POSTED_TO_OFFICE_DATA p
        JOIN OFFICE_CODES o ON o.c_office_id=p.c_office_id
        JOIN BIOG_MAIN b ON b.c_personid=p.c_personid
        WHERE b.c_index_year BETWEEN 450 AND 780 AND p.c_office_id>0
        """, con)
    post = post[post["pid"].isin(nodes.index)]
    LOCAL = ["刺史", "太守", "縣令", "縣尉", "縣丞", "參軍", "司馬", "長史", "別駕",
             "主簿", "節度使", "觀察使", "都督", "州", "郡", "鎮", "戍", "縣",
             "尉", "丞", "尹", "錄事", "判官", "推官", "巡官"]

    def central(name):
        if not isinstance(name, str) or "未詳" in name or "未知" in name:
            return False
        return not any(x in name for x in LOCAL)

    by = defaultdict(set)
    for r in post.itertuples():
        if central(r.office):
            by[r.oid].add(r.pid)
    G = nx.Graph()
    for oid, people in by.items():
        k = len(people)
        if k < 2 or k > max_holders:
            continue
        pl = list(people)
        # unweighted co-service counts: each shared central office adds 1
        w = 1.0
        for i in range(k):
            for j in range(i + 1, k):
                a, b = pl[i], pl[j]
                if G.has_edge(a, b):
                    G[a][b]["weight"] += w
                else:
                    G.add_edge(a, b, weight=w)
    return G


def backbone(G, k=5):
    keep = set()
    for n in G.nodes:
        for m, _ in sorted(G[n].items(), key=lambda x: -x[1].get("weight", 0))[:k]:
            keep.add((min(n, m), max(n, m)))
    H = nx.Graph()
    for a, b in keep:
        H.add_edge(a, b, weight=G[a][b]["weight"])
    return H


# pool = top 320 by weighted degree; backbone; top 250
O = central_office_graph(40)
wdeg = dict(O.degree(weight="weight"))
pool = [x for x, _ in sorted(wdeg.items(), key=lambda z: -z[1])[:320]]
S = O.subgraph(pool).copy()
S = S.subgraph(max(nx.connected_components(S), key=len)).copy()
B = backbone(S, 5)
B = B.subgraph(max(nx.connected_components(B), key=len)).copy()
d = dict(B.degree(weight="weight"))
keep = [x for x, _ in sorted(d.items(), key=lambda z: -z[1])[:250]]
B = B.subgraph(keep).copy()
B = B.subgraph(max(nx.connected_components(B), key=len)).copy()

parts = sorted(nx.community.louvain_communities(B, weight="weight", seed=42),
               key=len, reverse=True)
part_of = {v: i for i, p in enumerate(parts) for v in p}
Q = nx.community.modularity(B, parts, weight="weight")
deg = dict(B.degree())
bc = nx.betweenness_centrality(B, weight=None)

pos = nx.spring_layout(B, k=1.45 / np.sqrt(len(B)), iterations=400, seed=7,
                       weight="weight")

cmap = plt.cm.tab20(np.linspace(0, 1, 20))
fig, axes = plt.subplots(1, 2, figsize=(13.5, 7.2))

for ax, mode in zip(axes, ["community", "region"]):
    for a, b in B.edges():
        ax.plot([pos[a][0], pos[b][0]], [pos[a][1], pos[b][1]],
                color="#9e9e9e", linewidth=0.45, alpha=0.30, zorder=1)
    xs = [pos[n][0] for n in B.nodes]
    ys = [pos[n][1] for n in B.nodes]
    if mode == "community":
        cols = [cmap[part_of[n] % 20] for n in B.nodes]
        ecols = "white"
    else:
        cols = [REGION_COLOR.get(nodes.loc[n, "macro_region"], "#c8c8c8")
                if n in nodes.index else "#c8c8c8" for n in B.nodes]
        ecols = "white"
    sizes = [45 + 14 * np.sqrt(deg[n]) for n in B.nodes]
    ax.scatter(xs, ys, s=sizes, c=cols, edgecolors=ecols, linewidths=0.7, zorder=2)

    if mode == "community":
        top = sorted(bc, key=lambda n: -bc[n])[:10]
        for n in top:
            if n not in nodes.index:
                continue
            nm = str(nodes.loc[n, "name_chn"])
            if len(nm) > 7:
                nm = nm[:7] + "…"
            ax.annotate(nm, pos[n], xytext=(5, 3), textcoords="offset points",
                        fontsize=8, zorder=3,
                        path_effects=[pe.withStroke(linewidth=2.5, foreground="white")])

    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)

axes[0].set_title("(a) Colour = Louvain community", fontsize=10)
axes[1].set_title("(b) Colour = regional origin", fontsize=10)

handles = [Line2D([0], [0], marker="o", color="w", label=k, markerfacecolor=v,
                  markeredgecolor="white", markersize=9)
           for k, v in REGION_COLOR.items() if k in ("Guanlong", "East", "Jiangnan", "Unknown")]
fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, fontsize=9,
           bbox_to_anchor=(0.5, 0.01))
fig.suptitle(
    "Figure 4. Illustrative 250-person subgraph: communities are not regions\n"
    "Each node keeps its 5 strongest central-office ties; the full network has 3,469 nodes; "
    f"n={B.number_of_nodes()}, e={B.number_of_edges()}, modularity Q={Q:.2f}", fontsize=11, y=0.99)
plt.tight_layout(rect=[0, 0.06, 1, 0.93])
plt.savefig(os.path.join(FIG, "fig4_network_fixed.png"), dpi=300, bbox_inches="tight")
print(f"saved: n={B.number_of_nodes()} e={B.number_of_edges()} Q={Q:.3f} communities={len(parts)}")
