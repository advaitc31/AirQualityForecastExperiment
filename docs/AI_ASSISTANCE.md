# Generative-AI assistance

This file records the generative-AI assistance used in the research and in preparing this repository, in chronological order. Earlier sections are kept as written.

The project history records OpenAI ChatGPT/Codex assistance with analysis-code development, computational checks, figure generation and manuscript drafting. The preserved project contains acquisition, timebase checks, forecasting, bootstrap analyses, geographic extension, algorithm/year/seed follow-ups and an exploratory recent-autocorrelation analysis. It does not provide a reliable line-by-line authorship log, so this disclosure does not claim that every line was independently written or checked by the author or assign exact prompts/models to historical files.

For this ISRC preparation, Codex located saved forecasts, wrote the extraction and independent verification scripts, calculated the requested MAEs without training, checked reported gains under matching cohorts, inspected acquisition evidence, checked provider licensing pages, curated the publication folder, and drafted its documentation. The author is responsible for reviewing the analysis, deciding the code licence, approving publication and the final scientific claims.

Checks performed for this package: 30 complete site/horizon rows; 247,540 matched forecast records; all three models on identical finite rows within each horizon; saved MAE and sample-count agreement; London original HC/HCW forecast parity at all five horizons; common-five-horizon weather-gain agreement; geographic pairwise 12-minus-1 contrast agreement; independent standard-library MAE recalculation; explicit rejection tests; source and public-file SHA-256 checks; scan for personal information and credential patterns.

These checks do not establish real-time data availability, causality, universal geographic generalization, or exact refitting from current data services. Original acquisition dates are not invented. No synthetic observations, invented forecasts or newly fitted models were used to complete the requested table.

## December 2 reproducibility extension

Codex mapped the November 28 manuscript to original scripts and saved results, wrote lossless extraction and analysis-only adapters, reused original numerical function bodies, implemented manuscript and archive comparisons, regenerated historical figures, reconciled access-date documentation and prepared the public-file inventory. Codex also identified the archived KC1 issue-clock correction and kept it distinct from the initial interval. No forecasting models were refitted and no observations or forecasts were fabricated. Full-clone verification outcomes are recorded in results/reproducibility_audit; upstream exposure construction and raw-data/model-refit limitations remain explicit. Human author review and publication approval remain required.

Final publication preparation: Codex compared the actual user-confirmed submitted Word copies using file/content hashes, found their four-table/no-figure structure unchanged, recorded the requested-but-absent objects, synchronized access-date evidence without inventing timestamps, and reran the saved-result checks. No manuscript was rewritten and no scientific finding was changed.

## December 3 revised-manuscript verification and release preparation (Anthropic Claude)

At the author's request, Claude (Anthropic's Claude Code agent, Claude Opus 5.5 model) performed the final verification and repository update. It:

- located the revised six-table, two-figure manuscript and the December 2 preparation package, and confirmed that the package had been checked against the earlier four-table version;
- compared every table, both figures and the new numerical statements in the revised manuscript with the reproduced outputs, including a pixel comparison of the embedded figure images with the regenerated plots;
- wrote `scripts/check_revised_manuscript.py` and transcribed the 122 manuscript values it checks into `provenance/REVISED_MANUSCRIPT_VALUES.csv` (the transcription is itself checked against independently recalculated values);
- rewrote the README and updated the reproducibility matrix, audit summary, reproduction guides, gaps, publication review, download and access-date notes, licensing file list, audit-target record and this disclosure;
- reran the full reproduction pipeline and all automated tests from a clean copy, repeated the privacy and credential scan, and regenerated `PUBLIC_FILE_MANIFEST.csv` and `SHA256SUMS`.

Claude did not refit any model, alter any data, prediction, archived result or historical research-code file, or edit the manuscript. No scientific finding was changed. The revised manuscript's own generative-AI disclosure names ChatGPT and Codex; this repository-preparation step took place after that text was written. The author is responsible for reviewing these changes and approving publication.
