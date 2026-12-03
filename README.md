# Weather and pollutant history across forecast horizons

Research code, processed data, saved model predictions and reproducibility scripts supporting the manuscript **"Weather and pollutant history across forecast horizons: Retrospective comparisons at six UK monitoring sites"** (A. Choksi, 2026, ISRC Journal; revised manuscript with six tables and two figures).

The study compares 1-, 3-, 6-, 12- and 24-hour hourly air-quality forecasts at six UK monitoring sites using pollutant history plus calendar features (HC), weather plus calendar features (CW), and all three groups (HCW). Sites are Marylebone Road (MY1) and North Kensington (KC1) in London, and Plymouth Centre, Wirral Tranmere, Derry Rosemount and Southampton Centre. All concentrations and errors are in µg/m³ (written `ug/m3` in files).

## What can be reproduced

This repository supports three different levels of reproduction. They should not be confused.

| Level | What it covers | What you need |
|---|---|---|
| **1. Reproducible from this repository** | All six manuscript tables, both manuscript figures, the main statistical results, confidence intervals, multiplicity corrections and robustness analyses in Sections 3.1–3.3, recalculated from the saved predictions and processed observations included here | Python and the packages in `requirements-reproduction.txt`. No downloads, accounts or model training. |
| **2. Historical research code, for inspection** | The original acquisition, feature construction, model training and analysis code in `research_code/` | Readable as-is. It is not runnable end to end from this repository. |
| **3. Full model retraining** | Refitting the Random Forest, Ridge and gradient-boosting models from raw observations and weather data | The original raw and processed training inputs, which are **not** redistributed here (see [Limitations](#limitations)). |

Level 1 reproduces the reported statistics *from the saved forecasts*. It does not refit any forecasting model, so it is not an independent reproduction of the full raw-data-to-model pipeline.

## Quick start

From the repository root, with Python 3.10 or newer:

```sh
# 30-row MAE table (manuscript Table 4): standard library only
python scripts/verify_results.py
python scripts/test_verification.py
```

To recompute all reported statistics and figures (tested with Python 3.13; allow several minutes and about 2 GB of free disk space):

```sh
python -m pip install -r requirements-reproduction.txt
python scripts/verify_results.py --output /tmp/isrc-mae.csv
python scripts/test_full_analysis.py
PYTHONPATH=research_code python -m pytest -p no:cacheprovider research_code/tests
python scripts/reproduce_full_analysis.py --output /tmp/isrc-reproduced
python scripts/check_full_analysis.py --output /tmp/isrc-reproduced
python scripts/check_revised_manuscript.py --output /tmp/isrc-reproduced --mae /tmp/isrc-mae.csv
```

Output paths must not already exist and must be outside the repository. All three checkers exit with a non-zero status if any comparison fails. Full details: [docs/FULL_REPRODUCTION.md](docs/FULL_REPRODUCTION.md).

## Manuscript-to-repository map

| Manuscript object | How it is reproduced | Status |
|---|---|---|
| Table 1: sites and weather sources | Coverage stage re-runs site screening; station metadata checked | PASS (descriptive table) |
| Table 2: evaluation design | Checked against original code and configuration; coverage counts recalculated | PASS |
| Table 3: London 12- vs 1-hour contrasts and intervals | `reproduce_full_analysis.py` stage `london` | PASS |
| Table 4: 30-row HC/CW/HCW MAE table | `verify_results.py` (standard library) | PASS |
| Table 5: four-site RF and Ridge contrasts | stage `geographic` | PASS |
| Table 6: Southampton 12-hour shared-cohort MAE | stage `geographic` | PASS |
| Figure 1: London weather gains by horizon | stage `figures`, file `revision_v4/figures/Figure_1_common_horizon.png` | PASS (regenerated from verified inputs) |
| Figure 2: geographic weather gains by horizon | stage `figures`, file `extension_v6/figures/Figure_S2_geographic_horizons.png` | PASS (regenerated from verified inputs) |
| Sections 3.1–3.3 text values (development windows, follow-ups, seeds, delay, episodes, interpolation, ERA5 vs Heathrow, autocorrelation) | stages `london`, `geographic`, `robustness`, `weather`, `autocorrelation` | PASS |
| Full model refitting; upstream autocorrelation calibration; raw provider conversions; historical London persistence benchmark | — | NOT REPRODUCIBLE from this repository |

The figure files keep the names given by the historical plotting scripts; manuscript Figure 2 is the script's `Figure_S2`. Some internal check labels and output files (for example `manuscript_tables/Table_2.csv`) follow the numbering of an earlier four-table manuscript version. [docs/REPRODUCIBILITY_MATRIX.md](docs/REPRODUCIBILITY_MATRIX.md) gives the full mapping, commands, inputs and outputs for every result.

## Repository layout

| Path | Contents |
|---|---|
| `results/` | `ISRC_six_site_MAE_verified.csv` (manuscript Table 4 at full precision), cohort comparison, verification records |
| `results/reproducibility_audit/` | Dated records of the reproduction runs, numerical comparisons, manuscript checks and privacy scan |
| `data/processed/` | 30 compact saved-forecast tables used by the standard-library MAE verifier |
| `data/analysis/` | Saved forecasts, design rows and minimal observation subsets used by the full reproduction (`SOURCE_MANIFEST.json` lists source hashes and transformations) |
| `data/analysis_reference/`, `data/reference/` | Archived result tables used only as comparison targets, never as inputs |
| `scripts/` | Reproduction, verification and test scripts |
| `research_code/` | Historical research code (Level 2), with original relative paths |
| `provenance/` | Source hashes, download manifests, data-access evidence, code-copy audit |
| `docs/` | Reproduction guide, reproducibility matrix, audit summary, gaps, data dictionary, downloads, access dates, licensing, AI assistance |
| `PUBLIC_FILE_MANIFEST.csv`, `SHA256SUMS` | Size and SHA-256 hash of every file |

## Limitations

**Scientific caveats.** This is a retrospective evaluation. Historical reanalysis (ERA5) and archived monitoring data do not establish that inputs would have been available to a real-time forecaster. London and the four other sites use different weather sources and eligibility rules. Several follow-up analyses (HGB, the 2024 year, ten RF seeds, input delay, autocorrelation) were chosen after earlier results were known and are not untouched validation or preregistration. Results from different seeds or algorithms fitted to the same observations are correlated, not independent replications. Horizon-specific cohorts (Table 4) and common-five-horizon cohorts (Figures 1–2, Table 6) are deliberately different and must not be interchanged; see `results/cohort_comparison.csv`.

**Reproducibility limits.** The following cannot be done with this repository alone. Details and the minimum inputs needed are in [docs/REPRODUCIBILITY_GAPS.md](docs/REPRODUCIBILITY_GAPS.md).

- Refitting the forecasting models. Training meteorology, raw provider snapshots and some historical input locks are not redistributed.
- Rebuilding the upstream residual-exposure/calibration step of the exploratory autocorrelation analysis. The published slopes and intervals do reproduce from the saved design rows.
- Re-running the original provider-export conversions. Site coverage and selection do reproduce from the processed observations.
- The historical London persistence benchmark, which is not used numerically in the manuscript.
- Byte-identical figure images. The plotted numbers are verified and the regenerated images match the manuscript figures visually, but rendering can vary across library versions.
- Exact first-download dates for the early Marylebone AURN and Heathrow NOAA inputs remain unverified. See [docs/ACCESS_DATE_FINDINGS.md](docs/ACCESS_DATE_FINDINGS.md).

Re-downloaded provider data can differ from the archived inputs because of ratification and service revisions.

## Data sources and licensing

Original code listed in `LICENSE_CODE_FILES.txt` is released under the MIT licence (`LICENSE_CODE_MIT.txt`). **MIT does not apply** to data, predictions, results, provenance records or third-party material; see `LICENSE_SCOPE.md`.

Observations come from the UK Automatic Urban and Rural Network (AURN; Defra and the Devolved Governments via UK-AIR) and the London Air Quality Network API (Imperial College London). Both are reused under the Open Government Licence v3.0. Weather inputs came from NOAA NCEI ISD, Copernicus ERA5 and Open-Meteo (CC BY 4.0). No raw weather data are redistributed here. Required attributions and the licensing basis for each source are in [docs/LICENSING_AND_ATTRIBUTION.md](docs/LICENSING_AND_ATTRIBUTION.md). Data acquisition and dates are documented in [docs/DATA_DOWNLOADS.md](docs/DATA_DOWNLOADS.md) and [docs/ACCESS_DATE_FINDINGS.md](docs/ACCESS_DATE_FINDINGS.md).

## AI assistance

Generative AI tools (OpenAI ChatGPT and Codex, and Anthropic Claude) assisted with research code, analysis workflows, verification scripts, manuscript drafting and repository preparation. [docs/AI_ASSISTANCE.md](docs/AI_ASSISTANCE.md) describes what each tool did and which checks were performed. The author is responsible for the scientific claims.

## Verification record

[docs/AUDIT_SUMMARY.md](docs/AUDIT_SUMMARY.md) summarises the verification history, including the final check of the revised manuscript against the reproduced results. Earlier preparation reports are kept in `docs/` as dated historical records.

## Citation

Choksi, A. (2026). *AirQualityForecastExperiment: Six-site ozone forecasting reproducibility* [Computer software and research data]. GitHub. https://github.com/advaitc31/AirQualityForecastExperiment

The initial public data release is commit [`a299dd7`](https://github.com/advaitc31/AirQualityForecastExperiment/commit/a299dd700c09b46111dd78e912236d6e1c3273cf).
