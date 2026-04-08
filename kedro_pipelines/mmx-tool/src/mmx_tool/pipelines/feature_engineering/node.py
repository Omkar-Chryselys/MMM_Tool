import numpy as np
import pandas as pd


SATURATION_FUNCTIONS = {"log", "negexp"}
TARGET_ALIASES = {"sales": "target", "target": "sales"}


def adstock(x: pd.Series, lam: float, months: int | None = None) -> np.ndarray:
    values = x.to_numpy(dtype=float, copy=False)
    out = np.zeros(len(values), dtype=float)

    if months is None:
        for i in range(len(values)):
            out[i] = values[i] if i == 0 else values[i] + lam * out[i - 1]
        return out

    # Match the notebook's `horizon` semantics:
    # months=0 => current period only
    # months=1 => current period + previous 1 period
    # months=N => current period + previous N periods
    window = max(int(months), 0) + 1
    for i in range(len(values)):
        start = max(0, i - window + 1)
        total = 0.0
        for j in range(start, i + 1):
            lag = i - j
            total += (lam ** lag) * values[j]
        out[i] = total
    return out


def apply_saturation(x: pd.Series, method: str = "log", c: float = 1.0) -> pd.Series:
    if method not in SATURATION_FUNCTIONS:
        raise ValueError(f"Unsupported saturation method '{method}'. Use one of {SATURATION_FUNCTIONS}.")

    if method == "log":
        return np.log1p(c * x)

    return 1 - np.exp(-c * x)


def _resolve_saturation_config(
    channel_cols: list[str],
    saturation_config: dict | None,
) -> dict[str, dict[str, float | str]]:
    saturation_config = saturation_config or {}
    default_cfg = saturation_config.get("default", {})
    default_method = str(default_cfg.get("method", "log"))
    default_c = float(default_cfg.get("c", 0.5))

    resolved = {}
    for col in channel_cols:
        channel_cfg = saturation_config.get(col, {})
        resolved[col] = {
            "method": str(channel_cfg.get("method", default_method)),
            "c": float(channel_cfg.get("c", default_c)),
        }
    return resolved


def _resolve_adstock_months(
    channel_cols: list[str],
    adstock_months: int | dict[str, int] | None,
) -> dict[str, int | None]:
    if adstock_months is None:
        return {col: None for col in channel_cols}

    if isinstance(adstock_months, int):
        return {col: adstock_months for col in channel_cols}

    resolved = {}
    for col in channel_cols:
        value = adstock_months.get(col)
        resolved[col] = int(value) if value is not None else None
    return resolved



def _resolve_existing_column(df: pd.DataFrame, column_name: str, aliases: dict[str, str] | None = None) -> str:
    if column_name in df.columns:
        return column_name

    aliases = aliases or {}
    candidate = aliases.get(column_name)
    if candidate and candidate in df.columns:
        return candidate

    raise KeyError(
        f"Column '{column_name}' not found. Available columns: {sorted(df.columns.tolist())}"
    )

def create_features(
    df: pd.DataFrame,
    adstock_lambda: dict,
    adstock_months: int | dict[str, int] | None,
    saturation_config: dict | None,
    channel_cols: list[str],
    target_col: str,
    sales_lag_months: int,
    month_col: str = "month",
    id_col: str = "npi",
) -> pd.DataFrame:

    df = df.copy()

    # Resolve column names
    id_col = _resolve_existing_column(df, id_col)
    month_col = _resolve_existing_column(df, month_col)
    target_col = _resolve_existing_column(df, target_col, TARGET_ALIASES)

    # Validate columns
    missing_channels = [col for col in channel_cols if col not in df.columns]
    if missing_channels:
        raise KeyError(f"Channel columns not found: {missing_channels}")

    missing_adstock_lambda = [col for col in channel_cols if col not in adstock_lambda]
    if missing_adstock_lambda:
        raise KeyError(f"Missing adstock_lambda for channels: {missing_adstock_lambda}")

    # Convert numeric columns
    numeric_cols = [col for col in channel_cols + [target_col] if col in df.columns]
    df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors="coerce").fillna(0)

    # convert to string first
    df[month_col] = df[month_col].astype(str)

    # now parse correctly as day-month-year
    df[month_col] = pd.to_datetime(df[month_col], dayfirst=True)

    # sort
    df = df.sort_values([id_col, month_col]).reset_index(drop=True)

  

    # # Time features
    # df["time_idx"] = df.groupby(id_col).cumcount()
    # df["month_sin"] = np.sin(2 * np.pi * df[month_col].dt.month / 12)
    # df["month_cos"] = np.cos(2 * np.pi * df[month_col].dt.month / 12)

    # Lag features
    if sales_lag_months > 0:
        for lag in range(1, sales_lag_months + 1):
            df[f"{target_col}_lag_{lag}"] = (
                df.groupby(id_col)[target_col]
                .shift(lag)
                .fillna(0)
            )

    # Resolve configs
    resolved_sat_cfg = _resolve_saturation_config(channel_cols, saturation_config)
    resolved_adstock_months = _resolve_adstock_months(channel_cols, adstock_months)

    # Feature engineering
    for col in channel_cols:

        lam = float(adstock_lambda[col])
        months = resolved_adstock_months[col]

        df[f"{col}_adstock"] = (
            df.groupby(id_col, group_keys=False)[col]
            .apply(lambda x: pd.Series(adstock(x, lam, months), index=x.index))
        )

        # Saturation
        sat_cfg = resolved_sat_cfg[col]

        df[f"{col}_sat"] = apply_saturation(
            df[f"{col}_adstock"],
            method=str(sat_cfg["method"]),
            c=float(sat_cfg["c"]),
        )

    return df
