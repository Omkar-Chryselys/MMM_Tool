from kedro.pipeline import Pipeline, node

from .node import calculate_impact_after_modeling, calculate_impact_after_optimization


def create_pipeline(**kwargs):
    return Pipeline([
        node(
            func=calculate_impact_after_modeling,
            inputs=dict(
                feature_df="feature_df",
                lt_coefficients="lt_coefficients",
                corrf_dict="corrf_dict",
                channel_response_meta="channel_response_meta",
                promo_cost_assumptions="params:roi.promo_cost_assumptions",
                saturation_alpha="saturation_alpha",
                saturation_method="saturation_method",
                channel_cols="params:channel_columns",
                models_meta="models_meta",
            ),
            outputs=["modeling_impact_summary", "modeling_impact_hcp_week"],
            name="calculate_impact_after_modeling",
        ),
        node(
            func=calculate_impact_after_optimization,
            inputs=dict(
                feature_df="feature_df",
                lt_coefficients="lt_coefficients",
                corrf_dict="corrf_dict",
                channel_response_meta="channel_response_meta",
                promo_cost_assumptions="params:roi.promo_cost_assumptions",
                saturation_alpha="saturation_alpha",
                saturation_method="saturation_method",
                channel_cols="params:channel_columns",
                models_meta="models_meta",
                optimization_config="params:optimization.optimization_config",
                optimized_budget="optimized_budget",
            ),
            outputs=["impact_summary", "impact_hcp_week"],
            name="calculate_impact_after_optimization",
        ),
    ])
