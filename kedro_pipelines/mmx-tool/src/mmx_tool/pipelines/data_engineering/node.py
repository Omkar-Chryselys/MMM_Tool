import pandas as pd
from typing import Any


SUPPORTED_FILTERS = {">", "<", "==", "!=", ">=", "<=", "in", "not_in"}


def _extract_channel_columns(df: pd.DataFrame, params: dict[str, Any]) -> list[str]:
    """Resolve channel columns from params list/dict/dataframe or infer from dataframe."""
    channel_input = params.get("channel_columns")

    if isinstance(channel_input, dict):
        channels = list(channel_input.values())
    elif isinstance(channel_input, list):
        channels = channel_input
    elif isinstance(channel_input, pd.DataFrame):
        channels = channel_input.iloc[:, 0].dropna().astype(str).tolist()
    else:
        channels = []

    if channels:
        return [col for col in channels if col in df.columns]

    fixed_fields = set(params.get("column_mapping", {}).values())
    exclude_cols = set(params.get("non_channel_columns", [])) | fixed_fields

    inferred = [
        col
        for col in df.columns
        if col not in exclude_cols and pd.api.types.is_numeric_dtype(df[col])
    ]
    return inferred


def _apply_filters(df: pd.DataFrame, filters: dict[str, dict[str, Any]]) -> pd.DataFrame:
    for col, condition in filters.items():
        if col not in df.columns:
            continue

        operator = condition["operator"]
        value = condition["value"]

        if operator not in SUPPORTED_FILTERS:
            raise ValueError(f"Unsupported filter operator '{operator}' for column '{col}'.")

        if operator == ">":
            df = df[df[col] > value]
        elif operator == "<":
            df = df[df[col] < value]
        elif operator == "==":
            df = df[df[col] == value]
        elif operator == "!=":
            df = df[df[col] != value]
        elif operator == ">=":
            df = df[df[col] >= value]
        elif operator == "<=":
            df = df[df[col] <= value]
        elif operator == "in":
            df = df[df[col].isin(value)]
        elif operator == "not_in":
            df = df[~df[col].isin(value)]

    return df




def _validate_must_have_features(
    df: pd.DataFrame,
    must_have_features: list[str],
    resolved_channel_cols: list[str],
    require_channel_columns: bool,
) -> None:
    missing = [col for col in must_have_features if col not in df.columns]
    if missing:
        raise ValueError(
            "Missing must-have features after data engineering prep: " + ", ".join(missing)
        )

    if require_channel_columns and not resolved_channel_cols:
        raise ValueError(
            "No valid channel columns resolved. Provide `channel_columns` or ensure numeric channel fields exist."
        )

def prepare_model_input_data(
    raw_data: pd.DataFrame,
    params: dict[str, Any],
    channel_cols: list[str]
) -> pd.DataFrame:
    """Standardize dataset, prepare channels and return pipeline-ready MMM dataset."""

    df = raw_data.copy()

    column_mapping = params.get("column_mapping", {})
    rename_dict = {source: standard for standard, source in column_mapping.items()}
    df = df.rename(columns=rename_dict)

    if params.get("drop_columns"):
        df = df.drop(columns=params["drop_columns"], errors="ignore")

    if params.get("filters"):
        df = _apply_filters(df, params["filters"])

    if params.get("fillna"):
        for col, fill_value in params["fillna"].items():
            if col in df.columns:
                df[col] = df[col].fillna(fill_value)

    if params.get("dtypes"):
        for col, dtype in params["dtypes"].items():
            if col not in df.columns:
                continue
            if dtype.startswith("datetime"):
                df[col] = pd.to_datetime(df[col], errors="coerce")
            else:
                df[col] = df[col].astype(dtype)

    if params.get("derived_columns"):
        for new_col, expr in params["derived_columns"].items():
            df[new_col] = df.eval(expr)

    # -----------------------------------
    # Use channel_cols directly
    # -----------------------------------
    resolved_channel_cols = [col for col in channel_cols if col in df.columns]

    # Validate must-have features
    must_have_features = params.get("must_have_features", [])
    validation_cfg = params.get("validation", {})

    _validate_must_have_features(
        df=df,
        must_have_features=must_have_features,
        resolved_channel_cols=resolved_channel_cols,
        require_channel_columns=validation_cfg.get("require_channel_columns", True),
    )

    # Store channel columns in dataframe metadata
    channel_column_name = params.get("channel_column_name", "channel_cols")
    df.attrs[channel_column_name] = resolved_channel_cols

    if params.get("sort_by"):
        sort_cfg = params["sort_by"]
        sort_cols = [col for col in sort_cfg["columns"] if col in df.columns]
        if sort_cols:
            df = df.sort_values(by=sort_cols, ascending=sort_cfg.get("ascending", True))

    if params.get("reset_index", False):
        df = df.reset_index(drop=True)

    return df
