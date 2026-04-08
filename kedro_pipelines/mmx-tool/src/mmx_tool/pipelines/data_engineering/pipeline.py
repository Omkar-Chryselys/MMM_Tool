from kedro.pipeline import Pipeline, node
from .node import prepare_model_input_data


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline(
        [
            node(
                func=prepare_model_input_data,
                inputs=[
                    "raw_sales_data",
                    "params:data_engineering.prepare_model_input_data",
                    "params:channel_columns",
                ],
                outputs="clean_mmm_data",
                name="prepare_model_input_data_node",
            )
        ]
    )
