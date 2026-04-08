import numpy as np
import pandas as pd
import warnings
import ast
import re
import json
from scipy.optimize import minimize
from mmx_tool.pipelines.modeling.node import (
    effective_avg_activity_post_adstock,
    get_revenue,
    saturation_derivative,
)


def _format_whole_number(value):
    if value is None or pd.isna(value):
        return np.nan
    return f"{int(round(float(value))):,}"


def _mroi_for_activity(
    act,
    n_hcp,
    n_time,
    coef,
    sat_alpha,
    corrf,
    lam,
    horizon,
    unit_cost,
    saturation_method: str = "log",
):
    if unit_cost is None or pd.isna(unit_cost) or float(unit_cost) <= 0:
        return np.nan

    avg_act_post = effective_avg_activity_post_adstock(
        act=act,
        n_hcp=n_hcp,
        n_time=n_time,
        lam=lam,
        horizon=horizon,
    )

    lam_val = float(lam)
    horizon_int = int(horizon)
    if horizon_int == 0:
        adstock_multiplier = 1.0
    elif np.isclose(lam_val, 1.0):
        adstock_multiplier = float(horizon_int)
    else:
        adstock_multiplier = (1 - np.power(lam_val, horizon_int)) / (1 - lam_val)

    marginal_revenue = (
        saturation_derivative(
            avg_act_post,
            alpha=float(sat_alpha),
            method=saturation_method,
        )
        * adstock_multiplier
        * float(coef)
        * float(corrf)
    )
    return float(marginal_revenue) / float(unit_cost)


def _normalize_list(values) -> list[str]:
    if values is None:
        return []
    if isinstance(values, str):
        values = [values]
    out = []
    for value in values:
        if value is None:
            continue
        value_str = str(value).strip()
        if value_str:
            out.append(value_str)
    return list(dict.fromkeys(out))


def _parse_serialized_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return _normalize_list(value)

    text = str(value).strip()
    if not text or text.lower() == "nan":
        return []

    if "|" in text:
        return _normalize_list(text.split("|"))
    if "," in text:
        return _normalize_list(text.split(","))

    if text.startswith("[") and text.endswith("]"):
        try:
            parsed = ast.literal_eval(text)
            if isinstance(parsed, list):
                return _normalize_list(parsed)
        except (ValueError, SyntaxError):
            pass

    return [text]


def _coerce_model_key(model_number: int, value):
    if not isinstance(value, dict):
        return None
    if model_number in value:
        return model_number
    model_str = str(model_number)
    if model_str in value:
        return model_str
    return None


def _requested_seg_vars(optimization_config: dict | None) -> list[str]:
    cfg = optimization_config or {}
    model_sel_cfg = cfg.get("model_selection", {}) or {}
    seg_context_cfg = cfg.get("segment_context", {}) or {}

    requested = []
    requested.extend(_normalize_list(model_sel_cfg.get("seg_vars")))
    requested.extend(_normalize_list(model_sel_cfg.get("segment_vars")))

    if isinstance(seg_context_cfg, dict):
        explicit_seg_var = seg_context_cfg.get("seg_var")
        if explicit_seg_var is not None and str(explicit_seg_var).strip() != "":
            requested.append(str(explicit_seg_var))
        for seg_var, seg_value in seg_context_cfg.items():
            if seg_var in {"seg_var", "levels"}:
                continue
            if seg_value is not None and str(seg_value).strip() != "":
                requested.append(str(seg_var))

    return list(dict.fromkeys(requested))


def _requested_segment_channels(optimization_config: dict | None) -> list[str]:
    cfg = optimization_config or {}
    model_sel_cfg = cfg.get("model_selection", {}) or {}
    channel_bounds_cfg = cfg.get("channel_bounds", {}) or {}
    per_segment_cfg = channel_bounds_cfg.get("per_segment", {}) or {}

    requested = []
    requested.extend(_normalize_list(model_sel_cfg.get("interacted_channels")))
    requested.extend(_normalize_list(model_sel_cfg.get("channels")))
    requested.extend(_normalize_list(list(per_segment_cfg.keys())))
    return list(dict.fromkeys(requested))


def _term_to_channel(term: str) -> str:
    term = str(term).strip()
    for suffix in ["_sat", "_adstock"]:
        if term.endswith(suffix):
            return term[: -len(suffix)]
    return term


_INTERACTION_TERM_PATTERNS = (
    re.compile(r"^(?P<base>[^:]+):(?P<segvar>[^\[]+)\[(?P<seglevel>.+)\]$"),
    re.compile(r"^(?P<segvar>[^\[]+)\[(?P<seglevel>.+)\]:(?P<base>[^:]+)$"),
)


def _parse_feature_term(feature: str) -> dict:
    feature_str = str(feature).strip()
    match = next(
        (pattern.match(feature_str) for pattern in _INTERACTION_TERM_PATTERNS if pattern.match(feature_str)),
        None,
    )
    if match:
        base_feature = match.group("base").strip()
        seg_var = match.group("segvar").strip().replace("T.", "")
        seg_level = match.group("seglevel").strip().replace("T.", "")
        is_interaction = True
    else:
        base_feature = feature_str
        seg_var = "__overall__"
        seg_level = "__overall__"
        is_interaction = False

    return {
        "feature": feature_str,
        "base_feature": base_feature,
        "channel": _term_to_channel(base_feature),
        "segment_var": seg_var,
        "segment_level": seg_level,
        "is_interaction": is_interaction,
    }


def _parse_segment_context(value) -> dict:
    if isinstance(value, dict):
        return value
    if value is None:
        return {}
    text = str(value).strip()
    if not text:
        return {}
    try:
        parsed = ast.literal_eval(text)
        if isinstance(parsed, dict):
            return parsed
    except (ValueError, SyntaxError):
        pass
    return {}


def _selected_segment_level(optimization_config: dict | None, segment_variable: str) -> str | None:
    cfg = optimization_config or {}
    direct_candidates = [
        cfg.get("segment_level"),
        cfg.get("segment_value"),
        cfg.get("level"),
    ]
    for candidate in direct_candidates:
        if candidate is not None and str(candidate).strip() != "":
            return str(candidate).strip()

    seg_context_cfg = cfg.get("segment_context", {}) or {}
    if isinstance(seg_context_cfg, dict):
        explicit_levels = seg_context_cfg.get("levels")
        if isinstance(explicit_levels, dict):
            candidate = explicit_levels.get(segment_variable)
            if candidate is not None and str(candidate).strip() != "":
                return str(candidate).strip()

        candidate = seg_context_cfg.get(segment_variable)
        if candidate is not None and str(candidate).strip() != "":
            return str(candidate).strip()

    return None


def select_model(
    models_meta: pd.DataFrame | None,
    optimization_config: dict | None,
    available_models: list[int],
) -> int:
    available = sorted({int(m) for m in available_models})
    if not available:
        raise ValueError("No available models found for optimization.")

    cfg = optimization_config or {}
    selected_segment_var = cfg.get("segment_variable")
    if selected_segment_var is None or str(selected_segment_var).strip() == "":
        raise ValueError(
            "Missing optimization_config.segment_variable. "
            "Provide the segment variable used to select the single optimization model."
        )
    selected_segment_var = str(selected_segment_var).strip()
    selected_segment_level = _selected_segment_level(cfg, selected_segment_var)

    if models_meta is None or models_meta.empty or "model_number" not in models_meta.columns:
        raise ValueError(
            "Model metadata is unavailable; cannot select model by segment_variable."
        )

    meta = models_meta.copy()
    meta["model_number"] = pd.to_numeric(meta["model_number"], errors="coerce")
    meta = meta.dropna(subset=["model_number"])
    meta["model_number"] = meta["model_number"].astype(int)
    meta = meta[meta["model_number"].isin(available)]
    if meta.empty:
        raise ValueError(
            "No overlapping models between metadata and available models."
        )

    if "segment_var_used" not in meta.columns:
        if "seg_vars_used" in meta.columns:
            meta["segment_var_used"] = meta["seg_vars_used"].apply(
                lambda v: (_parse_serialized_list(v)[0] if _parse_serialized_list(v) else None)
            )
        else:
            raise ValueError(
                "Model metadata missing both 'segment_var_used' and 'seg_vars_used'. "
                "Cannot select model by segment_variable."
            )

    matches = meta.loc[
        meta["segment_var_used"].astype(str) == selected_segment_var
    ].copy()
    if matches.empty:
        segment_var_series = meta.get("segment_var_used", pd.Series(index=meta.index, dtype=object))
        segment_var_normalized = (
            segment_var_series.astype(str).str.strip().str.lower()
        )
        non_segmented_mask = (
            segment_var_series.isna()
            | segment_var_normalized.isin({"", "none", "nan"})
        )
        if "segmentation_applied" in meta.columns:
            segmentation_applied = (
                meta["segmentation_applied"]
                .fillna(False)
                .astype(str)
                .str.strip()
                .str.lower()
                .isin({"true", "1", "yes"})
            )
            non_segmented_mask = non_segmented_mask | (~segmentation_applied)

        non_segmented_models = meta.loc[non_segmented_mask, "model_number"].dropna().astype(int).unique().tolist()
        if len(non_segmented_models) == 1 and len(available) == 1:
            return int(non_segmented_models[0])

        raise ValueError(
            f"No model found for segment_variable='{selected_segment_var}'."
        )

    if matches["model_number"].nunique() > 1 and "segment" in matches.columns:
        matches["segment"] = matches["segment"].astype(str)
        if selected_segment_level is None:
            available_segments = sorted(
                matches["segment"].dropna().astype(str).unique().tolist()
            )
            raise ValueError(
                f"Multiple models found for segment_variable='{selected_segment_var}': "
                f"{sorted(matches['model_number'].unique().tolist())}. "
                "Provide optimization_config.segment_level to choose one of "
                f"{available_segments}."
            )

        scoped_matches = matches.loc[
            matches["segment"].astype(str) == str(selected_segment_level)
        ].copy()
        if scoped_matches.empty:
            available_segments = sorted(
                matches["segment"].dropna().astype(str).unique().tolist()
            )
            raise ValueError(
                f"No model found for segment_variable='{selected_segment_var}' "
                f"and segment_level='{selected_segment_level}'. Available segment levels: "
                f"{available_segments}."
            )
        matches = scoped_matches

    if matches["model_number"].nunique() > 1:
        raise ValueError(
            f"Multiple models found for segment_variable='{selected_segment_var}': "
            f"{sorted(matches['model_number'].unique().tolist())}. "
            "Expected exactly one."
        )

    return int(matches.iloc[0]["model_number"])


def _resolve_corrf_for_model(corrf_dict: dict, selected_model_number: int) -> dict:
    if not isinstance(corrf_dict, dict):
        return {}

    key = _coerce_model_key(selected_model_number, corrf_dict)
    if key is not None and isinstance(corrf_dict.get(key), dict):
        return corrf_dict[key]

    # Backward-compatible shape: flat channel -> corrf mapping.
    if corrf_dict and all(not isinstance(v, dict) for v in corrf_dict.values()):
        return corrf_dict

    if corrf_dict:
        first_key = next(iter(corrf_dict))
        first_val = corrf_dict[first_key]
        if isinstance(first_val, dict):
            raise ValueError(
                f"Missing corrf for selected model_number={selected_model_number}. "
                "Response curves must be generated for the exact selected model."
            )

    return {}


def _resolve_response_meta_for_model(
    channel_response_meta: dict, selected_model_number: int
) -> dict:
    if not isinstance(channel_response_meta, dict):
        return {}

    by_model = channel_response_meta.get("by_model")
    if isinstance(by_model, dict):
        key = _coerce_model_key(selected_model_number, by_model)
        if key is not None and isinstance(by_model.get(key), dict):
            return by_model[key]
        if by_model:
            raise ValueError(
                f"Missing channel_response_meta for selected model_number={selected_model_number}. "
                "Response metadata must be available for the exact selected model."
            )
        return {}

    return channel_response_meta

def _resolve_channel_bounds(
    usable_channels: list[str],
    current_channel_totals: np.ndarray,
    total_budget_spend: float,
    optimization_config: dict | None,
    cost_per_activity: dict[str, float] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Build channel-wise lower/upper bounds from config."""
    config = optimization_config or {}
    channel_bounds_cfg = config.get("channel_bounds", {}) or {}
    default_bounds_cfg = channel_bounds_cfg.get("default", {}) or {}
    per_channel_bounds_cfg = (
        channel_bounds_cfg.get("overall", {})
        or channel_bounds_cfg.get("per_channel", {})
        or {}
    )

    lower_bounds = []
    upper_bounds = []

    for channel, current_total in zip(usable_channels, current_channel_totals):
        # Merge defaults with any channel-specific overrides.
        channel_cfg = {
            **default_bounds_cfg,
            **(per_channel_bounds_cfg.get(channel, {}) or {}),
        }
        unit_cost = None if cost_per_activity is None else cost_per_activity.get(channel)

        min_budget = channel_cfg.get("min_budget")
        max_budget = channel_cfg.get("max_budget")
        min_multiplier = channel_cfg.get("min_multiplier")
        max_multiplier = channel_cfg.get("max_multiplier")

        # Validate user-entered per-channel spend bounds before unit conversion.
        if min_budget is not None and max_budget is not None and float(min_budget) >= float(max_budget):
            raise ValueError(
                f"Invalid optimization bounds for '{channel}': "
                "min_budget must be strictly less than max_budget."
            )
        if (
            min_multiplier is not None
            and max_multiplier is not None
            and float(min_multiplier) >= float(max_multiplier)
        ):
            raise ValueError(
                f"Invalid optimization bounds for '{channel}': "
                "min_multiplier must be strictly less than max_multiplier."
            )

        # `x` is optimized in activity units; convert absolute spend bounds to activity.
        if min_budget is not None and unit_cost not in (None, 0):
            min_budget = float(min_budget) / float(unit_cost)
        if max_budget is not None and unit_cost not in (None, 0):
            max_budget = float(max_budget) / float(unit_cost)

        if min_budget is None:
            min_budget = (
                0.0 if min_multiplier is None else float(min_multiplier) * current_total
            )

        if max_budget is None:
            if max_multiplier is None and (unit_cost is None or float(unit_cost) <= 0):
                raise ValueError(
                    f"Invalid cost_per_activity for '{channel}': unit_cost must be > 0 "
                    "when deriving default max activity from total_budget_spend."
                )
            max_budget = (
                (float(total_budget_spend) / float(unit_cost))
                if max_multiplier is None
                else float(max_multiplier) * current_total
            )

        min_budget = max(0.0, float(min_budget))
        max_budget = float(max_budget)

        if max_budget <= min_budget:
            raise ValueError(
                f"Invalid optimization bounds for '{channel}': "
                "resolved min bound must be strictly less than resolved max bound."
            )

        lower_bounds.append(min_budget)
        upper_bounds.append(max_budget)

    return np.array(lower_bounds, dtype=float), np.array(upper_bounds, dtype=float)




def _validate_mutually_exclusive_bounds(config: dict, units: list[dict]) -> None:
    channel_bounds_cfg = config.get("channel_bounds", {}) or {}
    overall_cfg = (
        channel_bounds_cfg.get("overall", {})
        or channel_bounds_cfg.get("per_channel", {})
        or {}
    )
    per_segment_cfg = channel_bounds_cfg.get("per_segment", {}) or {}

    has_segments = any(u.get("segment_var") != "__overall__" for u in units)

    def _validate_cfg(scope_label: str, cfg: dict) -> None:
        has_budget = any(cfg.get(k) is not None for k in ["min_budget", "max_budget"])
        has_multiplier = any(cfg.get(k) is not None for k in ["min_multiplier", "max_multiplier"])
        if has_budget and has_multiplier:
            raise ValueError(
                f"Conflicting budget constraints for '{scope_label}': use either budget bounds "
                "(min_budget/max_budget) or multiplier bounds (min_multiplier/max_multiplier), not both."
            )

    if not has_segments and per_segment_cfg:
        raise ValueError(
            "Conflicting budget constraints: per_segment bounds are provided, but the selected "
            "model does not use segment interactions. Use only channel-level bounds in channel_bounds.overall."
        )

    if not has_segments:
        for channel, cfg in overall_cfg.items():
            _validate_cfg(channel, cfg or {})
        return

    for channel, seg_map in per_segment_cfg.items():
        for seg_level, cfg in (seg_map or {}).items():
            _validate_cfg(f"{channel}/{seg_level}", cfg or {})


def _validate_channel_bound_feasibility(
    channel_order: list[str],
    indices_by_channel: dict[str, list[int]],
    lower_bounds: np.ndarray,
    upper_bounds: np.ndarray,
    lower_channel_bounds: np.ndarray,
    upper_channel_bounds: np.ndarray,
    tolerance: float = 1e-9,
) -> None:
    """Ensure unit-level feasible ranges intersect with each channel aggregate range."""

    def _fmt(value: float) -> str:
        return f"{float(value):.6g}"

    for idx, channel in enumerate(channel_order):
        index_array = np.asarray(indices_by_channel.get(channel, []), dtype=int)
        if index_array.size == 0:
            continue

        implied_min = float(np.sum(lower_bounds[index_array]))
        implied_max = float(np.sum(upper_bounds[index_array]))
        channel_min = float(lower_channel_bounds[idx])
        channel_max = float(upper_channel_bounds[idx])

        if implied_min > channel_max + tolerance:
            raise ValueError(
                "Optimization constraints are infeasible for channel "
                f"'{channel}': the sum of segment-level minimum bounds "
                f"({_fmt(implied_min)}) exceeds the overall channel maximum "
                f"({_fmt(channel_max)})."
            )

        if implied_max < channel_min - tolerance:
            raise ValueError(
                "Optimization constraints are infeasible for channel "
                f"'{channel}': the sum of segment-level maximum bounds "
                f"({_fmt(implied_max)}) is below the overall channel minimum "
                f"({_fmt(channel_min)})."
            )


def _rebalance_to_target(
    x: np.ndarray,
    lower_bounds: np.ndarray,
    upper_bounds: np.ndarray,
    target_total: float,
    tolerance: float,
    weights: np.ndarray | None = None,
    max_iter: int = 50,
) -> np.ndarray:
    """Clip to bounds and redistribute to hit the target (plain or weighted sum)."""
    x = np.clip(np.asarray(x, dtype=float), lower_bounds, upper_bounds)
    weights = (
        np.ones_like(x, dtype=float)
        if weights is None
        else np.asarray(weights, dtype=float)
    )

    for _ in range(max_iter):
        gap = float(target_total - np.dot(x, weights))
        if abs(gap) <= tolerance:
            return x

        if gap > 0:
            # Add budget only where there is headroom to the upper bound.
            capacity_activity = upper_bounds - x
            direction = 1.0
        else:
            # Remove budget only where values are above the lower bound.
            capacity_activity = x - lower_bounds
            direction = -1.0

        capacity = capacity_activity * weights
        movable = capacity > tolerance
        if not np.any(movable):
            break

        movable_capacity = capacity[movable]
        shift = min(abs(gap), float(movable_capacity.sum()))
        spend_shift = shift * (movable_capacity / movable_capacity.sum())
        x[movable] = x[movable] + direction * (spend_shift / weights[movable])
        x = np.clip(x, lower_bounds, upper_bounds)

    return x


def _build_cobyla_constraints(
    lower_bounds: np.ndarray,
    upper_bounds: np.ndarray,
    target_total: float,
    budget_tolerance: float,
    enforce_total_budget: bool = True,
    total_weights: np.ndarray | None = None,
) -> list[dict]:
    """COBYLA supports inequality constraints only, so equality is split in two."""
    constraints: list[dict] = []
    total_weights = (
        None if total_weights is None else np.asarray(total_weights, dtype=float)
    )

    for idx, (lower, upper) in enumerate(zip(lower_bounds, upper_bounds)):
        # COBYLA has no native `bounds`, so express per-channel limits as inequalities.
        constraints.append(
            {
                "type": "ineq",
                "fun": lambda x, idx=idx, lower=lower: float(x[idx] - lower),
            }
        )
        constraints.append(
            {
                "type": "ineq",
                "fun": lambda x, idx=idx, upper=upper: float(upper - x[idx]),
            }
        )

    if enforce_total_budget:
        # Approximate equality on total budget using two inequalities with tolerance.
        constraints.append(
            {
                "type": "ineq",
                "fun": (
                    lambda x, target_total=target_total, budget_tolerance=budget_tolerance, total_weights=total_weights: float(
                        (target_total + budget_tolerance)
                        - (np.dot(x, total_weights) if total_weights is not None else np.sum(x))
                    )
                ),
            }
        )
        constraints.append(
            {
                "type": "ineq",
                "fun": (
                    lambda x, target_total=target_total, budget_tolerance=budget_tolerance, total_weights=total_weights: float(
                        (np.dot(x, total_weights) if total_weights is not None else np.sum(x))
                        - (target_total - budget_tolerance)
                    )
                ),
            }
        )

    return constraints


def _prepare_solver(
    method: str,
    lower_bounds: np.ndarray,
    upper_bounds: np.ndarray,
    enforce_total_budget: bool,
    total_budget_spend: float,
    budget_tolerance: float,
    unit_costs: np.ndarray,
    enforcement_mode: str,
    solver_cfg: dict | None = None,
) -> tuple[list[dict], list[tuple[float, float]] | None, dict]:
    """Build solver-specific constraints, bounds, and options."""
    solver_cfg = solver_cfg or {}
    method = str(method).upper()
    enforcement_mode = str(enforcement_mode).lower()

    if method not in {"COBYLA", "SLSQP"}:
        raise ValueError(
            "Unsupported optimization_config.solver.method. "
            "Supported values are 'COBYLA' and 'SLSQP'."
        )
    if enforcement_mode not in {"band", "eq"}:
        raise ValueError(
            "Unsupported optimization_config.budget.enforcement_mode. "
            "Supported values are 'band' and 'eq'."
        )

    if method == "COBYLA":
        # COBYLA only supports inequalities; `eq` falls back to band behavior.
        constraints = _build_cobyla_constraints(
            lower_bounds=lower_bounds,
            upper_bounds=upper_bounds,
            target_total=total_budget_spend,
            budget_tolerance=budget_tolerance,
            enforce_total_budget=enforce_total_budget,
            total_weights=unit_costs,
        )
        options = {
            "maxiter": int(solver_cfg.get("maxiter", 1000)),
            "disp": bool(solver_cfg.get("disp", False)),
        }
        if solver_cfg.get("rhobeg") is not None:
            options["rhobeg"] = float(solver_cfg["rhobeg"])
        if solver_cfg.get("catol") is not None:
            options["catol"] = float(solver_cfg["catol"])
        return constraints, None, options

    constraints: list[dict] = []
    if enforce_total_budget:
        if enforcement_mode == "eq":
            constraints.append(
                {
                    "type": "eq",
                    "fun": (
                        lambda x, target_total=total_budget_spend, total_weights=unit_costs: float(
                            np.dot(x, total_weights) - target_total
                        )
                    ),
                }
            )
        else:
            constraints.append(
                {
                    "type": "ineq",
                    "fun": (
                        lambda x, target_total=total_budget_spend, budget_tolerance=budget_tolerance, total_weights=unit_costs: float(
                            (target_total + budget_tolerance) - np.dot(x, total_weights)
                        )
                    ),
                }
            )
            constraints.append(
                {
                    "type": "ineq",
                    "fun": (
                        lambda x, target_total=total_budget_spend, budget_tolerance=budget_tolerance, total_weights=unit_costs: float(
                            np.dot(x, total_weights) - (target_total - budget_tolerance)
                        )
                    ),
                }
            )

    options = {
        "maxiter": int(solver_cfg.get("maxiter", 1000)),
        "disp": bool(solver_cfg.get("disp", False)),
    }
    if solver_cfg.get("ftol") is not None:
        options["ftol"] = float(solver_cfg["ftol"])

    bounds = [(float(lower), float(upper)) for lower, upper in zip(lower_bounds, upper_bounds)]
    return constraints, bounds, options


def _resolve_unit_bounds(
    unit: dict,
    total_budget_spend: float,
    channel_bounds_cfg: dict,
) -> tuple[float, float]:
    default_cfg = channel_bounds_cfg.get("default", {}) or {}
    overall_cfg = (
        channel_bounds_cfg.get("overall", {})
        or channel_bounds_cfg.get("per_channel", {})
        or {}
    )
    per_segment_cfg = channel_bounds_cfg.get("per_segment", {}) or {}

    channel = unit["channel"]
    segment_level = unit["segment_level"]
    current_total = float(unit["current_activity"])
    unit_cost = float(unit["unit_cost"])

    bound_cfg = {**default_cfg, **(overall_cfg.get(channel, {}) or {})}
    if segment_level != "__overall__":
        bound_cfg = {
            **bound_cfg,
            **(
                (per_segment_cfg.get(channel, {}) or {}).get(segment_level, {}) or {}
            ),
        }

    min_budget = bound_cfg.get("min_budget")
    max_budget = bound_cfg.get("max_budget")
    min_multiplier = bound_cfg.get("min_multiplier")
    max_multiplier = bound_cfg.get("max_multiplier")

    if min_budget is not None and max_budget is not None and float(min_budget) >= float(max_budget):
        raise ValueError(
            f"Invalid optimization bounds for '{channel}/{segment_level}': "
            "min_budget must be strictly less than max_budget."
        )
    if (
        min_multiplier is not None
        and max_multiplier is not None
        and float(min_multiplier) >= float(max_multiplier)
    ):
        raise ValueError(
            f"Invalid optimization bounds for '{channel}/{segment_level}': "
            "min_multiplier must be strictly less than max_multiplier."
        )

    if min_budget is not None:
        min_activity = float(min_budget) / unit_cost
    elif min_multiplier is not None:
        min_activity = float(min_multiplier) * current_total
    else:
        min_activity = 0.0

    if max_budget is not None:
        max_activity = float(max_budget) / unit_cost
    elif max_multiplier is not None:
        max_activity = float(max_multiplier) * current_total
    else:
        max_activity = float(total_budget_spend) / unit_cost

    min_activity = max(0.0, float(min_activity))
    max_activity = float(max_activity)

    if max_activity <= min_activity:
        # Keep feasible interval when current activity is effectively zero.
        max_activity = min_activity + 1e-6

    return min_activity, max_activity


def _build_channel_aggregate_constraints(
    channel_order: list[str],
    indices_by_channel: dict[str, list[int]],
    lower_channel_bounds: np.ndarray,
    upper_channel_bounds: np.ndarray,
) -> list[dict]:
    constraints: list[dict] = []
    for idx, channel in enumerate(channel_order):
        index_array = np.asarray(indices_by_channel.get(channel, []), dtype=int)
        if index_array.size == 0:
            continue
        lower = float(lower_channel_bounds[idx])
        upper = float(upper_channel_bounds[idx])

        constraints.append(
            {
                "type": "ineq",
                "fun": (
                    lambda x, index_array=index_array, lower=lower: float(
                        np.sum(np.asarray(x, dtype=float)[index_array]) - lower
                    )
                ),
            }
        )
        constraints.append(
            {
                "type": "ineq",
                "fun": (
                    lambda x, index_array=index_array, upper=upper: float(
                        upper - np.sum(np.asarray(x, dtype=float)[index_array])
                    )
                ),
            }
        )
    return constraints


def optimize_budget_core(
    feature_df: pd.DataFrame,
    lt_coefficients: pd.DataFrame,
    corrf_dict: dict,
    channel_response_meta: dict,
    cost_per_activity: dict,
    saturation_alpha: dict,
    saturation_method: dict,
    channel_cols: list[str],
    models_meta: pd.DataFrame,
    optimization_config: dict | None = None,
):
    config = optimization_config or {}
    model_number_series = None
    if "model_number" in lt_coefficients.columns:
        model_number_series = pd.to_numeric(
            lt_coefficients["model_number"], errors="coerce"
        )
        meta_cols = [
            col
            for col in [
                "model_number",
                "formula",
                "segment",
                "segment_var_used",
                "segmentation_applied",
                "seg_vars_used",
                "interacted_channels",
                "segment_context",
                "status",
            ]
            if col in lt_coefficients.columns
        ]
        if meta_cols:
            models_meta = lt_coefficients[meta_cols].drop_duplicates(subset=["model_number"])
        available_models = model_number_series.dropna().astype(int).unique().tolist()
        if not available_models:
            available_models = [0]
    else:
        available_models = [0]

    selected_model_number = select_model(
        models_meta=models_meta,
        optimization_config=config,
        available_models=available_models,
    )

    if "model_number" in lt_coefficients.columns:
        selected_lt_coefficients = lt_coefficients.loc[
            model_number_series.astype("Int64") == selected_model_number
        ].copy()
        if selected_lt_coefficients.empty:
            raise ValueError(
                f"Selected model_number={selected_model_number} not present in lt_coefficients."
            )
    else:
        selected_lt_coefficients = lt_coefficients.copy()

    if "updated_coef" not in selected_lt_coefficients.columns:
        selected_lt_coefficients["updated_coef"] = selected_lt_coefficients.get(
            "coefficient", 0.0
        )

    corrf_dict = _resolve_corrf_for_model(corrf_dict or {}, selected_model_number)
    channel_response_meta = _resolve_response_meta_for_model(
        channel_response_meta or {}, selected_model_number
    )
    n_time = channel_response_meta.get("n_time")
    n_hcp_by_channel = channel_response_meta.get("n_hcp_by_channel", {}) or {}
    adstock_decay_by_channel = (
        channel_response_meta.get("adstock_decay_by_channel", {}) or {}
    )
    adstock_horizon_by_channel = (
        channel_response_meta.get("adstock_horizon_by_channel", {}) or {}
    )
    cost_per_activity = cost_per_activity or {}
    saturation_alpha = saturation_alpha or {}

    if not adstock_decay_by_channel or not adstock_horizon_by_channel:
        raise ValueError(
            "Missing channel_response_meta adstock fields. "
            "Expected 'adstock_decay_by_channel' and 'adstock_horizon_by_channel'."
        )

    by_feature_meta = {}
    for row in channel_response_meta.get("by_feature", []) or []:
        feature = str(row.get("feature", "")).strip()
        if feature:
            by_feature_meta[feature] = row

    units: list[dict] = []
    channel_set = set(channel_cols)
    for row in selected_lt_coefficients.itertuples(index=False):
        parsed = _parse_feature_term(getattr(row, "feature", ""))
        channel = parsed["channel"]
        if channel not in channel_set:
            continue
        if channel not in feature_df.columns:
            warnings.warn(
                f"Skipping channel '{channel}' in optimization: missing in feature data.",
                stacklevel=2,
            )
            continue

        feature_name = parsed["feature"]
        feature_meta = by_feature_meta.get(feature_name, {})
        seg_var = parsed["segment_var"]
        seg_level = parsed["segment_level"]

        if seg_var != "__overall__":
            if seg_var not in feature_df.columns:
                warnings.warn(
                    f"Skipping feature '{feature_name}' in optimization: segment column '{seg_var}' missing.",
                    stacklevel=2,
                )
                continue
            scope_mask = feature_df[seg_var].astype(str) == str(seg_level)
        else:
            scope_mask = pd.Series(True, index=feature_df.index)

        scoped_df = feature_df.loc[scope_mask]
        current_activity = float(scoped_df[channel].sum())

        lt_val = float(getattr(row, "updated_coef"))
        corrf_val = feature_meta.get("corrf", corrf_dict.get(channel))
        sat_alpha = saturation_alpha.get(channel)
        unit_cost = cost_per_activity.get(channel)
        n_hcp = feature_meta.get("n_hcp", n_hcp_by_channel.get(channel))
        if n_hcp in (None, 0):
            n_hcp = float(scoped_df.loc[scoped_df[channel] > 0].shape[0])
        lam = adstock_decay_by_channel.get(channel)
        horizon = adstock_horizon_by_channel.get(channel)

        if (
            corrf_val is None
            or sat_alpha is None
            or unit_cost is None
            or n_hcp is None
            or n_time is None
            or lam is None
            or horizon is None
        ):
            continue

        try:
            unit = {
                "feature": feature_name,
                "channel": channel,
                "segment_var": seg_var,
                "segment_level": seg_level,
                "current_activity": float(current_activity),
                "lt_coef": float(lt_val),
                "corrf": float(corrf_val),
                "sat_alpha": float(sat_alpha),
                "unit_cost": float(unit_cost),
                "n_hcp": float(n_hcp),
                "n_time": float(n_time),
                "lam": float(lam),
                "horizon": int(horizon),
            }
        except (TypeError, ValueError):
            continue

        if (
            not np.isfinite(unit["lt_coef"])
            or not np.isfinite(unit["corrf"])
            or not np.isfinite(unit["sat_alpha"])
            or not np.isfinite(unit["unit_cost"])
            or not np.isfinite(unit["n_hcp"])
            or not np.isfinite(unit["n_time"])
            or not np.isfinite(unit["lam"])
            or unit["unit_cost"] <= 0
            or unit["n_hcp"] <= 0
            or unit["n_time"] <= 0
            or unit["lam"] < 0
            or unit["horizon"] < 0
        ):
            continue
        units.append(unit)

    if not units:
        return pd.DataFrame(columns=["channel", "optimized_activity", "optimized_spend"])

    selected_model_meta = {}
    if models_meta is not None and not models_meta.empty and "model_number" in models_meta.columns:
        models_meta_num = pd.to_numeric(models_meta["model_number"], errors="coerce").astype("Int64")
        selected_meta_rows = models_meta.loc[
            models_meta_num == int(selected_model_number)
        ]
        if not selected_meta_rows.empty:
            selected_model_meta = selected_meta_rows.iloc[0].to_dict()

    selected_segment_var = selected_model_meta.get("segment_var_used")
    selected_model_is_segmented = False
    segmentation_applied = selected_model_meta.get("segmentation_applied")
    if segmentation_applied is not None and not pd.isna(segmentation_applied):
        selected_model_is_segmented = str(segmentation_applied).strip().lower() in {
            "true",
            "1",
            "yes",
        }
    elif selected_segment_var is not None and not pd.isna(selected_segment_var):
        selected_model_is_segmented = str(selected_segment_var).strip().lower() not in {
            "",
            "none",
            "nan",
        }

    used_segment_vars = {
        u["segment_var"] for u in units if u["segment_var"] != "__overall__"
    }
    if used_segment_vars:
        selected_model_is_segmented = True

    if selected_model_is_segmented:
        # Segment-only model requirement: selected model must segment all available channels
        # with exactly one segment variable.
        available_channels = [ch for ch in channel_cols if ch in feature_df.columns]
        segmented_channels = {
            u["channel"] for u in units if u["segment_var"] != "__overall__"
        }
        missing_segmented_channels = sorted(
            set(available_channels).difference(segmented_channels)
        )
        if missing_segmented_channels:
            raise ValueError(
                "Selected model is not a full segment-interaction model for channels: "
                f"{missing_segmented_channels}."
            )

        if len(used_segment_vars) != 1:
            raise ValueError(
                "Selected model must use exactly one segment variable. Found: "
                f"{sorted(used_segment_vars)}."
            )

    channel_order = sorted({u["channel"] for u in units})
    channel_to_idx = {channel: idx for idx, channel in enumerate(channel_order)}

    current_channel_totals = np.zeros(len(channel_order), dtype=float)
    for unit in units:
        current_channel_totals[channel_to_idx[unit["channel"]]] += unit["current_activity"]

    unit_current = np.array([u["current_activity"] for u in units], dtype=float)
    unit_costs = np.array([u["unit_cost"] for u in units], dtype=float)
    current_total_spend = float(np.dot(unit_current, unit_costs))
    current_total_activity = float(np.sum(unit_current))
    if current_total_activity <= 0 or current_total_spend <= 0:
        out = pd.DataFrame({"channel": channel_order})
        out["optimized_activity"] = 0.0
        out["optimized_spend"] = 0.0
        out["model_number"] = int(selected_model_number)
        return out

    solver_cfg = config.get("solver", {}) or {}
    budget_cfg = config.get("budget", {}) or {}
    solver_method = str(solver_cfg.get("method", "COBYLA")).upper()
    enforcement_mode = str(budget_cfg.get("enforcement_mode", "band")).lower()
    total_budget_spend_cfg = budget_cfg.get("total_budget_spend")

    enforce_total_budget = bool(budget_cfg.get("enforce_total", True))
    if enforce_total_budget and total_budget_spend_cfg is None:
        raise ValueError(
            "Missing required 'optimization_config.budget.total_budget_spend' "
            "for spend-based optimization."
        )
    total_budget_spend = (
        float(total_budget_spend_cfg)
        if total_budget_spend_cfg is not None
        else current_total_spend
    )
    if total_budget_spend <= 0:
        raise ValueError("optimization_config.budget.total_budget_spend must be > 0.")
    budget_tolerance = float(
        budget_cfg.get("tolerance", max(1e-6, total_budget_spend * 1e-6))
    )

    lower_bounds = []
    upper_bounds = []
    channel_bounds_cfg = config.get("channel_bounds", {}) or {}
    for unit in units:
        low, high = _resolve_unit_bounds(
            unit=unit,
            total_budget_spend=total_budget_spend,
            channel_bounds_cfg=channel_bounds_cfg,
        )
        lower_bounds.append(low)
        upper_bounds.append(high)
    lower_bounds = np.asarray(lower_bounds, dtype=float)
    upper_bounds = np.asarray(upper_bounds, dtype=float)

    lower_channel_bounds, upper_channel_bounds = _resolve_channel_bounds(
        usable_channels=channel_order,
        current_channel_totals=current_channel_totals,
        total_budget_spend=total_budget_spend,
        optimization_config=config,
        cost_per_activity=cost_per_activity,
    )
    indices_by_channel: dict[str, list[int]] = {}
    for idx, unit in enumerate(units):
        indices_by_channel.setdefault(unit["channel"], []).append(idx)

    _validate_channel_bound_feasibility(
        channel_order=channel_order,
        indices_by_channel=indices_by_channel,
        lower_bounds=lower_bounds,
        upper_bounds=upper_bounds,
        lower_channel_bounds=lower_channel_bounds,
        upper_channel_bounds=upper_channel_bounds,
    )

    if enforce_total_budget:
        min_total_spend = float(np.dot(lower_bounds, unit_costs))
        max_total_spend = float(np.dot(upper_bounds, unit_costs))
        if min_total_spend > total_budget_spend + budget_tolerance:
            raise ValueError(
                "Optimization constraints are infeasible: total_budget_spend is below "
                "the sum of minimum spends."
            )
        if max_total_spend < total_budget_spend - budget_tolerance:
            raise ValueError(
                "Optimization constraints are infeasible: total_budget_spend is above "
                "the sum of maximum spends."
            )


    def objective(x):
        profits = []
        for idx, unit in enumerate(units):
            activity = float(x[idx])
            revenue = get_revenue(
                act=activity,
                n_hcp=unit["n_hcp"],
                n_time=unit["n_time"],
                coef=unit["lt_coef"],
                sat_alpha=unit["sat_alpha"],
                corrf=unit["corrf"],
                lam=unit["lam"],
                horizon=unit["horizon"],
            )
            spend = activity * unit["unit_cost"]
            profits.append(float(revenue) - float(spend))
        return -float(np.sum(profits))

    constraints, bounds, solver_options = _prepare_solver(
        method=solver_method,
        lower_bounds=lower_bounds,
        upper_bounds=upper_bounds,
        enforce_total_budget=enforce_total_budget,
        total_budget_spend=total_budget_spend,
        budget_tolerance=budget_tolerance,
        unit_costs=unit_costs,
        enforcement_mode=enforcement_mode,
        solver_cfg=solver_cfg,
    )
    constraints.extend(
        _build_channel_aggregate_constraints(
            channel_order=channel_order,
            indices_by_channel=indices_by_channel,
            lower_channel_bounds=lower_channel_bounds,
            upper_channel_bounds=upper_channel_bounds,
        )
    )

    initial = np.clip(unit_current.copy(), lower_bounds, upper_bounds)
    if enforce_total_budget:
        initial = _rebalance_to_target(
            x=initial,
            lower_bounds=lower_bounds,
            upper_bounds=upper_bounds,
            target_total=total_budget_spend,
            tolerance=budget_tolerance,
            weights=unit_costs,
        )

    result = minimize(
        objective,
        initial,
        method=solver_method,
        bounds=bounds,
        constraints=constraints,
        tol=solver_cfg.get("tol"),
        options=solver_options,
    )

    result_x = None if result.x is None else np.asarray(result.x, dtype=float)
    if (
        bool(getattr(result, "success", False))
        and result_x is not None
        and result_x.shape == initial.shape
        and np.all(np.isfinite(result_x))
    ):
        optimized = result_x
    else:
        warnings.warn(
            "Optimization solver did not converge to a valid solution. "
            "Falling back to the initialized feasible allocation.",
            stacklevel=2,
        )
        optimized = np.asarray(initial, dtype=float)

    optimized = np.clip(optimized, lower_bounds, upper_bounds)
    if enforce_total_budget:
        optimized = _rebalance_to_target(
            x=optimized,
            lower_bounds=lower_bounds,
            upper_bounds=upper_bounds,
            target_total=total_budget_spend,
            tolerance=budget_tolerance,
            weights=unit_costs,
        )

    detail_df = pd.DataFrame(units).copy()
    detail_df["optimized_activity"] = optimized
    detail_df["optimized_spend"] = detail_df["optimized_activity"] * detail_df["unit_cost"]

    out = (
        detail_df.groupby("channel", as_index=False)[["optimized_activity", "optimized_spend"]]
        .sum()
    )
    out["model_number"] = int(selected_model_number)

    breakdown_rows = []
    for channel, group_df in detail_df.groupby("channel"):
        breakdown = group_df[
            ["feature", "segment_var", "segment_level", "optimized_activity", "optimized_spend"]
        ].to_dict("records")
        breakdown_rows.append(
            {"channel": channel, "segment_breakdown": json.dumps(breakdown)}
        )
    if breakdown_rows:
        out = out.merge(pd.DataFrame(breakdown_rows), on="channel", how="left")

    if not models_meta.empty and "segment_context" in models_meta.columns:
        models_meta_num = pd.to_numeric(models_meta["model_number"], errors="coerce").astype("Int64")
        selected_context = models_meta.loc[
            models_meta_num == selected_model_number,
            "segment_context",
        ]
        segment_context = (
            _parse_segment_context(selected_context.iloc[0])
            if not selected_context.empty
            else {}
        )
        out["segment_context"] = str(segment_context)

    return out





def optimize_budget(
    feature_df,
    lt_coefficients,
    corrf_dict,
    channel_response_meta,
    promo_cost_assumptions,
    saturation_alpha,
    saturation_method,
    channel_cols,
    models_meta,
    optimization_config,
):
    """
    Wrapper to call the core optimizer.

    Keeps EXACT same logical structure as Code 1.
    """

    return optimize_budget_core(
        feature_df=feature_df,
        lt_coefficients=lt_coefficients,
        corrf_dict=corrf_dict,
        channel_response_meta=channel_response_meta,
        cost_per_activity=promo_cost_assumptions,
        saturation_alpha=saturation_alpha,
        saturation_method=saturation_method,
        channel_cols=channel_cols,
        models_meta=models_meta,
        optimization_config=optimization_config,
    )

def compare_budget(
    feature_df: pd.DataFrame,
    optimized_budget: pd.DataFrame,
    params_cost: dict,
    channel_cols: list[str],
):
    channel_set = set(channel_cols or [])

    # ---------------------------
    # Overall channel-level report
    # ---------------------------
    overall_rows = []
    for channel in channel_cols:
        if channel not in feature_df.columns:
            continue

        unit_cost = float(params_cost.get(channel, 1.0))
        current_activity = float(feature_df[channel].sum())
        current_budget = current_activity * unit_cost
        overall_rows.append(
            {
                "report_level": "overall",
                "channel": channel,
                "segment_var": "__overall__",
                "segment_level": "__overall__",
                "current_activity": current_activity,
                "current_budget": current_budget,
            }
        )

    overall_current = pd.DataFrame(overall_rows)
    overall_optimized = optimized_budget.copy()
    if not overall_optimized.empty:
        overall_optimized = overall_optimized.copy()
        overall_optimized["report_level"] = "overall"
        overall_optimized["segment_var"] = "__overall__"
        overall_optimized["segment_level"] = "__overall__"

    overall_report = overall_current.merge(
        overall_optimized,
        on=["report_level", "channel", "segment_var", "segment_level"],
        how="outer",
    )

    # ---------------------------
    # Channel x segment-level report
    # ---------------------------
    segment_rows = []
    if (
        not optimized_budget.empty
        and "segment_breakdown" in optimized_budget.columns
    ):
        for row in optimized_budget.itertuples(index=False):
            channel = str(getattr(row, "channel", ""))
            if not channel or channel not in channel_set or channel not in feature_df.columns:
                continue

            raw_breakdown = getattr(row, "segment_breakdown", None)
            if raw_breakdown is None:
                continue
            if isinstance(raw_breakdown, float) and np.isnan(raw_breakdown):
                continue
            if isinstance(raw_breakdown, str) and not raw_breakdown.strip():
                continue

            try:
                parsed_breakdown = json.loads(raw_breakdown)
            except (TypeError, ValueError, json.JSONDecodeError):
                continue

            if not isinstance(parsed_breakdown, list):
                continue

            unit_cost = float(params_cost.get(channel, 1.0))
            model_number = getattr(row, "model_number", np.nan)
            segment_context = getattr(row, "segment_context", None)

            for item in parsed_breakdown:
                if not isinstance(item, dict):
                    continue

                seg_var = str(item.get("segment_var", "__overall__"))
                seg_level = str(item.get("segment_level", "__overall__"))
                feature_name = str(item.get("feature", ""))
                optimized_activity = float(item.get("optimized_activity", 0.0))
                optimized_spend = float(item.get("optimized_spend", 0.0))

                if seg_var == "__overall__" or seg_var not in feature_df.columns:
                    scope_mask = pd.Series(True, index=feature_df.index)
                else:
                    scope_mask = feature_df[seg_var].astype(str) == seg_level

                current_activity = float(feature_df.loc[scope_mask, channel].sum())
                current_budget = current_activity * unit_cost

                segment_rows.append(
                    {
                        "report_level": "channel_segment",
                        "channel": channel,
                        "segment_var": seg_var,
                        "segment_level": seg_level,
                        "feature": feature_name,
                        "current_activity": current_activity,
                        "current_budget": current_budget,
                        "optimized_activity": optimized_activity,
                        "optimized_spend": optimized_spend,
                        "model_number": model_number,
                        "segment_context": segment_context,
                    }
                )

    segment_report = pd.DataFrame(segment_rows)
    if not segment_report.empty:
        # Aggregate to channel x segment grain (feature-level rows may appear in breakdown).
        agg_cols = ["current_activity", "current_budget", "optimized_activity", "optimized_spend"]
        segment_report = (
            segment_report.groupby(
                ["report_level", "channel", "segment_var", "segment_level", "model_number", "segment_context"],
                as_index=False,
            )[agg_cols]
            .sum()
        )

    final_report = (
        pd.concat([overall_report, segment_report], ignore_index=True, sort=False)
        if not segment_report.empty
        else overall_report
    )

    if "optimized_spend" in final_report.columns and "optimized_budget" not in final_report.columns:
        final_report["optimized_budget"] = final_report["optimized_spend"]

    return final_report


