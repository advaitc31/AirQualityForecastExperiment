# Audit summary

## Final verification against the revised manuscript (December 3, 2026)

**Target.** The revised manuscript, *Weather and pollutant history across forecast horizons: Retrospective comparisons at six UK monitoring sites*, with six tables and two embedded figures (anonymous and author copies; hashes in `provenance/MANUSCRIPT_AUDIT_TARGET.json`). Both copies have identical tables and identical text from the Abstract onward. The earlier December 2 preparation had been checked against the November 28 four-table version, because the revised file had not been located at that time.

**What was checked.** Every table, both figures and all numerical statements in the Results were compared with outputs recalculated from this repository. No model was refitted, and no data, prediction, archived result or historical code file was changed.

| Manuscript object | Result |
|---|---|
| Table 1 (sites) | Site selection re-derived by the coverage rule; AURN station names and classes match. MY1 is classed "Urban Traffic" by AURN and described as "urban roadside" in the manuscript. |
| Table 2 (design) | Matches original code and configuration; coverage counts recalculated. |
| Tables 3, 5, 6 | All values, sample sizes and intervals match (24, 30 and 14 checks). |
| Table 4 (30-row MAE) | All 120 values (n, HC, CW, HCW MAE) match the standard-library recalculation at three decimals. |
| Figures 1–2 | Regenerated from inputs that match the archived tables exactly. The embedded images match the regenerated plots (mean grey-level difference 1.4/255 and 1.5/255; unrelated control figures 17–18/255). |
| Text, Sections 2–3 | All 64 numerical statements checked match, including the new 7,336-origin no-delay cohort (+0.521). |
| Data-access paragraph | Agrees with `ACCESS_DATE_FINDINGS.md` for all eight sources. |

**Discrepancies.** No numerical discrepancy was found. Two editorial issues in the manuscript were reported to the author and are not changed here: Section 3.2 refers to "Figure S2", which is not part of the manuscript (the corresponding plot is manuscript Figure 2), and Section 7 still says code and analysis archives "can be provided on request" although much of that material is now public in this repository.

**Tests.** See `results/reproducibility_audit/REVISED_MANUSCRIPT_VERIFICATION.json` for the run record. Summary: 30-row MAE verification PASS (247,540 matched forecast records); 18 automated tests passed (5 MAE, 4 analysis, 9 original pipeline); 41 archived result tables matched; 130 earlier manuscript checks passed; 267 revised-manuscript checks passed; public-file manifest and SHA-256 hashes verified.

**Remaining limits** are unchanged and listed in `REPRODUCIBILITY_GAPS.md`: no full model refitting, no rebuild of the upstream autocorrelation calibration, no rerun of raw provider conversions, the historical London persistence benchmark is reference-only, figure bytes are not identical, and the first-download dates of the early Marylebone AURN/NOAA inputs remain unverified.

## Earlier audit findings (December 2, 2026; text preserved, headings demoted)

The text below is the December 2 record. Its statements that nothing had been pushed, that the package was "proposed", and that the six-table/two-figure manuscript was absent describe that date and are superseded by the section above. Table numbers in it follow the four-table version (its Tables 1–4 are revised Tables 2, 3, 5 and 6).

### Final publication preparation: submitted ISRC copies

Prepared locally for review. Nothing has been pushed. Original archive and submitted manuscripts are unchanged.

**Version issue:** the user-confirmed submitted ISRC anonymous and author copies are the November 28 files. Both contain four tables and zero figures, not six tables and two figures. Their scientific body and table contents match exactly, and the anonymous file is byte-identical to the previously audited version. The matrix explicitly marks the four requested but absent manuscript objects NOT REPRODUCIBLE. It would be inaccurate to certify a six-table/two-figure manuscript that was not found.

The proposed package reproduces the manuscript's main quantitative findings from saved original results without refitting forecasting models. A fresh clone passed **130 manuscript checks**, **41 archived result/coverage table comparisons** (44,164 numerical cells), the **30-row MAE verification**, and **18 unit tests**. The maximum archived numerical difference was 3.35e-14; the check tolerance is documented. All six historical plots regenerate. The target manuscript has four tables and no embedded figures.

### Review files

- REPRODUCIBILITY_MATRIX.csv and .md: result-by-result script, input, command, output and status mapping.
- FULL_REPRODUCTION.md: complete offline commands and adapter explanations.
- REPRODUCIBILITY_GAPS.md: remaining upstream/refit limitations and the minimum restoration needed.
- PUBLICATION_REVIEW.md: file scope, privacy/licensing review and exclusions.
- ../PUBLIC_FILE_MANIFEST.csv: exact proposed public filenames, sizes and SHA-256 values.
- ../results/reproducibility_audit/: actual numeric comparisons and fresh-clone verification record.

### Findings and fixes

No discrepancy was found between the checked main numerical manuscript claims and the reproduced original results. The apparent KC1 2024 interval difference is the archived issue-hour correction, not a changed result. Primary and later sensitivity intervals retain their different seeds, draws and clocks. The Southampton common-five-horizon cohort remains distinct from the separate-horizon MAE table.

The original public package lacked the forecasts and design rows needed for broader inference. Those inputs are now included, with source hashes, original statistical code and deterministic adapters. Geographic site ranking, all candidate quarterly coverage and London observation completeness also reproduce. A first fresh-clone test found one missing original helper; it was restored verbatim and all tests then passed.

### Exact remaining limits

- Full forecasting model refits remain unsupported offline because exact training meteorology and some historical raw/lock dependencies are excluded.
- The exploratory autocorrelation **slopes and intervals reproduce**, but reconstructing the upstream residual-exposure/calibration rows without refitting the preprocessing model requires its original fitted coefficients, which are not included.
- Original provider-export conversion history is not regenerated. Coverage and selection do reproduce from preserved processed observations and station metadata.
- The old London persistence benchmark table, not numerically used in this manuscript's results, is retained as reference only.
- Historical image bytes/Word layout are not claimed identical; plotted numerical inputs are verified.
- Exact first-transfer dates for early MY1 AURN/NOAA files remain unverified. Recovered dates for other sources retain the qualifications in ACCESS_DATE_FINDINGS.md.

MIT applies only to explicitly listed original code. Provider-derived data retain their own terms and attribution. No raw weather payloads, private forensic records, credentials or author contact details are added. The no-refit and retrospective interpretation remain unchanged.

### Final publication preparation

The full pipeline and all 18 automated tests were rerun from the supplied ZIP; 130 manuscript checks and 41 archived-table comparisons passed again. Source-access evidence is synchronized while original records are retained. See FINAL_PUBLICATION_REPORT.md for the complete remaining-issue list, especially the unsupported six-table/two-figure version premise.
