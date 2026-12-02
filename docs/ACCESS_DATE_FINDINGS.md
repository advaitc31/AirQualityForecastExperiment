# Historical acquisition date findings (updated December 2026)

Dates are UTC. An **acquisition date** documented by an original session is not necessarily the **first-ever transfer** of those bytes. Browser transfer receipts, retained terminal sessions, file hashes and source manifests are distinguished from filesystem write times.

| Source | Supported acquisition evidence | Confidence |
|---|---|---|
| LAQN North Kensington (KC1), 2021–2024 | 2026-10-27 05:55:54.816626–05:59:43.874056; original monthly successful-download manifests and raw CSV SHA-256 matches | VERIFIED |
| LAQN North Kensington (KC1), 2025 | 2026-10-29 04:18:20.406226–04:19:15.864540; original monthly successful-download manifests and raw CSV SHA-256 matches | VERIFIED |
| Copernicus CDS ERA5 London, 2021–2024 | 2026-10-27 04:22:16–04:22:17; Chrome quarantine record, ECMWF archive-origin URL, and preserved ZIP/NetCDF SHA-256 hashes matching the conversion audit | STRONGLY SUPPORTED |
| Copernicus CDS ERA5 London, 2025 | 2026-10-29 04:06:48.336968–04:06:49.124152; Chrome completed-download entry, full transfer (409,885/409,885 bytes), archive basename matching conversion audit | VERIFIED completed browser transfer; historical archive absent for a new hash comparison |
| Geographic AURN (40 annual files across eight candidate sites) | 2026-11-02 19:19:30.714–19:20:06.108; retained timestamped terminal run, 40 clustered writes, URL/hash matches to original acquisition manifest | STRONGLY SUPPORTED |
| Open-Meteo ERA5 (four retained sites) | 2026-11-03 00:18:18.527–00:19:12.167; retained timestamped terminal run, four response records, clustered writes and URL/hash matches | STRONGLY SUPPORTED |
| AURN Marylebone Road and NOAA Heathrow, earlier project | 2026-07-13 UTC; preserved editor revisions/terminal excerpts and a July joined output show contemporaneous import and use | APPROXIMATE project-use date, not verified original transfer |
| Exact AURN Marylebone and NOAA Heathrow resubmission inputs | Cached source files created 2026-10-17 22:18:54; manifest written at 22:19:19; the script writes its timestamp even after cached reuse | Initial transfer UNVERIFIED |

## Evidence and limitations

- The 2021–2024 London Copernicus archive and its internal NetCDF were rehashed and agree with the historical conversion audit. The browser/quarantine evidence dates an archive event, but an explicit completed Chrome download row was not recovered.
- For the 2025 London archive, Chrome records a completed download at 2026-10-29 04:06:49 UTC and visits to the relevant CDS pages shortly before. The archive no longer exists at the recorded location; identification relies on its matching basename, provenance and conversion sequence.
- The geographic acquisition programs call `curl` only for missing files. Their preserved terminal runs and all 44 file-write/hash matches strongly support the stated days. They do not record per-file HTTP transfer receipts; earlier cached copies cannot be conclusively excluded.
- The older AURN/NOAA work predates the October resubmission folder. `research_code/test.R` writes `Sys.time()` after both fresh download and cached reuse, so the October 17 manifest is not proof of a first acquisition. July 13 is not a first-download date for the exact October source files.
- Observation years 2021–2025, ZIP/cache-directory dates, derived output dates, later GitHub commits and data-service page visits are **not** represented as original data acquisition dates.
- The complete private forensic investigation also identifies local VS Code history records, terminal-session line numbers, Chrome download-record IDs, browser quarantine evidence and all 44 source hashes. Private filesystem paths and browser-profile metadata have deliberately not been published in this summary.
- Original URL and source-hash references remain in `provenance/data_access_dates.csv`, `provenance/air_download_manifest.json`, `provenance/weather_manifest.json`, and `provenance/original_AURN_NOAA_source_manifest.csv`. The older CSV was compiled before this forensic recovery, so blank/uncertain date fields therein must be read together with this updated account.

The repository documents retrospective forecasts and does not claim that source observations were operationally available at each forecast issue time.
