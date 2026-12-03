# Table and evaluation definitions

Each row in results/ISRC_six_site_MAE_verified.csv is one site and forecast horizon. evaluation_year is the year of the saved retrospective issue times. n_matched is the number of distinct origins with finite actual ozone and all three model forecasts. The sample is shared by HC, CW and HCW within that row; it need not be shared across horizons. HC_MAE, CW_MAE and HCW_MAE are ordinary hour-weighted means of absolute errors. weather_gain_HC_minus_HCW is HC_MAE minus HCW_MAE; positive means lower error after adding weather to history and calendar. It is not a causal weather effect or the same quantity as HC minus CW.

source_file is relative to the original research directory; source_sha256 identifies its preserved bytes. processed_file identifies the corresponding portable public CSV.GZ. Each public file has issue_utc, actual, HC, CW and HCW columns. Timestamps are assumed retrospective UTC issue times, not verified public-release times. All numeric concentration and error columns use ug/m3. Site names are monitoring locations, not personal information.

All models use 100 trees, max_depth 12, min_samples_leaf 2, max_features 1.0 and random_state 42. MY1 uses the fixed pre-2024 all-history configuration, not the separate trailing-365-day sensitivity. London HC/CW/HCW values come from the archived extended factorial predictions in revision_v4. HC/HCW parity was checked against the original holdout/2025 forecasts at all five horizons. CW was already saved in the factorial files; it was not trained for this request. Geographic forecasts come from extension_v6, not the later HGB, Ridge or seed-sensitivity follow-ups.

MY1 uses the original AURN/Heathrow representation with quarterly target truncation. KC1 uses LAQN and the London rich ERA5 representation. Geographic sites use AURN and local Open-Meteo ERA5, without boundary-layer height; their masks additionally require seasonal persistence availability. These scientific differences are preserved rather than silently harmonized.

The reported common-five-horizon results use the intersection of eligible origins across all five horizons. Primary geographic 12-minus-1 contrasts use the pairwise intersection for those two horizons. Subtracting two row MAEs on different cohorts does not reproduce either matched horizon contrast. Use results/cohort_comparison.csv and verification_checks.csv for the relevant checks.

## Additional saved-analysis inputs

The paragraphs above describe the original 30-row RF MAE table. The expanded data/analysis files also contain Ridge, HGB and RF seed sensitivities; do not apply that paragraph's RF specification to those files. All concentration, prediction, absolute-error and gain values remain in ug/m3.

- London original long tables: origin, target_time, pollutant, horizon, scheme, model, actual, prediction, evaluation/training boundaries, architecture and seed. origin is the pollutant-hour start; the v4 issue clock adds one hour. All stored quarterly cutoff decisions are retained.
- KC1 long tables: pollution-hour start, assumed retrospective issue, target-hour start/end, site_code, pollutant, horizon_h, model, actual, prediction, n_train. Only KC1 HC and HC_ERA5_RICH are retained for the required analysis.
- Revision-v4 long tables: case, horizon, setting, model, issue, actual, prediction, n_train. The filename identifies grid, factorial, latency or interpolation experiment. Settings retain the original definitions in experiments.py.
- Geographic v6 wide tables: issue, target, current ozone o3, seasonal baseline, site/horizon/n_train and RF_/Ridge_ predictions for C, HC, CW, HCW. V7 wide tables name year/site/horizon/algorithm/seed in the filename and use C/HC/CW/HCW columns (seed follow-ups use HC/CW/HCW). HGB and Ridge specifications are in the original run_study.py; they are not inferred from RF defaults.
- Autocorrelation rows: issue, intercept, standardized weakness, original calendar terms, standardized level and log_sd, rho, pair_n, gain_RF, gain_Ridge, gain_HGB. weakness means 1-rho^2 standardized to the original pre-evaluation reference; raw calibration values remain in the archived reference table.
- MY1_observations contains the four original AURN pollutant columns and timestamp only. Missing and out-of-range values are not silently imputed. The episode adapter applies original QC bounds before thresholds.
- analysis_reference stores archived comparison targets. A reference table's presence alone never counts as reproduction. In particular calibration, exposure_summary and London persistence_benchmarks are not recalculated by the public runner.

SOURCE_MANIFEST.json records original relative paths, original hashes, public hashes and extraction transformations. Forecast outputs were reused; these filenames are not evidence of newly fitted or independently replicated models.

Coverage inputs add the original eight candidate AURN time/o3 tables and public station metadata (site names, coordinates, operating and ratification dates, administrative regions). KC1_2025_observations contains only site_code, pollutant-hour starts and ozone. No raw weather columns are introduced.
