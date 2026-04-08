from kedro.pipeline import Pipeline, node
from .node import create_features


def create_pipeline(**kwargs):
    return Pipeline(
        [
            node(
                func=create_features,
                inputs=dict(
                    df="clean_mmm_data",
                    adstock_lambda="params:feature_engineering.create_features.adstock_lambda",
                    adstock_months="params:feature_engineering.create_features.adstock_months",
                    saturation_config="params:feature_engineering.create_features.saturation",
                    channel_cols="params:channel_columns",
                    target_col="params:feature_engineering.create_features.target_col",
                    sales_lag_months="params:feature_engineering.create_features.sales_lag_months",
                    month_col="params:feature_engineering.create_features.month_column",
                    id_col="params:feature_engineering.create_features.id_column",
                ),
                outputs="feature_mmm_data",
                name="feature_engineering_create_features_node",
            )
        ]
    )
