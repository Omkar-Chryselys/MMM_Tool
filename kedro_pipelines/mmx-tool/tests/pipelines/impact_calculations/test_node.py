import pandas as pd

from mmx_tool.pipelines.impact_calculations.node import (
    _select_run_model_number,
    calculate_impact_after_modeling,
)


def test_select_run_model_number_prefers_selected_model_metadata():
    lt_coefficients = pd.DataFrame(
        {
            "model_number": [0, 1],
            "feature": ["Calls_sat", "Calls_sat"],
            "updated_coef": [1.0, 2.0],
        }
    )
    models_meta = pd.DataFrame(
        {
            "model_number": [0, 1],
            "selected_model_number": [0, 0],
            "is_selected_model": [True, False],
        }
    )

    selected = _select_run_model_number(
        lt_coefficients=lt_coefficients,
        models_meta=models_meta,
    )

    assert selected == 0


def test_calculate_impact_after_modeling_uses_run_selected_model_and_default_scenario_id():
    feature_df = pd.DataFrame(
        {
            "Calls": [10.0, 20.0],
            "segment": ["High", "Low"],
            "Calls_sat": [1.0, 2.0],
        }
    )
    lt_coefficients = pd.DataFrame(
        {
            "model_number": [0, 1],
            "feature": ["segment[High]:Calls_sat", "segment[Low]:Calls_sat"],
            "updated_coef": [1.5, 3.0],
            "segment_var_used": ["segment", "segment"],
            "segmentation_applied": [True, True],
        }
    )
    models_meta = pd.DataFrame(
        {
            "model_number": [0, 1],
            "segment_var_used": ["segment", "segment"],
            "segment": ["High", "Low"],
            "selected_model_number": [0, 0],
            "is_selected_model": [True, False],
        }
    )

    impact_summary, hcp_week_impact = calculate_impact_after_modeling(
        feature_df=feature_df,
        lt_coefficients=lt_coefficients,
        corrf_dict={0: {"Calls": 1.0}, 1: {"Calls": 1.0}},
        channel_response_meta={
            "by_model": {
                0: {
                    "n_time": 1,
                    "n_hcp_by_channel": {"Calls": 1},
                    "adstock_decay_by_channel": {"Calls": 0.0},
                    "adstock_horizon_by_channel": {"Calls": 1},
                    "by_feature": [{"feature": "segment[High]:Calls_sat", "corrf": 1.0, "n_hcp": 1}],
                },
                1: {
                    "n_time": 1,
                    "n_hcp_by_channel": {"Calls": 1},
                    "adstock_decay_by_channel": {"Calls": 0.0},
                    "adstock_horizon_by_channel": {"Calls": 1},
                    "by_feature": [{"feature": "segment[Low]:Calls_sat", "corrf": 1.0, "n_hcp": 1}],
                },
            }
        },
        promo_cost_assumptions={"Calls": 5.0},
        saturation_alpha={"Calls": 1.0},
        saturation_method={"Calls": "negexp"},
        channel_cols=["Calls"],
        models_meta=models_meta,
    )

    assert set(impact_summary["Model ID"]) == {0}
    assert set(hcp_week_impact["model_id"]) == {0}
    assert set(impact_summary["Scenario Id"]) == {1}
