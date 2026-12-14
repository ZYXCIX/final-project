"""Marriage mixing between non-Han / old-clan / other families."""
import sqlite3
from collections import Counter

import pandas as pd

DB = r"data/raw/cbdb/cbdb_20261128.sqlite3"
con = sqlite3.connect(DB)
cur = con.cursor()

NON_HAN = {"宇文", "獨孤", "長孫", "尉遲", "豆盧", "侯莫陳", "賀蘭", "慕容", "拓跋", "元",
           "乞伏", "沮渠", "禿髮", "源", "赫連", "爾朱", "斛斯", "庫狄", "厙狄", "万俟",
           "若干", "可朱渾", "叱列", "紇干", "賀樓", "步六孤", "丘穆陵", "破六韓",
           "于", "竇", "穆", "陸", "劉"}
OLD = {"崔", "盧", "鄭", "王", "李", "楊", "韋", "杜", "裴", "柳", "薛", "蕭",
       "陳", "謝", "袁", "荀", "鍾", "司馬", "顧", "張", "周", "虞", "孔"}


def surname(name):
    if not isinstance(name, str) or not name:
        return "?"
    for s in sorted(NON_HAN, key=len, reverse=True):
        if name.startswith(s):
            return s
    return name[0]


def group(s):
    if s in NON_HAN:
        return "NonHan"
    if s in OLD:
        return "OldClan"
    return "Other"


# names
names = dict(cur.execute("select c_personid, c_name_chn from BIOG_MAIN where c_index_year between 450 and 780"))
# father map
father = {}
for a, b in cur.execute("select c_personid,c_kin_id from KIN_DATA where c_kin_code=75"):
    father[a] = b
for a, b in cur.execute("select c_personid,c_kin_id from KIN_DATA where c_kin_code=180"):
    father.setdefault(b, a)

marriages = []
for h, w in cur.execute("select c_personid,c_kin_id from KIN_DATA where c_kin_code=135"):
    marriages.append((h, w))
for w, h in cur.execute("select c_personid,c_kin_id from KIN_DATA where c_kin_code=134"):
    marriages.append((h, w))

rows = []
for h, w in marriages:
    if h not in names or w not in names:
        continue
    hs = surname(names[h])
    # wife natal family = father's surname if known
    f = father.get(w)
    ws = surname(names[f]) if f in names else surname(names[w])
    rows.append((group(hs), group(ws)))

df = pd.DataFrame(rows, columns=["husband", "wife"])
ct = pd.crosstab(df["husband"], df["wife"])
print(ct.to_string())
print("\ntotal marriages:", len(df))
print("\nshare of marriages crossing group:")
cross = (df["husband"] != df["wife"]).mean()
print(f"{cross:.3f}")
print("\nmarriages involving NonHan:")
sub = df[(df.husband == "NonHan") | (df.wife == "NonHan")]
print(len(sub))
print(sub.apply(lambda r: "+".join(sorted([r.husband, r.wife])), axis=1).value_counts().to_string())

ct.to_csv(r"artifacts/marriage_mixing.csv", encoding="utf-8-sig")
