# AI use

This file documents how AI tools were used for the project, as required by the
course. The submitted report prose must be written by the student.

## Tools

- **OpenCode agent** (this session): dataset design, SQL queries, Python code,
  debugging, figure generation, and a bullet-point outline.
- **Python 3.14** with pandas, networkx, numpy, matplotlib.
- **China Biographical Database (CBDB)**, SQLite release 2026-11-28, used as the
  data source.

## What the AI did

1. Converted the research idea into an operational design: cohort definition
   (index year 450–780), edge layers (marriage, descent, sibling, co-office,
   association), and region labels (index-address coordinates).
2. Wrote and debugged the SQL and Python scripts in `code/`.
3. Ran the analysis and produced the tables in `artifacts/` and `artifacts/final_numbers.md`.
4. Produced the figures in `figures/`.

## What the student must do

- Re-run the pipeline and check the numbers in `artifacts/final_numbers.md`.
- Read the sources and the historiography; verify that the interpretation is
  defensible.
- Write every sentence of the report. AI-generated prose must not appear in the
  submission.
- Check every figure and table against the underlying data.
- Decide how to frame the findings, and state the limitations honestly.

## Disclaimer

AI output can contain errors. All numbers in the report must be reproduced from
the scripts, and all historical claims must be checked against the cited
literature and sources.
