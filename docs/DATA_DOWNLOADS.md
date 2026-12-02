# Source acquisition and excluded inputs

No original download was performed again while preparing this package. Original access evidence is in provenance/data_access_dates.csv. The preparation date 2026-12-01 is not an original data-access date.

## AURN and NOAA for Marylebone Road

Use research_code/test.R in a fresh research workspace. It uses openair::importAURN(site="my1", year=2021:2024) and worldmet::import_isd_hourly(code="037720-99999", year=2021:2024, source="fwf"). Source documentation: https://openair-project.github.io/openair/reference/importUKAQ.html and https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database . This produces the original source caches and merged data/raw/london_heathrow_data.csv. The recorded timestamp is 2026-10-17 22:19:19 UTC, but the script also writes this field on cached reruns, so the actual initial access date is not verified. Log fresh retrievals separately and never substitute them for the historical date.

## LAQN for North Kensington

The original data came from the documented LAQN API, not scraped web graphs. For each month from January 2021 through December 2025, use the URLs preserved in provenance/data_access_dates.csv. Example: https://api.erg.ic.ac.uk/AirQuality/Data/Site/Wide/SiteCode=KC1/StartDate=01-Jan-2025/EndDate=01-Feb-2025/csv . The acquisition code is research_code/extension_v3/src/download_laqn_sites.py and download_laqn_2025.py. Each original monthly manifest was checked against the matching raw CSV hash. MeasurementDateGMT is an observation clock; neither ratification nor real-time release is established by this export. See the timebase construction code before merging.

## Four geographic AURN sites

Station codes are PLYM, TRAN, DERR and SOUT. Download 2021–2025 RData records from https://uk-air.defra.gov.uk/openair/R_data/{SITE}_{YEAR}.RData . Exact candidate download URLs and hashes are in provenance/air_download_manifest.json. Download/conversion code is research_code/extension_v6/src/download_air.py and extract_air.R. The manifest covers eight screened candidates; only four were selected. These scripts expect candidate_sites.csv/site_selection.csv from the original archive. Selection code and protocol are included. No download timestamp was recorded; do not infer one from the November analysis lock.

## Geographic Open-Meteo ERA5

Use the exact four URL queries in provenance/weather_manifest.json. They request 2021-01-01 through 2025-12-31, models=era5, timezone=GMT, wind_speed_unit=ms, elevation=nan and cell_selection=nearest. The query includes boundary-layer height, which was excluded from the model because of missing values. study.py derives wind components and aligns weather by timestamp. No original access date is present in the request manifest; the analysis lock is not an access date.

## London Copernicus ERA5

London weather used the separate Copernicus one-point hourly ERA5 retrieval at latitude 51.5, longitude -0.25, covering 2021–2024 and 2025 in separate files. Required variables are t2m, d2m, u10, v10, sp, tp, ssrd and blh. Consult https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-timeseries and research_code/extension_v3/src/era5_convert_and_audit.py / era5_convert_2025.py. Conversion checks exact clocks, units, grid point and accumulation semantics. Raw ZIP/NetCDF archives and CDS credentials are excluded; the original data-access date was not verified from the conversion audit. Any account/API credentials must stay local. No licence is granted here to excluded archives.

All raw inputs, full training tables and bulky follow-up forecasts are omitted from this compact release. Their absence limits full model-refit reproducibility but not the included saved-forecast MAE verification. No data with unresolved redistribution rights is included merely because it was present on disk.
