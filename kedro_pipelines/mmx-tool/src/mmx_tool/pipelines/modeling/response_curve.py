from __future__ import annotations

import re
import warnings
import numpy as np
import pandas as pd

from mmx_tool.pipelines.feature_engineering.node import (
    SATURATION_FUNCTIONS,
    _resolve_saturation_config,
)

from .node import get_revenue


_INTERACTION_TERM_PATTERNS = (
    re.compile(r"^(?P<base>[^:]+):(?P<segvar>[^\[]+)\[(?P<seglevel>.+)\]$"),
    re.compile(r"^(?P<segvar>[^\[]+)\[(?P<seglevel>.+)\]:(?P<base>[^:]+)$"),
)


def _resolve_channel_coefficient(model, channel: str) -> float | None:
    """Pick the best available coefficient for a channel."""

    if isinstance(model, dict) and "models" in model:
        models = model.get("models", {})
        if not models:
            return None
        selected_model_number = model.get("selected_model_number")
        if selected_model_number in models:
            model = models[selected_model_number]
        elif 0 in models:
            model = models[0]
        else:
            model = models[sorted(models.keys())[0]]

    params = model.fe_params if hasattr(model, "fe_params") else model.params

    for candidate in [f"{channel}_sat", channel]:
        if candidate in params.index:
            return float(params[candidate])
    return None


def _parse_response_term(term: str) -> dict:
    term_str = str(term).strip()
    match = next(
        (pattern.match(term_str) for pattern in _INTERACTION_TERM_PATTERNS if pattern.match(term_str)),
        None,
    )

    if match:
        base_feature = match.group("base").strip()
        seg_var = match.group("segvar").strip().replace("T.", "")
        seg_level = match.group("seglevel").strip().replace("T.", "")
        is_interaction = True
    else:
        base_feature = term_str
        seg_var = None
        seg_level = None
        is_interaction = False

    if base_feature.endswith("_sat"):
        channel = base_feature[: -len("_sat")]
    elif base_feature.endswith("_adstock"):
        channel = base_feature[: -len("_adstock")]
    else:
        channel = base_feature

    return {
        "feature": term_str,
        "base_feature": base_feature,
        "channel": channel,
        "is_interaction": is_interaction,
        "segment_var": seg_var,
        "segment_level": seg_level,
    }


def _weighted_channel_corrf(feature_rows: list[dict]) -> dict:
    by_channel: dict[str, float] = {}
    grouped: dict[str, list[dict]] = {}

    for row in feature_rows:
        grouped.setdefault(row["channel"], []).append(row)

    for channel, rows in grouped.items():
        weights = np.array([float(r.get("act_activity", 0.0)) for r in rows], dtype=float)
        corrf_vals = np.array([float(r.get("corrf", 0.0)) for r in rows], dtype=float)
        if np.isclose(weights.sum(), 0.0):
            by_channel[channel] = float(np.nanmean(corrf_vals)) if len(corrf_vals) else np.nan
        else:
            by_channel[channel] = float(np.average(corrf_vals, weights=weights))

    return by_channel


def _resolve_channel_adstock(channel: str, adstock_cfg: dict | None) -> tuple[float, int]:
    cfg = adstock_cfg or {}
    per_channel_cfg = cfg.get("per_channel", {}) or {}
    channel_cfg = per_channel_cfg.get(channel, {}) or {}

    # Support both branch-2 keys (decay/horizon) and current params (adstock_lambda/adstock_months)
    lam = channel_cfg.get("decay")
    horizon = channel_cfg.get("horizon")

    if lam is None:
        lam = cfg.get("decay")
    if lam is None:
        lam_map = cfg.get("adstock_lambda", {}) or {}
        lam = lam_map.get(channel)
    if horizon is None:
        horizon_map = cfg.get("adstock_months", {}) or {}
        horizon = horizon_map.get(channel)
    if horizon is None:
        horizon = cfg.get("horizon")

    if lam is None or horizon is None:
        raise ValueError(f"Missing adstock settings for channel '{channel}'.")

    return float(lam), int(horizon)


def _resolve_saturation_settings(
    channel_columns: list[str],
    saturation_config: dict | None,
) -> tuple[dict[str, float], dict[str, str]]:
    resolved = _resolve_saturation_config(channel_columns, saturation_config)
    saturation_alpha: dict[str, float] = {}
    saturation_method: dict[str, str] = {}

    for channel, cfg in resolved.items():
        method = str(cfg.get("method", "log"))
        if method not in SATURATION_FUNCTIONS:
            raise ValueError(
                f"Unsupported saturation method '{method}' for channel '{channel}'. "
                f"Use one of {sorted(SATURATION_FUNCTIONS)}."
            )
        saturation_method[channel] = method
        saturation_alpha[channel] = float(cfg.get("c"))

    return saturation_alpha, saturation_method


def generate_response_curves(
    feature_df: pd.DataFrame,
    model,
    channel_columns: list[str],
    points: int = 25,
    max_multiplier: float = 2.0,
    lt_coefficients: pd.DataFrame | None = None,
    cost_per_activity: dict | None = None,
    adstock_config: dict | None = None,
    saturation_config: dict | None = None,
    id_col: str = "customer_id",
    time_col: str = "month",
    response_curve_step: float | None = None,
):
    """Branch-2 equivalent response-curve math with terminal adstock + saturation."""

    cost_per_activity = cost_per_activity or {}
    saturation_alpha, saturation_method = _resolve_saturation_settings(
        channel_columns,
        saturation_config,
    )

    if lt_coefficients is None or lt_coefficients.empty:
        raise ValueError(
            "lt_coefficients is required for response curve generation to preserve "
            "terminal-adstock + saturation math parity."
        )

    df_t = feature_df.copy()
    lt_coef = lt_coefficients.copy()
    if "updated_coef" not in lt_coef.columns:
        lt_coef["updated_coef"] = lt_coef.get("coefficient", 0.0)
    if "model_number" not in lt_coef.columns:
        lt_coef["model_number"] = 0

    models_to_run = sorted(lt_coef["model_number"].dropna().astype(int).unique().tolist())
    resp_frames = []
    corrf_output = {}
    meta_by_model = {}

    for current_model in models_to_run:
        model_lt_coef = lt_coef[lt_coef["model_number"] == current_model].copy()
        if model_lt_coef.empty:
            warnings.warn(f"No coefficients found for model_number={current_model}; skipping.", stacklevel=2)
            continue

        parsed_terms = model_lt_coef.copy()
        parsed_terms["__parsed"] = parsed_terms["feature"].apply(_parse_response_term)
        parsed_terms["channel"] = parsed_terms["__parsed"].apply(lambda d: d["channel"])
        parsed_terms["base_feature"] = parsed_terms["__parsed"].apply(lambda d: d["base_feature"])
        parsed_terms["is_interaction"] = parsed_terms["__parsed"].apply(lambda d: d["is_interaction"])
        parsed_terms["segment_var"] = parsed_terms["__parsed"].apply(lambda d: d["segment_var"])
        parsed_terms["segment_level"] = parsed_terms["__parsed"].apply(lambda d: d["segment_level"])
        parsed_terms = parsed_terms.drop(columns=["__parsed"])

        parsed_terms = parsed_terms[parsed_terms["channel"].astype(str).isin(set(cost_per_activity.keys()))].copy()
        if parsed_terms.empty:
            continue

        n_time = int(df_t[time_col].nunique()) if time_col in df_t.columns else int(df_t.shape[0])

        adstock_by_channel = {}
        for ch in sorted(parsed_terms["channel"].unique()):
            lam, horizon = _resolve_channel_adstock(ch, adstock_config)
            adstock_by_channel[ch] = {"decay": lam, "horizon": horizon}

        feature_rows = []
        ch_df_list = []

        for row in parsed_terms.itertuples(index=False):
            feature_name = str(row.feature)
            channel = str(row.channel)
            base_feature = str(row.base_feature)
            seg_var = row.segment_var
            seg_level = row.segment_level
            coef_val = float(getattr(row, "updated_coef"))
            seg_var_label = "__overall__" if seg_var is None or pd.isna(seg_var) else str(seg_var)
            seg_level_label = "__overall__" if seg_level is None or pd.isna(seg_level) else str(seg_level)

            if channel not in df_t.columns:
                continue
            model_feature_col = base_feature if base_feature in df_t.columns else channel
            if model_feature_col not in df_t.columns:
                continue

            if bool(row.is_interaction):
                if seg_var not in df_t.columns:
                    continue
                mask = df_t[seg_var].astype(str) == str(seg_level)
            else:
                mask = pd.Series(True, index=df_t.index)

            scoped = df_t.loc[mask]
            if scoped.empty:
                continue

            act_activity = float(scoped[channel].sum())
            model_activity = float(scoped[model_feature_col].sum())
            n_hcp = int(scoped.loc[scoped[channel] > 0, id_col].nunique()) if id_col in scoped.columns else int((scoped[channel] > 0).sum())
            if act_activity <= 0 or model_activity == 0 or n_hcp <= 0:
                continue

            sat_alpha = float(saturation_alpha.get(channel, 1.0))
            sat_method = str(saturation_method.get(channel, "log"))
            tot_impact = get_revenue(
                act=act_activity,
                n_hcp=n_hcp,
                n_time=n_time,
                coef=coef_val,
                sat_alpha=sat_alpha,
                corrf=1.0,
                lam=adstock_by_channel[channel]["decay"],
                horizon=adstock_by_channel[channel]["horizon"],
                saturation_method=sat_method,
            )
            model_impact = model_activity * coef_val
            if np.isclose(tot_impact, 0.0):
                continue
            corrf_val = float(model_impact / tot_impact)

            max_spend = float(max_multiplier * (act_activity * cost_per_activity.get(channel, 1.0)))
            if response_curve_step is not None:
                step = float(response_curve_step)
            else:
                step = max_spend / max(points - 1, 1)
            if step <= 0:
                spend_grid = np.array([0.0])
            else:
                spend_grid = np.arange(0.0, max_spend, step)
            ch_df = pd.DataFrame({"spend": spend_grid})
            ch_df["model_number"] = int(current_model)
            ch_df["feature"] = feature_name
            ch_df["channel"] = channel
            ch_df["segment_var"] = seg_var_label
            ch_df["segment_level"] = seg_level_label
            ch_df["coefficient"] = coef_val
            ch_df["corrf"] = corrf_val
            ch_df["activity"] = ch_df["spend"] / float(cost_per_activity.get(channel, 1.0))
            ch_df["revenue"] = get_revenue(
                act=ch_df["activity"],
                n_hcp=n_hcp,
                n_time=n_time,
                coef=coef_val,
                sat_alpha=sat_alpha,
                corrf=corrf_val,
                lam=adstock_by_channel[channel]["decay"],
                horizon=adstock_by_channel[channel]["horizon"],
                saturation_method=sat_method,
            )
            ch_df_list.append(ch_df)
            feature_rows.append(
                {
                    "feature": feature_name,
                    "channel": channel,
                    "segment_var": seg_var_label,
                    "segment_level": seg_level_label,
                    "corrf": corrf_val,
                    "act_activity": act_activity,
                    "n_hcp": n_hcp,
                }
            )

        if ch_df_list:
            resp_frames.append(pd.concat(ch_df_list, ignore_index=True))

        by_channel_corrf = _weighted_channel_corrf(feature_rows)
        corrf_output[int(current_model)] = by_channel_corrf

        n_hcp_by_channel = {}
        for ch in sorted(parsed_terms["channel"].unique()):
            n_hcp_by_channel[ch] = int(df_t.loc[df_t[ch] > 0, id_col].nunique()) if id_col in df_t.columns else int((df_t[ch] > 0).sum())

        meta_by_model[int(current_model)] = {
            "n_time": int(n_time),
            "n_hcp_by_channel": n_hcp_by_channel,
            "adstock_decay_by_channel": {k: float(v["decay"]) for k, v in adstock_by_channel.items()},
            "adstock_horizon_by_channel": {k: int(v["horizon"]) for k, v in adstock_by_channel.items()},
            "by_feature": feature_rows,
        }

    resp_df = pd.concat(resp_frames, ignore_index=True) if resp_frames else pd.DataFrame(
        columns=[
            "model_number", "feature", "channel", "segment_var", "segment_level",
            "coefficient", "corrf", "spend", "activity", "revenue"
        ]
    )

    if len(corrf_output) == 1:
        selected = next(iter(corrf_output))
        return (
            resp_df,
            meta_by_model.get(selected, {}),
            corrf_output[selected],
            saturation_alpha,
            saturation_method,
        )

    return resp_df, {"by_model": meta_by_model}, corrf_output, saturation_alpha, saturation_method
