"""Network statistics and community detection for the Guanlong dataset."""
import json
import os
from collections import Counter

import networkx as nx
import pandas as pd

OUT = r"data/processed"
ART = r"artifacts"

nodes = pd.read_csv(os.path.join(OUT, "nodes.csv"))
edges = pd.read_csv(os.path.join(OUT, "edges.csv"))
edges = edges[edges["kind"] == "kin"]

G = nx.Graph()
for _, r in edges.iterrows():
    a, b = int(r["source"]), int(r["target"])
    if G.has_edge(a, b):
        G[a][b]["weight"] += 1
        G[a][b]["layers"] = G[a][b]["layers"] + "+" + str(r["layer"])
    else:
        G.add_edge(a, b, weight=1, layers=str(r["layer"]), kind=str(r["kind"]))

# drop isolates so that the statistics match the kinship-only network in the report
G.remove_nodes_from(list(nx.isolates(G)))

lines = []
lines.append(f"nodes={G.number_of_nodes()} edges={G.number_of_edges()}")
lines.append(f"density={nx.density(G):.2e}")
comps = sorted(nx.connected_components(G), key=len, reverse=True)
lines.append(f"components={len(comps)} giant={len(comps[0])} "
             f"({len(comps[0])/G.number_of_nodes():.1%})")
lines.append("top component sizes: " + ", ".join(str(len(c)) for c in comps[:10]))
deg = dict(G.degree())
lines.append(f"mean degree={sum(deg.values())/len(deg):.2f} max degree={max(deg.values())}")
lines.append(f"isolates={sum(1 for v in deg.values() if v==0)}")

H = G.subgraph(comps[0]).copy()
lines.append(f"giant: nodes={H.number_of_nodes()} edges={H.number_of_edges()} "
             f"density={nx.density(H):.2e}")

lines.append("computing clustering ...")
lines.append(f"avg clustering (giant)={nx.average_clustering(H):.4f}")

lines.append("computing louvain ...")
parts = nx.community.louvain_communities(H, weight="weight", seed=42)
parts = sorted(parts, key=len, reverse=True)
Q = nx.community.modularity(H, parts, weight="weight")
lines.append(f"communities={len(parts)} modularity={Q:.4f}")
lines.append("sizes: " + ", ".join(str(len(p)) for p in parts[:15]))

# community table
COMPOUND = ["宇文", "獨孤", "長孫", "侯莫陳", "豆盧", "賀蘭", "尉遲", "公孫", "司馬",
            "上官", "皇甫", "令狐", "夏侯", "諸葛", "歐陽", "慕容", "拓跋", "乞伏",
            "沮渠", "禿髮", "万俟", "赫連", "爾朱", "斛斯", "庫狄", "閻", "竇"]


def surname(name):
    if not isinstance(name, str) or not name:
        return "?"
    for s in COMPOUND:
        if name.startswith(s):
            return s
    return name[0]


rows = []
for i, part in enumerate(parts):
    sub = nodes[nodes["id"].isin(part)]
    sur = Counter(surname(n) for n in sub["name_chn"])
    reg = sub["macro_region"].value_counts()
    rows.append({
        "community": i,
        "size": len(part),
        "top_surnames": "; ".join(f"{k}:{v}" for k, v in sur.most_common(6)),
        "regions": "; ".join(f"{k}:{v}" for k, v in reg.head(4).items()),
        "guanlong_share": round(reg.get("Guanlong", 0) / max(len(sub), 1), 3),
        "east_share": round(reg.get("East", 0) / max(len(sub), 1), 3),
        "jiangnan_share": round(reg.get("Jiangnan", 0) / max(len(sub), 1), 3),
        "top_office_share": round(sub["top_office"].mean(), 3),
    })
ct = pd.DataFrame(rows)
ct.to_csv(os.path.join(ART, "communities.csv"), index=False, encoding="utf-8-sig")
lines.append("\ncommunity table (top 12):\n" + ct.head(12).to_string(index=False))

part_of = {}
for i, part in enumerate(parts):
    for v in part:
        part_of[v] = i

# roster positions
roster = pd.read_csv(os.path.join(OUT, "roster.csv"))
rmap = {int(r.id): r.name for r in roster.itertuples() if pd.notna(r.id)}
lines.append("\nroster nodes in giant component / community:")
for pid, nm in rmap.items():
    if pid in part_of:
        size = len(parts[part_of[pid]])
        lines.append(f"  {nm} ({pid}): community {part_of[pid]} size {size}")
    else:
        lines.append(f"  {nm} ({pid}): not in giant component")

# top degree nodes
top = sorted(deg.items(), key=lambda x: -x[1])[:25]
name = dict(zip(nodes["id"], nodes["name_chn"]))
lines.append("\ntop degree:")
for pid, d in top:
    lines.append(f"  {name.get(pid,'?')} ({pid}) degree={d}")

with open(os.path.join(ART, "network_stats.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("\n".join(lines))
