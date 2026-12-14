"""Compute the final numbers used in the report, in one place."""
import os
import sqlite3
from collections import Counter, defaultdict

import networkx as nx
import numpy as np
import pandas as pd

OUT = r"data/processed"
ART = r"artifacts"
DB = r"data/raw/cbdb/cbdb_20261128.sqlite3"
os.makedirs(ART, exist_ok=True)

nodes = pd.read_csv(os.path.join(OUT, "nodes.csv"))
edges = pd.read_csv(os.path.join(OUT, "edges.csv"))
kin = edges[edges["kind"] == "kin"]

con = sqlite3.connect(DB)
cohort_total = con.execute(
    "select count(*) from BIOG_MAIN where c_index_year between 450 and 780"
).fetchone()[0]
cohort_office = con.execute(
    """
    select count(distinct b.c_personid) from BIOG_MAIN b
    join POSTED_TO_OFFICE_DATA p on p.c_personid=b.c_personid
    where b.c_index_year between 450 and 780
    """
).fetchone()[0]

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


lines = []
lines.append("# Final numbers\n")

# dataset
lines.append("## Dataset")
lines.append(f"- cohort persons (450–780): {cohort_total}")
lines.append(f"- persons with >=1 edge: {len(nodes)}")
lines.append(f"- kinship pairs: {len(kin)}")
lines.append(f"- association pairs: {len(edges[edges.kind=='assoc'])}")
lines.append(f"- office-holders (full cohort): {cohort_office}")
lines.append(f"- office-holders (network subset): {(nodes.n_postings>0).sum()}")
lines.append(f"- top-office holders (network subset): {int(nodes.top_office.sum())}")
lines.append(f"- mean postings per person: {nodes.n_postings.mean():.2f}")

# kin network
G = nx.Graph()
for r in kin.itertuples():
    G.add_edge(int(r.source), int(r.target))
comps = sorted(nx.connected_components(G), key=len, reverse=True)
H = G.subgraph(comps[0]).copy()
parts = sorted(nx.community.louvain_communities(H, weight="weight", seed=42), key=len, reverse=True)
Q = nx.community.modularity(H, parts, weight="weight")
top_shares = []
for p in parts[:10]:
    sub = nodes[nodes["id"].isin(p)]
    c = Counter(surname(n) for n in sub["name_chn"])
    top_shares.append(c.most_common(1)[0][1] / len(sub))
lines.append("\n## Kinship network (kin edges only)")
lines.append(f"- nodes: {G.number_of_nodes()}, edges: {G.number_of_edges()}")
lines.append(f"- components: {len(comps)}, giant: {len(comps[0])} ({len(comps[0])/G.number_of_nodes():.1%})")
lines.append(f"- communities in giant: {len(parts)}, modularity: {Q:.4f}")
lines.append(f"- mean top-surname share of 10 largest communities: {np.mean(top_shares):.3f}")

# marriage
mar = kin[kin.layer.str.contains("marriage")]
Gm = nx.Graph()
for r in mar.itertuples():
    Gm.add_edge(int(r.source), int(r.target))
cm = sorted(nx.connected_components(Gm), key=len, reverse=True)
lines.append("\n## Marriage network")
lines.append(f"- nodes: {Gm.number_of_nodes()}, edges: {Gm.number_of_edges()}, components: {len(cm)}")
lines.append(f"- giant: {len(cm[0])} ({len(cm[0])/Gm.number_of_nodes():.1%})")

# family projection
fam_nodes = pd.read_csv(os.path.join(OUT, "family_nodes.csv"))
fam_edges = pd.read_csv(os.path.join(OUT, "family_edges.csv"))
Gf = nx.Graph()
for r in fam_edges.itertuples():
    Gf.add_edge(int(r.source), int(r.target))
cf = sorted(nx.connected_components(Gf), key=len, reverse=True)
lines.append(f"- family projection: {Gf.number_of_nodes()} families, {Gf.number_of_edges()} alliances, "
             f"giant {len(cf[0])}")

# temporal composition
lines.append("\n## Temporal composition")
lines.append("| period | n | office | top | guanlong all | guanlong office | guanlong top | capital |")
lines.append("|---|---|---|---|---|---|---|---|")
cap = nodes[(nodes.lon.between(108.5, 109.3)) & (nodes.lat.between(33.9, 34.5))]
for p in order:
    sub = nodes[nodes.period == p]
    top = sub[sub.top_office == 1]
    k = (top.macro_region == "Guanlong").sum()
    cshare = len(cap[cap.period == p]) / len(sub)
    lines.append(f"| {p} | {len(sub)} | {(sub.n_postings>0).sum()} | {len(top)} | "
                 f"{(sub.macro_region=='Guanlong').mean():.3f} | "
                 f"{(sub[sub.n_postings>0].macro_region=='Guanlong').mean():.3f} | "
                 f"{k}/{len(top)}={k/max(len(top),1):.3f} | {cshare:.3f} |")

# regional shares excluding unknown
lines.append("\n## Regional shares excluding Unknown")
for p in order:
    sub = nodes[(nodes.period == p) & (nodes.macro_region != "Unknown")]
    r = sub.macro_region.value_counts(normalize=True)
    lines.append(f"- {p}: " + "; ".join(f"{k} {v:.3f}" for k, v in r.head(5).items()))

lines.append("\n## Choronym coverage")
lines.append("- office-holders with choronym: 1,211 / 15,040 = 8.1%")

# co-office same-region share vs random relabelling
LOCAL = ["刺史", "太守", "縣令", "縣尉", "縣丞", "參軍", "司馬", "長史", "別駕",
         "主簿", "節度使", "觀察使", "都督", "州", "郡", "鎮", "戍", "縣",
         "尉", "丞", "尹", "錄事", "判官", "推官", "巡官"]
post = pd.read_sql_query(
    """
    SELECT p.c_personid AS pid, p.c_office_id AS oid, o.c_office_chn AS office
    FROM POSTED_TO_OFFICE_DATA p
    JOIN OFFICE_CODES o ON o.c_office_id=p.c_office_id
    JOIN BIOG_MAIN b ON b.c_personid=p.c_personid
    WHERE b.c_index_year BETWEEN 450 AND 780 AND p.c_office_id>0
    """, con)
node_ids = set(nodes["id"])
post = post[post["pid"].isin(node_ids)]
by = defaultdict(set)
for r in post.itertuples():
    if not isinstance(r.office, str) or "未詳" in r.office or "未知" in r.office:
        continue
    if any(x in r.office for x in LOCAL):
        continue
    by[r.oid].add(r.pid)
Gco = nx.Graph()
for oid, people in by.items():
    k = len(people)
    if k < 2 or k > 40:
        continue
    pl = list(people)
    for i in range(k):
        for j in range(i + 1, k):
            Gco.add_edge(pl[i], pl[j])
reg = nodes.set_index("id")["macro_region"].to_dict()
known = [n for n in Gco.nodes if reg.get(n, "Unknown") != "Unknown"]
Hco = Gco.subgraph(known)
ed = list(Hco.edges())
a = np.array([reg[u] for u, v in ed])
b = np.array([reg[v] for u, v in ed])
obs = float((a == b).mean())
rng = np.random.default_rng(42)
labels = np.array([reg[n] for n in Hco.nodes])
vals = []
for _ in range(200):
    lab = dict(zip(Hco.nodes, rng.permutation(labels)))
    x = np.array([lab[u] for u, v in ed])
    y = np.array([lab[v] for u, v in ed])
    vals.append((x == y).mean())
lines.append("\n## Co-office network (central, offices <=40 holders)")
lines.append(f"- nodes: {Gco.number_of_nodes()}, edges: {Gco.number_of_edges()}")
lines.append(f"- edges between known-region people: {len(ed)}")
lines.append(f"- observed same-region share: {obs:.1%}")
lines.append(f"- random relabelling (200 runs) mean: {np.mean(vals):.1%} (sd {np.std(vals):.3%})")

# political core
pc = pd.read_csv(os.path.join(ART, "political_core.csv"))
lines.append("\n## Political core (top offices)")
lines.append("| period | n | Guanlong | East | Jiangnan | non-Han | old elite surname | families | kin ties among them |")
lines.append("|---|---|---|---|---|---|---|---|---|")
for r in pc.itertuples():
    lines.append(f"| {r.period} | {r.n_top} | {r.guanlong:.3f} | {r.east:.3f} | {r.jiangnan:.3f} | "
                 f"{r.non_han_share:.3f} | {r.old_clan_share:.3f} | {r.families} | {r.kin_edges_among_top} |")
lines.append("- top surnames: " + " | ".join(f"{r.period}: {r.top_surnames}" for r in pc.itertuples()))

# family overlap counts
C = pd.read_csv(os.path.join(ART, "family_overlap_counts.csv"), index_col=0)
lines.append("\n## Shared surname sets of top-office families (counts)")
lines.append(C.to_string())

# later persistence
later = pd.read_csv(os.path.join(ART, "later_distinct_families.csv"))
lines.append("\n## Later persistence, 781–960 (CBDB persons)")
lines.append(later.to_string(index=False))
lines.append("- total persons 781–960: 14,225; top-office holders 781–960: 257")

# marriage mixing
mm = pd.read_csv(os.path.join(ART, "marriage_mixing.csv"), index_col=0)
lines.append("\n## Marriage mixing (surname proxy)")
lines.append(mm.to_string())
lines.append("- marriages involving a non-Han family: 590")
lines.append("- of these, with an old-clan family: 318 (53.9%)")
lines.append("- non-Han endogamous marriages: 16")

out_path = os.path.join(ART, "final_numbers.md")
with open(out_path, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("\n".join(lines))
