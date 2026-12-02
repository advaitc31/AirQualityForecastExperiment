# Reproduction scope and commands

## Level 1 Saved forecast verification supported offline

Run the three commands in the README. The standard-library verifier independently recalculates MAEs from the bundled forecast records using math.fsum, while the initial extraction used pandas/numpy. It checks 30 row identities, all three models sharing unique finite origins, sample sizes, evaluation years, saved MAEs, common-horizon gains and file hashes. Unit tests also require duplicate origins, nonfinite values and incorrect numeric results to fail. No fitting code is imported by these commands.

## Level 2 Re-extract from the original archive

Install requirements-analysis.txt in your own environment. Run:

```sh
python scripts/extract_from_original_archive.py --archive /path/to/air_quality_resubmission --output /path/to/new_extraction
```

The output directory must not exist. This reads 30 original prediction files and preserved reference tables. It checks London HC/HCW prediction parity at all five horizons and geographic primary contrasts. It does not alter originals or retrain models. Original hashes in provenance/original_source_hashes.json identify the source bytes used for this package.

## Level 3 Historical fitting code included but not executed

research_code preserves the layout expected by the research scripts. Training requires inputs described in DATA_DOWNLOADS.md and the original locks/manifests. The original environment is recorded in research_code/environment_lock.txt and research_code/extension_v6/docs/environment.json; these are historical evidence, not a claim that every pinned version is installable today. Original Python was 3.13.9. Optional research requirements include numpy, pandas, scipy, scikit-learn, matplotlib, pytest, PyYAML, h5py for ERA5 conversion and R packages openair, worldmet, dplyr and readr for acquisition. h5py and R package versions were not fully pinned in the original top-level lock.

Do not run historical training commands inside the only preserved archive. Copy the historical research workspace and supply the exact hash-identified inputs and locks. London paths are data/raw/london_heathrow_data.csv and extension_v3/data/derived/extension_timebase_2021_2025_v1.csv, with the older timebase and source metadata also required by load/verify routines. Geographic fitting uses extension_v6/data/{SITE}_air.csv, extension_v6/data/raw/{SITE}_era5.json, site_selection.csv and docs/analysis_lock.json. The original archive's locks must be restored, not recreated as if newly preregistered. Several locks reference more files than the minimum fitted predictors.

The historical entry points are src/run.py (London original workflow), extension_v3/src/validate_2025_extension.py (2025 London extension), revision_v4/src/experiments.py (factorial), extension_v6/src/study.py (primary geography), extension_v7/src/run_study.py (algorithm/year/seed follow-up) and extension_v8/src/study_persistence.py (exploratory association). Their command-line interfaces and source code document the stages. They are supplied for transparency; the public repository is deliberately not advertised as a self-contained full-refit archive.

Redownloaded data can change through ratification or service revisions. Matching a current download to its old hash is required before claiming exact reproduction. Passing the saved-forecast verifier demonstrates arithmetic and cohort consistency, not validity of every modelling assumption, raw-input provenance or causal interpretation.
