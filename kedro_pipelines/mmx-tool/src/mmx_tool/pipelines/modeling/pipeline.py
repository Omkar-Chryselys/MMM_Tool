from kedro.pipeline import Pipeline, node
from .node import (
    filter_modeling_data,
    train_model,
    generate_lmm_results,
    build_model_results_csv,
)
from .response_curve import generate_response_curves


def create_pipeline(**kwargs):

    return Pipeline([

        node(
            func=filter_modeling_data,
            inputs=dict(
                df="feature_mmm_data",
                month_col="params:modeling.common.month_column",
                id_col="params:modeling.common.id_column",
                sales_lag_months="params:modeling.common.sales_lag_months",
                target_col="params:modeling.common.target_col",
                model_start_date="params:modeling.common.model_start_date",
            ),
            outputs="modeling_data",
            name="filter_modeling_data",
        ),

        node(
            func=train_model,
            inputs=dict(
                train_df="modeling_data",
                model_type="params:modeling.model_selection.model_type",
                model_features="params:modeling.training.model_features",
                target_col="params:modeling.common.target_col",
                id_col="params:modeling.common.id_column",
                seg_cols="params:modeling.generate_lmm_results.segment_column",
                channel_cols="params:channel_columns",
                lme_config="params:modeling.train_lme_model",
                modeling_approach="params:modeling.model_selection.modeling_approach",
            ),
            outputs="model",
            name="train_model",
        ),

        node(
            func=generate_lmm_results,
            inputs=[
                "model",
                "modeling_data",
                "params:channel_columns",
                "params:modeling.generate_lmm_results.promo_cost_assumptions",
                "params:modeling.common.target_col",
                "params:modeling.training.model_features",
                "params:modeling.common.month_column",
                "params:modeling.common.id_column",
                "params:modeling.generate_lmm_results.segment_column",
                "params:feature_engineering.create_features.adstock_lambda",
                "params:feature_engineering.create_features.adstock_months",
            ],
            outputs=[
                "performance",
                "final_coefficients",
                "lt_coefficients",
                "feature_df",
                "models_meta",
                "lmm_performance",
                "lmm_fixed_effects",
                "lmm_final_coefficients",
                "lmm_contribution",
                "lmm_roi",
                "lmm_trend_seasonality",
                "lmm_hcp_variability",
                "lmm_residuals",
                "contrib_summary",
                "contrib_ts",
                "contrib_hcp_month",
                "contrib_segment_summary",
                "model_results_json",
            ],
            name="generate_lmm_results",
        ),

        node(
            func=generate_response_curves,
            inputs=dict(
                feature_df="feature_df",
                model="model",
                channel_columns="params:channel_columns",
                points="params:modeling.response_curve.points",
                max_multiplier="params:modeling.response_curve.max_multiplier",
                lt_coefficients="lt_coefficients",
                cost_per_activity="params:modeling.generate_lmm_results.promo_cost_assumptions",
                adstock_config="params:feature_engineering.create_features",
                saturation_config="params:feature_engineering.create_features.saturation",
                id_col="params:modeling.common.id_column",
                time_col="params:modeling.common.month_column",
                response_curve_step="params:modeling.response_curve.step",
            ),
            outputs=[
                "response_curve",
                "channel_response_meta",
                "corrf_dict",
                "saturation_alpha",
                "saturation_method",
            ],
            name="generate_response_curves",
        ),

        node(
            func=build_model_results_csv,
            inputs=dict(
                performance="performance",
                final_coefficients="final_coefficients",
                channel_cols="params:channel_columns",
                feature_df="feature_df",
                target_col="params:modeling.common.target_col",
                id_col="params:modeling.common.id_column",
                month_col="params:modeling.common.month_column",
                segment_col="params:modeling.generate_lmm_results.segment_column",
                cost_dict="params:modeling.generate_lmm_results.promo_cost_assumptions",
                reach_dict="params:modeling.generate_lmm_results.reach_assumptions",
            ),
            outputs="model_results",
            name="build_model_results_csv",
        ),

    ])
