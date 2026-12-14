"""Project person-level marriages onto patrilineal families (clans)."""
import os
from collections import Counter, defaultdict

import networkx as nx
import pandas as pd

DB = r"data/raw/cbdb/cbdb_20261128.sqlite3"
OUT = r"data/processed"
ART = r"artifacts"
os.makedirs(OUT, exist_ok=True)

import sqlite3
con = sqlite3.connect(DB)

Y0, Y1 = 450, 780

# father map (ego -> father) from code 75
father = {}
for pid, fid in con.execute(
    "select c_personid, c_kin_id from KIN_DATA where c_kin_code=75"
):
    father[pid] = fid

# also use inverse code 180 (father -> son)
for fid, pid in con.execute(
    "select c_personid, c_kin_id from KIN_DATA where c_kin_code=180"
):
    father.setdefault(pid, fid)

# person attributes
people = pd.read_sql_query(
    """
    SELECT b.c_personid AS id, b.c_name_chn AS name, b.c_female AS female,
           b.c_index_year AS year, b.c_index_addr_id AS addr_id,
           ad.x_coord AS lon, ad.y_coord AS lat
    FROM BIOG_MAIN b LEFT JOIN ADDR_CODES ad ON ad.c_addr_id=b.c_index_addr_id
    WHERE b.c_index_year BETWEEN ? AND ?
    """, con, params=(Y0, Y1))
people = people.set_index("id")

# climb paternal line (max 6 steps) to the top recorded ancestor
def top_ancestor(pid):
    seen = set()
    cur = pid
    for _ in range(6):
        f = father.get(cur)
        if not f or f in seen:
            break
        seen.add(f)
        cur = f
    return cur

fam_cache = {}
def family_of(pid):
    if pid in fam_cache:
        return fam_cache[pid]
    top = top_ancestor(pid)
    fam_cache[pid] = top
    return top

# marriages: code 135 -> (husband, wife); code 134 -> (husband, wife) reversed
marriages = []
for ego, kin in con.execute("select c_personid, c_kin_id from KIN_DATA where c_kin_code=135"):
    marriages.append((ego, kin))
for ego, kin in con.execute("select c_personid, c_kin_id from KIN_DATA where c_kin_code=134"):
    marriages.append((kin, ego))

# restrict to people in cohort (either spouse)
marriages = [(h, w) for h, w in marriages if h in people.index or w in people.index]

# husband family; wife natal family = family of her father (or of herself if no father)
fam_edges = Counter()
fam_people = defaultdict(set)
for h, w in marriages:
    if h not in people.index or w not in people.index:
        continue
    fh = family_of(h)
    # wife's natal family: her father if known, else her own paternal line
    fw = family_of(father.get(w, w))
    if fh == fw:
        continue
    fam_edges[(min(fh, fw), max(fh, fw))] += 1
    fam_people[fh].add(h)
    fam_people[fw].add(w)

# family labels
def family_label(fid):
    if fid in people.index:
        return people.loc[fid, "name"]
    return str(fid)

rows = []
for (a, b), w in fam_edges.items():
    rows.append({"source": a, "target": b, "weight": w})
fam = pd.DataFrame(rows)

# attributes: region of family head, size in cohort
def region(lon, lat):
    if pd.isna(lon) or pd.isna(lat):
        return "Unknown"
    if 105.0 <= lon <= 110.8 and 33.2 <= lat <= 36.9:
        return "Guanlong"
    if 92.0 <= lon < 105.0 and 33.0 <= lat <= 41.0:
        return "Guanlong"
    if 110.5 <= lon <= 114.2 and 34.3 <= lat <= 40.8:
        return "East"
    if 113.5 <= lon <= 120.5 and 34.8 <= lat <= 42.8:
        return "East"
    if 110.5 <= lon <= 116.2 and 32.3 <= lat <= 36.2:
        return "East"
    if 115.0 <= lon <= 123.0 and 34.3 <= lat <= 38.8:
        return "East"
    if 108.0 <= lon <= 123.0 and 22.0 <= lat < 33.0:
        return "Jiangnan"
    if 102.0 <= lon <= 110.0 and 28.0 <= lat < 33.0:
        return "Bashu"
    if 104.0 <= lon <= 120.5 and lat < 23.0:
        return "Lingnan"
    return "Other"

fam_nodes = []
for fid in set(fam["source"]) | set(fam["target"]):
    nm = family_label(fid)
    lon = people.loc[fid, "lon"] if fid in people.index else None
    lat = people.loc[fid, "lat"] if fid in people.index else None
    fam_nodes.append({
        "id": fid, "name": nm, "surname": nm[0] if nm else "?",
        "region": region(lon, lat), "n_people": len(fam_people.get(fid, [])),
    })
fam_nodes = pd.DataFrame(fam_nodes)

G = nx.Graph()
for r in fam_nodes.itertuples():
    G.add_node(int(r.id), name=r.name, region=r.region)
for r in fam.itertuples():
    G.add_edge(int(r.source), int(r.target), weight=int(r.weight))

lines = []
lines.append(f"marriages used: {len(marriages)}")
lines.append(f"family nodes: {G.number_of_nodes()} family edges: {G.number_of_edges()}")
comps = sorted(nx.connected_components(G), key=len, reverse=True)
lines.append(f"components={len(comps)} giant={len(comps[0])}")
if len(comps[0]) >= 3:
    H = G.subgraph(comps[0]).copy()
    lines.append(f"giant density={nx.density(H):.3e} avg_clustering={nx.average_clustering(H):.3f}")
    parts = nx.community.louvain_communities(H, weight="weight", seed=42)
    parts = sorted(parts, key=len, reverse=True)
    lines.append(f"communities={len(parts)} modularity={nx.community.modularity(H, parts, weight='weight'):.3f}")
    for i, p in enumerate(parts[:10]):
        sub = fam_nodes[fam_nodes["id"].isin(p)]
        reg = sub["region"].value_counts()
        lines.append(f"  C{i} n={len(p)} " + ";".join(f"{k}:{v}" for k, v in reg.head(4).items())
                     + " | top: " + ", ".join(sub.sort_values("n_people", ascending=False)["name"].head(6)))

top = sorted(G.degree(weight="weight"), key=lambda x: -x[1])[:15]
name = {r.id: r.name for r in fam_nodes.itertuples()}
lines.append("\ntop families by weighted degree:")
for fid, d in top:
    lines.append(f"  {name.get(fid)} ({fid}) wdeg={d} region={G.nodes[fid]['region']}")

fam.to_csv(os.path.join(OUT, "family_edges.csv"), index=False, encoding="utf-8-sig")
fam_nodes.to_csv(os.path.join(OUT, "family_nodes.csv"), index=False, encoding="utf-8-sig")
with open(os.path.join(ART, "family_network.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("\n".join(lines))
