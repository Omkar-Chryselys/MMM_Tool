import json

import numpy as np
import pandas as pd

from mmx_tool.pipelines.optimization.node import (
    _parse_feature_term,
    _resolve_corrf_for_model,
    _resolve_response_meta_for_model,
    _mroi_for_activity,
    _format_whole_number,
    select_model,
)


def _select_impact_model_number(
    lt_coefficients: pd.DataFrame,
    models_meta: pd.DataFrame,
    optimization_config: dict | None,
) -> int:
    available_models = [0]
    if "model_number" in lt_coefficients.columns:
        model_series = pd.to_numeric(lt_coefficients["model_number"], errors="coerce")
        available_models = model_series.dropna().astype(int).unique().tolist() or [0]

    if optimization_config:
        return select_model(
            models_meta=models_meta,
            optimization_config=optimization_config,
            available_models=available_models,
        )

    if len(available_models) == 1:
        return int(available_models[0])

    raise ValueError(
        "Impact calculations require optimization_config.segment_variable when multiple "
        "models are available."
    )


def _select_run_model_number(
    lt_coefficients: pd.DataFrame,
    models_meta: pd.DataFrame,
) -> int:
    available_models = [0]
    if "model_number" in lt_coefficients.columns:
        model_series = pd.to_numeric(lt_coefficients["model_number"], errors="coerce")
        available_models = model_series.dropna().astype(int).unique().tolist() or [0]

    if models_meta is not None and not models_meta.empty and "model_number" in models_meta.columns:
        meta = models_meta.copy()
        meta["model_number"] = pd.to_numeric(meta["model_number"], errors="coerce")
        meta = meta.dropna(subset=["model_number"])
        meta["model_number"] = meta["model_number"].astype(int)
        meta = meta[meta["model_number"].isin(available_models)]

        if not meta.empty and "is_selected_model" in meta.columns:
            selected_mask = (
                meta["is_selected_model"]
                .fillna(False)
                .astype(str)
                .str.strip()
                .str.lower()
                .isin({"true", "1", "yes"})
            )
            selected_models = (
                meta.loc[selected_mask, "model_number"].dropna().astype(int).unique().tolist()
            )
            if len(selected_models) == 1:
                return int(selected_models[0])

        if not meta.empty and "selected_model_number" in meta.columns:
            selected_models = (
                pd.to_numeric(meta["selected_model_number"], errors="coerce")
                .dropna()
                .astype(int)
                .unique()
                .tolist()
            )
            selected_models = [m for m in selected_models if m in available_models]
            if len(selected_models) == 1:
                return int(selected_models[0])

    if len(available_models) == 1:
        return int(available_models[0])

    raise ValueError(
        "Impact-after-modeling requires a persisted selected model in models_meta "
        "when multiple models are available."
    )


def _build_baseline_budget_for_modeling(
    feature_df: pd.DataFrame,
    channel_cols: list[str],
    promo_cost_assumptions: dict,
    lt_coefficients: pd.DataFrame,
    models_meta: pd.DataFrame,
    optimization_config: dict | None,
    selected_model_number: int | None = None,
) -> pd.DataFrame:
    if selected_model_number is None:
        selected_model_number = _select_impact_model_number(
            lt_coefficients=lt_coefficients,
            models_meta=models_meta,
            optimization_config=optimization_config,
        )
    selected_lt = lt_coefficients.copy()
    if "model_number" in selected_lt.columns:
        model_series = pd.to_numeric(selected_lt["model_number"], errors="coerce")
        selected_lt = selected_lt.loc[
            model_series.astype("Int64") == selected_model_number
        ].copy()

    rows = []
    for channel in channel_cols or []:
        if channel not in feature_df.columns:
            continue
        activity = float(feature_df[channel].sum())
        unit_cost = float((promo_cost_assumptions or {}).get(channel, 1.0))
        spend = activity * unit_cost
        segment_breakdown = []
        seen_keys = set()
        for coef_row in selected_lt.itertuples(index=False):
            parsed = _parse_feature_term(getattr(coef_row, "feature", ""))
            if parsed["channel"] != channel:
                continue

            seg_var = parsed["segment_var"]
            seg_level = parsed["segment_level"]
            feature_name = str(getattr(coef_row, "feature", ""))
            key = (feature_name, seg_var, seg_level)
            if key in seen_keys:
                continue

            if seg_var != "__overall__" and seg_var in feature_df.columns:
                scope_mask = feature_df[seg_var].astype(str) == str(seg_level)
            else:
                scope_mask = pd.Series(True, index=feature_df.index)
                seg_var = "__overall__"
                seg_level = "__overall__"

            scoped_activity = float(feature_df.loc[scope_mask, channel].sum())
            scoped_spend = scoped_activity * unit_cost
            segment_breakdown.append(
                {
                    "feature": feature_name or f"{channel}_sat",
                    "segment_var": seg_var,
                    "segment_level": seg_level,
                    "optimized_activity": scoped_activity,
                    "optimized_spend": scoped_spend,
                }
            )
            seen_keys.add(key)

        if not segment_breakdown:
            segment_breakdown = [
                {
                    "feature": f"{channel}_sat",
                    "segment_var": "__overall__",
                    "segment_level": "__overall__",
                    "optimized_activity": activity,
                    "optimized_spend": spend,
                }
            ]
        rows.append(
            {
                "channel": channel,
                "optimized_activity": activity,
                "optimized_spend": spend,
                "optimized_budget": spend,
                "model_number": selected_model_number,
                "segment_breakdown": json.dumps(segment_breakdown),
            }
        )

    return pd.DataFrame(rows)


def _build_impact_summary_core(
    feature_df: pd.DataFrame,
    lt_coefficients: pd.DataFrame,
    corrf_dict: dict,
    channel_response_meta: dict,
    promo_cost_assumptions: dict,
    saturation_alpha: dict,
    saturation_method: dict,
    channel_cols: list[str],
    optimization_config: dict | None,
    optimized_budget: pd.DataFrame,
) -> pd.DataFrame:
    optimized_detail = optimized_budget.copy()
    if optimized_detail.empty:
        return pd.DataFrame(
            columns=[
                "Segments",
                "Channels",
                "Historical Spends",
                "Historical Sales",
                "Historical ROI",
                "Historical MROI",
                "Scenario Spend",
                "Scenario Sales",
                "Scenario ROI",
                "Scenario MROI",
                "Abs Impact",
                "Impact %",
                "Scenario Id",
                "Model ID",
            ]
        )

    optimized_lookup: dict[tuple[str, str, str], dict] = {}
    for row in optimized_detail.itertuples(index=False):
        channel = str(getattr(row, "channel", ""))
        raw_breakdown = getattr(row, "segment_breakdown", None)
        if isinstance(raw_breakdown, str) and raw_breakdown.strip():
            try:
                parsed_breakdown = json.loads(raw_breakdown)
            except (TypeError, ValueError, json.JSONDecodeError):
                parsed_breakdown = []
            for item in parsed_breakdown:
                if not isinstance(item, dict):
                    continue
                key = (
                    channel,
                    str(item.get("segment_var", "__overall__")),
                    str(item.get("segment_level", "__overall__")),
                )
                optimized_lookup[key] = item
        else:
            key = (channel, "__overall__", "__overall__")
            optimized_lookup[key] = {
                "optimized_activity": float(getattr(row, "optimized_activity", 0.0)),
                "optimized_spend": float(getattr(row, "optimized_spend", 0.0)),
            }

    model_number = int(pd.to_numeric(optimized_detail.get("model_number"), errors="coerce").dropna().iloc[0])

    config = optimization_config or {}
    scenario_id = int(((config.get("scenario", {}) or {}).get("scenario_id", 1)))

    model_number_series = pd.to_numeric(lt_coefficients.get("model_number"), errors="coerce")
    selected_lt_coefficients = lt_coefficients.loc[
        model_number_series.astype("Int64") == model_number
    ].copy() if "model_number" in lt_coefficients.columns else lt_coefficients.copy()
    if "updated_coef" not in selected_lt_coefficients.columns:
        selected_lt_coefficients["updated_coef"] = selected_lt_coefficients.get("coefficient", 0.0)

    corrf_by_channel = _resolve_corrf_for_model(corrf_dict or {}, model_number)
    response_meta = _resolve_response_meta_for_model(channel_response_meta or {}, model_number)
    n_time = response_meta.get("n_time")
    n_hcp_by_channel = response_meta.get("n_hcp_by_channel", {}) or {}
    adstock_decay = response_meta.get("adstock_decay_by_channel", {}) or {}
    adstock_horizon = response_meta.get("adstock_horizon_by_channel", {}) or {}
    by_feature_meta = {
        str(row.get("feature", "")).strip(): row
        for row in (response_meta.get("by_feature", []) or [])
        if str(row.get("feature", "")).strip()
    }

    channel_set = set(channel_cols or [])

    rows = []
    for coef_row in selected_lt_coefficients.itertuples(index=False):
        parsed = _parse_feature_term(getattr(coef_row, "feature", ""))
        channel = parsed["channel"]
        seg_var = parsed["segment_var"]
        seg_level = parsed["segment_level"]
        if channel not in feature_df.columns:
            continue

        if seg_var != "__overall__" and seg_var in feature_df.columns:
            scope_mask = feature_df[seg_var].astype(str) == str(seg_level)
            segment_name = str(seg_level)
        else:
            scope_mask = pd.Series(True, index=feature_df.index)
            segment_name = "National"
            seg_var = "__overall__"
            seg_level = "__overall__"

        scoped_df = feature_df.loc[scope_mask]
        if scoped_df.empty:
            continue

        historical_activity = float(scoped_df[channel].sum())
        coef = float(getattr(coef_row, "updated_coef", np.nan))
        if not np.isfinite(coef):
            continue

        base_feature = parsed.get("base_feature", "")
        historical_sales = float(
            (scoped_df[base_feature].astype(float) * coef).sum()
        ) if base_feature and base_feature in scoped_df.columns else (historical_activity * coef)

        unit_cost = float((promo_cost_assumptions or {}).get(channel, np.nan))
        is_paid_channel = channel in channel_set and np.isfinite(unit_cost) and unit_cost > 0
        historical_spend = historical_activity * unit_cost if is_paid_channel else 0.0

        lookup = optimized_lookup.get((channel, seg_var, seg_level))
        if lookup is None:
            lookup = optimized_lookup.get((channel, "__overall__", "__overall__"), {})

        scenario_activity = float(lookup.get("optimized_activity", historical_activity))
        scenario_spend = float(lookup.get("optimized_spend", scenario_activity * unit_cost if is_paid_channel else 0.0))
        scenario_sales = scenario_activity * coef

        feature_meta = by_feature_meta.get(str(getattr(coef_row, "feature", "")), {})
        n_hcp = feature_meta.get("n_hcp", n_hcp_by_channel.get(channel))
        lam = adstock_decay.get(channel)
        horizon = adstock_horizon.get(channel)
        sat_alpha = float((saturation_alpha or {}).get(channel, np.nan))
        sat_method = str((saturation_method or {}).get(channel, "log"))
        corrf_val = float(feature_meta.get("corrf", corrf_by_channel.get(channel, np.nan)))

        rows.append(
            {
                "Segments": segment_name,
                "Channels": channel,
                "Historical Spends": _format_whole_number(historical_spend),
                "Historical Sales": _format_whole_number(historical_sales),
                "Historical ROI": historical_sales / historical_spend if historical_spend > 0 else np.nan,
                "Historical MROI": _mroi_for_activity(historical_activity, n_hcp, n_time, coef, sat_alpha, corrf_val, lam, int(horizon), unit_cost, saturation_method=sat_method) if is_paid_channel and not any(pd.isna(v) for v in [n_hcp, n_time, lam, horizon, sat_alpha, corrf_val]) else np.nan,
                "Scenario Spend": _format_whole_number(scenario_spend),
                "Scenario Sales": _format_whole_number(scenario_sales),
                "Scenario ROI": scenario_sales / scenario_spend if scenario_spend > 0 else np.nan,
                "Scenario MROI": _mroi_for_activity(scenario_activity, n_hcp, n_time, coef, sat_alpha, corrf_val, lam, int(horizon), unit_cost, saturation_method=sat_method) if is_paid_channel and not any(pd.isna(v) for v in [n_hcp, n_time, lam, horizon, sat_alpha, corrf_val]) else np.nan,
                "Abs Impact": scenario_sales - historical_sales,
                "Impact %": ((scenario_sales - historical_sales) / historical_sales * 100.0) if historical_sales != 0 else np.nan,
                "Scenario Id": scenario_id,
                "Model ID": model_number,
            }
        )

    return pd.DataFrame(rows)


def _build_hcp_week_impact_core(
    feature_df: pd.DataFrame,
    lt_coefficients: pd.DataFrame,
    channel_cols: list[str],
    models_meta: pd.DataFrame,
    optimization_config: dict | None,
    optimized_budget: pd.DataFrame | None,
) -> pd.DataFrame:
    if feature_df is None or feature_df.empty or lt_coefficients is None or lt_coefficients.empty:
        return pd.DataFrame()

    config = optimization_config or {}
    scenario_id = int(((config.get("scenario", {}) or {}).get("scenario_id", 1)))

    selected_model_number = None
    if optimized_budget is not None and not optimized_budget.empty and "model_number" in optimized_budget.columns:
        model_series = pd.to_numeric(optimized_budget["model_number"], errors="coerce").dropna()
        if not model_series.empty:
            selected_model_number = int(model_series.iloc[0])

    if selected_model_number is None:
        selected_model_number = _select_impact_model_number(
            lt_coefficients=lt_coefficients,
            models_meta=models_meta,
            optimization_config=config,
        )

    if "model_number" in lt_coefficients.columns:
        model_number_series = pd.to_numeric(lt_coefficients["model_number"], errors="coerce")
        selected_lt_coefficients = lt_coefficients.loc[
            model_number_series.astype("Int64") == selected_model_number
        ].copy()
    else:
        selected_lt_coefficients = lt_coefficients.copy()

    if "updated_coef" not in selected_lt_coefficients.columns:
        selected_lt_coefficients["updated_coef"] = selected_lt_coefficients.get("coefficient", 0.0)

    id_cols = [
        col for col in ["week", "Week", "month", "Month", "date", "Date", "hcp", "HCP", "hcp_id", "HCP_ID"]
        if col in feature_df.columns
    ]

    out_frames: list[pd.DataFrame] = []
    channel_set = set(channel_cols or [])

    for coef_row in selected_lt_coefficients.itertuples(index=False):
        parsed = _parse_feature_term(getattr(coef_row, "feature", ""))
        channel = parsed["channel"]
        feature_name = parsed["base_feature"]
        seg_var = parsed["segment_var"]
        seg_level = parsed["segment_level"]

        if channel not in channel_set or feature_name not in feature_df.columns:
            continue

        coef = float(getattr(coef_row, "updated_coef", np.nan))
        if not np.isfinite(coef):
            continue

        if seg_var != "__overall__" and seg_var in feature_df.columns:
            scope_mask = feature_df[seg_var].astype(str) == str(seg_level)
        else:
            scope_mask = pd.Series(True, index=feature_df.index)
            seg_var = "__overall__"
            seg_level = "__overall__"

        scoped = feature_df.loc[scope_mask, id_cols + [feature_name]].copy()
        if scoped.empty:
            continue

        scoped = scoped.reset_index().rename(columns={"index": "row_index"})
        scoped["transformed_adstock_value"] = pd.to_numeric(scoped[feature_name], errors="coerce")
        scoped = scoped.dropna(subset=["transformed_adstock_value"])
        if scoped.empty:
            continue

        scoped["channel"] = channel
        scoped["feature"] = feature_name
        scoped["segment_var"] = seg_var
        scoped["segment_level"] = seg_level
        scoped["model_coefficient"] = coef
        scoped["impacted_sales"] = scoped["transformed_adstock_value"] * coef
        scoped["scenario_id"] = scenario_id
        scoped["model_id"] = int(selected_model_number)

        keep_cols = [
            "row_index", *id_cols,
            "channel", "feature", "segment_var", "segment_level",
            "transformed_adstock_value", "model_coefficient", "impacted_sales",
            "scenario_id", "model_id",
        ]
        out_frames.append(scoped[keep_cols])

    return pd.concat(out_frames, ignore_index=True) if out_frames else pd.DataFrame()


def calculate_impact_after_modeling(
    feature_df: pd.DataFrame,
    lt_coefficients: pd.DataFrame,
    corrf_dict: dict,
    channel_response_meta: dict,
    promo_cost_assumptions: dict,
    saturation_alpha: dict,
    saturation_method: dict,
    channel_cols: list[str],
    models_meta: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    run_selected_model_number = _select_run_model_number(
        lt_coefficients=lt_coefficients,
        models_meta=models_meta,
    )
    baseline_budget = _build_baseline_budget_for_modeling(
        feature_df=feature_df,
        channel_cols=channel_cols,
        promo_cost_assumptions=promo_cost_assumptions,
        lt_coefficients=lt_coefficients,
        models_meta=models_meta,
        optimization_config=None,
        selected_model_number=run_selected_model_number,
    )
    impact_summary = _build_impact_summary_core(
        feature_df=feature_df,
        lt_coefficients=lt_coefficients,
        corrf_dict=corrf_dict,
        channel_response_meta=channel_response_meta,
        promo_cost_assumptions=promo_cost_assumptions,
        saturation_alpha=saturation_alpha,
        saturation_method=saturation_method,
        channel_cols=channel_cols,
        optimization_config=None,
        optimized_budget=baseline_budget,
    )
    hcp_week_impact = _build_hcp_week_impact_core(
        feature_df=feature_df,
        lt_coefficients=lt_coefficients,
        channel_cols=channel_cols,
        models_meta=models_meta,
        optimization_config=None,
        optimized_budget=baseline_budget,
    )
    return impact_summary, hcp_week_impact


def calculate_impact_after_optimization(
    feature_df: pd.DataFrame,
    lt_coefficients: pd.DataFrame,
    corrf_dict: dict,
    channel_response_meta: dict,
    promo_cost_assumptions: dict,
    saturation_alpha: dict,
    saturation_method: dict,
    channel_cols: list[str],
    models_meta: pd.DataFrame,
    optimization_config: dict | None,
    optimized_budget: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    impact_summary = _build_impact_summary_core(
        feature_df=feature_df,
        lt_coefficients=lt_coefficients,
        corrf_dict=corrf_dict,
        channel_response_meta=channel_response_meta,
        promo_cost_assumptions=promo_cost_assumptions,
        saturation_alpha=saturation_alpha,
        saturation_method=saturation_method,
        channel_cols=channel_cols,
        optimization_config=optimization_config,
        optimized_budget=optimized_budget,
    )
    hcp_week_impact = _build_hcp_week_impact_core(
        feature_df=feature_df,
        lt_coefficients=lt_coefficients,
        channel_cols=channel_cols,
        models_meta=models_meta,
        optimization_config=optimization_config,
        optimized_budget=optimized_budget,
    )
    return impact_summary, hcp_week_impact
