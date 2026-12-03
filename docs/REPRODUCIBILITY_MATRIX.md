# Reproducibility matrix

Status of each result in the revised manuscript (six tables, two figures) when recalculated from this repository. "PASS" means the reported value was recalculated from saved forecasts or processed observations and matched; it does not mean a forecasting model was refitted. `REPRODUCIBILITY_MATRIX.csv` gives the original script, inputs, outputs and command for each row. Detailed values are in `results/reproducibility_audit/manuscript_checks.csv` and `REVISED_MANUSCRIPT_VERIFICATION.json`.

| Result | Status | Stage or command |
|---|---|---|
| Table 1: six monitoring sites, settings, weather sources and test years | PASS | coverage |
| Table 2: evaluation design and split definitions | PASS | coverage |
| Table 3: MY1 four-pollutant contrasts, n and corrected intervals | PASS | london |
| Table 3: KC1 2024 corrected issue-day contrast | PASS | london |
| Table 3: KC1 2025 contrast | PASS | london |
| Table 4: 30-row six-site HC/CW/HCW MAE table | PASS | `python scripts/verify_results.py` |
| Table 5 and 3.2: geographic RF/Ridge, site and pooled intervals | PASS | geographic |
| Table 6 and 3.3: Southampton RF/HGB MAE and dominance | PASS | geographic |
| 3.1: all 160 2023 windows; 14 negative gains; ozone 12h range | PASS | london |
| 3.1: common-origin relative gains and 12h/24h contrasts | PASS | robustness |
| London clock and block-length sensitivities | PASS | robustness |
| 3.2: HGB 2025 and RF/Ridge/HGB 2024 follow-ups | PASS | geographic |
| 3.2: 40 positive correlated site-seed contrasts | PASS | geographic |
| Geographic horizon curves, algorithm differences, quarterly metrics | PASS | geographic |
| RF hyperparameter robustness and factorial feature comparisons | PASS | robustness |
| 3.3: delay 0/1/3h and six-family paired changes | PASS | robustness |
| 3.3: MY1 2024 interpolation sensitivity | PASS | robustness |
| 3.3: realized high-ozone and large-change episodes | PASS | robustness |
| 3.3: richer ERA5 versus Heathrow heterogeneity | PASS | weather |
| 3.3: exploratory autocorrelation slopes and six-family intervals | PASS | autocorrelation |
| Figure 1: London ozone weather gains at five horizons (absolute and relative) | PASS | figures |
| Figure 2: geographic RF weather gains at five horizons (absolute and relative) | PASS | figures |
| Historical archive figures 1,2,S1 | PASS | figures |
| Historical archive figures 3,S2 | PASS | figures |
| Historical archive figure 4 | PASS | figures |
| Full model refitting | NOT REPRODUCIBLE | See docs/REPRODUCIBILITY_GAPS.md |
| Upstream autocorrelation residual/calibration construction | NOT REPRODUCIBLE | See docs/REPRODUCIBILITY_GAPS.md |
| Candidate screening and raw hourly completeness | PASS | coverage |
| Historical London persistence benchmark | NOT REPRODUCIBLE | See docs/REPRODUCIBILITY_GAPS.md |

## Table numbering

An earlier version of the manuscript (November 28, 2026) had four tables and no figures. The revised manuscript adds Table 1 (sites), Table 4 (30-row MAE table), Figure 1 and Figure 2, and renumbers the others. `scripts/check_full_analysis.py` and its output still use the earlier labels; `scripts/check_revised_manuscript.py` reports them under the revised numbering.

| Revised manuscript | Earlier (Nov 28) manuscript | Check labels / output file |
|---|---|---|
| Table 1 | — (new) | `check_revised_manuscript.py`: Table 1 |
| Table 2 | Table 1 | Section 2.1 checks |
| Table 3 | Table 2 | `Table 2 ...` checks; `manuscript_tables/Table_2.csv` |
| Table 4 | — (new; previously the separate 30-row reviewer table) | `verify_results.py`; `check_revised_manuscript.py`: Table 4 |
| Table 5 | Table 3 | `Table 3 ...` checks; `manuscript_tables/Table_3.csv` |
| Table 6 | Table 4 | `Table 4 ...` checks; `manuscript_tables/Table_4.csv` |
| Figure 1 | — (new) | `revision_v4/figures/Figure_1_common_horizon.png` |
| Figure 2 | — (new) | `extension_v6/figures/Figure_S2_geographic_horizons.png` |

## Earlier finding superseded

The December 2 preparation package marked revised Tables 5–6 and Figures 1–2 as "NOT REPRODUCIBLE" because only the four-table manuscript had been located. The revised six-table, two-figure manuscript was subsequently located and checked on December 3, 2026; those rows were replaced by the results above. The earlier record is preserved in `docs/FINAL_PUBLICATION_REPORT.md` and `results/reproducibility_audit/FINAL_PREPARATION_CHECKS.json`.
