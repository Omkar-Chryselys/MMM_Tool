# Consolidated Notes

This is the single consolidated notes file for the repository.

It preserves the full contents of the previously separate notes files:

- `mmx-tool/notes.md`
- `notes.md`

## Imported from `mmx-tool/notes.md`

# Saturation Change Notes

## Summary

The saturation flow was updated so downstream modeling, response curve, optimization, impact calculation, and ROI logic can use the same saturation implementation as feature engineering.

This work started by replacing the old modeling-only saturation helper with the shared `apply_saturation(...)` helper from feature engineering. After that, the flow was extended so downstream sites are no longer implicitly limited to `log` saturation and can use `negexp` as well.

## Functional Changes

### 1. Shared saturation usage

- `src/mmx_tool/pipelines/modeling/node.py`
  - `saturation(...)` now delegates to `apply_saturation(...)`.
  - `get_revenue(...)` now accepts `saturation_method`.
  - Added `saturation_derivative(...)` for method-aware marginal calculations.

### 2. Method-aware response curve outputs

- `src/mmx_tool/pipelines/modeling/response_curve.py`
  - Resolved both saturation parameter (`c`) and saturation method per channel from feature engineering config.
  - Response/revenue calculations now pass `saturation_method` into `get_revenue(...)`.
  - `generate_response_curves(...)` now returns:
    - `saturation_alpha`
    - `saturation_method`

- `src/mmx_tool/pipelines/modeling/pipeline.py`
  - Added `saturation_method` as an output from the response curve node.

### 3. Pipeline wiring for downstream consumers

- `src/mmx_tool/pipelines/optimization/pipeline.py`
- `src/mmx_tool/pipelines/impact_calculations/pipeline.py`
- `src/mmx_tool/pipelines/roi/pipeline.py`

These pipelines were updated to consume the new `saturation_method` dataset alongside `saturation_alpha`.

### 4. Optimization and impact calculations

- `src/mmx_tool/pipelines/optimization/node.py`
  - Added support for carrying channel-level `saturation_method` through optimization units.
  - Optimization objective now passes the selected method into `get_revenue(...)`.
  - Added `_mroi_for_activity(...)` and `_format_whole_number(...)` in this module so impact calculations can import and use them consistently.

- `src/mmx_tool/pipelines/impact_calculations/node.py`
  - Modeling and optimization impact flows now accept `saturation_method`.
  - Historical and scenario MROI calculations now use the correct method per channel.

### 5. ROI marginal logic

- `src/mmx_tool/pipelines/roi/node.py`
  - `compute_marginal_roi(...)` now accepts `saturation_method`.
  - Marginal ROI is now computed using the derivative of the selected saturation curve.
  - It uses average adstocked activity where available, falling back to raw channel activity.

## Log Saturation Formula Correction

The original feature engineering implementation for log saturation was:

```python
np.log1p(1 + (c * x))
```

That was corrected to the intended standard form:

```python
np.log1p(c * x)
```

Files updated:

- `src/mmx_tool/pipelines/feature_engineering/node.py`
- `src/mmx_tool/pipelines/modeling/node.py`

Because of that correction, the derivative for log saturation was also changed from:

```python
alpha / (2 + alpha * x)
```

to:

```python
alpha / (1 + alpha * x)
```

## New Dataset

- `conf/base/optimization/catalog.yml`
  - Added `saturation_method` JSON dataset:
    - `Data/08_reporting/saturation_method.json`

## Test Updates

- `tests/pipelines/modeling/test_node.py`
  - Added tests for:
    - shared log saturation usage
    - `negexp` saturation support
    - log revenue path
    - negexp revenue path

- `tests/pipelines/optimization/test_node.py`
  - Updated existing impact tests to include `saturation_method`
  - Added a negexp impact/MROI coverage case

## Verification Performed

- Python syntax compilation (`py_compile`) passed for edited modules.
- Direct runtime checks passed for:
  - log saturation
  - negexp saturation
  - shared revenue path
  - negexp MROI path

## Limitation

`pytest` could not be run end-to-end in the available interpreter because `pytest` is not installed in that environment.

---

## Imported from prior repo-level `notes.md`

## Scope covered

This note captures the work completed in this chat across `diff.md` analysis, modeling-pipeline code changes, pipeline execution, ROI fixes, and config updates.

## Diff review highlights

Reviewed `diff.md` and flagged the main merge-risk areas:

- Pipeline/output contract drift between `final_algo_brnach_ab` and `shriyansh_v1`
- Config/schema drift, especially around parameter shapes and branch-specific assumptions
- Optimization guardrails and stricter segmentation requirements
- ROI logic mismatch risk
- Segment-first modeling brittleness for incomplete configs
- Response-curve ownership split across branches

## Modeling merge work implemented

Goal requested:

- Keep equation generation logic from `final_algo_brnach_ab`
- Preserve `train_model` switching between `OLS` and `LME`
- Emit an exhaustive model performance/report output that includes fields from both branches

Files updated:

- `mmx-tool/src/mmx_tool/pipelines/modeling/node.py`
- `mmx-tool/src/mmx_tool/pipelines/modeling/pipeline.py`
- `mmx-tool/tests/pipelines/modeling/test_node.py`

Implemented behavior:

- `create_eq()` now enforces segment-aware formulas and channel x segment interactions
- `train_model()` still supports switching between `OLS` and `LME`
- `generate_lmm_results()` was expanded to emit both the existing outputs and the richer reporting outputs
- Response-curve/reporting integration was kept compatible with the segment-interaction model structure

Expanded modeling outputs now include:

- `performance`
- `final_coefficients`
- `lt_coefficients`
- `feature_df`
- `models_meta`
- `lmm_performance`
- `lmm_fixed_effects`
- `lmm_final_coefficients`
- `lmm_contribution`
- `lmm_roi`
- `lmm_trend_seasonality`
- `lmm_hcp_variability`
- `lmm_residuals`
- `contrib_summary`
- `contrib_ts`
- `contrib_hcp_month`
- `contrib_segment_summary`
- `model_results_json`

## Data/catalog adjustment made to run the project

The raw input provided in the workspace was an Excel file rather than the expected CSV.

File updated:

- `mmx-tool/conf/base/data_engineering/catalog.yml`

Change made:

- `raw_sales_data` was switched from `CSVDataset` with `mmm_dataset_datetime.csv`
- to `ExcelDataset` with `mmm_dataset_datetime.xlsx`

This allowed Kedro runs to succeed with the pasted input file.

## Reach logic change in model results

User request:

- Change the reach number in model results to use the unique exposed HCP count for the feature

File updated:

- `mmx-tool/src/mmx_tool/pipelines/modeling/node.py`

Change made in `build_model_results_csv()`:

- `reach` now uses unique HCP count among rows where the relevant channel activity is greater than zero
- It still falls back to configured `reach_assumptions` if feature-specific reach cannot be derived

Observed result:

- `reach` became feature-specific and segment-specific in `model_results.csv`

Related clarification:

- `pre_outlier` still reflects `time_period * unique_hcps_in_subset`
- That means it varies by segment population and is not yet feature-specific

## ROI bug fix

Problem identified:

- `lmm_roi` was dividing `sales_contribution` by unit cost only
- This made ROI values unrealistically large

File updated:

- `mmx-tool/src/mmx_tool/pipelines/modeling/node.py`

Change made in `channel_roi()`:

- Added spend calculation using actual historical activity totals from feature/modeling data
- Preserved `cost` as unit cost
- Added `spend` column
- Changed ROI formula to `sales_contribution / spend`

After the fix, `lmm_roi` now reports spend-based ROI and is consistent with the intent of `model_results.csv`.

## Feature-engineering config update from BEST_CONFIG

User provided a `BEST_CONFIG` mapping with:

- `alpha` -> `adstock_lambda`
- `horizon` -> `adstock_months`
- `transform` -> `saturation.method`
- `c` -> `saturation.c`

File updated:

- `mmx-tool/conf/base/feature_engineering/parameters.yml`

Changes made:

- Updated per-channel `adstock_lambda`
- Updated per-channel `adstock_months`
- Updated per-channel saturation `method` and `c`
- Normalized provided transform value `negex` to supported code value `negexp`

## Pipeline runs completed

Interpreter used:

- `C:\Users\AnubhabBose\AppData\Local\Python\pythoncore-3.14-64\python.exe`

Reason:

- Default `python` and `py` commands resolved to WindowsApps stubs and were not usable in this shell

Kedro note:

- Runs were executed with warning suppression for the Kedro Python 3.14 compatibility warning
- `KEDRO_DISABLE_TELEMETRY=1` was set for the shell session during runs

Successful runs completed during this chat:

1. Modeling pipeline run after the branch-merge implementation
2. Modeling pipeline rerun after the reach change
3. Modeling pipeline rerun after the spend-based ROI fix
4. End-to-end run through modeling outputs after applying `BEST_CONFIG`:
   `kedro run --pipeline __default__ --to-nodes build_model_results_csv`

## Key modeling results observed before BEST_CONFIG update

From the earlier successful modeling run:

- `R² = 0.8152`
- `adj R² = 0.8151`
- `RMSE = 7.6931`
- `nobs = 48000`

Segment fit:

- `High`: `R² = 0.6285`, `RMSE = 7.8143`
- `Low`: `R² = 0.6179`, `RMSE = 7.7849`
- `Medium`: `R² = 0.6393`, `RMSE = 7.5783`

Notable outputs:

- Strongest positive fixed effects included `Email_sat:segment[High]`, `Calls_sat:segment[High]`, and `Samples_sat:segment[High]`
- Initial `lmm_roi` values were later corrected because they were based on unit cost rather than spend

## Key modeling results after BEST_CONFIG update

Run status:

- Successful through `build_model_results_csv`

Primary fit metrics:

- `R² = 0.7548979802434745`
- `adj R² = 0.7547293531607083`
- `RMSE = 8.860091747584162`
- `nobs = 48000`

Segment fit:

- `High`: `R² = 0.5062242744066836`, `RMSE = 9.009274542583045`
- `Low`: `R² = 0.4885728342952663`, `RMSE = 9.006628092088238`
- `Medium`: `R² = 0.5241731474887263`, `RMSE = 8.704493627208203`

Selected formula:

- `target ~ Calls_sat:segment + Email_sat:segment + Ads_sat:segment + Webinar_sat:segment + Samples_sat:segment + Detail_sat:segment + Event_sat:segment + Digital_sat:segment + Banner_sat:segment + Video_sat:segment + target_lag_1 + target_lag_2 + target_lag_3`

Largest fixed effects observed:

- `Calls_sat:segment[High] = 253.860775`
- `Calls_sat:segment[Medium] = 231.902732`
- `Calls_sat:segment[Low] = 209.370710`
- `Email_sat:segment[High] = 24.132748`
- `Digital_sat:segment[High] = 20.547079`

Spend-based `lmm_roi` after the config update:

- `Email`: contribution `378,740`, spend `28,869.2`, ROI `13.12`
- `Detail`: contribution `170,424`, spend `48,307`, ROI `3.53`
- `Samples`: contribution `2,079,305`, spend `963,260`, ROI `2.16`
- `Digital`: contribution `303,116`, spend `239,795`, ROI `1.26`
- `Calls`: contribution `481,689`, spend `575,718`, ROI `0.84`

## Output locations referenced during the chat

Main reporting outputs:

- `mmx-tool/Data/08_reporting/lmm_performance.json`
- `mmx-tool/Data/08_reporting/lmm_fixed_effects.parquet`
- `mmx-tool/Data/08_reporting/lmm_roi.parquet`
- `mmx-tool/Data/08_reporting/model_results.csv`
- `mmx-tool/Data/08_reporting/response_curve.csv`

## Outstanding notes

- Warnings still appear for missing `adstock_lambda` on `Intercept` and `target_lag_*`
- `pre_outlier` is still segment-population based, not feature-exposure based
- The latest config run reduced overall fit versus the earlier configuration, while making `Calls` much more dominant in the fitted coefficients

## Notebook and Kedro alignment update

### Scope

This section captures the later work done to compare:

- the Kedro modeling pipeline through `build_model_results_csv`
- the notebook:
  - `C:\Users\AnubhabBose\OneDrive - Chryselys Services Private Limited\Desktop\MMM\Testing with Dummy Data\adstock_transform_ols_from_config.ipynb`

Goal:

- run both implementations
- compare transformed features, coefficients, and metrics
- diagnose mismatches
- update code so both implementations align

### Key finding

The main mismatch was caused by a difference in finite-window adstock semantics.

Notebook behavior:

- `horizon = N` means current period plus previous `N` periods
- implemented via `for lag in range(horizon + 1)`

Original Kedro behavior:

- `adstock_months = N` meant a total window length of `N`
- so `adstock_months = 1` meant current period only

As a result:

- notebook `horizon = 1` was equivalent to Kedro `adstock_months = 2`
- this created the largest differences in channels with short carryover, especially `Webinar`

### Diagnostic work completed

Verified during comparison:

- raw Excel source used by Kedro and notebook was identical
- lag features matched exactly
- interaction-model formulas were aligned after notebook updates
- when the notebook formula was fit on Kedro-engineered features, results matched Kedro

This confirmed the remaining gap came from feature engineering rather than downstream regression code.

### Notebook changes made

File updated:

- `C:\Users\AnubhabBose\OneDrive - Chryselys Services Private Limited\Desktop\MMM\Testing with Dummy Data\adstock_transform_ols_from_config.ipynb`

Changes made:

- notebook now fits the interaction model by default
- notebook now adds `Sales_lag_1`, `Sales_lag_2`, `Sales_lag_3`
- notebook coefficient output now includes interaction variables by default
- notebook promo sign check is now channel x segment aware
- notebook artifact now includes `model_formula`

Example notebook default formula after the change:

- `Sales ~ Calls_model:Segment + Email_model:Segment + Webinar_model:Segment + Ads_model:Segment + Samples_model:Segment + Detail_model:Segment + Event_model:Segment + Digital_model:Segment + Banner_model:Segment + Video_model:Segment + Sales_lag_1 + Sales_lag_2 + Sales_lag_3`

### Kedro changes made

Files updated:

- `mmx-tool/src/mmx_tool/pipelines/feature_engineering/node.py`
- `mmx-tool/conf/base/feature_engineering/parameters.yml`
- `mmx-tool/tests/pipelines/feature_engineering/test_node.py`

Code change made:

- finite-window adstock was changed to match notebook horizon semantics

Old Kedro interpretation:

- `adstock_months = 1` => current period only

New Kedro interpretation:

- `adstock_months = 0` => current period only
- `adstock_months = 1` => current period + previous 1 period

Config comment was updated to reflect the new meaning.

### Interaction reporting status

Kedro status:

- Kedro was already reporting interaction rows by default in `mmx-tool/Data/08_reporting/model_results.csv`

Notebook status after patch:

- interaction variables are now present by default in notebook artifact outputs

### Final rerun result after Kedro fix

After patching Kedro adstock semantics, both implementations were rerun and compared again.

Result:

- Kedro and notebook now match to numerical precision

Observed final metrics:

- `R² = 0.754446`
- `adj R² = 0.754277`
- `RMSE = 8.868259`
- `AIC = 345804.029844`
- `BIC = 346102.514358`
- `nobs = 48000`

Residual differences after rerun were only floating-point noise:

- max metric absolute difference: `2.220446049250313e-16`
- max feature MAE: `5.533475691729367e-17`
- max absolute coefficient difference: `1.7024603948812e-11`

### Output folders generated during this work

Comparison and diagnostic outputs referenced:

- `mmx-tool/Data/08_reporting/notebook_compare`
- `mmx-tool/Data/08_reporting/notebook_compare_updated`
- `mmx-tool/Data/08_reporting/comparison_diagnostics`
- `mmx-tool/Data/08_reporting/difference_diagnostics`
- `mmx-tool/Data/08_reporting/post_patch_comparison`
- `mmx-tool/Data/08_reporting/rerun_now_comparison`

### Limitation

- `pytest` could not be run through the installed interpreter because `pytest` is not installed in that environment
- direct Python validation and full Kedro/notebook reruns were used instead

## Optimization alignment and COBYLA run

### Scope

This section captures the later work done to:

- align optimization behavior with `final_algo_brnach_ab`
- remove the more forgiving `shriyansh_v1` optimization fallbacks from the active optimization path
- run the pipeline successfully through optimization using `COBYLA`

### Optimization code changes made

Files updated:

- `mmx-tool/src/mmx_tool/pipelines/optimization/node.py`
- `mmx-tool/tests/pipelines/optimization/test_node.py`

Implemented behavior in `optimization/node.py`:

- `select_model()` now requires `optimization_config.segment_variable`
- `select_model()` now errors if model metadata is missing or incomplete
- `select_model()` now errors if no exact model matches the configured segment variable
- optimization now requires the selected model to segment all available channels
- optimization now requires the selected model to use exactly one segment variable
- fallback model selection for incomplete metadata was removed from the active optimization path
- the extra `_validate_mutually_exclusive_bounds()` guard is no longer invoked inside optimization
- the optimization objective no longer uses per-channel `saturation_method`; it now follows the simpler `final_algo_brnach_ab` revenue path

Test updates made in `tests/pipelines/optimization/test_node.py`:

- removed the earlier tests that were asserting the newer forgiving behavior
- added focused strictness tests for:
  - missing `segment_variable`
  - missing metadata
  - incomplete segment-interaction models
  - multiple segment variables in the selected model

### COBYLA test run setup

File updated:

- `mmx-tool/conf/base/optimization/parameters.yml`

Config used for the successful optimization run:

- `segment_variable: segment`
- `solver.method: COBYLA`
- `budget.enforce_total: True`
- `budget.enforcement_mode: band`
- `budget.total_budget_spend: 2396362.7`
- `budget.tolerance: 0.001`
- `channel_bounds.default.min_multiplier: 0.5`
- `channel_bounds.default.max_multiplier: 1.5`

Why this config was chosen:

- current trained model metadata in `lt_coefficients.csv` showed the true segment variable was `segment`
- strict optimization now requires that segment variable explicitly
- the total budget was set to the observed current spend from `feature_df`
- the 0.5x to 1.5x multipliers were chosen as feasible test constraints so `COBYLA` could rebalance without infeasibility

### Command used

Working interpreter:

- `C:\Users\AnubhabBose\AppData\Local\Python\bin\python.exe`

Reason:

- default `python` and `py` commands in this shell resolved to WindowsApps stubs and were not usable

Successful run command:

```powershell
& "C:\Users\AnubhabBose\AppData\Local\Python\bin\python.exe" -W "default:Kedro is not yet fully compatible" -m kedro run --to-nodes compare_budget
```

Run scope:

- data engineering
- feature engineering
- modeling
- response curve generation
- optimization
- budget comparison

Run result:

- pipeline execution completed successfully
- `optimize_budget` completed successfully using `COBYLA`
- outputs were written through `compare_budget`

### Optimization outputs generated

Primary output files:

- `mmx-tool/Data/08_reporting/optimized_budget.csv`
- `mmx-tool/Data/08_reporting/budget_comparison.csv`

### Budget parity check

Post-run totals from `budget_comparison.csv`:

- current total budget: `2396362.7`
- optimized total budget: `2396362.70099811`
- delta: `0.000998110044747591`

Interpretation:

- budget parity held for practical purposes
- the tiny delta is solver-tolerance / floating-point noise

### Overall channel reallocation observed

From the latest successful `COBYLA` run:

- `Ads`: `144420.0 -> 72210.0` (`-50.00%`)
- `Banner`: `72052.5 -> 47215.8` (`-34.47%`)
- `Calls`: `575718.0 -> 325012.9` (`-43.55%`)
- `Detail`: `48307.0 -> 58093.6` (`+20.26%`)
- `Digital`: `239795.0 -> 341165.6` (`+42.27%`)
- `Email`: `28869.2 -> 43303.8` (`+50.00%`)
- `Event`: `85476.0 -> 42738.0` (`-50.00%`)
- `Samples`: `963260.0 -> 1347390.6` (`+39.88%`)
- `Video`: `191020.0 -> 95510.0` (`-50.00%`)
- `Webinar`: `47445.0 -> 23722.5` (`-50.00%`)

High-level read:

- optimizer shifted spend materially toward `Samples`, `Digital`, `Email`, and slightly `Detail`
- several other channels were pushed down to or near the lower test bound

### Additional note

- Kedro emitted its usual Python 3.14 compatibility warning, but the run itself completed successfully under that interpreter

### Impact-calculations follow-up fix

After the strict optimization change, `impact_calculations/node.py` surfaced a regression:

- `calculate_impact_after_modeling()` called `_build_baseline_budget_for_modeling()`
- `_build_baseline_budget_for_modeling()` still called `select_model(..., optimization_config=None)`
- strict `select_model()` now correctly raises when `segment_variable` is missing

File updated:

- `mmx-tool/src/mmx_tool/pipelines/impact_calculations/node.py`

Fix made:

- added `_select_impact_model_number(...)`
- impact calculations now use the provided `optimization_config` when selecting the model
- for non-optimization callers, impact calculations only auto-select a model if exactly one model is available
- baseline modeling-impact generation no longer bypasses the strict segment-variable requirement incorrectly

Verification performed:

- successful Kedro run through `calculate_impact_after_modeling`
- successful Kedro run through `calculate_impact_after_optimization`

Commands used:

```powershell
& "C:\Users\AnubhabBose\AppData\Local\Python\bin\python.exe" -W "default:Kedro is not yet fully compatible" -m kedro run --to-nodes calculate_impact_after_modeling
& "C:\Users\AnubhabBose\AppData\Local\Python\bin\python.exe" -W "default:Kedro is not yet fully compatible" -m kedro run --to-nodes calculate_impact_after_optimization
```

## Optimization feasibility guard for segment vs overall bounds

### Scope

This section captures the later work done to add an explicit feasibility check between:

- segment-level optimization bounds in `channel_bounds.per_segment`
- overall channel bounds in `channel_bounds.overall`

Goal:

- fail early when segment-level absolute constraints and channel-level absolute constraints cannot both be satisfied
- avoid leaving these contradictions to the numerical solver
- surface a clear error message before optimization starts

### Problem addressed

Previously, the pipeline already checked feasibility against global `budget.total_budget_spend`, but it did not explicitly validate contradictions like:

- `Calls/high: min_budget 0.5, max_budget 1.0`
- `Calls/medium: min_budget 0.5, max_budget 1.0`
- `Calls/low: min_budget 0.5, max_budget 1.0`
- `Calls overall: min_budget 0.0, max_budget 1.0`

In that example:

- the sum of segment minimums is `1.5`
- the overall channel maximum is `1.0`

So the feasible ranges do not intersect.

Before this fix:

- that contradiction was not caught explicitly
- the solver would be given inconsistent constraints
- optimization could fall back to the initialized allocation instead of raising a clean bound-feasibility error

### Code changes made

Files updated:

- `mmx-tool/src/mmx_tool/pipelines/optimization/node.py`
- `mmx-tool/tests/pipelines/optimization/test_node.py`

Implemented behavior in `optimization/node.py`:

- added `_validate_channel_bound_feasibility(...)`
- for each channel, it now computes:
  - sum of unit/segment-level lower bounds
  - sum of unit/segment-level upper bounds
  - overall channel lower bound
  - overall channel upper bound
- it raises a `ValueError` if:
  - summed segment minimums exceed the overall channel maximum
  - summed segment maximums are below the overall channel minimum

Where this now runs:

- after per-unit bounds are built
- after per-channel aggregate bounds are built
- before solver execution begins

### Example of new behavior

For the contradictory `Calls` example above, the pipeline now raises:

```text
Optimization constraints are infeasible for channel 'Calls': the sum of segment-level minimum bounds (1.5) exceeds the overall channel maximum (1).
```

### Test coverage added

In `tests/pipelines/optimization/test_node.py`:

- added a regression test that builds a 3-segment `Calls` setup
- configures contradictory absolute `per_segment` and `overall` bounds
- asserts that `optimize_budget_core(...)` raises the new infeasibility error

### Verification performed

- `pytest` could not be run in the available interpreter because `pytest` is not installed there
- direct Python validation was run against `optimize_budget_core(...)`
- the contradictory `Calls` configuration raised the expected `ValueError` before solver execution
