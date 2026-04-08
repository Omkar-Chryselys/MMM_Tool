import numpy as np
import pandas as pd
import pytest

from mmx_tool.pipelines.modeling.node import (
    _parse_term_metadata,
    build_model_results_csv,
    channel_contribution,
    create_eq,
    effective_avg_activity_post_adstock,
    generate_lmm_results,
    train_model,
    update_fac,
)


def test_create_eq_requires_segment_columns():
    with pytest.raises(
        ValueError,
        match="No segment columns were provided for segmented formula construction.",
    ):
        create_eq(
            target_col="sales",
            model_features=["calls_sat", "sales_lag_1"],
            seg_cols=None,
            channel_cols=["calls"],
        )


def test_create_eq_builds_channel_segment_interaction_formulas():
    df = pd.DataFrame(
        {
            "sales": [10, 11],
            "calls_sat": [1.0, 2.0],
            "sales_lag_1": [8.0, 9.0],
            "hcp_segment": ["A", "B"],
        }
    )

    formulas = create_eq(
        target_col="sales",
        model_features=["calls_sat", "sales_lag_1"],
        seg_cols=["hcp_segment"],
        channel_cols=["calls"],
        df=df,
    )

    assert formulas == ["sales ~ hcp_segment:(calls_sat + sales_lag_1) + hcp_segment - 1"]


def test_train_model_supports_ols_with_interaction_metadata():
    df = pd.DataFrame(
        {
            "customer_id": ["A", "A", "B", "B"],
            "calls_sat": [1.0, 2.0, 1.5, 2.5],
            "sales_lag_1": [4.0, 5.0, 4.5, 5.5],
            "hcp_segment": ["A", "A", "B", "B"],
            "sales": [10.0, 12.0, 11.0, 13.0],
        }
    )

    result = train_model(
        train_df=df,
        model_type="ols",
        model_features=["calls_sat", "sales_lag_1"],
        target_col="sales",
        id_col="customer_id",
        seg_cols=["hcp_segment"],
        channel_cols=["calls"],
    )

    assert result["models"]
    assert "interacted_channels" in result["meta"].columns
    assert result["meta"]["interacted_channels"].iloc[0] == "calls_sat"


def test_parse_term_metadata_maps_pooled_segment_main_effect_to_intercept():
    parsed = _parse_term_metadata(
        "segment[Medium Value]",
        channel_terms=["calls_sat", "email_sat"],
        seg_cols=["segment"],
    )

    assert parsed["base_channel"] == "Intercept"
    assert parsed["seg_var"] == "Medium Value"
    assert parsed["term_type"] == "segment_main_effect"
    assert parsed["is_interaction"] is False


def test_parse_term_metadata_maps_pooled_segment_interaction_to_segment_level_and_term():
    parsed = _parse_term_metadata(
        "segment[Low Value]:email_sat",
        channel_terms=["calls_sat", "email_sat"],
        seg_cols=["segment"],
    )

    assert parsed["base_channel"] == "email_sat"
    assert parsed["seg_var"] == "Low Value"
    assert parsed["term_type"] == "interaction"
    assert parsed["is_interaction"] is True


def test_parse_term_metadata_uses_dynamic_segment_column_name():
    parsed = _parse_term_metadata(
        "hcp_segment[High Value]:calls_sat",
        channel_terms=["calls_sat", "email_sat"],
        seg_cols=["hcp_segment"],
    )

    assert parsed["base_channel"] == "calls_sat"
    assert parsed["seg_var"] == "High Value"


def test_parse_term_metadata_preserves_existing_non_segment_behavior():
    parsed = _parse_term_metadata(
        "calls_sat",
        channel_terms=["calls_sat", "email_sat"],
        seg_cols=["segment"],
    )

    assert parsed["base_channel"] == "calls_sat"
    assert parsed["seg_var"] is None
    assert parsed["term_type"] == "channel_main_effect"


def test_train_model_supports_by_segment_switch():
    df = pd.DataFrame(
        {
            "customer_id": ["A1", "A2", "A3", "B1", "B2", "B3"],
            "calls": [10.0, 12.0, 14.0, 8.0, 10.0, 12.0],
            "calls_sat": [1.0, 1.2, 1.4, 0.8, 1.0, 1.2],
            "sales_lag_1": [4.0, 4.5, 5.0, 3.5, 4.0, 4.5],
            "hcp_segment": ["A", "A", "A", "B", "B", "B"],
            "sales": [10.0, 11.5, 13.0, 7.5, 9.0, 10.5],
        }
    )

    pooled = train_model(
        train_df=df,
        model_type="ols",
        model_features=["calls_sat", "sales_lag_1"],
        target_col="sales",
        id_col="customer_id",
        seg_cols=["hcp_segment"],
        channel_cols=["calls"],
        modeling_approach="pooled",
    )
    by_segment = train_model(
        train_df=df,
        model_type="ols",
        model_features=["calls_sat", "sales_lag_1"],
        target_col="sales",
        id_col="customer_id",
        seg_cols=["hcp_segment"],
        channel_cols=["calls"],
        modeling_approach="by_segment",
    )

    assert pooled["available_models"] == [0]
    assert by_segment["available_models"] == [0, 1]
    assert list(by_segment["models"].keys()) == [0, 1]
    assert len(by_segment["segment_models"]) == 2
    assert len(by_segment["performance"]) == 2
    assert by_segment["meta"]["modeling_approach"].eq("by_segment").all()
    assert set(by_segment["performance"]["segment"]) == {"A", "B"}
    assert set(by_segment["coefficients"]["segment"]) == {"A", "B"}
    assert by_segment["coefficients"]["feature"].str.contains(
        r"calls_sat:hcp_segment\[T\.(A|B)\]"
    ).any()


def test_train_model_pooled_falls_back_to_non_segmented_formula_when_segment_not_selected():
    df = pd.DataFrame(
        {
            "customer_id": ["A1", "A2", "A3", "B1", "B2", "B3"],
            "calls_sat": [1.0, 1.2, 1.4, 0.8, 1.0, 1.2],
            "sales_lag_1": [4.0, 4.5, 5.0, 3.5, 4.0, 4.5],
            "sales": [10.0, 11.5, 13.0, 7.5, 9.0, 10.5],
        }
    )

    pooled = train_model(
        train_df=df,
        model_type="ols",
        model_features=["calls_sat", "sales_lag_1"],
        target_col="sales",
        id_col="customer_id",
        seg_cols=None,
        channel_cols=["calls"],
        modeling_approach="pooled",
    )

    assert pooled["available_models"] == [0]
    assert pooled["meta"]["segmentation_applied"].eq(False).all()
    assert pooled["meta"]["segment_var_used"].isna().all()
    assert pooled["meta"]["formula"].iloc[0] == "sales ~ calls_sat + sales_lag_1"


def test_train_model_supports_lme_switch(monkeypatch):
    captured = {}

    def fake_train_lme_model(**kwargs):
        captured.update(kwargs)
        return "lme-result"

    monkeypatch.setattr(
        "mmx_tool.pipelines.modeling.node.train_lme_model",
        fake_train_lme_model,
    )

    result = train_model(
        train_df=pd.DataFrame(),
        model_type="lme",
        model_features=["calls_sat"],
        target_col="sales",
        id_col="customer_id",
        seg_cols=["hcp_segment"],
        channel_cols=["calls"],
        lme_config={"fit_method": "lbfgs"},
    )

    assert result == "lme-result"
    assert captured["seg_cols"] == ["hcp_segment"]
    assert captured["channel_cols"] == ["calls"]


def test_update_fac_uses_lt_factor_one_for_zero_horizon():
    coeff_df = pd.DataFrame(
        {
            "feature": ["Banner_sat", "Calls_sat"],
            "coefficient": [3.0, 2.0],
        }
    )

    updated = update_fac(
        coeff_df=coeff_df,
        adstock_lambda={"Banner": 0.2, "Calls": 0.3},
        adstock_months={"Banner": 0, "Calls": 3},
    )

    banner_row = updated.loc[updated["feature"] == "Banner_sat"].iloc[0]
    calls_row = updated.loc[updated["feature"] == "Calls_sat"].iloc[0]

    assert banner_row["lt_factor"] == 1.0
    assert banner_row["updated_coef"] == 3.0
    assert calls_row["lt_factor"] > 1.0


def test_effective_avg_activity_post_adstock_uses_unit_multiplier_for_zero_horizon():
    value = effective_avg_activity_post_adstock(
        act=120.0,
        n_hcp=10,
        n_time=3,
        lam=0.2,
        horizon=0,
    )

    assert value == 120.0 / (10 * 3)


def test_channel_contribution_handles_interaction_terms():
    df = pd.DataFrame(
        {
            "customer_id": ["A", "B"],
            "month": pd.to_datetime(["2025-01-01", "2025-01-01"]),
            "hcp_segment": ["A", "B"],
            "calls_sat": [2.0, 3.0],
        }
    )
    coefficients = pd.DataFrame(
        {
            "feature": ["calls_sat:hcp_segment[T.A]"],
            "coefficient": [5.0],
            "model_number": [0],
        }
    )

    contrib_ts, contrib_summary, contrib_hcp_month = channel_contribution(
        result=None,
        df=df,
        model_features=["calls_sat"],
        time_col="month",
        id_col="customer_id",
        coefficients_df=coefficients,
    )

    assert len(contrib_ts) == 1
    assert contrib_ts["contribution"].iloc[0] == 10.0
    assert contrib_summary["sales_contribution"].iloc[0] == 10.0
    assert contrib_hcp_month["sales_contribution"].iloc[0] == 10.0


class DummyOLSResult:
    def __init__(self):
        self.params = pd.Series(
            {
                "Intercept": 10.0,
                "calls_sat:hcp_segment[T.A]": 2.0,
                "sales_lag_1": 0.5,
            }
        )
        self.bse = pd.Series(
            {
                "Intercept": 0.1,
                "calls_sat:hcp_segment[T.A]": 0.2,
                "sales_lag_1": 0.3,
            }
        )
        self.pvalues = pd.Series(
            {
                "Intercept": 0.001,
                "calls_sat:hcp_segment[T.A]": 0.01,
                "sales_lag_1": 0.04,
            }
        )
        self.rsquared = 0.9
        self.rsquared_adj = 0.85
        self.aic = 1.0
        self.bic = 2.0
        self.nobs = 4
        self.df_model = 2
        self.df_resid = 1
        self.mse_resid = 0.25
        self.model = type("Model", (), {"exog": np.ones((4, 3))})()
        self.fittedvalues = np.array([11.5, 13.5, 12.0, 14.0])

    def conf_int(self):
        return pd.DataFrame(
            {
                0: [9.0, 1.5, 0.1],
                1: [11.0, 2.5, 0.9],
            },
            index=["Intercept", "calls_sat:hcp_segment[T.A]", "sales_lag_1"],
        )


def test_generate_lmm_results_returns_exhaustive_outputs():
    result = DummyOLSResult()
    bundle = {
        "models": {0: result},
        "performance": pd.DataFrame([{"model_number": 0, "r2": 0.9, "adj_r2": 0.85}]),
        "coefficients": pd.DataFrame(
            {
                "model_number": [0, 0, 0],
                "feature": ["Intercept", "calls_sat:hcp_segment[T.A]", "sales_lag_1"],
                "coefficient": [10.0, 2.0, 0.5],
                "p_value": [0.001, 0.01, 0.04],
            }
        ),
        "meta": pd.DataFrame(
            {
                "model_number": [0],
                "formula": ["sales ~ hcp_segment:(calls_sat + sales_lag_1) + hcp_segment - 1"],
                "interacted_channels": ["calls_sat"],
                "segment_context": ["{'seg_vars': ['hcp_segment'], 'channels_interacted': ['calls_sat']}"],
            }
        ),
        "selected_model_number": 0,
    }
    df = pd.DataFrame(
        {
            "customer_id": ["A", "A", "B", "B"],
            "month": pd.to_datetime(["2025-01-01", "2025-02-01", "2025-01-01", "2025-02-01"]),
            "hcp_segment": ["A", "A", "B", "B"],
            "calls_sat": [1.0, 2.0, 1.5, 2.5],
            "sales_lag_1": [4.0, 5.0, 4.5, 5.5],
            "sales": [12.0, 14.0, 11.0, 13.0],
        }
    )

    outputs = generate_lmm_results(
        model_bundle=bundle,
        df_full=df,
        channel_cols=["calls"],
        cost_dict={"calls": 10.0},
        target_col="sales",
        model_features=["calls_sat", "sales_lag_1"],
        month_col="month",
        id_col="customer_id",
        segment_col=["hcp_segment"],
        adstock_lambda={"calls": 0.5},
        adstock_months={"calls": 12},
    )

    assert len(outputs) == 18
    lmm_performance = outputs[5]
    lmm_fixed_effects = outputs[6]
    lmm_roi = outputs[9]
    contrib_summary = outputs[13]
    model_results_json = outputs[17]

    assert lmm_performance["selected_model_number"] == 0
    assert not lmm_fixed_effects.empty
    assert not contrib_summary.empty
    assert "roi" in lmm_roi.columns
    assert "performance" in model_results_json


def test_generate_lmm_results_preserves_schema_for_by_segment_modeling():
    df = pd.DataFrame(
        {
            "customer_id": ["A1", "A2", "A3", "B1", "B2", "B3"],
            "month": pd.to_datetime(
                [
                    "2025-01-01",
                    "2025-02-01",
                    "2025-03-01",
                    "2025-01-01",
                    "2025-02-01",
                    "2025-03-01",
                ]
            ),
            "calls": [10.0, 12.0, 14.0, 8.0, 10.0, 12.0],
            "calls_sat": [1.0, 1.2, 1.4, 0.8, 1.0, 1.2],
            "sales_lag_1": [4.0, 4.5, 5.0, 3.5, 4.0, 4.5],
            "hcp_segment": ["A", "A", "A", "B", "B", "B"],
            "sales": [10.0, 11.5, 13.0, 7.5, 9.0, 10.5],
        }
    )
    model_bundle = train_model(
        train_df=df,
        model_type="ols",
        model_features=["calls_sat", "sales_lag_1"],
        target_col="sales",
        id_col="customer_id",
        seg_cols=["hcp_segment"],
        channel_cols=["calls"],
        modeling_approach="by_segment",
    )

    outputs = generate_lmm_results(
        model_bundle=model_bundle,
        df_full=df,
        channel_cols=["calls"],
        cost_dict={"calls": 10.0},
        target_col="sales",
        model_features=["calls_sat", "sales_lag_1"],
        month_col="month",
        id_col="customer_id",
        segment_col=["hcp_segment"],
        adstock_lambda={"calls": 0.5},
        adstock_months={"calls": 12},
    )

    assert len(outputs) == 18
    performance = outputs[0]
    final_coefficients = outputs[1]
    models_meta = outputs[4]
    lmm_performance = outputs[5]
    contrib_ts = outputs[8]
    model_results_json = outputs[17]

    assert list(model_bundle["models"].keys()) == [0, 1]
    assert not performance.empty
    assert set(performance["model_number"]) == {0, 1}
    assert set(performance["segment"]) == {"A", "B"}
    assert not final_coefficients.empty
    assert not contrib_ts.empty
    assert models_meta["modeling_approach"].eq("by_segment").all()
    assert set(models_meta["segment"]) == {"A", "B"}
    assert lmm_performance["modeling_approach"] == "by_segment"
    assert final_coefficients["feature"].str.contains(r"hcp_segment\[T\.(A|B)\]").any()
    assert model_results_json["performance"]["modeling_approach"] == "by_segment"


def test_build_model_results_csv_maps_metrics_by_segment_model_number():
    performance = pd.DataFrame(
        {
            "model_number": [0, 1],
            "segment": ["A", "B"],
            "r2": [0.8, 0.3],
            "adj_r2": [0.75, 0.2],
        }
    )
    final_coefficients = pd.DataFrame(
        {
            "model_number": [0, 1],
            "feature": ["calls_sat:hcp_segment[T.A]", "calls_sat:hcp_segment[T.B]"],
            "coefficient": [2.0, 1.0],
            "p_value": [0.01, 0.02],
        }
    )
    feature_df = pd.DataFrame(
        {
            "customer_id": ["A1", "B1"],
            "month": pd.to_datetime(["2025-01-01", "2025-01-01"]),
            "hcp_segment": ["A", "B"],
            "calls": [10.0, 20.0],
            "calls_sat": [5.0, 6.0],
            "sales": [100.0, 80.0],
        }
    )

    result = build_model_results_csv(
        performance=performance,
        final_coefficients=final_coefficients,
        channel_cols=["calls"],
        feature_df=feature_df,
        target_col="sales",
        id_col="customer_id",
        month_col="month",
        segment_col="hcp_segment",
        cost_dict={"calls": 10.0},
        reach_dict={"calls": 100.0},
    )

    row_a = result.loc[result["model_number"] == 0].iloc[0]
    row_b = result.loc[result["model_number"] == 1].iloc[0]
    assert row_a["segment"] == "hcp_segment=A"
    assert row_b["segment"] == "hcp_segment=B"
    assert row_a["r2"] == 0.8
    assert row_b["r2"] == 0.3
