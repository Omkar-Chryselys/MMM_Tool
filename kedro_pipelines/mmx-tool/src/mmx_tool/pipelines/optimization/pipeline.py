from kedro.pipeline import Pipeline, node
from .node import (
    optimize_budget,
    compare_budget,
)


def create_pipeline(**kwargs):

    return Pipeline([

        node(
            func=optimize_budget,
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
            ),
            outputs="optimized_budget",
            name="optimize_budget",
        ),

        node(
            func=compare_budget,
            inputs=dict(
                feature_df="feature_df",
                optimized_budget="optimized_budget",
                params_cost="params:roi.promo_cost_assumptions",
                channel_cols="params:channel_columns",
            ),
            outputs="budget_comparison",
            name="compare_budget",
        ),


    ])
