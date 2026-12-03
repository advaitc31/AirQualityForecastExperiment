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
- Original URL and source-hash references remain in `provenance/data_access_dates.csv`, `provenance/air_download_manifest.json`, `provenance/weather_manifest.json`, and `provenance/original_AURN_NOAA_source_manifest.csv`. The per-file CSV now includes current confidence and supported acquisition windows from this account. Original status/note fields are retained in original_status/original_note; recorded_access_utc remains the original manifest timestamp, not a newly inferred transfer date.

The repository documents retrospective forecasts and does not claim that source observations were operationally available at each forecast issue time.

## Reproducibility audit, 2026-12-02

This extension preserves the forensic findings already present in repository commit 5f06f06d7b7eb5c01fbcbad05d6a1faf31e4000f. It reconciles DATA_DOWNLOADS.md with them, without re-running the private browser/editor-history investigation or upgrading its confidence levels. No new source acquisition occurred. Original manifest evidence is preserved alongside explicitly labeled current findings. No per-file first-transfer timestamp is inferred from a group acquisition window.

## Final publication synchronization

provenance/ACCESS_DATE_SUMMARY.csv mirrors the eight source/evidence/confidence rows above. provenance/data_access_dates.csv now carries current evidence labels and supported acquisition windows, while preserving original_status, original_note and original recorded_access_utc. Group windows are explicitly marked as group evidence. Source download manifests, raw hashes and historical code remain unchanged as acquisition evidence. This synchronization adds no new forensic evidence and does not upgrade confidence.

## Consistency with the revised manuscript (2026-12-03)

The revised manuscript's "Data-access provenance" paragraph was compared with the table above. Its dates, time windows and confidence wording agree for all eight rows: KC1 October 27 and October 29; London ERA5 2021–2024 October 27 04:22:16–04:22:17 (strongly supported, exact transfer start/end not established); London ERA5 2025 completed browser download October 29 04:06:48–04:06:49 (archive absent for a new hash check); geographic AURN November 2 19:19:30–19:20:06; Open-Meteo November 3 00:18:18–00:19:12; July 13 project use and the unresolved October 17 cache timestamps for the early Marylebone AURN and Heathrow NOAA inputs. No new forensic evidence was gathered and no confidence level was changed.
