"""Build the Guanlong network dataset from CBDB.

Outputs:
  data/processed/nodes.csv
  data/processed/edges.csv
  data/processed/roster.csv
  artifacts/dataset_summary.txt

Node cohort: persons with c_index_year between 450 and 780.
Edges: kinship (deduplicated, layered) and curated political association.
"""
import json
import os
import sqlite3

import pandas as pd

DB = r"data/raw/cbdb/cbdb_20261128.sqlite3"
OUT = r"data/processed"
ART = r"artifacts"
os.makedirs(OUT, exist_ok=True)
os.makedirs(ART, exist_ok=True)

Y0, Y1 = 450, 780

con = sqlite3.connect(DB)

# ---------------------------------------------------------------- nodes
nodes = pd.read_sql_query(
    """
    SELECT b.c_personid AS id,
           b.c_name_chn AS name_chn,
           b.c_name AS name,
           b.c_dy AS dy_code,
           d.c_dynasty AS dynasty,
           b.c_index_year AS index_year,
           b.c_birthyear AS birth,
           b.c_deathyear AS death,
           b.c_female AS female,
           b.c_choronym_code AS choronym_code,
           cc.c_choronym_desc AS choronym,
           b.c_index_addr_id AS addr_id,
           a.c_name_chn AS addr_name,
           a.x_coord AS lon,
           a.y_coord AS lat
    FROM BIOG_MAIN b
    LEFT JOIN DYNASTIES d ON d.c_dy = b.c_dy
    LEFT JOIN CHORONYM_CODES cc ON cc.c_choronym_code = b.c_choronym_code
    LEFT JOIN ADDR_CODES a ON a.c_addr_id = b.c_index_addr_id
    WHERE b.c_index_year BETWEEN ? AND ?
    """,
    con,
    params=(Y0, Y1),
)

off = pd.read_sql_query(
    """
    SELECT p.c_personid AS id,
           COUNT(*) AS n_postings,
           MAX(CASE WHEN o.c_office_chn LIKE '%宰相%'
                      OR o.c_office_chn LIKE '%中書令%'
                      OR o.c_office_chn LIKE '%侍中%'
                      OR o.c_office_chn LIKE '%僕射%'
                      OR o.c_office_chn LIKE '%平章事%'
                      OR o.c_office_chn LIKE '%尚書令%'
                    THEN 1 ELSE 0 END) AS top_office
    FROM POSTED_TO_OFFICE_DATA p
    JOIN OFFICE_CODES o ON o.c_office_id = p.c_office_id
    JOIN BIOG_MAIN b ON b.c_personid = p.c_personid
    WHERE b.c_index_year BETWEEN ? AND ?
    GROUP BY p.c_personid
    """,
    con,
    params=(Y0, Y1),
)
nodes = nodes.merge(off, on="id", how="left")
nodes["n_postings"] = nodes["n_postings"].fillna(0).astype(int)
nodes["top_office"] = nodes["top_office"].fillna(0).astype(int)

# region from index-address coordinates (transparent boxes; documented in README)
def region(lon, lat):
    if pd.isna(lon) or pd.isna(lat):
        return "Unknown"
    if 105.0 <= lon <= 110.8 and 33.2 <= lat <= 36.9:
        return "Guanzhong"
    if 92.0 <= lon < 105.0 and 33.0 <= lat <= 41.0:
        return "Longyou"
    if 110.5 <= lon <= 114.2 and 34.3 <= lat <= 40.8:
        return "Hedong"
    if 113.5 <= lon <= 120.5 and 34.8 <= lat <= 42.8:
        return "Hebei"
    if 110.5 <= lon <= 116.2 and 32.3 <= lat <= 36.2:
        return "Henan"
    if 115.0 <= lon <= 123.0 and 34.3 <= lat <= 38.8:
        return "Shandong"
    if 108.0 <= lon <= 123.0 and 22.0 <= lat < 33.0:
        return "Jiangnan"
    if 102.0 <= lon <= 110.0 and 28.0 <= lat < 33.0:
        return "Bashu"
    if 104.0 <= lon <= 120.5 and lat < 23.0:
        return "Lingnan"
    return "Other"


nodes["region"] = [region(x, y) for x, y in zip(nodes["lon"], nodes["lat"])]
nodes["macro_region"] = nodes["region"].map(
    lambda r: "Guanlong" if r in ("Guanzhong", "Longyou")
    else ("East" if r in ("Hedong", "Hebei", "Henan", "Shandong") else r)
)

# ---------------------------------------------------------------- kin edges
kin = pd.read_sql_query(
    """
    SELECT k.c_personid AS a,
           k.c_kin_id AS b,
           k.c_kin_code AS code,
           kc.c_kinrel AS rel,
           kc.c_kinrel_chn AS rel_chn
    FROM KIN_DATA k
    JOIN KINSHIP_CODES kc ON kc.c_kincode = k.c_kin_code
    JOIN BIOG_MAIN b1 ON b1.c_personid = k.c_personid
    JOIN BIOG_MAIN b2 ON b2.c_personid = k.c_kin_id
    WHERE b1.c_index_year BETWEEN ? AND ?
      AND b2.c_index_year BETWEEN ? AND ?
    """,
    con,
    params=(Y0, Y1, Y0, Y1),
)

MARRIAGE = {134, 135, 76, 181}
DESCENT = {75, 180, 111, 176, 62, 243, 48, 255, 182, 183, 184, 185, 191, 194,
           196, 199, 206, 251, 347, 39, 63, 244, 263, 397, 398}
SIBLING = {118, 125, 126, 164, 169}


def layer_of(codes):
    s = set(codes)
    layers = []
    if s & MARRIAGE:
        layers.append("marriage")
    if s & DESCENT:
        layers.append("descent")
    if s & SIBLING:
        layers.append("sibling")
    if not layers:
        layers.append("kin_other")
    return "+".join(sorted(set(layers)))


kin["lo"] = kin[["a", "b"]].min(axis=1)
kin["hi"] = kin[["a", "b"]].max(axis=1)
kin_edges = (
    kin.groupby(["lo", "hi"])
    .agg(codes=("code", lambda x: sorted(set(x))),
         rels=("rel", lambda x: sorted(set(x))))
    .reset_index()
)
kin_edges["layer"] = [layer_of(c) for c in kin_edges["codes"]]
kin_edges = kin_edges.rename(columns={"lo": "source", "hi": "target"})
kin_edges["kind"] = "kin"

# ---------------------------------------------------------------- assoc edges
assoc = pd.read_sql_query(
    """
    SELECT a.c_personid AS source,
           a.c_assoc_id AS target,
           a.c_assoc_code AS code,
           ac.c_assoc_desc AS desc_en,
           ac.c_assoc_desc_chn AS desc_chn
    FROM ASSOC_DATA a
    JOIN ASSOC_CODES ac ON ac.c_assoc_code = a.c_assoc_code
    JOIN BIOG_MAIN b1 ON b1.c_personid = a.c_personid
    JOIN BIOG_MAIN b2 ON b2.c_personid = a.c_assoc_id
    WHERE b1.c_index_year BETWEEN ? AND ?
      AND b2.c_index_year BETWEEN ? AND ?
      AND a.c_assoc_id > 0
    """,
    con,
    params=(Y0, Y1, Y0, Y1),
)

# political / personal ties only; literary and commemorative ties excluded
KEEP = {
    4, 5,      # patron / client
    9, 10,     # friend
    13, 14,    # recommendation
    17, 18,    # praise / admired
    21, 22, 23,  # coalition, student
    66, 67,    # staff / patron's staff
    197, 198,  # same bureau
    210, 211,  # killed / killed by
    343, 344,  # defeated / defeated by
    481, 482,  # superior / subordinate
    522,       # joint action
}
assoc = assoc[assoc["code"].isin(KEEP)]
assoc["lo"] = assoc[["source", "target"]].min(axis=1)
assoc["hi"] = assoc[["source", "target"]].max(axis=1)
assoc_edges = (
    assoc.groupby(["lo", "hi"])
    .agg(codes=("code", lambda x: sorted(set(x))),
         rels=("desc_en", lambda x: sorted(set(x))))
    .reset_index()
    .rename(columns={"lo": "source", "hi": "target"})
)
assoc_edges["layer"] = "association"
assoc_edges["kind"] = "assoc"

# ---------------------------------------------------------------- combine
kin_edges["weight"] = 1
assoc_edges["weight"] = 1
edges = pd.concat([kin_edges, assoc_edges], ignore_index=True)
edges = edges[edges["source"] != edges["target"]]

nodes = nodes[nodes["id"].isin(set(edges["source"]) | set(edges["target"]))].copy()

# ---------------------------------------------------------------- roster
roster = pd.DataFrame([
    ("宇文泰", 31770, "good"),
    ("李虎", 31121, "good"),
    ("李弼", 30889, "good"),
    ("于謹", 31473, "good"),
    ("豆盧寧", 30960, "good"),
    ("楊忠", 30953, "good"),
    ("獨孤信", 507604, "stub"),
    ("侯莫陳崇", 462787, "stub"),
    ("宇文導", 507605, "stub"),
    ("達奚武", 462970, "stub"),
    ("賀蘭祥", 508933, "stub"),
    ("元欣", None, "missing"),
    ("元贊", None, "missing"),
    ("元育", None, "missing"),
    ("元廓", None, "missing"),
    ("侯莫陳順", None, "missing"),
    ("李遠", 194476, "uncertain"),
    ("宇文貴", 462983, "stub"),
    ("王雄", 22038, "uncertain"),
    ("趙貴", 147025, "uncertain"),
], columns=["name", "id", "coverage"])
roster["id"] = roster["id"].astype("Int64")
nodes["is_roster"] = nodes["id"].isin(set(roster["id"].dropna().astype(int)))

# ---------------------------------------------------------------- write
nodes.to_csv(os.path.join(OUT, "nodes.csv"), index=False, encoding="utf-8-sig")
edges.to_csv(os.path.join(OUT, "edges.csv"), index=False, encoding="utf-8-sig")
roster.to_csv(os.path.join(OUT, "roster.csv"), index=False, encoding="utf-8-sig")

lines = []
lines.append(f"cohort years: {Y0}-{Y1}")
lines.append(f"nodes with at least one edge: {len(nodes)}")
lines.append(f"edges: {len(edges)} (kin {(edges['kind'] == 'kin').sum()}, "
             f"assoc {(edges['kind'] == 'assoc').sum()})")
lines.append("node region counts:\n" + nodes["macro_region"].value_counts().to_string())
lines.append("edge layer counts:\n" + edges["layer"].value_counts().to_string())
lines.append(f"roster matched: {(roster['coverage']=='good').sum()} good, "
             f"{(roster['coverage']=='stub').sum()} stub, "
             f"{(roster['coverage']=='uncertain').sum()} uncertain, "
             f"{(roster['coverage']=='missing').sum()} missing")
with open(os.path.join(ART, "dataset_summary.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))

print("\n".join(lines))
