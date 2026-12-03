# Publication review: contents, exclusions, privacy and licensing

This review was prepared on December 2, 2026 for the expanded saved-analysis release and rechecked on December 3, 2026 for the revised manuscript (see AUDIT_SUMMARY.md). The exact file inventory is PUBLIC_FILE_MANIFEST.csv, with SHA256SUMS for independent integrity checking. It includes the original public package as well as the additions. Git history retains the earlier repository commits. No original archive file has been overwritten or altered.

## Contents and exclusions

Added saved-analysis inputs: 277 compressed forecast/analysis/observation files (including eight candidate-site AURN histories, station metadata and two minimal London observation subsets), plus their source manifest. Existing 30 compact MAE forecast files remain for backward-compatible verification. Additional reference tables and the KC1 timing-audit JSON provide independent comparison targets. New scripts extract saved results, execute original statistical functions, check manuscript values and maintain inventories. Documentation includes the audit matrix, reproduction commands, exact remaining gaps, attribution and expanded AI disclosure. The manuscript itself, personal metadata, full raw/training meteorology, account files, environments, model binaries and private forensic evidence are excluded.

The package retains the archived input schemas for direct reuse of original code. It omits unused KC1 weather variants and the unused 2025 MY1 extension, generated result duplicates, raw weather snapshots, full training matrices and pre-rendered image duplicates. It is a compact saved-analysis release, not a byte-minimal sufficient-statistic encoding that would prevent independent origin/cohort checks.

## Privacy and licensing review

A content scan included decompressed CSVs and existing code/documentation, checking token formats, private-key headers, personal filesystem paths and email-like strings. No credentials or private paths were found. Four email-pattern matches were inspected: all were Python matrix multiplication expressions, not addresses. Numeric scientific data include monitoring-station identities/times, not participant records. This is a documented scan, not a guarantee against every possible secret pattern.

Additional observations are AURN/LAQN API numerical data under the provider terms cited in LICENSING_AND_ATTRIBUTION.md. The AURN and LAQN API licence statements were checked again on December 2, 2026. No raw meteorological payload with uncertain redistribution scope is added. Original code alone receives MIT via LICENSE_CODE_FILES.txt; data, results, provenance and third-party material are excluded from that grant. Historical acquisition confidence levels remain unchanged.

All 277 source inputs were rehashed against the original archive after extraction; the archived reference copies were also byte-compared. Scientific findings and original research files were not changed. Full analysis verification is from a separate local clone, with results recorded in results/reproducibility_audit.

The first fresh-clone test exposed an omitted helper required by an existing test. The original latency_sensitivity.py was added verbatim, with source/public hashes in provenance/ADDITIONAL_CODE_HASHES.json. This is a packaging fix, not a new analysis.

## December 3 recheck

Before the revised-manuscript update was published, the whole repository was scanned again, including decompressed data files, for credential and private-key formats, local filesystem paths, personal email addresses and contact details, manuscripts, submission correspondence, environment files, caches and temporary files. Nothing was found. The only email-like match is a Python matrix-multiplication expression (`w@xy.reshape`). The largest file is 13 MB. No raw NOAA, Open-Meteo or Copernicus weather values are included; the redistributed observations are AURN and LAQN API data under the Open Government Licence, as documented in LICENSING_AND_ATTRIBUTION.md. Provider licence pages were last checked on December 2, 2026. The files added on December 3 are a verification script (MIT, listed in LICENSE_CODE_FILES.txt), the transcribed manuscript values it checks, and two JSON verification records containing hashes and check results but no manuscript text. As before, a pattern scan cannot prove that no conceivable secret is present.
