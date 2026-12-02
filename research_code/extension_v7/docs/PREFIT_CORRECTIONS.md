# Pre-fit corrections

The initial test execution detected a module-name collision: importing v6 study put its directory first on the module path, so the tests imported the old analyze module. The path now appends the v6 source directory, retaining the v7 inference module. The future-data perturbation test initially changed a source observation whose interval ended exactly at the training cutoff, which is legitimately eligible. Its perturbation now starts at source intervals beginning at the cutoff. Model boundaries were unchanged.

A shell command proceeded to create an initial lock after the failed test invocation. No model was fitted and no prediction output existed. That lock is retained as prefit_superseded_lock.json. The corrected code is tested before creating the effective followup_lock.json. These corrections occurred before any v7 model outcome.
