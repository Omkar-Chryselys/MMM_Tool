# Branch Diff Report

## Compared branches

- `shriyansh_v1`
- `origin/final_algo_brnach_ab`

## Snapshot

- Merge base: `0d67ae5c0f88ab2ec173375559e6c10e712ae410`
- Unique commits since merge base:
  - `shriyansh_v1`: `78`
  - `origin/final_algo_brnach_ab`: `15`
- High-level reading:
  - `final_algo_brnach_ab` is the branch that introduces the older OLS plus SLSQP-era modeling and optimization flow.
  - `shriyansh_v1` has moved further and adds downstream impact-calculation work, broader compatibility logic, extra validation, and a different config structure.

## What changed functionally

### 1. End-to-end pipeline behavior

- `shriyansh_v1` runs a broader default Kedro flow. Its default pipeline includes:
  - data engineering
  - feature engineering
  - modeling
  - ROI
  - optimization
  - impact calculations
- `final_algo_brnach_ab` has a narrower default flow. Its default pipeline includes:
  - data engineering
  - feature engineering
  - modeling
  - optimization
- Practical impact:
  - `shriyansh_v1` is designed to produce post-model and post-optimization impact outputs as part of the normal run.
  - `final_algo_brnach_ab` does not include the dedicated impact-calculation pipeline and also comments ROI out of the default run, even though the ROI pipeline still exists.

### 2. Modeling pipeline

- `final_algo_brnach_ab` has a richer modeling output stage inside `generate_lmm_results`.
  - It produces selected-model performance details, contributions, ROI-style outputs, segment summaries, HCP-month contribution views, residuals, and response-curve inputs directly from modeling logic.
  - Response-curve generation is implemented directly inside `modeling/node.py` via `create_resp_curve`.
- `shriyansh_v1` simplifies the modeling stage.
  - It keeps multi-model OLS training and coefficient extraction.
  - `generate_lmm_results` mainly returns performance, coefficients, long-term adjusted coefficients, the feature dataframe, and model metadata.
  - Response-curve generation is moved into a separate `modeling/response_curve.py` module.
  - It adds `build_model_results_csv` for a flat model summary export.
- Practical impact:
  - `final_algo_brnach_ab` bundles more reporting logic into modeling itself.
  - `shriyansh_v1` separates modeling from downstream reporting and impact generation.

### 3. Equation generation and model selection

- `final_algo_brnach_ab` is stricter about segmentation.
  - `create_eq` requires segment columns and enforces segment-interaction formulas.
  - `train_ols_model` records model metadata such as interacted channels, segment context, and per-formula success or failure.
- `shriyansh_v1` is more permissive.
  - If segment columns are missing or empty, it can fall back to a non-segment formula.
  - `train_model` still supports switching between OLS and LME.
- Practical impact:
  - `final_algo_brnach_ab` favors a stricter segment-driven modeling workflow.
  - `shriyansh_v1` is easier to run across mixed or incomplete configurations.

### 4. Response-curve and long-term math

- Both branches use terminal-adstock-style revenue logic.
- `final_algo_brnach_ab` introduces explicit adstock config with `decay` and `horizon`, and wires that through response-curve generation.
- `shriyansh_v1` keeps parity logic but resolves it through a separate response-curve module and supports configurable saturation methods in the shared math helpers.
- Practical impact:
  - `final_algo_brnach_ab` is more explicit about terminal-adstock configuration in the main parameter file and UI.
  - `shriyansh_v1` is more modular and more backward-compatible with mixed config shapes.

### 5. ROI behavior

- `final_algo_brnach_ab` keeps a simple ROI implementation:
  - ROI uses fitted coefficients against `<channel>_sat`.
  - marginal ROI uses a direct log-saturation derivative formula.
- `shriyansh_v1` adds more flexible saturation support:
  - shared derivative logic supports multiple saturation methods
  - ROI selection logic is built to work against model bundles with multiple models
- Practical impact:
  - `shriyansh_v1` is better aligned with multi-model and configurable saturation workflows.
  - `final_algo_brnach_ab` is simpler, but assumes a narrower log-saturation path.

### 6. Optimization behavior

- `final_algo_brnach_ab` is stricter.
  - `select_model` requires `optimization_config.segment_variable`.
  - it errors if model metadata is missing
  - it requires the selected model to segment all available channels and to use exactly one segment variable
  - it removes fallback behavior for missing metadata
- `shriyansh_v1` is more forgiving.
  - it can fall back to the first available model when segment metadata is incomplete
  - it adds `_validate_mutually_exclusive_bounds` to catch conflicting budget constraints
  - it preserves more wrapper compatibility in `optimize_budget`
  - it keeps extra marginal-ROI helper logic for optimization support
- Practical impact:
  - `final_algo_brnach_ab` enforces a cleaner but more fragile segmented optimization contract.
  - `shriyansh_v1` is more defensive and easier to run when metadata or constraints are imperfect.

### 7. Data engineering and feature engineering

- `final_algo_brnach_ab` uses a more hardcoded preprocessing flow.
  - `clean_mmm_data` explicitly renames expected raw columns and aggregates to `npi x month x hcp_segment`
  - feature engineering uses:
    - recursive adstock
    - log saturation
    - within-group centering
    - flat top-level params like `channel_cols`, `saturation_alpha`, `ID_column`
- `shriyansh_v1` uses a more generic preparation flow.
  - `prepare_model_input_data` supports column mapping, filtering, dtypes, derived columns, validation, inferred channel resolution, and dataframe metadata
  - feature engineering supports per-channel saturation config and adstock-window settings
- Practical impact:
  - `final_algo_brnach_ab` is tuned for a specific dataset shape.
  - `shriyansh_v1` is more reusable across datasets but depends on the config being structured correctly.

### 8. Config layout

- `final_algo_brnach_ab` collapses much of the configuration into one expanded `conf/base/parameters.yml`.
  - channel list
  - adstock
  - saturation alpha
  - costs
  - model features
  - optimization bounds
  - segment settings
- `shriyansh_v1` keeps more of the older namespaced Kedro config layout.
  - several per-pipeline files under `conf/base/data_engineering`, `feature_engineering`, `modeling`, `optimization`, `roi`, and `general_data_engineering`
  - a smaller top-level `parameters.yml` with shared aliases
- Practical impact:
  - `final_algo_brnach_ab` is easier to inspect in one file.
  - `shriyansh_v1` is more modular, but the configuration is spread across more files.

### 9. Streamlit and parameter-generation UX

- `final_algo_brnach_ab` adds user-facing support for terminal adstock horizon.
  - Data Upload page writes `adstock.decay`, `adstock.horizon`, and per-channel overrides
  - Parameter Setting page keeps adstock lambda and horizon in sync
  - parameter-generation scripts also now emit the nested `adstock` block
- `shriyansh_v1` does not include those UI and script additions in the same form.
- Practical impact:
  - `final_algo_brnach_ab` gives better UI support for configuring terminal adstock directly from the app and scripts.

### 10. Additional outputs only present on `shriyansh_v1`

- dedicated `impact_calculations` pipeline
- `model_results.csv` builder in modeling
- explicit modeling-vs-optimization impact separation
- validation logic around optimization bounds that is not present on `final_algo_brnach_ab`

### 11. Additional outputs only present on `final_algo_brnach_ab`

- stricter segment-driven OLS equation generation
- richer modeling-side contribution and residual reporting inside the modeling node itself
- flat unified parameter file for terminal adstock and segmented optimization
- Streamlit and script support for nested adstock config

## Biggest behavioral differences in one sentence

- `final_algo_brnach_ab` is a stricter, segment-first OLS and optimization branch with unified flat config and better terminal-adstock UI support.
- `shriyansh_v1` is the broader downstream branch that adds ROI-plus-impact reporting, more validation, more fallbacks, and a more modular but more distributed Kedro setup.

## Notable compatibility risks

- The two branches are not drop-in equivalents.
- Merging them will require decisions on:
  - whether impact calculations stay as a dedicated pipeline or move back into modeling outputs
  - whether optimization should fail hard on missing segment metadata or fall back gracefully
  - whether config should remain flat or namespaced
  - whether response-curve math should live in `modeling/node.py` or in `modeling/response_curve.py`

## Files most relevant to the functional diff

- `mmx-tool/src/mmx_tool/pipeline_registry.py`
- `mmx-tool/src/mmx_tool/pipelines/modeling/node.py`
- `mmx-tool/src/mmx_tool/pipelines/modeling/pipeline.py`
- `mmx-tool/src/mmx_tool/pipelines/modeling/response_curve.py`
- `mmx-tool/src/mmx_tool/pipelines/optimization/node.py`
- `mmx-tool/src/mmx_tool/pipelines/optimization/pipeline.py`
- `mmx-tool/src/mmx_tool/pipelines/roi/node.py`
- `mmx-tool/src/mmx_tool/pipelines/data_engineering/node.py`
- `mmx-tool/src/mmx_tool/pipelines/feature_engineering/node.py`
- `mmx-tool/conf/base/parameters.yml`
- `mmx-tool/conf/base/catalog.yml`
- `mmx-tool/p_streamlit_app/pages/1_Data_Upload.py`
- `mmx-tool/p_streamlit_app/pages/2_Parameter_Setting.py`
