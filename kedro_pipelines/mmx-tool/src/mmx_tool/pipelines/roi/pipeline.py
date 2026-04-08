from kedro.pipeline import Pipeline, node
from .node import compute_roi, compute_marginal_roi


def create_pipeline(**kwargs):

    return Pipeline([

        node(
            func=compute_roi,
            inputs=dict(
                feature_df="feature_df",
                model="model",
                channel_cols="params:roi.channel_columns",
                promo_cost_assumptions="params:roi.promo_cost_assumptions",
            ),
            outputs="roi_table",
            name="compute_roi",
        ),

        node(
            func=compute_marginal_roi,
            inputs=dict(
                feature_df="feature_df",
                model="model",
                saturation_alpha="saturation_alpha",
                saturation_method="saturation_method",
                channel_cols="params:roi.channel_columns",
            ),
            outputs="marginal_roi",
            name="compute_marginal_roi",
        ),

    ])
