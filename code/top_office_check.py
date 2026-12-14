import pandas as pd
from collections import Counter

nodes = pd.read_csv(r"data/processed/nodes.csv")
order = ["450-579", "580-617", "618-689", "690-780"]
nodes["period"] = pd.cut(nodes["index_year"], bins=[449, 579, 617, 689, 780], labels=order)

NON_HAN = {"宇文", "獨孤", "長孫", "尉遲", "豆盧", "侯莫陳", "賀蘭", "慕容", "拓跋", "元",
           "乞伏", "沮渠", "禿髮", "源", "赫連", "爾朱", "斛斯", "庫狄", "厙狄", "万俟",
           "若干", "可朱渾", "叱列", "紇干", "賀樓", "步六孤", "丘穆陵", "破六韓",
           "于", "竇", "穆", "陸", "劉", "獨孤渾", "賀拔", "侯莫陳"}

def sur(name):
    if not isinstance(name, str) or not name:
        return "?"
    for s in sorted(NON_HAN, key=len, reverse=True):
        if name.startswith(s):
            return s
    return name[0]

nodes["surname"] = nodes["name_chn"].map(sur)

for p in order:
    sub = nodes[(nodes.period == p) & (nodes.top_office == 1)]
    c = Counter(sub.surname)
    print(f"\n{p}: n={len(sub)} non_han={sub.surname.isin(NON_HAN).sum()} "
          f"guanlong={(sub.macro_region=='Guanlong').sum()}")
    print("  ", c.most_common(12))
    print("  names:", ", ".join(sub.name_chn.head(20)))
