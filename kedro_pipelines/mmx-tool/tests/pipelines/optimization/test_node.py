import pandas as pd
import pytest

from mmx_tool.pipelines.optimization.node import optimize_budget_core, select_model


def test_select_model_requires_segment_variable():
    models_meta = pd.DataFrame(
        {
            "model_number": [0],
            "segment_var_used": ["hcp_segment"],
        }
    )

    with pytest.raises(ValueError, match="Missing optimization_config.segment_variable"):
        select_model(
            models_meta=models_meta,
            optimization_config={},
            available_models=[0],
        )


def test_select_model_requires_metadata():
    with pytest.raises(ValueError, match="Model metadata is unavailable"):
        select_model(
            models_meta=pd.DataFrame(),
            optimization_config={"segment_variable": "hcp_segment"},
            available_models=[0],
        )


def test_select_model_requires_segment_level_when_multiple_models_match():
    models_meta = pd.DataFrame(
        {
            "model_number": [0, 1, 2],
            "segment_var_used": ["segment", "segment", "segment"],
            "segment": ["High", "Low", "Medium"],
        }
    )

    with pytest.raises(ValueError, match="Provide optimization_config.segment_level"):
        select_model(
            models_meta=models_meta,
            optimization_config={"segment_variable": "segment"},
            available_models=[0, 1, 2],
        )


def test_select_model_uses_segment_level_to_disambiguate_models():
    models_meta = pd.DataFrame(
        {
            "model_number": [0, 1, 2],
            "segment_var_used": ["segment", "segment", "segment"],
            "segment": ["High", "Low", "Medium"],
        }
    )

    selected = select_model(
        models_meta=models_meta,
        optimization_config={
            "segment_variable": "segment",
            "segment_level": "Low",
        },
        available_models=[0, 1, 2],
    )

    assert selected == 1


def test_select_model_falls_back_to_single_non_segmented_model():
    models_meta = pd.DataFrame(
        {
            "model_number": [0],
            "segment_var_used": [None],
            "segmentation_applied": [False],
        }
    )

    selected = select_model(
        models_meta=models_meta,
        optimization_config={"segment_variable": "segment"},
        available_models=[0],
    )

    assert selected == 0


def test_optimize_budget_core_requires_full_segment_model():
    feature_df = pd.DataFrame(
        {
            "Calls": [10.0, 20.0],
            "hcp_segment": ["A", "B"],
        }
    )
    lt_coefficients = pd.DataFrame(
        {
            "model_number": [0],
            "feature": ["Calls"],
            "updated_coef": [2.0],
            "segment_var_used": ["hcp_segment"],
        }
    )

    with pytest.raises(ValueError, match="full segment-interaction model"):
        optimize_budget_core(
            feature_df=feature_df,
            lt_coefficients=lt_coefficients,
            corrf_dict={0: {"Calls": 1.0}},
            channel_response_meta={
                "n_time": 1,
                "n_hcp_by_channel": {"Calls": 1},
                "adstock_decay_by_channel": {"Calls": 0.0},
                "adstock_horizon_by_channel": {"Calls": 1},
            },
            cost_per_activity={"Calls": 5.0},
            saturation_alpha={"Calls": 1.0},
            saturation_method={"Calls": "negexp"},
            channel_cols=["Calls"],
            models_meta=lt_coefficients[["model_number", "segment_var_used"]].copy(),
            optimization_config={
                "segment_variable": "hcp_segment",
                "budget": {"enforce_total": False},
                "channel_bounds": {
                    "default": {"min_multiplier": 0.0, "max_multiplier": 2.0},
                    "overall": {},
                    "per_segment": {},
                },
            },
        )


def test_optimize_budget_core_supports_overall_only_models():
    feature_df = pd.DataFrame(
        {
            "Calls": [10.0, 20.0],
            "Email": [5.0, 7.0],
        }
    )
    lt_coefficients = pd.DataFrame(
        {
            "model_number": [0, 0],
            "feature": ["Calls", "Email"],
            "updated_coef": [2.0, 1.0],
            "segment_var_used": [None, None],
            "segmentation_applied": [False, False],
        }
    )

    result = optimize_budget_core(
        feature_df=feature_df,
        lt_coefficients=lt_coefficients,
        corrf_dict={0: {"Calls": 1.0, "Email": 1.0}},
        channel_response_meta={
            "n_time": 1,
            "n_hcp_by_channel": {"Calls": 2, "Email": 2},
            "adstock_decay_by_channel": {"Calls": 0.0, "Email": 0.0},
            "adstock_horizon_by_channel": {"Calls": 1, "Email": 1},
        },
        cost_per_activity={"Calls": 5.0, "Email": 2.0},
        saturation_alpha={"Calls": 1.0, "Email": 1.0},
        saturation_method={"Calls": "negexp", "Email": "negexp"},
        channel_cols=["Calls", "Email"],
        models_meta=lt_coefficients[
            ["model_number", "segment_var_used", "segmentation_applied"]
        ].drop_duplicates(),
        optimization_config={
            "segment_variable": "segment",
            "budget": {"enforce_total": False},
            "channel_bounds": {
                "default": {"min_multiplier": 0.0, "max_multiplier": 2.0},
                "overall": {},
                "per_segment": {},
            },
        },
    )

    assert set(result["channel"]) == {"Calls", "Email"}
    assert result["model_number"].eq(0).all()


def test_optimize_budget_core_supports_zero_horizon_channels():
    feature_df = pd.DataFrame(
        {
            "Banner": [10.0, 20.0],
            "segment": ["High", "High"],
        }
    )
    lt_coefficients = pd.DataFrame(
        {
            "model_number": [0],
            "feature": ["segment[High]:Banner_sat"],
            "updated_coef": [3.0],
            "segment_var_used": ["segment"],
            "segmentation_applied": [True],
        }
    )

    result = optimize_budget_core(
        feature_df=feature_df,
        lt_coefficients=lt_coefficients,
        corrf_dict={0: {"Banner": 1.0}},
        channel_response_meta={
            "n_time": 1,
            "n_hcp_by_channel": {"Banner": 2},
            "adstock_decay_by_channel": {"Banner": 0.2},
            "adstock_horizon_by_channel": {"Banner": 0},
        },
        cost_per_activity={"Banner": 5.0},
        saturation_alpha={"Banner": 1.0},
        saturation_method={"Banner": "negexp"},
        channel_cols=["Banner"],
        models_meta=lt_coefficients[
            ["model_number", "segment_var_used", "segmentation_applied"]
        ].drop_duplicates(),
        optimization_config={
            "segment_variable": "segment",
            "segment_level": "High",
            "budget": {"enforce_total": False},
            "channel_bounds": {
                "default": {"min_multiplier": 0.0, "max_multiplier": 2.0},
                "overall": {},
                "per_segment": {},
            },
        },
    )

    assert set(result["channel"]) == {"Banner"}
    assert result["model_number"].eq(0).all()


def test_optimize_budget_core_requires_exactly_one_segment_variable():
    feature_df = pd.DataFrame(
        {
            "Calls": [10.0, 20.0],
            "hcp_segment": ["A", "A"],
            "region": ["North", "South"],
        }
    )
    lt_coefficients = pd.DataFrame(
        {
            "model_number": [0, 0],
            "feature": [
                "Calls:hcp_segment[A]",
                "Calls:region[North]",
            ],
            "updated_coef": [2.0, 1.5],
            "segment_var_used": ["hcp_segment", "hcp_segment"],
        }
    )

    with pytest.raises(ValueError, match="exactly one segment variable"):
        optimize_budget_core(
            feature_df=feature_df,
            lt_coefficients=lt_coefficients,
            corrf_dict={0: {"Calls": 1.0}},
            channel_response_meta={
                "n_time": 1,
                "n_hcp_by_channel": {"Calls": 1},
                "adstock_decay_by_channel": {"Calls": 0.0},
                "adstock_horizon_by_channel": {"Calls": 1},
            },
            cost_per_activity={"Calls": 5.0},
            saturation_alpha={"Calls": 1.0},
            saturation_method={"Calls": "negexp"},
            channel_cols=["Calls"],
            models_meta=lt_coefficients[["model_number", "segment_var_used"]].copy(),
            optimization_config={
                "segment_variable": "hcp_segment",
                "budget": {"enforce_total": False},
                "channel_bounds": {
                    "default": {"min_multiplier": 0.0, "max_multiplier": 2.0},
                    "overall": {},
                    "per_segment": {},
                },
            },
        )


def test_optimize_budget_core_rejects_infeasible_segment_vs_channel_bounds():
    feature_df = pd.DataFrame(
        {
            "Calls": [1.0, 1.0, 1.0],
            "segment": ["high", "medium", "low"],
        }
    )
    lt_coefficients = pd.DataFrame(
        {
            "model_number": [0, 0, 0],
            "feature": [
                "Calls:segment[high]",
                "Calls:segment[medium]",
                "Calls:segment[low]",
            ],
            "updated_coef": [2.0, 2.0, 2.0],
            "segment_var_used": ["segment", "segment", "segment"],
        }
    )

    with pytest.raises(
        ValueError,
        match="sum of segment-level minimum bounds .* exceeds the overall channel maximum",
    ):
        optimize_budget_core(
            feature_df=feature_df,
            lt_coefficients=lt_coefficients,
            corrf_dict={0: {"Calls": 1.0}},
            channel_response_meta={
                "n_time": 1,
                "n_hcp_by_channel": {"Calls": 1},
                "adstock_decay_by_channel": {"Calls": 0.0},
                "adstock_horizon_by_channel": {"Calls": 1},
            },
            cost_per_activity={"Calls": 1.0},
            saturation_alpha={"Calls": 1.0},
            saturation_method={"Calls": "negexp"},
            channel_cols=["Calls"],
            models_meta=lt_coefficients[["model_number", "segment_var_used"]].drop_duplicates(),
            optimization_config={
                "segment_variable": "segment",
                "budget": {"enforce_total": False},
                "channel_bounds": {
                    "default": {},
                    "overall": {
                        "Calls": {
                            "min_budget": 0.0,
                            "max_budget": 1.0,
                        }
                    },
                    "per_segment": {
                        "Calls": {
                            "high": {"min_budget": 0.5, "max_budget": 1.0},
                            "medium": {"min_budget": 0.5, "max_budget": 1.0},
                            "low": {"min_budget": 0.5, "max_budget": 1.0},
                        }
                    },
                },
            },
        )
