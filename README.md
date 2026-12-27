# Zippto Night Owl

**The night shift lost ₹631,513.43 over eight weeks.** Each delivered night order contributed ₹48.71 before the store bill and **−₹21.52 after it**. Regular daytime orders contributed ₹97.17. The fee waiver increased orders per assigned user by 14.855% but reduced variable contribution by ₹12.48 per assigned user.

[Open the Streamlit dashboard](https://medushyant.github.io/zippto-night-owl/) · [Read the CFO memo and report](output/pdf/Night-Owl.pdf) · [See all 12 answers with queries](output/answers.json)

[![Night Owl overview showing night contribution, six weekly trends and store costs](preview.png)](https://medushyant.github.io/zippto-night-owl/)

## Walk through the dashboard

Open the public link in a fresh browser. No account, API key or environment file is needed. [Architecture and data model](ARCHITECTURE.md)

1. **Overview** opens on 29,343 night orders. Switch the weekly chart between six measures. Hover or focus a point to read the exact value. Selecting a week changes the totals and highlights that week against the full trend. Order and GMV shares use the combined 24-hour total for those filters. AOV and margin show the rupee difference from the opposite shift. Repeat and on-time differences are percentage points. These descriptive differences use unrounded figures.
2. Select **Hyderabad → Day → W3 · 12 Oct → Free delivery**. Expect **1,575 orders** and **₹910,614.68 GMV** across seven stores. The contribution chart switches from ranked cities to stores within Hyderabad. Check SHYD00 for 207 orders. **Download store CSV** exports the seven filtered store aggregates with numeric amounts. Buyers can visit multiple stores, so distinct counts cannot be added across rows. Repeat counts buyers with at least two orders in the selection.
3. **Fee experiment** keeps all 42,000 assignments regardless of the filters. Compare weekly rates, balance checks and confidence intervals. Scroll down for daytime demand by cohort and a four-week forecast with rolling validation errors.
4. **Ask the data** can explain the selected margin, compare cities or retrieve Q1 through Q12 with the exact SQL. Try **Q12** for the full-study fee lift. **Day orders**, **Forecast** and **Fee impact** return study-wide findings even when the overview is filtered. The lookup uses local rules and stores the last six questions in session memory. Clear the conversation to remove them.

## Decision and limits

End the blanket waiver and test a paid pilot in Bengaluru. To see why the fee alone is insufficient, [the scenario query](sql/diagnostics.sql) multiplies each city's control average variable contribution by all local assignments and subtracts the observed bill once. It estimates a combined loss of ₹368,029 with unchanged capacity. This extrapolation assumes that control behavior would carry over. The randomized test addresses the fee. Closing stores, rider congestion and longer-term habits need separate evidence.

## Reproduce the analysis

Use Python 3.12 from the repository root. The first run downloads the [v1.1 case archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) and verifies its SHA-256 digest. An existing copy can go in `data/zippto.zip`. Raw records stay local. Only aggregate outputs are served.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python build.py
python analysis.py
python report.py
python -m pytest -q
streamlit run docs/app.py
```

The public version uses [stlite](https://github.com/whitphx/stlite) and GitHub Pages from `main/docs`. A first visit needs JavaScript, WebAssembly and a runtime download. The local command uses the same app and aggregate file.

### Check the experiment denominators

The control group placed 13,589 night orders across 20,902 assigned users. The free-delivery group placed 15,754 across 21,098. Those denominators stay fixed in every week, including users with no purchases. Only 4,426 control and 4,542 free-delivery users bought at night. Use those smaller counts for orders per night buyer.

The analysis checks customer IDs and treatment groups against the assignment file for the full period and each week. It stops on an undefined ratio or test statistic. The tests independently divide ledger totals by assignment counts and compare both published exports.

| Evidence | Files and checks |
| --- | --- |
| Cleaning | [Ledger SQL](sql/ledger.sql) converts legacy UTC to IST, resolves city via store, deduplicates normalized events and links negative refund rows. [Audit](sql/diagnostics.sql) and report page 5 reconcile 340,249 raw rows to 316,981 deliveries. |
| Unit economics | Launch begins 28 Sep 2026 local time. Night covers [00:00, 04:00). Apply 22% to GMV less discount, add the fee, then subtract the hourly rider rate, ₹7 packaging and ₹2,300 per enabled store-night. All 896 store-nights are charged. A store with a wholly idle week would stop this build at reconciliation and require separate overhead allocation. |
| Answers | [Twelve queries](sql/answers.sql) run in the same DuckDB session after the ledger. [Report pages 6 and 7](output/pdf/Night-Owl.pdf) include actual SQL and results. |
| Experiment | [Analysis](analysis.py) compares user totals, including zeros, and estimates ratio uncertainty from joint user-level numerator and denominator residuals using the [delta method](https://www.microsoft.com/en-us/research/publication/applying-the-delta-method-in-metric-analytics-a-practical-guide-with-novel-ideas/). [Results](output/experiment.json) include balance checks and paired early-to-late changes. |
| Additional analysis | Report page 4 compares daytime orders across cohorts and evaluates four weeks of rolling predictions. A flat 3,538 orders per week assumes the existing fee mix. |
| Validation | [Order and experiment tests](test_ledger.py) check denominators and costs. [Dashboard tests](test_dashboard.py) compare fresh SQL to cached slices and exercise UI interactions. |

## Verification and AI usage log

On 27 December 2026, 28 tests passed, including comparisons against fresh DuckDB results, distinct buyer counts, the 405 filter combinations and store totals. An [independent pandas check](test_source_reconciliation.py) rebuilds all twelve answers and the variable contribution interval from the source files. It uses timezone conversion and subtracts each city’s entire store bill directly. The [PDF check](test_report.py) extracts the seven published pages, checks the opening memo and compares each printed query and answer with fresh SQL. Browser checks covered phone, split-screen and desktop layouts, chart selection, a filtered seven-store CSV download, the question panel and the experiment view. The published dashboard uses [Inter under the SIL Open Font License](docs/Inter-LICENSE.txt).

Codex helped implement queries, inference, tests, report generation and the dashboard. An early AI-written count excluded 4,420 non-buyers from the experiment average. [The correction](https://github.com/medushyant/zippto-night-owl/commit/0366352) replaced it with a filtered count and checked the result against order and assignment totals. Report page 5 shows the effect and the independent division check.
