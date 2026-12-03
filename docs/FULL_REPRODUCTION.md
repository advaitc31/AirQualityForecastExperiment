# Reproduce the manuscript results from saved forecasts

Target: **Weather and pollutant history across forecast horizons: Retrospective comparisons at six UK monitoring sites**, revised manuscript with six tables and two embedded figures. Tables 1–2 describe the sites and study design; Tables 3–6 and Figures 1–2 contain quantitative results. The manuscript itself is not redistributed here.

The pipeline was first built and audited against an earlier, November 28 version of the manuscript (four tables, no figures). Every numerical result reported in that version appears unchanged in the revision; the text was revised, tables were renumbered, and Table 1, Table 4 and Figures 1–2 were added. Some check labels and output filenames still use the earlier numbering; see the numbering table in `REPRODUCIBILITY_MATRIX.md`.

## Run from a fresh clone

Use Python 3.13 and install `requirements-reproduction.txt` in an environment outside the checkout. The original fitting environment remains in `research_code/environment_lock.txt`. The verification run used its installed numerical libraries, not its research inputs. No R, data-service account, original research folder, network download or trained model file is required for these analysis commands.

```sh
python -m pip install -r requirements-reproduction.txt
python scripts/verify_results.py
python scripts/verify_results.py --output /tmp/isrc-mae.csv
python scripts/test_verification.py
python scripts/test_full_analysis.py
PYTHONPATH=research_code PYTHONDONTWRITEBYTECODE=1 python -m pytest -p no:cacheprovider research_code/tests
PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR=/tmp/isrc-matplotlib python scripts/reproduce_full_analysis.py --output /tmp/isrc-reproduced
python scripts/check_full_analysis.py --output /tmp/isrc-reproduced
python scripts/check_revised_manuscript.py --output /tmp/isrc-reproduced --mae /tmp/isrc-mae.csv
```

The output directory must not exist for a complete run and must be outside the repository. Allow several minutes and about 2 GB free disk space; runtime depends on hardware. Generated data and figures stay outside the checkout. Individual `--stage` choices support troubleshooting after `--stage stage` creates the working inputs: `coverage`, `london`, `geographic`, `robustness`, `weather`, `autocorrelation`, `figures`. A complete check requires every stage. Reference CSVs are used only by the checker, never as numerical inputs to the analysis.

Outputs include `manuscript_tables/Table_2.csv` through `Table_4.csv` (revised Tables 3, 5 and 6), 41 original-format result/coverage tables, `KC1_primary.csv`, six historical PNG figures (five also have SVG output), `archive_comparison.csv`, `manuscript_checks.csv` and `verification_summary.json`. These are numerical tables, not a revised Word manuscript. The matrix in `REPRODUCIBILITY_MATRIX.csv` links claims, original scripts, inputs and outputs. `EXPECTED_ANALYSIS_OUTPUTS.json` makes a missing required result a failed verification rather than silently skipping it.

## What the adapters do

`scripts/reproduce_full_analysis.py` loads explicitly selected original Python function bodies using the AST; it does not execute historical fitting imports or download commands. Geographic statistical calculations are the original `analyze()` functions. Their old raw-input lock calls are replaced with checks of the new saved-input manifest. This verifies the released analysis inputs, **not** the absent full training-input locks. The original code and locks are retained as historical evidence, not rewritten.

London primary analysis executes the original `src/analyze.py` with its original configuration. It retains the 2,000-draw seed construction, pollutant-hour clock, four-pollutant primary family and 16-comparison secondary family. KC1 2024 uses the documented issue-hour correction; the initial phase-1 CSV used pollutant-hour starts. The corrected audit JSON is provided and independently checked. KC1 2025 uses the original issue-hour bootstrap. The 10,000-draw revision-v4 clock audit is a distinct sensitivity analysis; its intervals must not be substituted for manuscript Table 3 (Table 2 in the earlier numbering).

Revision-v4 saved-forecast analyses retain the original daily aggregation, 3/7/14/28-day sensitivities, seeds, paired cohorts and families. The raw-input persistence benchmark block is explicitly omitted from `summarize_original`; it is not needed for the target manuscript's quantitative claims. Episodes use only the original four AURN pollutant columns, reindexed and QC-filtered exactly as in `core.load_raw`, to reconstruct training thresholds and realized episode membership. No raw weather fields are released.

Geographic primary inference uses 10,000 draws, seed 20261102, synchronized calendar blocks and the original four-site/20-cell families. Follow-up inference uses 100,000 draws, seed 20261103, leap-year-aware calendars and original 16-site/year/model, four-pooled and 80-horizon families. It preserves the direct algorithm contrasts and the ten correlated RF seeds. Pointwise, pairwise-horizon and common-five-horizon cohorts remain distinct.

Autocorrelation inference starts from the original 40 saved design/gain tables. It recalculates cell OLS slopes, daily cross-products and the synchronized 20,000-draw 7/14/28/56-day bootstrap with seed 20261104 and six model-year corrections. Solving those statistical regressions is part of reproducing the published association; no forecasting models or climatology models are fitted. Reconstructing the original residual exposure/calibration from training observations is a separate unreproduced upstream step.

## Exactness and interpretation

Archived tables are checked cell by cell with absolute tolerance 1e-8 and relative tolerance 1e-9. Manuscript values are checked at their reported three-decimal precision (absolute tolerance 0.0005). Sample counts and sign/exclusion statements are checked exactly. Original prediction strings and precision are retained; KC1 extraction removes unused sites and weather variants only. `SOURCE_MANIFEST.json` records source hashes and each transformation. The standard-library 30-row MAE verifier remains independent of NumPy/pandas.

Historical figures are regenerated by the preserved plotting scripts from recalculated tables. Their numeric inputs are verified; byte-identical PNG/SVG rendering across graphics-library versions is not promised. The historical Figure 3 script includes its original top title. `revision_v4/figures/Figure_1_common_horizon.png` is manuscript Figure 1 and `extension_v6/figures/Figure_S2_geographic_horizons.png` is manuscript Figure 2; the other four plots are archive figures not used in the manuscript.

Passing these checks establishes reproducibility of the stated saved-forecast statistics. It does not establish causal interpretation, operational input availability, independent replication by correlated models/seeds, or exact model refitting from today's provider downloads. See `REPRODUCIBILITY_GAPS.md` for the explicit remaining gaps.

## Release inventory

PUBLIC_FILE_MANIFEST.csv lists every public file and its SHA-256, except its own recursively impossible self-hash. SHA256SUMS offers a standard checksum listing, excluding itself and the manifest; the manifest in turn hashes SHA256SUMS. Refresh both only after reviewing changes, using `python scripts/refresh_public_manifest.py`. A passing integrity check detects accidental changes; it does not by itself certify scientific validity.

## Source coverage

The coverage stage reuses the original selection and quarterly-coverage code on all eight processed AURN ozone histories and the original monitoring-station metadata. It intentionally omits only the historical selection-lock writer, avoiding any claim of a new preregistration. London completeness is recalculated from the minimal public observation subsets. Original raw RData/API export conversion is not repeated.

## Revised-manuscript verification

`scripts/check_revised_manuscript.py` runs after `check_full_analysis.py`. It reports the 130 existing numerical checks under the revised table numbers and requires them all to pass, compares all 120 values of revised Table 4 (n and three MAEs for each of 30 rows) with a freshly recomputed MAE file, checks the Table 1 site selection and station classes and the Section 3.3 no-delay cohort (7,336 origins, +0.521), and confirms that Figures 1–2 were regenerated from inputs that match the archived tables. The manuscript values it checks are transcribed in `provenance/REVISED_MANUSCRIPT_VALUES.csv`.

If you hold a copy of the revised manuscript, add `--docx PATH` to also check its structure (six tables, two drawings) and compare its embedded figure images with the regenerated PNGs. `python scripts/audit_manuscript_structure.py ANONYMOUS.docx AUTHOR.docx --output /tmp/manuscript-comparison.json` records file hashes and table/body digests without publishing manuscript text.

## Earlier submitted-version check (December 2, historical)

The December 2 preparation compared the November 28 anonymous and author copies (four tables, no figures) and recorded the revised Tables 5–6 and Figures 1–2 as absent, because the revised manuscript had not been located. That record is kept in `results/reproducibility_audit/SUBMITTED_MANUSCRIPT_COMPARISON.json`; it is superseded by `REVISED_MANUSCRIPT_COMPARISON.json` and `REVISED_MANUSCRIPT_VERIFICATION.json`.
