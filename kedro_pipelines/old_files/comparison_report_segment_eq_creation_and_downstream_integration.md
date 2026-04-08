# Logic Comparison Report (Modeling, ROI, Optimization)

Baseline commit used as proxy for `segment_eq_creation_and_downstream_integration`: `fd584cd` ("Integrate downstream modeling, ROI, optimization updates").

## Method used
- Compared current `HEAD` to baseline across modeling/ROI/optimization node and pipeline files.
- Performed AST-level comparison for top-level function additions/removals/signature changes.
- Reviewed `git diff --stat` and targeted diffs for behavior-level changes.

## File-level change size (`git diff --stat`)
- `mmx-tool/src/mmx_tool/pipelines/modeling/node.py   |  827 +++++--------`
- ` .../src/mmx_tool/pipelines/modeling/pipeline.py    |   83 +-`
- ` .../mmx_tool/pipelines/modeling/response_curve.py  |   84 +-`
- ` .../src/mmx_tool/pipelines/optimization/node.py    | 1279 +++++++++++++++++++-`
- ` .../mmx_tool/pipelines/optimization/pipeline.py    |   25 +-`
- ` mmx-tool/src/mmx_tool/pipelines/roi/node.py        |  124 +-`
- ` mmx-tool/src/mmx_tool/pipelines/roi/pipeline.py    |   20 +-`
- ` 7 files changed, 1798 insertions(+), 644 deletions(-)`

## Function-level logic deltas
### Modeling: `mmx-tool/src/mmx_tool/pipelines/modeling/node.py`
- Added functions: `8`
  - _build_coefficients_df, _build_performance_row, _compute_lt_factor, _normalize_list, _parse_term_metadata, _resolve_channel_features, create_eq, update_fac
- Removed functions: `14`
  - _build_model_results_payload, _coefs_with_pvalues_by_channel_and_segment, _cost_for_channel, _model_params, _normalize_optional_column, _random_intercept_series, build_impactables, channel_contribution, channel_roi, extract_model_results, final_group_coefficients, fixed_effect_summary, model_performance, segment_channel_contribution
- Signature changes: `4`
  - generate_lmm_results, train_lme_model, train_model, train_ols_model

### Modeling pipeline: `mmx-tool/src/mmx_tool/pipelines/modeling/pipeline.py`
- Added functions: `0`
- Removed functions: `0`
- Signature changes: `0`

### Modeling response curve: `mmx-tool/src/mmx_tool/pipelines/modeling/response_curve.py`
- Added functions: `0`
- Removed functions: `0`
- Signature changes: `0`

### ROI: `mmx-tool/src/mmx_tool/pipelines/roi/node.py`
- Added functions: `1`
  - _select_model_result
- Removed functions: `0`
- Signature changes: `2`
  - compute_marginal_roi, compute_roi

### ROI pipeline: `mmx-tool/src/mmx_tool/pipelines/roi/pipeline.py`
- Added functions: `0`
- Removed functions: `0`
- Signature changes: `0`

### Optimization: `mmx-tool/src/mmx_tool/pipelines/optimization/node.py`
- Added functions: `19`
  - _build_channel_aggregate_constraints, _build_cobyla_constraints, _coerce_model_key, _normalize_list, _parse_feature_term, _parse_segment_context, _parse_serialized_list, _prepare_solver, _rebalance_to_target, _requested_seg_vars, _requested_segment_channels, _resolve_channel_bounds, _resolve_corrf_for_model, _resolve_response_meta_for_model, _resolve_unit_bounds, _term_to_channel, get_revenue, optimize_budget_core, select_model
- Removed functions: `0`
- Signature changes: `2`
  - compare_budget, optimize_budget

### Optimization pipeline: `mmx-tool/src/mmx_tool/pipelines/optimization/pipeline.py`
- Added functions: `0`
- Removed functions: `0`
- Signature changes: `0`

## Interpretation for requested parity check
- **Modeling logic is not exactly the same** as baseline: significant helper/function restructuring, changed training/generation signatures, and new equation/factor update helpers indicate non-trivial behavior evolution.
- **ROI logic is not exactly the same** as baseline: ROI function signatures changed and model-result selection helper was added, indicating different edge-case handling/data selection behavior.
- **Optimization logic is not exactly the same** as baseline: many new constraint parsing and solver-preparation helpers were introduced and optimization interfaces changed, indicating expanded/modified optimization behavior.

## Verdict
Current branch contains additional and changed logic for modeling, ROI, and optimization relative to the baseline integration commit; therefore it is **not an exact logic-equivalent copy** of that baseline.
