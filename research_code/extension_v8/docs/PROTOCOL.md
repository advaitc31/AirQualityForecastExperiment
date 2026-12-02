# Extension 1 recent autocorrelation and incremental weather value

This is a bounded exploratory follow-up motivated by the external review and known v6/v7 forecast results. Existing 2024/2025 outcomes have been examined. No claim of new independent holdout validation or prospective preregistration is made. Freeze this protocol and implementation before examining any persistence–gain association. Retain all outcomes and do not vary windows, definitions, controls or model sets to obtain significance.

## Question and information boundary

Does a weaker recent linear autocorrelation signal predict a larger HC-to-HCW error reduction, conditional on site, forecast horizon, calendar patterns and recent pollution level/variability? This is a conditional association question, not a causal mechanism or an operational validation.

Use the four geographic ozone stations, horizons 1/3/6/12/24 and fixed seed42 RF, Ridge and HGB forecasts in 2024 and 2025. No forecasting model is refitted. Eight auxiliary calendar climatologies are fitted: standardized Ridge alpha1 predicts ozone from the original ten calendar harmonics using only eligible source observations in 2021 through the end of the year before evaluation. This climatology is fixed for the evaluation year. Subtract it from the raw hourly source series to remove training-estimated periodic structure. Negative or nonfinite source observations remain missing; do not fill.

At pollution-hour label t (assumed issue t+1), compute Pearson correlation between residual ozone at u and u−h using u in the 720-hour trailing window [t−719,t]. All paired observations have completed by assumed issue. Require at least576 finite pairs, at least576 finite raw observations for mean/SD, and positive residual variances. Retain the sign of rho in output, but define weakness as 1−rho². Squaring avoids labeling a strong negative autocorrelation as an absence of linear predictive information. This is a proxy for recent linear autocorrelation strength, not a direct measurement of all information in a nonlinear history model.

Center/scale weakness, trailing raw ozone mean and log(1+trailing raw ozone SD) using finite reference rows from 2021 through the pre-evaluation cutoff. Calendar harmonics are the same ten predictors as v6. Reference transforms and climatologies do not use test outcomes. The 30-day window is fixed; do not search alternative windows.

## Association model and effects

Within each site/horizon/year, use exactly the same complete eligible origins for all three algorithms. Outcome g is absolute HC error minus absolute HCW error in µg/m³. Fit ordinary least squares with intercept, standardized weakness, the ten calendar harmonics, standardized trailing level and log-SD. The weakness coefficient gives the change in conditional mean weather gain per one training-reference SD of increased autocorrelation weakness. A positive coefficient supports the proposed association under this specification. Do not use contemporaneous HC test error as the persistence predictor, which would share an algebraic term with g.

Report every one of the120 site/horizon/year/algorithm coefficients descriptively, with counts, conditioning diagnostics, and raw rho/weakness distributions. A simple intercept-plus-weakness slope is a descriptive confounding check, not an additional significance test. Also report descriptive coefficients after calendar-only adjustment to show the role of pollution level/variance controls; these are not additional tested outcomes.

For each of six year/algorithm combinations, average the20 fully adjusted coefficients equally across four sites and five horizons. This balances site and horizon and prevents a mere across-horizon correlation from answering the question. Do not treat sites, horizons, seeds or years as independent sampling units. The six pooled coefficients form one Bonferroni family. Do not select a favorable model or pool years as independent replications.

## Dependence and uncertainty

Resample synchronized circular calendar-day blocks across all sites and horizons within each evaluation year. Use28-day blocks as primary because the exposure uses a30-day window; sensitivity lengths7,14,56 days. Use20,000 draws and seed20261104 for each block length. Retain366 days in2024 and365 in2025. Refit each OLS association under each draw using resampled daily sufficient statistics; recompute the equally weighted mean. Report unadjusted95% and six-test-adjusted intervals, explicitly conditioned on selected sites, fixed forecasts, fitted climatology and transformations. Bootstrap does not include uncertainty from training the climatology or original forecasting models. Intervals depend on block/stationarity assumptions; do not choose a block size by its outcome.

Require at least2,000 eligible test hours over100 distinct days per cell and full-rank design with condition number below1e10 for the observed normal matrix. If a cell fails, report failure and do not silently remove it or redefine the pooled target. Require finite successful bootstrap solutions; report numerical failures rather than changing regularization after outcomes. No additional regression transformations or subgroup searches follow the results.

## Verification and stopping

Before locking: test exact past-window correlation against a direct calculation, invariance to perturbations after issue, isolation of training from test-year perturbations, algebraic equivalence of weighted daily-statistic OLS and repeated-row OLS, and leap-year block sizes. Audit final row-level predictor windows against raw snapshots, saved targets/predictions against v6/v7, association coefficients with an independent least-squares implementation, all pooled point effects, family sizes and input/code hashes. Archive all eligibility decisions, association rows and six results regardless of direction. Stop after these specified tests and report the result as exploratory, including a null or opposite-direction result.
