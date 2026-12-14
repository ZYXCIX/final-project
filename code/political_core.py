"""Political core (top offices) by period: composition, family overlap, cohesion."""
import os
from collections import Counter

import networkx as nx
import pandas as pd
import sqlite3

OUT = r"data/processed"
ART = r"artifacts"
DB = r"data/raw/cbdb/cbdb_20261128.sqlite3"

nodes = pd.read_csv(os.path.join(OUT, "nodes.csv")).set_index("id")
edges = pd.read_csv(os.path.join(OUT, "edges.csv"))
kin = edges[edges["kind"] == "kin"]

order = ["450-579", "580-617", "618-689", "690-780"]
nodes["period"] = pd.cut(nodes["index_year"], bins=[449, 579, 617, 689, 780], labels=order)

NON_HAN = {"宇文", "獨孤", "長孫", "尉遲", "豆盧", "侯莫陳", "賀蘭", "慕容", "拓跋", "元",
           "乞伏", "沮渠", "禿髮", "源", "赫連", "爾朱", "斛斯", "庫狄", "厙狄", "万俟",
           "若干", "可朱渾", "叱列", "紇干", "賀樓", "步六孤", "丘穆陵", "破六韓",
           "于", "竇", "穆", "陸", "劉", "獨孤渾", "賀拔", "侯莫陳"}
OLD_CLAN = {"崔", "盧", "鄭", "王", "李", "楊", "韋", "杜", "裴", "柳", "薛", "蕭",
            "陳", "謝", "袁", "荀", "鍾", "司馬", "陸", "顧", "張", "周", "虞", "孔"}


def surname(name):
    if not isinstance(name, str) or not name:
        return "?"
    for s in sorted(NON_HAN, key=len, reverse=True):
        if name.startswith(s):
            return s
    return name[0]


nodes["surname"] = [surname(n) for n in nodes["name_chn"]]
nodes["non_han"] = nodes["surname"].isin(NON_HAN)
nodes["old_clan"] = nodes["surname"].isin(OLD_CLAN)

# kinship graph
G = nx.Graph()
for r in kin.itertuples():
    G.add_edge(int(r.source), int(r.target))

rows = []
family_sets = {}
for p in order:
    sub = nodes[(nodes["period"] == p) & (nodes["top_office"] == 1)]
    ids = list(sub.index)
    S = G.subgraph(ids)
    comps = sorted(nx.connected_components(S), key=len, reverse=True) if len(ids) else []
    fam = set(sub["surname"])
    family_sets[p] = fam
    top = Counter(sub["surname"]).most_common(8)
    rows.append({
        "period": p,
        "n_top": len(sub),
        "guanlong": round((sub.macro_region == "Guanlong").mean(), 3),
        "east": round((sub.macro_region == "East").mean(), 3),
        "jiangnan": round((sub.macro_region == "Jiangnan").mean(), 3),
        "unknown": round((sub.macro_region == "Unknown").mean(), 3),
        "non_han": int(sub.non_han.sum()),
        "non_han_share": round(sub.non_han.mean(), 3),
        "old_clan_share": round(sub.old_clan.mean(), 3),
        "families": len(fam),
        "kin_edges_among_top": S.number_of_edges(),
        "kin_components": len(comps),
        "largest_kin_component": len(comps[0]) if comps else 0,
        "top_surnames": "; ".join(f"{s}:{n}" for s, n in top),
    })

pc = pd.DataFrame(rows)
pc.to_csv(os.path.join(ART, "political_core.csv"), index=False, encoding="utf-8-sig")
print(pc.to_string(index=False))

# family-set overlap (shared surname counts)
C = pd.DataFrame(index=order, columns=order, dtype=int)
for a in order:
    for b in order:
        C.loc[a, b] = len(family_sets[a] & family_sets[b])
C.to_csv(os.path.join(ART, "family_overlap_counts.csv"), encoding="utf-8-sig")
print("\nfamily-set shared surname counts:")
print(C.to_string())

# choronym coverage among top offices
con = sqlite3.connect(DB)
q = """
select case when b.c_index_year<580 then '450-579'
            when b.c_index_year<618 then '580-617'
            when b.c_index_year<690 then '618-689'
            else '690-780' end p,
       count(*) n,
       sum(case when b.c_choronym_code>0 then 1 else 0 end) with_choronym
from BIOG_MAIN b
where b.c_index_year between 450 and 780
and exists (select 1 from POSTED_TO_OFFICE_DATA p where p.c_personid=b.c_personid)
group by p
"""
print("\nchoronym coverage among all office-holders:")
print(pd.read_sql_query(q, con).to_string(index=False))

# later persistence of distinctive families
q2 = """
select b.c_name_chn as name, b.c_index_year as year
from BIOG_MAIN b where b.c_index_year between 781 and 960
"""
later = pd.read_sql_query(q2, con)
later["surname"] = [surname(n) for n in later["name"]]
DISTINCT = ["宇文", "獨孤", "長孫", "尉遲", "豆盧", "侯莫陳", "賀蘭", "慕容", "元",
            "韋", "杜", "裴", "柳", "薛", "楊", "李", "崔", "盧", "鄭", "王"]
c = later["surname"].value_counts()
out = pd.DataFrame({"surname": DISTINCT, "persons_781_960": [int(c.get(s, 0)) for s in DISTINCT]})
out.to_csv(os.path.join(ART, "later_distinct_families.csv"), index=False, encoding="utf-8-sig")
print("\npersons 781-960 by family surname:")
print(out.to_string(index=False))
print("total 781-960:", len(later))
