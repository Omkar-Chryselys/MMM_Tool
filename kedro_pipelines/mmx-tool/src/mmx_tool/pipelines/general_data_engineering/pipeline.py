from kedro.pipeline import Pipeline, node
from .nodes import (
    clean_promotional_data,
    run_sanity_checks,
    generate_eda_report,
    generate_promotional_channel_analysis,
)


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline(
        [
            node(
                func=clean_promotional_data,
                inputs=dict(
                    df="clean_mmm_data",
                    month_col="params:general_data_engineering.clean_promotional_data.month_column",
                    id_col="params:general_data_engineering.clean_promotional_data.id_column",
                ),
                outputs="cleaned_promotional_data",
                name="clean_modeling_dataset_node",
            ),
            node(
                func=run_sanity_checks,
                inputs=dict(
                    df="cleaned_promotional_data",
                    id_col="params:general_data_engineering.clean_promotional_data.id_column",
                    month_col="params:general_data_engineering.clean_promotional_data.month_column",
                ),
                outputs="promotional_data_validation_report",
                name="sanity_checks_node",
            ),
            node(
                func=generate_eda_report,
                inputs=dict(
                    df="cleaned_promotional_data",
                    month_col="params:general_data_engineering.reporting.month_column",
                    id_col="params:general_data_engineering.reporting.id_column",
                    target_col="params:general_data_engineering.reporting.target_col",
                    promo_cols="params:general_data_engineering.reporting.channel_cols",
                    promo_cost_assumptions="params:promo_cost_assumptions",
                ),
                outputs="eda_report",
                name="generate_eda_report_node",
            ),
            node(
                func=generate_promotional_channel_analysis,
                inputs=dict(
                    df="cleaned_promotional_data",
                    month_col="params:general_data_engineering.reporting.month_column",
                    promo_cols="params:channel_columns",
                ),
                outputs="promotional_channel_analysis",
                name="generate_promotional_channel_analysis_node",
            ),
        ]
    )
