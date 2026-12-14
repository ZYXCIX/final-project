# Network Analysis of the Guanlong Group — Zhang Yang

A network-analysis study built from the China Biographical Database (CBDB),
for DHG 502.

## Data

- CBDB SQLite snapshot `cbdb_20261128`, downloaded from
  <https://huggingface.co/datasets/cbdb/cbdb-sqlite>.
- Local copy: `data/raw/cbdb/cbdb_20261128.sqlite3` (about 603 MiB, not committed).
- Cohort: all persons with `c_index_year` between 450 and 780 (33,500 persons);
  31,817 appear in at least one relation and form the analysis network.
- Coverage: 24,464 have an index address; 15,040 in the full cohort hold an
  office (14,423 in the network subset); 2,114 persons have a choronym (郡望),
  of whom 1,211 are office-holders (8.1%). The network subset records 28,589
  postings across 1,674 offices.
- Later cohort (781–960): 14,225 persons, including 257 top-office holders.

## Pipeline

Run in this order from the project root:

```bash
python code/build_dataset.py      # nodes.csv, edges.csv, roster.csv
python code/analyze_network.py    # kinship network, Louvain communities, stats
python code/family_network.py     # project marriages onto patrilineal families
python code/political_core.py     # top-office composition, shared-family counts, later persistence
python code/marriage_mixing.py    # marriage mixing matrix
python code/figures_final.py      # figures 2 and 3, plus appendix composition figure
python code/fig_network_final.py  # figure 4 (illustrative fixed-layout subgraph)
python code/figures_core.py       # figures 1 and 5 (political core, family change)
python code/report_numbers.py     # artifacts/final_numbers.md
```

`build_dataset.py` requires the CBDB SQLite file above. Figure scripts use
`data/processed/` and the SQLite file; regenerate figures after changing the
analysis outputs.

## Outputs

- `data/processed/nodes.csv`, `edges.csv`, `roster.csv`, `family_nodes.csv`,
  `family_edges.csv`
- `artifacts/dataset_summary.txt`, `network_stats.txt`, `communities.csv`,
  `family_network.txt`, `political_core.csv`, `family_overlap_counts.csv`,
  `later_distinct_families.csv`, `marriage_mixing.csv`, `final_numbers.md`
- Report figures: `figures/fig1_political_core.png`, `fig2_lineages.png`,
  `fig3_marriage.png`, `fig4_network_fixed.png`, `fig5_family_change.png`
- Appendix figure: `figures/appendix_composition.png`
- Final report: `report/DHG502-final paper.docx`
- Research summary: `research/findings.md`

## Definitions and caveats

- **Region** is derived from the coordinates of each person's *index address*
  (籍貫), not from the choronym, because choronym coverage is only 6% of the
  cohort (8.1% of office-holders). Boxes:
  Guanzhong (105–110.8E, 33.2–36.9N), Longyou (92–105E, 33–41N), East
  (Hedong, Hebei, Henan, Shandong), Jiangnan, Bashu, Lingnan, Unknown.
  Officials resident in the capital are therefore over-counted as Guanlong.
- **Kinship** edges are undirected and deduplicated; marriage, descent and
  sibling layers are flagged.
- **Co-office** edges are an unweighted clique projection of person–office
  membership, capped at offices with at most 40 holders. Local offices
  (刺史, 縣令, etc.) are excluded in the "central" variant. The same-region
  tie share is compared with 200 random relabellings of region labels.
- **Marriage** as a person-level network is very fragmented: 5,893 nodes but a
  giant component of only 54. Marriage alliances cannot be reconstructed at
  scale from CBDB kinship alone.
- **Index year** is used as a period proxy; it is often a death year or floruit.
- **Surname proxies** are used for ethnicity and family sets; they are checked
  against the small number of coded ethnicity cases and are not direct
  observations.

## Status

Reframed around two questions: (1) was the Guanlong Group tight or dispersed,
in regional and ethnic terms, and how did its core change? (2) how did it rise
and decline, how did it relate to the Wei–Jin elite, and what survived after 780?

The evidence points to a changing coalition rather than a closed corporate
group: kinship communities are lineages, the marriage network is too fragmented
to reconstruct, central-office co-service is not regionally sorted, the
families holding top offices turn over (2 of 20 reappear in 580–617, 9 in
618–689, 11 in 690–780), and the distinctive military families fade after 780
while the old Han elite persists.

Caveat: CBDB's ethnicity field covers only 84 of 33,500 persons (0.25%), so the
ethnic analysis uses a documented surname proxy. See `research/findings.md` and
`artifacts/final_numbers.md`.
