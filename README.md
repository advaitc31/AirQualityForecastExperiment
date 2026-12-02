# Six site ozone forecasting reproducibility

This repository provides the 30-row ozone MAE table requested for an ISRC minor revision, computed from saved Random Forest seed-42 forecasts. It includes matched evaluation predictions, original reference metrics, verification code, and historical scientific source code. No model was retrained to produce this revision.

The evaluations are Marylebone Road (MY1), 2024, and North Kensington (KC1), Plymouth Centre (PLYM), Wirral Tranmere (TRAN), Derry Rosemount (DERR) and Southampton Centre (SOUT), 2025. Horizons are 1, 3, 6, 12 and 24 hours. H denotes pollution history, C calendar features and W meteorology. All MAEs are in micrograms per cubic metre (ug/m3).

## Verify the table

From this folder, using Python 3.10 or newer:

```sh
python -B scripts/verify_results.py
python -B scripts/test_verification.py
python -B scripts/verify_results.py --output /tmp/ISRC_MAE_recomputed.csv
```

Choose a new output path; the verifier refuses to overwrite an existing output. These commands require no downloads or third-party Python packages and never fit a model. Verification reconstructs all 90 MAEs from 247,540 matched site/horizon records, checks weather gains against archived metrics on their original cohorts, and verifies the public-file hashes. The same observation can appear at different horizons; these are not independent observations.

`results/ISRC_six_site_MAE_verified.csv` is the reviewer table. `results/cohort_comparison.csv` explains why horizon-specific gains can differ from the paper's common-five-horizon gains. Those two cohorts must not be silently interchanged. `results/verification_checks.csv` records the original-archive checks.

## Contents and limitations

- `data/processed/`: 30 compressed tables with issue timestamps, observed ozone and HC/CW/HCW saved predictions, all on identical rows within each file.
- `data/reference/`: five original summary tables used for numerical cross-checks.
- `scripts/`: deterministic verification, tests and optional extraction from the original private research archive.
- `research_code/`: historical acquisition, feature construction, training and analysis code; original paths retained inside this subfolder. This is source transparency, not a claim that a full refit was run or that every historical input is bundled.
- `provenance/`: input hashes, acquisition evidence and a code-copy audit.
- `docs/`: reproduction scope, downloads, data dictionary, attribution and AI assistance.
- `PUBLIC_FILE_MANIFEST.csv`: exact proposed public file list, sizes and SHA-256 checksums (except its own hash).

This is a retrospective evaluation. Historical reanalysis does not establish real-time predictor availability. London and geographic models use different weather representations and eligibility masks. Some follow-ups were chosen after earlier results and must not be described as untouched validation or prospective preregistration.

Raw source archives, full training inputs, alternative-seed/algorithm predictions, large intermediate files, manuscripts, correspondence and private environment files are excluded. See `docs/REPRODUCTION.md` and `docs/DATA_DOWNLOADS.md`. This package reproduces saved-forecast metrics offline; it does not claim an independently reproduced full raw-data-to-trained-model pipeline.

Public repository: https://github.com/advaitc31/AirQualityForecastExperiment . The initial public data-release commit is https://github.com/advaitc31/AirQualityForecastExperiment/commit/a299dd700c09b46111dd78e912236d6e1c3273cf .

## Code and data licences

Original code listed in `LICENSE_CODE_FILES.txt` is licensed under MIT (`LICENSE_CODE_MIT.txt`). MIT does not cover third-party data, forecasts, results or provenance. Read `LICENSE_SCOPE.md` and `docs/LICENSING_AND_ATTRIBUTION.md` for the separate data terms, including the documented LAQN API licensing basis.
