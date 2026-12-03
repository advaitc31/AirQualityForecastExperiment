> **Historical record (December 2, 2026).** This report describes the preparation package as it stood before the revised manuscript was located. Its conclusion that no six-table/two-figure manuscript was available is superseded: the revised manuscript was found and verified on December 3, 2026 (see `AUDIT_SUMMARY.md` and `results/reproducibility_audit/REVISED_MANUSCRIPT_VERIFICATION.json`). Statements below that nothing had been pushed describe that date. The report is otherwise kept unchanged.

# Final publication preparation report

**Review status: the available submitted four-table manuscript is numerically verified. A six-table/two-figure manuscript has not been supplied or located, so that version cannot be certified.** Nothing has been pushed. No original research or manuscript files were modified.

## Manuscript version evidence

The user identified the submitted ISRC anonymous and author copies in Downloads. `ISRC_Air_Quality_Manuscript_AnonymousCopy.docx` and `ISRC_Air_Quality_Manuscript_AuthorCopy.docx` each contain four tables, zero drawing objects, zero media files and no numbered figure references. Their scientific body text from Abstract onward and all table contents are identical. The anonymous file is byte-identical to the November 28 audit target. The earlier `ISRC_Air_Quality_Author_Manuscript.docx` has the same four tables and scientific results; its declaration/AI-disclosure wording differs. No relevant newer Word manuscript with six tables and two figures was found in Downloads.

Only file/content hashes and structural counts are published in `SUBMITTED_MANUSCRIPT_COMPARISON.json`; author details and manuscript text are excluded. The result matrix and audit summary explicitly record the requested but absent Tables 5–6 and Figures 1–2 as NOT REPRODUCIBLE. The six regenerated historical figures are separate research artifacts, not evidence that the submitted manuscript contains two figures.

## Completed verification

The original proposed ZIP passed its CRC, exact file inventory and all 484 file hashes before extraction. The complete saved-analysis pipeline was rerun from that freshly extracted package, followed by the numerical checker and automated tests:

- 130 manuscript checks passed, including the actual Tables 2–4, result statements and coverage counts.
- 41 archived result/coverage tables matched: 44,164 numerical cells, maximum absolute discrepancy about 3.35e-14 (floating-point precision).
- The separate 30-row MAE verifier passed for 247,540 matched forecast records.
- All 18 tests passed: five MAE/integrity tests, four analysis tests and nine original pipeline/revision/latency tests.
- All six historical PNG figures and five SVG counterparts regenerated from verified numeric inputs. Historical image-byte identity is not claimed.
- All 436 scientific data and historical research-code files are unchanged from the supplied ZIP. No forecasting models were retrained and no scientific findings were changed.

The final public manifest and SHA256SUMS are regenerated after documentation changes; every file hash is checked again. Results are in `results/reproducibility_audit/`. The new manuscript-structure script was executed against both submitted copies. It is an additional document check, not a substitute for numerical verification.

## Access-date synchronization

All 216 original acquisition records preserve their recorded timestamps, source paths, URLs and hashes. Their earlier confidence/note fields are retained as `original_status` and `original_note`; current status and supported-window fields now agree with `ACCESS_DATE_FINDINGS.md`. `ACCESS_DATE_SUMMARY.csv` mirrors that document's eight evidence/confidence rows. The download guide now agrees with these records.

Group acquisition windows are not represented as exact per-file transfers. The geographic AURN and Open-Meteo evidence remains STRONGLY SUPPORTED. The London CDS 2025 browser transfer is verified, but the historical archive is absent for a new hash check. Exact first transfer of the early MY1 AURN/NOAA resubmission inputs remains UNVERIFIED; July project use and October cache timestamps do not establish it. Original download manifests and locked research protocols are retained as historical evidence, not retrospectively altered.

## Privacy and licensing

The scan covers code, prose and decompressed data, checks common credential/private-key formats, private filesystem paths, email-like strings, environments, caches and temporary files. Reviewed email-pattern matches in original numerical code are matrix multiplication expressions, not addresses. The scan outcome is separately recorded; pattern scans cannot prove absence of every conceivable secret.

Original code alone is enumerated under MIT, including the new document-audit script. Observations and derived results are not relabeled MIT. The provider pages continue to support the documented AURN and LAQN API reuse routes: [UK-AIR licensing](https://uk-air.defra.gov.uk/about-these-pages) and [LAQN API terms](https://www.londonair.org.uk/LondonAir/API/Default.aspx). Their attribution is retained. The LAQN general website's more restrictive notice does not authorize reuse of its graphs or other web content; none is added. Raw NOAA/Open-Meteo/CDS weather payloads, credentials, browser/editor forensic records and author contact information remain excluded. No new unresolved licensing issue was identified in the proposed changes.

## Every remaining issue

| Issue | Effect on publication review | Required resolution or disclosure |
|---|---|---|
| Requested six-table/two-figure version is absent | Cannot certify Tables 5–6 or Figures 1–2 as manuscript objects | If those objects are intended, provide that actual manuscript; otherwise retain the verified four-table description. |
| Manuscript availability statement still says archives are available on request | Text does not describe the planned expanded public package | After author approval and publication, update the manuscript's repository/commit citation if the journal permits. No manuscript edit was made here. |
| Full forecasting refits unsupported offline | Saved-statistic reproduction is not end-to-end model refitting | Exact training meteorology and remaining historical raw/lock dependencies would be required; current findings are reproduced without refits. |
| Upstream autocorrelation exposure/calibration is not rebuilt | Slopes and intervals reproduce conditional on saved analysis rows | Exact fitted preprocessing coefficients are not included; rebuilding them would require a preprocessing refit. |
| Original provider-export/conversion history is not rerun | Provenance has an upstream boundary | Processed coverage and site selection reproduce; recreating original raw conversions needs preserved exports and the conversion environment. |
| Old London persistence benchmark is reference-only | Not numerically used in the submitted Results | Restore original feature grids/eligibility masks for that separate historical result if desired. |
| Early MY1 AURN/NOAA first-transfer dates unresolved | Must not claim exact acquisition dates | Preserve UNVERIFIED status and the documented cache/project-use distinction. Other sources retain their confidence qualifications. |
| Fourteen NumPy timedelta deprecation warnings in original tests | No current test failures; future environment compatibility risk | Keep the tested dependency versions; any later compatibility change needs separate validation. |
| Historical figure/Word byte identity not established | Numeric plot inputs verified, not original rendering/layout bytes | Do not claim exact visual or Word-layout reproduction. |

No additional numerical mismatch, credential finding, unexplained temporary file or newly introduced licensing problem was identified. Final upload/push still requires author review and is not performed by this preparation.
