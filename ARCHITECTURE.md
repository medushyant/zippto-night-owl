# How Night Owl produces its figures

[Setup and demo](README.md) · [Ledger](sql/ledger.sql) · [Experiment](analysis.py) · [Dashboard](docs/app.py)

```mermaid
flowchart LR
  A[Verified case archive] --> B[Local DuckDB]
  B --> C[Delivered order ledger]
  B --> D[Assignment population]
  C --> E[SQL answers]
  C --> F[Store and city aggregates]
  C --> G[User outcomes]
  D --> G
  G --> H[Experiment statistics]
  E --> I[ReportLab PDF]
  H --> I
  E --> J[summary.json]
  H --> J
  F --> J
  J --> K[Streamlit in the browser]
```

## Follow an order

1. [Build](build.py) verifies the archive digest before loading the case files. The SQL converts UTC to IST, takes the city from the store, removes repeated events and excludes tests and undelivered orders. A linked refund is reported separately. The original order remains in gross sales.
2. Each launched order has one ledger row. A separate calendar contains all 896 enabled store-nights. An occupied night splits its charge across deliveries. An empty night spreads the charge across the same store's week. A mismatch between calendar and allocated costs stops the build.
3. The experiment starts from one row per assigned customer. A left join keeps people with no orders. The treatment comparison uses variable contribution before shared store costs. A full-study question can use a different time window from the eight-week overview. Q1, Q10 and Q11 use all 16 weeks.
4. [Reporting](report.py) checks that the current SQL results agree with the saved answers before generating the memo and report. Run the scripts in the order in the README when the input changes.

## What is public

The five-part aggregate key is city, time band, launch week, experiment arm and store. Each cell carries orders, GMV, contribution, on-time deliveries, distinct buyers, repeat buyers, refunds and allocated store cost. The dashboard computes percentages and per-order amounts from the chosen cell. Summing distinct buyers across stores would double-count people.

[GitHub Pages](docs/index.html) serves the app and its assets. The browser downloads the pinned stlite runtime and runs Python locally. Raw records, customer identifiers and a live SQL connection are unnecessary. This makes a fresh session slower to open and limits analysis to published aggregates. The loading screen links directly to the report if the runtime fails.

The question panel matches known metrics and study numbers. It never executes typed SQL. A conflicting city, hour band, week or experiment arm prompts a filter change. Each response saves its scope so that a later filter change cannot silently relabel it. The experiment always compares the original groups.
