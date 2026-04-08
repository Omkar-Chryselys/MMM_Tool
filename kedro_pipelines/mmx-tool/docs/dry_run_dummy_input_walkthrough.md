# Dry run walkthrough (updated branch) with dummy input

This document explains what the modeling, ROI, and optimization code does step-by-step for concrete dummy input.

## 1) Dummy input used

We use this input dataframe (`df`) and these params:

| month      | hcp_id | calls | email | calls_sat | email_sat | webinars | sales |
|------------|--------|-------|-------|-----------|-----------|----------|-------|
| 2025-01-01 | A      | 8     | 12    | 10        | 5         | 0        | 120   |
| 2025-02-01 | A      | 10    | 13    | 20        | 6         | 1        | 150   |
| 2025-03-01 | B      | 11    | 14    | 30        | 7         | 0        | 160   |
| 2025-04-01 | B      | 13    | 15    | 40        | 8         | 1        | 190   |

Common params used below:

- `month_col="month"`
- `id_col="hcp_id"`
- `target_col="sales"`
- `model_start_date="2025-02-01"`
- `model_type="ols"`
- `model_features=["calls_sat", "webinars"]`
- `seg_cols=None`
- `channel_cols=["calls", "email"]`

The model-fitting rows are intentionally linear:

`sales = 100 + 2*calls_sat + 10*webinars`.

---

## 2) `filter_modeling_data(...)`

Behavior:

1. Copies input df.
2. Converts `month` to datetime with coercion.
3. Applies `month >= model_start_date` filter when provided.

Output (`filtered`):

| month      | hcp_id | calls | email | calls_sat | email_sat | webinars | sales |
|------------|--------|-------|-------|-----------|-----------|----------|-------|
| 2025-02-01 | A      | 10    | 13    | 20        | 6         | 1        | 150   |
| 2025-03-01 | B      | 11    | 14    | 30        | 7         | 0        | 160   |
| 2025-04-01 | B      | 13    | 15    | 40        | 8         | 1        | 190   |

So 1 row (2025-01-01) is dropped.

---

## 3) `train_model(...)` with `model_type="ols"`

`train_model` dispatches to `train_ols_model`.

### 3.1 `create_eq(...)`

Because `seg_cols=None`, `create_eq` emits a single formula:

- `sales ~ calls_sat + webinars`

### 3.2 OLS fitting (`statsmodels.OLS(y, X).fit()`)

With the chosen dummy input, this is an exact linear system and the fitted coefficients are:

- Intercept = `100.0`
- `calls_sat` = `2.0`
- `webinars` = `10.0`

Predictions for filtered rows:

- 2025-02-01: `100 + 2*20 + 10*1 = 150`
- 2025-03-01: `100 + 2*30 + 10*0 = 160`
- 2025-04-01: `100 + 2*40 + 10*1 = 190`

Residuals are exactly zero for this synthetic input.

### 3.3 Model bundle output shape

`train_ols_model` returns a dict with keys:

- `models` (dict, one entry, key `0`)
- `coefficients` (DataFrame with one row per fitted term)
- `performance` (DataFrame, one row for model 0)
- `meta` (DataFrame with formula metadata)
- `selected_model_number` (= `0`)

Expected `meta` row:

| model_number | formula                       | segment_var_used |
|--------------|-------------------------------|------------------|
| 0            | sales ~ calls_sat + webinars | null             |

Expected `coefficients.feature` values:

- `Intercept`
- `calls_sat`
- `webinars`

Term typing from parser:

- `Intercept` → `term_type="intercept"`
- `calls_sat` → `term_type="channel_main_effect"` (because `calls` resolves to `calls_sat`)
- `webinars` → `term_type="control"`

---

## 4) `generate_lmm_results(...)`

This function:

1. Reads `performance` and `coefficients` from model bundle.
2. Calls `update_fac(coeff_df)`.
3. Copies original modeling dataframe into `feature_df`.
4. Returns: `(performance, final_coefficients, lt_coefficients, feature_df, models_meta)`.

### 4.1 `update_fac(...)` math

- It sums coefficients where feature contains `"_lag"`.
- Here there are no lag features, so `lam = 0`.
- Long-term factor: `(1 - lam^12)/(1 - lam) = 1`.
- `updated_coef = coefficient * 1`, so coefficients are unchanged.

Expected `lt_coefficients` key columns:

| feature    | coefficient | lt_factor | updated_coef |
|------------|-------------|-----------|--------------|
| Intercept  | 100.0       | 1.0       | 100.0        |
| calls_sat  | 2.0         | 1.0       | 2.0          |
| webinars   | 10.0        | 1.0       | 10.0         |

---

## 5) Final return payload from modeling (conceptual)

- `performance`: one-row table for OLS diagnostics (for this perfect synthetic linear data, `r2` should be 1.0).
- `final_coefficients`: coefficient table with metadata columns.
- `lt_coefficients`: same as coefficients + `lt_factor`/`updated_coef`.
- `feature_df`: filtered input dataframe (3 rows).
- `models_meta`: single row with formula used.

---

## 6) ROI dry run in detail

ROI pipeline calls:

1. `compute_roi(feature_df, model, channel_cols, promo_cost_assumptions)`
2. `compute_marginal_roi(feature_df, model, saturation_alpha, channel_cols)`

### 6.1 Dummy ROI inputs

Use the `feature_df` from section 2, plus:

- `channel_cols=["calls", "email"]`
- `promo_cost_assumptions={"calls": 5.0, "email": 2.0}`
- fitted params contain at least `calls_sat=2.0` and `email_sat=1.5`
- `saturation_alpha={"calls": 0.1, "email": 0.2}`

### 6.2 `compute_roi(...)` exact logic and output

For each channel `ch`:

- feature used = `f"{ch}_sat"`
- `incremental_sales = sum(feature_df[ch_sat] * coef[ch_sat])`
- `spend = sum(feature_df[ch]) * unit_cost`
- `ROI = incremental_sales / spend` when `spend > 0`

#### Calls channel

- `calls_sat` values = `20, 30, 40`, sum weighted by coef `2.0`:
  - `incremental_sales = 20*2 + 30*2 + 40*2 = 180`
- raw activity `calls = 10 + 11 + 13 = 34`
- `spend = 34 * 5 = 170`
- `ROI = 180 / 170 = 1.0588235294`

#### Email channel

- `email_sat` values = `6, 7, 8`, coef `1.5`:
  - `incremental_sales = 6*1.5 + 7*1.5 + 8*1.5 = 31.5`
- raw activity `email = 13 + 14 + 15 = 42`
- `spend = 42 * 2 = 84`
- `ROI = 31.5 / 84 = 0.375`

Expected ROI table:

| channel | incremental_sales | spend | ROI        |
|---------|-------------------|-------|------------|
| calls   | 180.0             | 170.0 | 1.05882353 |
| email   | 31.5              | 84.0  | 0.375      |

### 6.3 `compute_marginal_roi(...)` exact logic and output

Formula in code:

`marginal_roi = coef[ch_sat] * alpha[ch] / (1 + alpha[ch] * mean(ch_sat))`

#### Calls

- `mean(calls_sat) = (20+30+40)/3 = 30`
- `coef=2.0`, `alpha=0.1`
- `marginal_roi = 2*0.1/(1+0.1*30) = 0.2/4 = 0.05`

#### Email

- `mean(email_sat) = (6+7+8)/3 = 7`
- `coef=1.5`, `alpha=0.2`
- `marginal_roi = 1.5*0.2/(1+0.2*7) = 0.3/2.4 = 0.125`

Expected marginal ROI table:

| channel | marginal_roi |
|---------|--------------|
| calls   | 0.05         |
| email   | 0.125        |

---

## 7) Optimization dry run in detail

Optimization pipeline calls:

1. `optimize_budget(...)` (wrapper)
2. `optimize_budget_core(...)`
3. `compare_budget(...)`

### 7.1 Dummy optimization inputs

Use:

- `channel_cols=["calls", "email"]`
- `promo_cost_assumptions={"calls": 5.0, "email": 2.0}`
- `saturation_alpha={"calls": 0.1, "email": 0.2}`
- `lt_coefficients` includes rows:
  - `feature="calls_sat", updated_coef=2.0`
  - `feature="email_sat", updated_coef=1.5`
- `corrf_dict={"calls": 1.0, "email": 1.0}`
- `channel_response_meta`:
  - `n_time=3`
  - `n_hcp_by_channel={"calls": 2, "email": 2}`
  - `adstock_decay_by_channel={"calls": 0.5, "email": 0.3}`
  - `adstock_horizon_by_channel={"calls": 3, "email": 3}`
- bounds configuration (illustrative):
  - calls activity in `[20, 45]`
  - email activity in `[30, 55]`
  - total spend fixed to current spend (by default behavior)

Current totals from `feature_df`:

- calls activity `=34`, spend `=34*5=170`
- email activity `=42`, spend `=42*2=84`
- total spend baseline `=254`

### 7.2 Revenue function used by optimizer

For each unit/channel, code uses:

- `spend_per_period = activity / n_time`
- `sat_effect = (alpha * spend_per_period) / (1 + alpha * spend_per_period)`
- `adstock = sum(lam^t for t in range(horizon))`
- `response = coef * sat_effect * adstock * corrf`
- `revenue = response * n_hcp`

And objective is:

- maximize `sum(revenue - spend)` across channels
- implemented as minimize of negative profit.

### 7.3 One concrete feasible optimized point (for walkthrough)

Suppose solver returns:

- `calls optimized_activity = 30`
- `email optimized_activity = 52`

Check spend:

- calls spend `=30*5=150`
- email spend `=52*2=104`
- total `=254` (matches baseline total budget)

#### Calls revenue at activity 30

- `n_time=3` → per-period act `=10`
- saturation: `0.1*10/(1+0.1*10) = 1/2 = 0.5`
- adstock (`lam=0.5, horizon=3`): `1 + 0.5 + 0.25 = 1.75`
- response: `coef(2.0) * 0.5 * 1.75 * corrf(1) = 1.75`
- revenue: `1.75 * n_hcp(2) = 3.5`
- profit contribution: `3.5 - 150 = -146.5`

#### Email revenue at activity 52

- per-period act `=52/3 = 17.3333`
- saturation: `0.2*17.3333/(1+0.2*17.3333) = 3.4667/4.4667 = 0.776119`
- adstock (`lam=0.3, horizon=3`): `1 + 0.3 + 0.09 = 1.39`
- response: `1.5 * 0.776119 * 1.39 * 1 = 1.618209`
- revenue: `1.618209 * 2 = 3.236418`
- profit contribution: `3.236418 - 104 = -100.763582`

Total objective value at this point:

- total profit `=-247.263582`
- optimizer objective returns `-profit = 247.263582`

(Important: this numeric example demonstrates code mechanics only. Actual optimal results depend on full config and constraints.)

### 7.4 Expected optimizer output tables

`optimize_budget` returns channel-level table like:

| channel | optimized_activity | optimized_spend | model_number |
|---------|--------------------|-----------------|--------------|
| calls   | 30.0               | 150.0           | 0            |
| email   | 52.0               | 104.0           | 0            |

It may also include `segment_breakdown` and `segment_context` when segment models are used.

### 7.5 `compare_budget(...)` output behavior

`compare_budget` builds:

1. overall rows per channel with current and optimized spend/activity
2. optional channel-segment rows (if `segment_breakdown` exists)
3. `optimized_budget` alias column from `optimized_spend`

For this non-segment walkthrough, overall rows expected conceptually:

| report_level | channel | current_activity | current_budget | optimized_activity | optimized_spend | optimized_budget |
|--------------|---------|------------------|----------------|--------------------|-----------------|------------------|
| overall      | calls   | 34.0             | 170.0          | 30.0               | 150.0           | 150.0            |
| overall      | email   | 42.0             | 84.0           | 52.0               | 104.0           | 104.0            |

---

## 8) End-to-end pipeline artifact summary

After running modeling + ROI + optimization pipelines with this dummy setup:

- modeling outputs: `performance`, `final_coefficients`, `lt_coefficients`, `feature_df`, `models_meta`
- ROI outputs: `roi_table`, `marginal_roi`
- optimization outputs: `optimized_budget`, `budget_comparison`

This gives a full dry run from model fit to commercial metrics (ROI) and budget reallocation outputs.
