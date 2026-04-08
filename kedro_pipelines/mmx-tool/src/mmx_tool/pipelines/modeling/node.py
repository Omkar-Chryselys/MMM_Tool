import ast
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Optional

import numpy as np
import pandas as pd
import re
import statsmodels.api as sm
import statsmodels.formula.api as smf
import warnings
from patsy import dmatrices
from sklearn.metrics import mean_squared_error, r2_score

from mmx_tool.pipelines.feature_engineering.node import apply_saturation


DEFAULT_LAG_FEATURE_PATTERNS = (
    r".*_lag(?:_\d+)?$",
)
DEFAULT_MODELING_APPROACH = "pooled"


def saturation(x: pd.Series, alpha: float = 1.0, method: str = "log") -> pd.Series:
    """Delegate to the shared feature-engineering saturation helper."""
    return apply_saturation(x, method=method, c=alpha)


def saturation_derivative(x, alpha: float = 1.0, method: str = "log"):
    """Derivative of the shared saturation curve with respect to input activity."""
    if method == "log":
        return alpha / (1 + (alpha * x))
    if method == "negexp":
        return alpha * np.exp(-alpha * x)
    raise ValueError(f"Unsupported saturation method '{method}'.")


def effective_avg_activity_post_adstock(
    act: float,
    n_hcp: int,
    n_time: int,
    lam: float,
    horizon: int,
) -> float:
    """Per-HCP/per-time effective activity after terminal geometric adstock."""
    if n_hcp <= 0:
        raise ValueError("n_hcp must be > 0.")
    if n_time <= 0:
        raise ValueError("n_time must be > 0.")

    if horizon is None:
        raise ValueError("horizon must be provided for terminal adstock.")
    if isinstance(horizon, bool):
        raise ValueError("horizon must be a non-negative integer.")
    try:
        horizon_int = int(horizon)
    except (TypeError, ValueError) as exc:
        raise ValueError("horizon must be a non-negative integer.") from exc
    if horizon_int < 0 or not np.isclose(float(horizon), float(horizon_int)):
        raise ValueError("horizon must be a non-negative integer.")

    if lam is None:
        raise ValueError("lam must be provided for terminal adstock.")
    try:
        lam_val = float(lam)
    except (TypeError, ValueError) as exc:
        raise ValueError("lam must be a numeric value >= 0.") from exc
    if lam_val < 0:
        raise ValueError("lam must be >= 0.")
    if lam_val > 1:
        warnings.warn(
            "lam > 1 detected for terminal adstock multiplier; this can amplify "
            "carryover and is usually unintended in MMM.",
            stacklevel=2,
        )

    avg_act = act / (n_hcp * n_time)
    if horizon_int == 0:
        multiplier = 1.0
    elif np.isclose(lam_val, 1.0):
        multiplier = float(horizon_int)
    else:
        multiplier = (1 - np.power(lam_val, horizon_int)) / (1 - lam_val)
    return avg_act * multiplier


def get_revenue(
    act,
    n_hcp,
    n_time,
    coef,
    sat_alpha,
    corrf,
    lam,
    horizon,
    saturation_method: str = "log",
):
    """Revenue from terminal-adstock effective average activity fed to saturation."""
    avg_act_post = effective_avg_activity_post_adstock(
        act=act,
        n_hcp=n_hcp,
        n_time=n_time,
        lam=lam,
        horizon=horizon,
    )
    return (
        (n_hcp * n_time)
        * saturation(avg_act_post, sat_alpha, method=saturation_method)
        * coef
        * corrf
    )


def filter_modeling_data(
    df,
    month_col,
    id_col,
    sales_lag_months,
    target_col,
    model_start_date=None,
):
    filtered = df.copy()
    filtered[month_col] = pd.to_datetime(filtered[month_col], errors="coerce")

    if model_start_date:
        filtered = filtered[filtered[month_col] >= pd.to_datetime(model_start_date)]
    # filtered.to_csv('C:/Users/AnubhabBose/OneDrive - Chryselys Services Private Limited/Desktop/MMM/Testing with Dummy Data/chk.csv')
    return filtered


def _normalize_list(values):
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


def _dedupe_preserve_order(values):
    seen = set()
    out = []

    for value in values:
        if value is None:
            continue
        value_str = str(value).strip()
        if not value_str or value_str in seen:
            continue
        seen.add(value_str)
        out.append(value_str)

    return out


def _serialize_list(values) -> str:
    return "|".join(_dedupe_preserve_order(values))


def _normalize_modeling_approach(modeling_approach: str | None) -> str:
    approach = (
        DEFAULT_MODELING_APPROACH
        if modeling_approach is None
        else str(modeling_approach).strip().lower()
    )
    if approach not in {"pooled", "by_segment"}:
        raise ValueError(
            "Unsupported modeling_approach "
            f"'{modeling_approach}'. Use 'pooled' or 'by_segment'."
        )
    return approach


def _segment_level_label(value) -> str:
    return "__missing__" if pd.isna(value) else str(value)


def _tag_segment_feature_name(feature: str, segment_col: str, segment_level) -> str:
    feature_name = str(feature).strip()
    if not feature_name:
        return feature_name
    if feature_name == "const":
        feature_name = "Intercept"
    segment_token = f"{segment_col}[T.{_segment_level_label(segment_level)}]"
    return f"{feature_name}:{segment_token}"


def _resolve_primary_segment_column(df: pd.DataFrame, seg_cols) -> str:
    seg_candidates = _normalize_list(seg_cols)
    segment_audit = _filter_valid_dataframe_terms(
        df,
        seg_candidates,
        context_label="segment columns",
    )
    usable_seg_vars = segment_audit["valid"]

    if usable_seg_vars:
        if len(usable_seg_vars) > 1:
            warnings.warn(
                "Multiple usable segment columns were supplied for by-segment modeling. "
                f"Using '{usable_seg_vars[0]}' and ignoring {usable_seg_vars[1:]}.",
                stacklevel=2,
            )
        return usable_seg_vars[0]

    if not seg_candidates:
        raise ValueError(
            "No segment columns were provided for by-segment modeling."
        )

    raise ValueError(
        "No usable segment columns were found for by-segment modeling. "
        f"Requested={seg_candidates}, missing={segment_audit['missing']}, "
        f"all_null={segment_audit['all_null']}, zero_variance={segment_audit['zero_variance']}."
    )


def _parse_debug_dict(value) -> dict:
    if isinstance(value, dict):
        return value
    if value is None:
        return {}

    text = str(value).strip()
    if not text:
        return {}

    try:
        parsed = ast.literal_eval(text)
    except (SyntaxError, ValueError):
        return {}

    return parsed if isinstance(parsed, dict) else {}


def _classify_term_variance(series: pd.Series) -> tuple[bool, str | None]:
    non_null = series.dropna()
    if non_null.empty:
        return False, "all_null"

    try:
        nunique = int(non_null.nunique(dropna=True))
    except TypeError:
        nunique = int(non_null.astype(str).nunique(dropna=True))

    if nunique <= 1:
        return False, "zero_variance"

    return True, None


def _filter_valid_dataframe_terms(
    df: pd.DataFrame | None,
    terms,
    *,
    context_label: str,
    exclude_terms=None,
):
    candidates = _dedupe_preserve_order(terms)
    excluded = set(_normalize_list(exclude_terms))

    audit = {
        "valid": [],
        "missing": [],
        "all_null": [],
        "zero_variance": [],
        "excluded": [],
    }

    if df is None:
        audit["valid"] = [term for term in candidates if term not in excluded]
        audit["excluded"] = [term for term in candidates if term in excluded]
        return audit

    available_columns = set(df.columns)
    for term in candidates:
        if term in excluded:
            audit["excluded"].append(term)
            continue
        if term not in available_columns:
            audit["missing"].append(term)
            continue

        is_valid, reason = _classify_term_variance(df[term])
        if is_valid:
            audit["valid"].append(term)
        elif reason == "all_null":
            audit["all_null"].append(term)
        else:
            audit["zero_variance"].append(term)

    if audit["missing"]:
        warnings.warn(
            f"Skipping {context_label} not present in modeling dataframe: {audit['missing']}.",
            stacklevel=2,
        )
    if audit["all_null"]:
        warnings.warn(
            f"Skipping {context_label} with all-null values: {audit['all_null']}.",
            stacklevel=2,
        )
    if audit["zero_variance"]:
        warnings.warn(
            f"Skipping {context_label} with zero variance: {audit['zero_variance']}.",
            stacklevel=2,
        )

    return audit


def _resolve_channel_features(model_features, channel_cols):
    features = _normalize_list(model_features)
    channels = _normalize_list(channel_cols)
    feature_set = set(features)

    resolved = []
    for channel in channels:
        candidates = [channel, f"{channel}_sat", f"{channel}_adstock"]
        matched = next((candidate for candidate in candidates if candidate in feature_set), None)
        if matched and matched not in resolved:
            resolved.append(matched)

    return resolved


def _resolve_lag_features(model_features, lag_patterns=None):
    features = _normalize_list(model_features)
    patterns = lag_patterns or DEFAULT_LAG_FEATURE_PATTERNS
    compiled_patterns = [re.compile(pattern) for pattern in patterns]

    resolved = []
    for feature in features:
        if any(pattern.search(feature) for pattern in compiled_patterns):
            resolved.append(feature)

    return _dedupe_preserve_order(resolved)


def _clean_formula_token(token: str) -> str:
    token = str(token).strip()
    if token.startswith("C(") and ")" in token:
        token = token[2 : token.index(")")]
    if "[T." in token:
        token = token.split("[T.", 1)[0]
    return token.strip()


def infer_segment_context_from_formula(formula: str) -> dict:
    if "~" not in str(formula):
        return {
            "seg_vars": [],
            "channels_interacted": [],
            "interacted_lags": [],
            "interacted_terms": [],
            "global_controls": [],
            "segment_main_effects": [],
        }

    rhs = str(formula).split("~", 1)[1]
    grouped_interaction_pattern = re.compile(
        r"(?P<seg_var>[A-Za-z_][A-Za-z0-9_]*)\s*:\s*\((?P<terms>[^)]*)\)"
    )
    seg_vars = set()
    interacted_terms = set()
    non_interaction_terms = []

    for match in grouped_interaction_pattern.finditer(rhs):
        seg_var = _clean_formula_token(match.group("seg_var"))
        if seg_var:
            seg_vars.add(seg_var)
        grouped_terms = [
            _clean_formula_token(term)
            for term in match.group("terms").split("+")
            if str(term).strip()
        ]
        interacted_terms.update(term for term in grouped_terms if term)

    rhs_without_grouped = grouped_interaction_pattern.sub("", rhs)

    for raw_term in rhs_without_grouped.split("+"):
        term = raw_term.strip()
        if not term or term == "- 1":
            continue
        if ":" not in term:
            non_interaction_terms.append(_clean_formula_token(term))
            continue
        parts = [_clean_formula_token(part) for part in term.split(":") if str(part).strip()]
        if not parts:
            continue
        interacted_terms.add(parts[0])
        for seg_var in parts[1:]:
            seg_vars.add(seg_var)

    segment_main_effects = sorted(seg for seg in seg_vars if seg in non_interaction_terms)
    global_controls = sorted(
        {term for term in non_interaction_terms if term not in set(segment_main_effects)}
    )
    interacted_terms_sorted = sorted(interacted_terms)
    interacted_lags = _resolve_lag_features(interacted_terms_sorted)
    interacted_lag_set = set(interacted_lags)
    interacted_channels = [
        term for term in interacted_terms_sorted if term not in interacted_lag_set
    ]

    return {
        "seg_vars": sorted(seg_vars),
        "channels_interacted": interacted_channels,
        "interacted_lags": interacted_lags,
        "interacted_terms": interacted_terms_sorted,
        "global_controls": global_controls,
        "segment_main_effects": segment_main_effects,
    }


def _parse_pooled_segment_term_metadata(term_str: str, seg_cols) -> dict | None:
    """Parse pooled OLS segment terms without losing the segment level.

    Statsmodels emits pooled interaction terms like:
    - segment[Medium Value]
    - segment[Low Value]:calls_sat

    The generic token cleaner is useful for most terms, but it cannot recover the
    segment level from these bracketed names. We therefore match these terms
    explicitly first and fall back to the legacy parser for everything else.
    """
    for seg_col in _normalize_list(seg_cols):
        seg_col_pattern = re.escape(str(seg_col).strip())

        pure_match = re.match(rf"^{seg_col_pattern}\[(.+?)\]$", term_str)
        if pure_match:
            return {
                "is_interaction": False,
                "base_channel": "Intercept",
                "seg_var": pure_match.group(1).strip(),
                "term_type": "segment_main_effect",
            }

        interaction_match = re.match(rf"^{seg_col_pattern}\[(.+?)\]:(.+)$", term_str)
        if interaction_match:
            return {
                "is_interaction": True,
                "base_channel": interaction_match.group(2).strip(),
                "seg_var": interaction_match.group(1).strip(),
                "term_type": "interaction",
            }

    return None


def _parse_term_metadata(term, channel_terms, seg_cols):
    term_str = str(term)
    pooled_segment_parsed = _parse_pooled_segment_term_metadata(term_str, seg_cols)
    if pooled_segment_parsed is not None:
        return pooled_segment_parsed

    normalized_seg_cols = set(_normalize_list(seg_cols))
    normalized_channel_terms = set(_normalize_list(channel_terms))

    is_interaction = ":" in term_str
    parts = [_clean_formula_token(part) for part in term_str.split(":")]

    base_channel = None
    seg_var = None

    if is_interaction:
        for part in parts:
            if base_channel is None and part in normalized_channel_terms:
                base_channel = part
            if seg_var is None and part in normalized_seg_cols:
                seg_var = part
        if base_channel is None and parts:
            base_channel = parts[0]
        if seg_var is None and len(parts) > 1:
            seg_var = parts[1]
    else:
        cleaned = _clean_formula_token(term_str)
        if cleaned in normalized_channel_terms:
            base_channel = cleaned
        if cleaned in normalized_seg_cols:
            seg_var = cleaned

    if term_str in {"Intercept", "const"}:
        term_type = "intercept"
    elif is_interaction:
        term_type = "interaction"
    elif base_channel is not None:
        term_type = "channel_main_effect"
    elif seg_var is not None:
        term_type = "segment_main_effect"
    elif "_lag" in term_str:
        term_type = "lag_control"
    else:
        term_type = "control"

    return {
        "is_interaction": bool(is_interaction),
        "base_channel": base_channel,
        "seg_var": seg_var,
        "term_type": term_type,
    }


def _build_coefficients_df(result, model_number, channel_terms, seg_cols):
    params = result.fe_params if hasattr(result, "fe_params") else result.params
    conf_int = result.conf_int()
    std_err = getattr(result, "bse_fe", None)
    if std_err is None:
        std_err = getattr(result, "bse", pd.Series(dtype=float))
    p_values = getattr(result, "pvalues", pd.Series(dtype=float))

    rows = []
    for feature, coefficient in params.items():
        parsed = _parse_term_metadata(feature, channel_terms, seg_cols)
        rows.append(
            {
                "model_number": int(model_number),
                "feature": str(feature),
                "coefficient": float(coefficient),
                "std_err": float(std_err.get(feature, np.nan)),
                "p_value": float(p_values.get(feature, np.nan)),
                "conf_low": float(conf_int.loc[feature, 0]) if feature in conf_int.index else np.nan,
                "conf_high": float(conf_int.loc[feature, 1]) if feature in conf_int.index else np.nan,
                "is_interaction": parsed["is_interaction"],
                "base_channel": parsed["base_channel"],
                "seg_var": parsed["seg_var"],
                "term_type": parsed["term_type"],
            }
        )

    return pd.DataFrame(rows)


def _build_performance_row(result, model_number):
    return {
        "model_number": int(model_number),
        "r2": float(getattr(result, "rsquared", np.nan)),
        "adj_r2": float(getattr(result, "rsquared_adj", np.nan)),
        "aic": float(getattr(result, "aic", np.nan)),
        "bic": float(getattr(result, "bic", np.nan)),
        "nobs": float(getattr(result, "nobs", np.nan)),
        "df_model": float(getattr(result, "df_model", np.nan)),
        "df_resid": float(getattr(result, "df_resid", np.nan)),
        "mse_resid": float(getattr(result, "mse_resid", np.nan)),
    }


@dataclass
class SegmentedOLSResult:
    segment_col: str
    level_value_map: dict[str, object]
    segment_models: dict[str, object]
    formula_by_segment: dict[str, str]
    params: pd.Series
    bse: pd.Series
    pvalues: pd.Series
    _conf_int_df: pd.DataFrame
    fittedvalues: pd.Series
    model_exog: np.ndarray
    rsquared: float
    rsquared_adj: float
    aic: float
    bic: float
    nobs: float
    df_model: float
    df_resid: float
    mse_resid: float
    modeling_approach: str = "by_segment"

    def __post_init__(self):
        self.model = SimpleNamespace(exog=np.asarray(self.model_exog, dtype=float))

    def conf_int(self):
        return self._conf_int_df.copy()

    def predict(self, df: pd.DataFrame | None = None):
        if df is None:
            return self.fittedvalues.to_numpy(dtype=float)

        if self.segment_col not in df.columns:
            raise ValueError(
                f"Segment column '{self.segment_col}' is missing from prediction dataframe."
            )

        preds = pd.Series(np.nan, index=df.index, dtype=float)
        for level_label, fitted in self.segment_models.items():
            original_value = self.level_value_map.get(level_label)
            if pd.isna(original_value):
                mask = df[self.segment_col].isna()
            else:
                mask = df[self.segment_col].astype(str) == str(original_value)
            if not mask.any():
                continue
            preds.loc[mask] = np.asarray(
                fitted.predict(df.loc[mask]),
                dtype=float,
            )

        return preds.to_numpy(dtype=float)


def _aggregate_segmented_ols_statistics(
    train_df: pd.DataFrame,
    target_col: str,
    fittedvalues: pd.Series,
    param_count: int,
) -> dict:
    preds = pd.to_numeric(fittedvalues, errors="coerce")
    y = pd.to_numeric(train_df[target_col], errors="coerce")
    valid_mask = preds.notna() & y.notna()
    if not valid_mask.any():
        raise ValueError(
            "Unable to compute segmented OLS statistics because no segment predictions were produced."
        )

    y_valid = y.loc[valid_mask].astype(float)
    preds_valid = preds.loc[valid_mask].astype(float)
    nobs = int(len(y_valid))
    rss = float(np.square(y_valid - preds_valid).sum())
    tss = float(np.square(y_valid - y_valid.mean()).sum())
    r2 = np.nan if np.isclose(tss, 0.0) else 1.0 - (rss / tss)

    df_model = max(int(param_count) - 1, 0)
    df_resid = max(nobs - int(param_count), 0)
    if df_resid > 0 and not pd.isna(r2):
        adj_r2 = 1.0 - ((1.0 - float(r2)) * (nobs - 1) / df_resid)
        mse_resid = rss / df_resid
    else:
        adj_r2 = np.nan
        mse_resid = np.nan

    if nobs > 0:
        sigma2 = max(rss / nobs, np.finfo(float).eps)
        llf = -0.5 * nobs * (np.log(2.0 * np.pi * sigma2) + 1.0)
        aic = -2.0 * llf + (2.0 * int(param_count))
        bic = -2.0 * llf + (np.log(nobs) * int(param_count))
    else:
        aic = np.nan
        bic = np.nan

    return {
        "rsquared": float(r2) if not pd.isna(r2) else np.nan,
        "rsquared_adj": float(adj_r2) if not pd.isna(adj_r2) else np.nan,
        "aic": float(aic) if not pd.isna(aic) else np.nan,
        "bic": float(bic) if not pd.isna(bic) else np.nan,
        "nobs": float(nobs),
        "df_model": float(df_model),
        "df_resid": float(df_resid),
        "mse_resid": float(mse_resid) if not pd.isna(mse_resid) else np.nan,
    }


def create_eq(
    target_col: str,
    model_features,
    seg_cols,
    channel_cols,
    df: pd.DataFrame | None = None,
    mode: str = "channel_combo_multi_seg",
    max_interacted_channels: Optional[int] = None,
    lag_patterns=None,
    allow_segment_fallback: bool = False,
    return_metadata: bool = False,
):
    """Build dynamic formulas with segment-specific intercepts and approved interactions."""
    _ = mode
    _ = max_interacted_channels

    if df is not None and target_col not in df.columns:
        raise ValueError(
            f"Target column '{target_col}' is missing from modeling dataframe. "
            f"Available columns: {sorted(df.columns.tolist())}."
        )

    feature_audit = _filter_valid_dataframe_terms(
        df,
        model_features,
        context_label="configured model_features",
        exclude_terms=[target_col],
    )
    valid_features = feature_audit["valid"]

    if not valid_features:
        warnings.warn(
            "No valid model_features were found after dataframe validation. "
            "Formula construction will rely on the segment main effect or intercept only.",
            stacklevel=2,
        )

    detected_channels = _resolve_channel_features(valid_features, channel_cols)
    detected_lags = _resolve_lag_features(valid_features, lag_patterns=lag_patterns)
    detected_channel_set = set(detected_channels)
    interacted_lags = [
        term for term in detected_lags if term not in detected_channel_set
    ]

    seg_candidates = _normalize_list(seg_cols)
    segment_audit = _filter_valid_dataframe_terms(
        df,
        seg_candidates,
        context_label="segment columns",
    )
    usable_seg_vars = segment_audit["valid"]

    def _build_formula_spec(segment_var: str | None, fallback_reason: str | None = None) -> dict:
        segmentation_applied = bool(segment_var)
        segment_terms = [segment_var] if segmentation_applied else []
        interacted_terms = _dedupe_preserve_order(
            sorted(list(detected_channels) + list(interacted_lags))
        )

        if segmentation_applied:
            global_controls = [
                term
                for term in valid_features
                if term not in detected_channel_set
                and term not in set(interacted_lags)
                and term != segment_var
            ]
            rhs_terms = []
            if interacted_terms:
                rhs_terms.append(f"{segment_var}:({' + '.join(interacted_terms)})")
            rhs_terms.extend(segment_terms)
            rhs_terms.extend(global_controls)
        else:
            global_controls = [term for term in valid_features if term != segment_var]
            rhs_terms = global_controls

        rhs_terms = _dedupe_preserve_order(rhs_terms)
        if segmentation_applied:
            formula_body = " + ".join(rhs_terms) if rhs_terms else "1"
            formula = f"{target_col} ~ {formula_body} - 1"
        else:
            formula = f"{target_col} ~ {' + '.join(rhs_terms) if rhs_terms else '1'}"

        segment_context = {
            "seg_vars": [segment_var] if segmentation_applied else [],
            "channels_interacted": list(detected_channels) if segmentation_applied else [],
            "interacted_lags": list(interacted_lags) if segmentation_applied else [],
            "interacted_terms": interacted_terms if segmentation_applied else [],
            "global_controls": list(global_controls),
            "segment_main_effects": [segment_var] if segmentation_applied else [],
            "segmentation_applied": segmentation_applied,
            "fallback_reason": fallback_reason,
        }

        return {
            "formula": formula,
            "segment_var_used": segment_var,
            "seg_vars_used": [segment_var] if segmentation_applied else [],
            "detected_channel_terms": list(detected_channels),
            "detected_lag_terms": list(detected_lags),
            "detected_global_controls": list(global_controls),
            "interacted_channels": list(detected_channels) if segmentation_applied else [],
            "interacted_lags": list(interacted_lags) if segmentation_applied else [],
            "dropped_missing_features": list(feature_audit["missing"]),
            "dropped_all_null_features": list(feature_audit["all_null"]),
            "dropped_zero_variance_features": list(feature_audit["zero_variance"]),
            "segmentation_applied": segmentation_applied,
            "segment_fallback_reason": fallback_reason,
            "segment_context": segment_context,
        }

    if usable_seg_vars:
        if not detected_channels and not interacted_lags:
            warnings.warn(
                "No valid channel or lag features were detected for segment interactions. "
                "Formula will include the segment main effect and any remaining global controls only.",
                stacklevel=2,
            )
        formula_specs = [_build_formula_spec(seg_var) for seg_var in usable_seg_vars]
    else:
        message = (
            "No usable segment columns were found for segmented formula construction. "
            f"Requested={seg_candidates}, missing={segment_audit['missing']}, "
            f"all_null={segment_audit['all_null']}, zero_variance={segment_audit['zero_variance']}."
        )
        if not seg_candidates:
            message = (
                "No segment columns were provided for segmented formula construction."
            )

        if allow_segment_fallback:
            warnings.warn(
                f"{message} Falling back to non-segmented formula construction.",
                stacklevel=2,
            )
            formula_specs = [_build_formula_spec(None, fallback_reason=message)]
        else:
            raise ValueError(message)

    if return_metadata:
        return formula_specs

    return [spec["formula"] for spec in formula_specs]


def _build_model_meta_row(model_number: int, formula_spec: dict) -> dict:
    segment_context = formula_spec.get("segment_context", {}) or {}
    row = {
        "model_number": int(model_number),
        "formula": formula_spec.get("formula"),
        "segment_var_used": formula_spec.get("segment_var_used"),
        "seg_vars_used": _serialize_list(formula_spec.get("seg_vars_used")),
        "interacted_channels": _serialize_list(formula_spec.get("interacted_channels")),
        "interacted_lags": _serialize_list(formula_spec.get("interacted_lags")),
        "detected_channel_terms": _serialize_list(formula_spec.get("detected_channel_terms")),
        "detected_lag_terms": _serialize_list(formula_spec.get("detected_lag_terms")),
        "global_controls": _serialize_list(formula_spec.get("detected_global_controls")),
        "dropped_missing_features": _serialize_list(
            formula_spec.get("dropped_missing_features")
        ),
        "dropped_all_null_features": _serialize_list(
            formula_spec.get("dropped_all_null_features")
        ),
        "dropped_zero_variance_features": _serialize_list(
            formula_spec.get("dropped_zero_variance_features")
        ),
        "segmentation_applied": bool(formula_spec.get("segmentation_applied")),
        "segment_fallback_reason": formula_spec.get("segment_fallback_reason"),
        "segment_context": str(segment_context),
        "status": "success",
        "error": None,
    }
    if formula_spec.get("segment") is not None:
        row["segment"] = formula_spec.get("segment")
    optional_serialized_columns = {
        "segment_levels": formula_spec.get("segment_levels"),
        "successful_segment_levels": formula_spec.get("successful_segment_levels"),
        "failed_segment_levels": formula_spec.get("failed_segment_levels"),
    }
    for column, values in optional_serialized_columns.items():
        if values is not None:
            row[column] = _serialize_list(values)

    if formula_spec.get("segment_formulas") is not None:
        row["segment_formulas"] = str(formula_spec.get("segment_formulas"))
    if formula_spec.get("modeling_approach") is not None:
        row["modeling_approach"] = str(formula_spec.get("modeling_approach"))

    return row


def train_segmented_ols_model(
    train_df,
    model_features,
    target_col,
    id_col,
    seg_cols=None,
    channel_cols=None,
    return_all: bool = True,
):
    _ = id_col
    segment_col = _resolve_primary_segment_column(train_df, seg_cols)
    channel_terms = _resolve_channel_features(model_features, channel_cols)

    segment_values = [
        value
        for value in train_df[segment_col].drop_duplicates().tolist()
        if not pd.isna(value)
    ]
    if not segment_values:
        raise ValueError(
            f"No non-null segment levels were found in '{segment_col}' for by-segment modeling."
        )

    models = {}
    segment_models = {}
    coefficient_frames = []
    performance_rows = []
    meta_rows = []

    def _decorate_formula_spec(
        formula_spec: dict,
        segment_label: str,
        *,
        fallback_reason: str | None = None,
    ) -> dict:
        detected_channel_terms = sorted(formula_spec.get("detected_channel_terms", []))
        detected_lag_terms = sorted(formula_spec.get("detected_lag_terms", []))
        detected_controls = sorted(formula_spec.get("detected_global_controls", []))
        return {
            **formula_spec,
            "segment": segment_label,
            "segment_var_used": segment_col,
            "seg_vars_used": [segment_col],
            "detected_channel_terms": detected_channel_terms,
            "detected_lag_terms": detected_lag_terms,
            "detected_global_controls": detected_controls,
            "interacted_channels": detected_channel_terms,
            "interacted_lags": detected_lag_terms,
            "segmentation_applied": True,
            "segment_fallback_reason": fallback_reason,
            "segment_context": {
                "seg_vars": [segment_col],
                "segment_levels": [segment_label],
                "channels_interacted": detected_channel_terms,
                "interacted_lags": detected_lag_terms,
                "interacted_terms": [],
                "global_controls": detected_controls,
                "segment_main_effects": [segment_col],
                "segmentation_applied": True,
                "fallback_reason": fallback_reason,
                "modeling_approach": "by_segment",
            },
            "segment_levels": [segment_label],
            "successful_segment_levels": [segment_label] if fallback_reason is None else [],
            "failed_segment_levels": [] if fallback_reason is None else [segment_label],
            "segment_formulas": {segment_label: formula_spec.get("formula")},
            "modeling_approach": "by_segment",
        }

    for model_number, segment_value in enumerate(segment_values):
        segment_label = _segment_level_label(segment_value)
        subset_mask = train_df[segment_col].astype(str) == str(segment_value)
        subset_df = train_df.loc[subset_mask].copy()
        if subset_df.empty:
            continue

        formula_spec = create_eq(
            target_col=target_col,
            model_features=model_features,
            seg_cols=[],
            channel_cols=channel_cols,
            df=subset_df,
            allow_segment_fallback=True,
            return_metadata=True,
        )[0]
        formula_spec = _decorate_formula_spec(formula_spec, segment_label)
        formula = formula_spec["formula"]
        meta = _build_model_meta_row(model_number, formula_spec)

        try:
            y, x = dmatrices(
                formula,
                subset_df,
                return_type="dataframe",
                NA_action="raise",
            )
            if y.shape[0] < x.shape[1]:
                intercept_spec = create_eq(
                    target_col=target_col,
                    model_features=[],
                    seg_cols=[],
                    channel_cols=channel_cols,
                    df=subset_df,
                    allow_segment_fallback=True,
                    return_metadata=True,
                )[0]
                fallback_reason = (
                    "Insufficient rows for the validated feature set; "
                    "falling back to an intercept-only segment model."
                )
                formula_spec = _decorate_formula_spec(
                    intercept_spec,
                    segment_label,
                    fallback_reason=fallback_reason,
                )
                formula = formula_spec["formula"]
                meta = _build_model_meta_row(model_number, formula_spec)
                y, x = dmatrices(
                    formula,
                    subset_df,
                    return_type="dataframe",
                    NA_action="raise",
                )

            fitted = sm.OLS(y, x).fit()
        except Exception as exc:
            meta["status"] = "failed"
            meta["error"] = str(exc)
            warnings.warn(
                f"Skipping segment '{segment_label}' for by-segment modeling: {exc}",
                stacklevel=2,
            )
            meta_rows.append(meta)
            continue
        meta_rows.append(meta)

        coeff_df = _build_coefficients_df(
            result=fitted,
            model_number=model_number,
            channel_terms=channel_terms,
            seg_cols=[segment_col],
        )
        coeff_df["feature"] = [
            _tag_segment_feature_name(feature, segment_col, segment_value)
            for feature in coeff_df["feature"]
        ]

        reparsed_rows = []
        for row in coeff_df.to_dict("records"):
            parsed = _parse_term_metadata(row["feature"], channel_terms, [segment_col])
            reparsed_rows.append(
                {
                    **row,
                    "segment": segment_label,
                    "is_interaction": parsed["is_interaction"],
                    "base_channel": parsed["base_channel"],
                    "seg_var": parsed["seg_var"],
                    "term_type": parsed["term_type"],
                }
            )
        coefficient_frames.append(pd.DataFrame(reparsed_rows))

        perf_row = {
            **_build_performance_row(fitted, model_number),
            "segment": segment_label,
        }
        perf_metrics = model_performance(
            result=fitted,
            df=subset_df,
            target_col=target_col,
            model_features=model_features,
            segment_col=None,
        )
        perf_row.update(
            {
                key: value
                for key, value in perf_metrics.items()
                if key != "segment_metrics"
            }
        )
        performance_rows.append(perf_row)

        models[model_number] = fitted
        segment_models[segment_label] = fitted

    if not models:
        raise ValueError(
            "All by-segment OLS equations failed. Check segment sizes, NA handling, and collinearity."
        )

    coefficients_df = (
        pd.concat(coefficient_frames, ignore_index=True)
        if coefficient_frames
        else pd.DataFrame(
            columns=[
                "model_number",
                "feature",
                "coefficient",
                "std_err",
                "p_value",
                "conf_low",
                "conf_high",
                "segment",
                "is_interaction",
                "base_channel",
                "seg_var",
                "term_type",
            ]
        )
    )
    meta_df = pd.DataFrame(meta_rows)
    performance_df = pd.DataFrame(performance_rows)
    available_models = sorted(models.keys())
    output = {
        "models": models,
        "segment_models": segment_models,
        "coefficients": coefficients_df.reset_index(drop=True),
        "performance": performance_df,
        "meta": meta_df,
        "available_models": available_models,
        "selected_model_number": 0 if 0 in models else available_models[0],
    }

    if not return_all:
        return models[output["selected_model_number"]]

    return output


def train_ols_model(
    train_df,
    model_features,
    target_col,
    id_col,
    seg_cols=None,
    channel_cols=None,
    eq_mode: str = "channel_combo_multi_seg",
    max_interacted_channels: Optional[int] = None,
    multi_model: bool = True,
    return_all: bool = True,
    modeling_approach: str = DEFAULT_MODELING_APPROACH,
):
    if _normalize_modeling_approach(modeling_approach) == "by_segment":
        return train_segmented_ols_model(
            train_df=train_df,
            model_features=model_features,
            target_col=target_col,
            id_col=id_col,
            seg_cols=seg_cols,
            channel_cols=channel_cols,
            return_all=return_all,
        )

    formula_specs_all = create_eq(
        target_col=target_col,
        model_features=model_features,
        seg_cols=seg_cols,
        channel_cols=channel_cols,
        df=train_df,
        mode=eq_mode,
        max_interacted_channels=max_interacted_channels,
        allow_segment_fallback=True,
        return_metadata=True,
    )
    formula_specs = formula_specs_all if multi_model else formula_specs_all[:1]

    channel_terms = _resolve_channel_features(model_features, channel_cols)

    models = {}
    coefficients = []
    performance_rows = []
    meta_rows = []

    for model_number, formula_spec in enumerate(formula_specs):
        formula = formula_spec["formula"]
        meta = _build_model_meta_row(model_number, formula_spec)

        try:
            y, x = dmatrices(
                formula,
                train_df,
                return_type="dataframe",
                NA_action="raise",
            )
            fitted = sm.OLS(y, x).fit()
            models[model_number] = fitted
            coefficients.append(
                _build_coefficients_df(
                    result=fitted,
                    model_number=model_number,
                    channel_terms=channel_terms,
                    seg_cols=seg_cols,
                )
            )
            performance_rows.append(_build_performance_row(fitted, model_number))
        except Exception as exc:
            meta["status"] = "failed"
            meta["error"] = str(exc)
            warnings.warn(
                f"Model {model_number} failed for formula '{formula}': {exc}",
                stacklevel=2,
            )

        meta_rows.append(meta)

    if not models:
        raise ValueError(
            "All OLS equations failed. Check NA handling, formula validity, and collinearity."
        )

    available_models = sorted(models.keys())
    selected_model_number = 0 if 0 in models else available_models[0]
    output = {
        "models": models,
        "coefficients": (
            pd.concat(coefficients, ignore_index=True)
            if coefficients
            else pd.DataFrame(
                columns=[
                    "model_number",
                    "feature",
                    "coefficient",
                    "std_err",
                    "p_value",
                    "conf_low",
                    "conf_high",
                    "is_interaction",
                    "base_channel",
                    "seg_var",
                    "term_type",
                ]
            )
        ),
        "performance": pd.DataFrame(performance_rows),
        "meta": pd.DataFrame(meta_rows),
        "available_models": available_models,
        "selected_model_number": selected_model_number,
    }

    if (not return_all) or (not multi_model):
        return models[selected_model_number]

    return output


def train_lme_model(
    train_df,
    model_features,
    target_col,
    id_col,
    seg_cols=None,
    channel_cols=None,
    lme_config=None,
):
    seg_vars = _normalize_list(seg_cols)
    if seg_vars:
        formula_specs = create_eq(
            target_col=target_col,
            model_features=model_features,
            seg_cols=seg_vars,
            channel_cols=channel_cols,
            df=train_df,
            allow_segment_fallback=True,
            return_metadata=True,
        )
        if len(formula_specs) > 1:
            warnings.warn(
                "Multiple segment formulas were generated for LME. "
                "Using the first one; OLS multi-model mode keeps all formulas.",
                stacklevel=2,
            )
        formula = formula_specs[0]["formula"]
    else:
        formula_specs = create_eq(
            target_col=target_col,
            model_features=model_features,
            seg_cols=[],
            channel_cols=channel_cols,
            df=train_df,
            allow_segment_fallback=True,
            return_metadata=True,
        )
        formula = formula_specs[0]["formula"]

    fit_cfg = lme_config or {}
    model = smf.mixedlm(formula, train_df, groups=train_df[id_col])
    return model.fit(
        method=fit_cfg.get("fit_method", "lbfgs"),
        reml=bool(fit_cfg.get("reml", True)),
        maxiter=int(fit_cfg.get("maxiter", 200)),
    )


def train_model(
    train_df,
    model_type,
    model_features,
    target_col,
    id_col,
    seg_cols=None,
    channel_cols=None,
    lme_config=None,
    eq_mode: str = "channel_combo_multi_seg",
    max_interacted_channels: Optional[int] = None,
    multi_model: bool = True,
    return_all: bool = True,
    modeling_approach: str = DEFAULT_MODELING_APPROACH,
):
    model_type_normalized = str(model_type).strip().lower()
    normalized_approach = _normalize_modeling_approach(modeling_approach)

    if model_type_normalized == "ols":
        return train_ols_model(
            train_df=train_df,
            model_features=model_features,
            target_col=target_col,
            id_col=id_col,
            seg_cols=seg_cols,
            channel_cols=channel_cols,
            eq_mode=eq_mode,
            max_interacted_channels=max_interacted_channels,
            multi_model=multi_model,
            return_all=return_all,
            modeling_approach=normalized_approach,
        )

    if model_type_normalized == "lme":
        if normalized_approach == "by_segment":
            raise ValueError(
                "modeling_approach='by_segment' is currently supported only for OLS runs."
            )
        return train_lme_model(
            train_df=train_df,
            model_features=model_features,
            target_col=target_col,
            id_col=id_col,
            seg_cols=seg_cols,
            channel_cols=channel_cols,
            lme_config=lme_config,
        )

    raise ValueError(f"Unsupported model type '{model_type}'. Use 'ols' or 'lme'.")


def extract_model_results(model):
    params = model.fe_params if hasattr(model, "fe_params") else model.params
    std_err = getattr(model, "bse_fe", None)
    if std_err is None:
        std_err = getattr(model, "bse", pd.Series(dtype=float))
    p_values = getattr(model, "pvalues", pd.Series(dtype=float))
    conf_int = model.conf_int()

    rows = []
    for feature, coefficient in params.items():
        rows.append(
            {
                "feature": str(feature),
                "coefficient": float(coefficient),
                "std_err": float(std_err.get(feature, np.nan)),
                "p_value": float(p_values.get(feature, np.nan)),
                "ci_lower": float(conf_int.loc[feature, 0]) if feature in conf_int.index else np.nan,
                "ci_upper": float(conf_int.loc[feature, 1]) if feature in conf_int.index else np.nan,
            }
        )

    return pd.DataFrame(rows)


def fixed_effect_summary(result) -> pd.DataFrame:
    params = result.fe_params if hasattr(result, "fe_params") else result.params
    std_err = getattr(result, "bse_fe", None)
    if std_err is None:
        std_err = getattr(result, "bse", pd.Series(dtype=float))
    p_values = getattr(result, "pvalues", pd.Series(dtype=float))

    summary = pd.DataFrame(
        {
            "feature": params.index.astype(str),
            "coefficient": params.astype(float).values,
            "std_error": [float(std_err.get(feature, np.nan)) for feature in params.index],
            "p_value": [float(p_values.get(feature, np.nan)) for feature in params.index],
        }
    )
    summary["significance"] = pd.cut(
        summary["p_value"],
        bins=[-1, 0.001, 0.01, 0.05, 1],
        labels=["***", "**", "*", "ns"],
    )

    return summary


def trend_seasonality_insight(result) -> dict:
    params = result.fe_params if hasattr(result, "fe_params") else result.params
    return {
        "trend_per_period": float(params.get("time_idx", np.nan)),
        "seasonality_strength": float(
            np.sqrt(params.get("month_sin", 0.0) ** 2 + params.get("month_cos", 0.0) ** 2)
        ),
    }


def hcp_variability(result) -> dict:
    if hasattr(result, "cov_re") and result.cov_re is not None and not result.cov_re.empty:
        variance = float(result.cov_re.iloc[0, 0])
        interpretation = (
            "High variance indicates strong differences in baseline sales "
            "across entities, which supports using a mixed-effects specification."
        )
    else:
        variance = np.nan
        interpretation = (
            "Random-effect variance is not available for this model output. "
            "This is expected for OLS runs."
        )

    return {
        "hcp_random_intercept_variance": variance,
        "interpretation": interpretation,
    }


def _predict_in_sample(result, df: pd.DataFrame):
    fitted = getattr(result, "fittedvalues", None)
    if fitted is not None:
        fitted_series = pd.Series(fitted)
        if len(fitted_series) == len(df):
            return fitted_series.to_numpy(dtype=float)

    try:
        preds = result.predict(df)
    except Exception:
        preds = result.predict()

    return np.asarray(preds, dtype=float)


def model_performance(
    result,
    df,
    target_col,
    model_features=None,
    segment_col: str | None = None,
):
    _ = model_features

    y_full = pd.to_numeric(df[target_col], errors="coerce")
    preds_series = pd.Series(_predict_in_sample(result, df), index=df.index)
    valid_mask = preds_series.notna() & y_full.notna()
    if not valid_mask.any():
        raise ValueError("Unable to compute model performance because no valid predictions were produced.")

    y = y_full.loc[valid_mask].astype(float)
    preds = preds_series.loc[valid_mask].astype(float).to_numpy()

    output = {
        "r2": float(r2_score(y, preds)),
        "rmse": float(np.sqrt(mean_squared_error(y, preds))),
        "mean_actual": float(y.mean()),
        "mean_predicted": float(np.mean(preds)),
    }

    if hasattr(result, "fe_params") and hasattr(result, "cov_re") and result.cov_re is not None:
        fixed_pred = result.model.exog @ result.fe_params.values
        var_fixed = float(np.var(fixed_pred))
        var_random = float(result.cov_re.iloc[0, 0]) if not result.cov_re.empty else 0.0
        var_resid = float(result.scale)
        denom = var_fixed + var_random + var_resid
        if not np.isclose(denom, 0.0):
            output["marginal_r2"] = var_fixed / denom
            output["conditional_r2"] = (var_fixed + var_random) / denom
    elif hasattr(result, "params"):
        fixed_pred = result.model.exog @ result.params.values
        var_fixed = float(np.var(fixed_pred))
        var_resid = (
            float(result.mse_resid)
            if hasattr(result, "mse_resid")
            else float(getattr(result, "scale", np.nan))
        )
        denom = var_fixed + var_resid
        if not np.isclose(denom, 0.0):
            output["var_explained_proxy"] = var_fixed / denom

    if segment_col and segment_col in df.columns:
        segment_rows = []
        pred_series = preds_series.loc[valid_mask]
        for segment_value, segment_df in df.groupby(segment_col, dropna=False):
            segment_df = segment_df.loc[segment_df.index.intersection(pred_series.index)]
            if segment_df.empty:
                continue
            segment_preds = pred_series.loc[segment_df.index]
            segment_row = {
                "segment": "__missing__" if pd.isna(segment_value) else str(segment_value),
                "n_obs": int(len(segment_df)),
                "mean_actual": float(pd.to_numeric(segment_df[target_col], errors="coerce").mean()),
                "mean_predicted": float(segment_preds.mean()),
            }
            segment_actual = pd.to_numeric(segment_df[target_col], errors="coerce")
            if len(segment_df) > 1 and segment_actual.nunique() > 1:
                segment_row["r2"] = float(r2_score(segment_actual, segment_preds))
                segment_row["rmse"] = float(
                    np.sqrt(mean_squared_error(segment_actual, segment_preds))
                )
            else:
                segment_row["r2"] = np.nan
                segment_row["rmse"] = np.nan
            segment_rows.append(segment_row)
        output["segment_metrics"] = segment_rows

    return output


def _random_intercept_series(result, df: pd.DataFrame, id_col: str) -> pd.Series:
    """Return row-aligned random intercept contribution for each observation."""

    def _coerce_random_value(value) -> float:
        if hasattr(value, "iloc"):
            return float(value.iloc[0])
        if isinstance(value, dict):
            return float(next(iter(value.values())))
        if isinstance(value, (list, tuple, np.ndarray)):
            return float(value[0])
        return float(value)

    try:
        random_effects = {
            group: _coerce_random_value(value)
            for group, value in result.random_effects.items()
        }
    except Exception:
        random_effects = {}

    return df[id_col].map(random_effects).fillna(0.0)


def final_group_coefficients(result, model_features, id_col=None, group_label="__global__"):
    """Return fixed and random-adjusted coefficients with a schema that works for OLS and LME."""
    if hasattr(result, "fe_params") and hasattr(result, "random_effects"):
        fixed_intercept = float(
            result.fe_params.get("Intercept", result.fe_params.get("const", 0.0))
        )
        base_rows = []
        base_row = {
            "feature": "Intercept",
            "fixed_coef": fixed_intercept,
            "random_adjustment": 0.0,
            "final_coef": fixed_intercept,
        }
        if id_col:
            base_row[id_col] = group_label
        base_rows.append(base_row)

        for feature in model_features:
            fixed_val = float(result.fe_params.get(feature, 0.0))
            row = {
                "feature": feature,
                "fixed_coef": fixed_val,
                "random_adjustment": 0.0,
                "final_coef": fixed_val,
            }
            if id_col:
                row[id_col] = group_label
            base_rows.append(row)

        group_rows = []
        group_ids = list(getattr(result, "random_effects", {}).keys())
        random_intercepts = (
            _random_intercept_series(
                result=result,
                df=pd.DataFrame({id_col: group_ids}),
                id_col=id_col,
            )
            if id_col
            else pd.Series(dtype=float)
        )

        for group_value, random_intercept in zip(group_ids, random_intercepts):
            group_rows.append(
                {
                    id_col: group_value,
                    "feature": "Intercept",
                    "fixed_coef": fixed_intercept,
                    "random_adjustment": float(random_intercept),
                    "final_coef": fixed_intercept + float(random_intercept),
                }
            )
            for feature in model_features:
                fixed_val = float(result.fe_params.get(feature, 0.0))
                group_rows.append(
                    {
                        id_col: group_value,
                        "feature": feature,
                        "fixed_coef": fixed_val,
                        "random_adjustment": 0.0,
                        "final_coef": fixed_val,
                    }
                )

        return pd.DataFrame(base_rows + group_rows)

    params = result.params
    intercept_name = (
        "Intercept"
        if "Intercept" in params.index
        else ("const" if "const" in params.index else None)
    )
    intercept_value = float(params[intercept_name]) if intercept_name else 0.0

    rows = []
    intercept_row = {
        "feature": "Intercept",
        "fixed_coef": intercept_value,
        "random_adjustment": 0.0,
        "final_coef": intercept_value,
    }
    if id_col:
        intercept_row[id_col] = group_label
    rows.append(intercept_row)

    for feature in model_features:
        coef = float(params.get(feature, 0.0))
        row = {
            "feature": feature,
            "fixed_coef": coef,
            "random_adjustment": 0.0,
            "final_coef": coef,
        }
        if id_col:
            row[id_col] = group_label
        rows.append(row)

    return pd.DataFrame(rows)


_INTERACTION_TERM_PATTERNS = (
    re.compile(r"^(?P<base>[^:]+):(?P<segvar>[^\[]+)\[(?P<seglevel>.+)\]$"),
    re.compile(r"^(?P<segvar>[^\[]+)\[(?P<seglevel>.+)\]:(?P<base>[^:]+)$"),
)


def _term_to_channel(term: str) -> str:
    term = str(term).strip()
    for suffix in ["_sat", "_adstock"]:
        if term.endswith(suffix):
            return term[: -len(suffix)]
    return term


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
    else:
        base_feature = feature_str
        seg_var = "__overall__"
        seg_level = "__overall__"

    return {
        "feature": feature_str,
        "base_feature": base_feature,
        "channel": _term_to_channel(base_feature),
        "segment_var": seg_var,
        "segment_level": seg_level,
    }


def channel_contribution(
    result,
    df,
    model_features,
    time_col,
    id_col,
    coefficients_df: pd.DataFrame | None = None,
):
    """Return detailed and aggregated contribution views, including interaction terms."""
    _ = result
    coefficient_rows = []

    if coefficients_df is not None and not coefficients_df.empty:
        coefficient_rows = coefficients_df.to_dict("records")
    else:
        params = getattr(result, "fe_params", getattr(result, "params", pd.Series(dtype=float)))
        for feature, coefficient in params.items():
            coefficient_rows.append({"feature": feature, "coefficient": coefficient})

    rows = []
    for coefficient_row in coefficient_rows:
        feature = str(coefficient_row.get("feature", "")).strip()
        coefficient = float(coefficient_row.get("coefficient", 0.0))
        if not feature:
            continue

        parsed = _parse_feature_term(feature)
        seg_var = parsed["segment_var"]
        seg_level = parsed["segment_level"]

        if feature in {"Intercept", "const"}:
            scoped = df[[time_col, id_col]].copy()
            scoped["feature"] = feature
            scoped["channel"] = "intercept"
            scoped["segment_var"] = "__overall__"
            scoped["segment_level"] = "__overall__"
            scoped["contribution"] = coefficient
            rows.append(scoped)
            continue

        base_feature = parsed["base_feature"]
        if base_feature not in df.columns:
            continue

        if seg_var != "__overall__" and seg_var in df.columns:
            scope_mask = df[seg_var].astype(str) == str(seg_level)
        else:
            scope_mask = pd.Series(True, index=df.index)

        scoped = df.loc[scope_mask, [time_col, id_col, base_feature]].copy()
        if scoped.empty:
            continue

        scoped["feature"] = feature
        scoped["channel"] = parsed["channel"]
        scoped["segment_var"] = seg_var
        scoped["segment_level"] = seg_level
        scoped["contribution"] = coefficient * scoped[base_feature]
        rows.append(scoped.drop(columns=[base_feature]))

    contrib_ts = (
        pd.concat(rows, ignore_index=True)
        if rows
        else pd.DataFrame(
            columns=[
                time_col,
                id_col,
                "feature",
                "channel",
                "segment_var",
                "segment_level",
                "contribution",
            ]
        )
    )

    hcp_month_summary = (
        contrib_ts.groupby([id_col, time_col, "channel"], as_index=False)["contribution"]
        .sum()
        .rename(columns={"contribution": "sales_contribution"})
    )

    summary = (
        contrib_ts.groupby("channel", as_index=False)["contribution"]
        .sum()
        .rename(columns={"contribution": "sales_contribution"})
    )
    total = summary["sales_contribution"].sum()
    summary["percent"] = (
        0.0 if np.isclose(total, 0.0) else 100.0 * summary["sales_contribution"] / total
    )

    return contrib_ts, summary, hcp_month_summary


def segment_channel_contribution(
    contrib_ts: pd.DataFrame,
    df: pd.DataFrame,
    id_col: str,
    segment_col: str | None,
) -> pd.DataFrame:
    """Aggregate channel contribution by segment."""
    if not segment_col or segment_col not in df.columns:
        return pd.DataFrame(
            columns=[
                segment_col or "segment",
                "channel",
                "sales_contribution",
                "percent_within_segment",
            ]
        )

    mapping = df[[id_col, segment_col]].dropna(subset=[id_col]).drop_duplicates(subset=[id_col])
    merged = contrib_ts.merge(mapping, on=id_col, how="left")
    segment_summary = (
        merged.groupby([segment_col, "channel"], dropna=False)["contribution"]
        .sum()
        .reset_index(name="sales_contribution")
    )
    denom = segment_summary.groupby(segment_col)["sales_contribution"].transform("sum")
    segment_summary["percent_within_segment"] = np.where(
        denom != 0,
        100 * segment_summary["sales_contribution"] / denom,
        0.0,
    )

    return segment_summary


def channel_roi(contribution_df, cost_dict, feature_df=None):
    roi = contribution_df.copy()
    base_df = feature_df.copy() if feature_df is not None else pd.DataFrame()
    if roi.empty:
        return pd.DataFrame(
            columns=["channel", "sales_contribution", "percent", "cost", "spend", "roi"]
        )

    promo_mask = pd.Series(False, index=roi.index)
    for key in cost_dict.keys():
        promo_mask = promo_mask | roi["channel"].astype(str).str.startswith(str(key))
    roi = roi[promo_mask].copy()

    for key, value in cost_dict.items():
        roi.loc[roi["channel"].astype(str).str.startswith(str(key)), "cost"] = float(value)

    roi["spend"] = np.nan
    if not base_df.empty:
        for idx, channel in roi["channel"].items():
            activity_col = None
            for candidate in [str(channel), f"{channel}_sat", f"{channel}_adstock"]:
                if candidate in base_df.columns:
                    activity_col = candidate
                    break
            if activity_col is None:
                continue
            unit_cost = pd.to_numeric(roi.at[idx, "cost"], errors="coerce")
            if pd.isna(unit_cost):
                continue
            activity = pd.to_numeric(base_df[activity_col], errors="coerce").fillna(0).sum()
            roi.at[idx, "spend"] = float(activity) * float(unit_cost)

    roi["roi"] = np.where(
        pd.to_numeric(roi["spend"], errors="coerce") > 0,
        roi["sales_contribution"] / roi["spend"],
        np.nan,
    )
    return roi.sort_values("roi", ascending=False)


def update_fac(coeff_df, adstock_lambda, adstock_months=None, horizon=12):
    coeff_df = coeff_df.copy()

    lt_factors = []
    for _, row in coeff_df.iterrows():
        parsed = _parse_feature_term(str(row["feature"]))
        channel = parsed["channel"]
        base_feature = parsed.get("base_feature", "")
        requires_adstock = str(base_feature).endswith("_sat") or str(base_feature).endswith("_adstock")

        if channel not in adstock_lambda:
            if requires_adstock:
                warnings.warn(f"No adstock_lambda for {channel}. Using lt_factor=1.", stacklevel=2)
            lt_factors.append(1.0)
            continue

        lam = adstock_lambda[channel]

        current_horizon = horizon
        if isinstance(adstock_months, dict):
            current_horizon = adstock_months.get(channel, horizon)
        elif adstock_months is not None:
            current_horizon = adstock_months

        current_horizon = int(current_horizon)

        # A zero horizon means "no carryover", so preserve the same-period effect.
        if current_horizon <= 0:
            lt_factor = 1.0
        elif np.isclose(1 - lam, 0):
            lt_factor = current_horizon
        else:
            lt_factor = (1 - lam**current_horizon) / (1 - lam)

        lt_factors.append(lt_factor)

    coeff_df["lt_factor"] = lt_factors
    coeff_df["updated_coef"] = coeff_df["coefficient"] * coeff_df["lt_factor"]

    return coeff_df


def residuals_df(result, df, target_col):
    preds = _predict_in_sample(result, df)
    residuals = df[target_col].astype(float) - preds
    return pd.DataFrame(
        {"actual": df[target_col].astype(float), "predicted": preds, "residual": residuals}
    )


def _coerce_model_key(model_number: int, value):
    if not isinstance(value, dict):
        return None
    if model_number in value:
        return model_number
    model_str = str(model_number)
    if model_str in value:
        return model_str
    return None


def _resolve_corrf_for_model(corrf_dict: dict, selected_model_number: int) -> dict:
    if not isinstance(corrf_dict, dict):
        return {}

    key = _coerce_model_key(selected_model_number, corrf_dict)
    if key is not None and isinstance(corrf_dict.get(key), dict):
        return corrf_dict[key]

    if corrf_dict and all(not isinstance(v, dict) for v in corrf_dict.values()):
        return corrf_dict

    return {}


def _resolve_response_meta_for_model(channel_response_meta: dict, selected_model_number: int) -> dict:
    if not isinstance(channel_response_meta, dict):
        return {}
    by_model = channel_response_meta.get("by_model")
    if isinstance(by_model, dict):
        key = _coerce_model_key(selected_model_number, by_model)
        if key is not None and isinstance(by_model.get(key), dict):
            return by_model[key]
    return channel_response_meta if "by_feature" in channel_response_meta else {}


def generate_lmm_results(
    model_bundle,
    df_full,
    channel_cols,
    cost_dict,
    target_col,
    model_features,
    month_col,
    id_col,
    segment_col,
    adstock_lambda,
    adstock_months,
):
    segment_col_name = (
        segment_col[0]
        if isinstance(segment_col, list) and len(segment_col) > 0
        else segment_col
    )

    if isinstance(model_bundle, dict) and "models" in model_bundle:
        available_models = sorted(model_bundle.get("models", {}).keys())
        if not available_models:
            raise ValueError("No fitted models available in multi-model result bundle.")

        selected_model_number = int(
            model_bundle.get("selected_model_number", available_models[0])
        )
        if selected_model_number not in model_bundle["models"]:
            selected_model_number = int(available_models[0])

        selected_result = model_bundle["models"][selected_model_number]
        performance = (
            model_bundle.get("performance", pd.DataFrame()).copy()
            if isinstance(model_bundle.get("performance"), pd.DataFrame)
            else pd.DataFrame()
        )
        final_coefficients = (
            model_bundle.get("coefficients", pd.DataFrame()).copy()
            if isinstance(model_bundle.get("coefficients"), pd.DataFrame)
            else pd.DataFrame()
        )
        models_meta = (
            model_bundle.get("meta", pd.DataFrame()).copy()
            if isinstance(model_bundle.get("meta"), pd.DataFrame)
            else pd.DataFrame()
        )
    else:
        selected_result = model_bundle
        selected_model_number = 0
        performance = pd.DataFrame([_build_performance_row(selected_result, selected_model_number)])
        fallback_formula_specs = create_eq(
            target_col=target_col,
            model_features=model_features,
            seg_cols=segment_col,
            channel_cols=channel_cols,
            df=df_full,
            allow_segment_fallback=True,
            return_metadata=True,
        )
        fallback_formula_spec = (
            fallback_formula_specs[0]
            if fallback_formula_specs
            else {
                "formula": f"{target_col} ~ 1",
                "segment_var_used": None,
                "seg_vars_used": [],
                "detected_channel_terms": [],
                "detected_lag_terms": [],
                "detected_global_controls": [],
                "interacted_channels": [],
                "interacted_lags": [],
                "dropped_missing_features": [],
                "dropped_all_null_features": [],
                "dropped_zero_variance_features": [],
                "segmentation_applied": False,
                "segment_fallback_reason": "Unable to infer a segmented formula specification.",
                "segment_context": {
                    "seg_vars": [],
                    "channels_interacted": [],
                    "interacted_lags": [],
                    "interacted_terms": [],
                    "global_controls": [],
                    "segment_main_effects": [],
                    "segmentation_applied": False,
                    "fallback_reason": "Unable to infer a segmented formula specification.",
                },
            }
        )
        final_coefficients = _build_coefficients_df(
            result=selected_result,
            model_number=selected_model_number,
            channel_terms=_resolve_channel_features(model_features, channel_cols),
            seg_cols=segment_col,
        )
        models_meta = pd.DataFrame(
            [_build_model_meta_row(selected_model_number, fallback_formula_spec)]
        )

    if "model_number" not in final_coefficients.columns:
        final_coefficients["model_number"] = int(selected_model_number)

    if not models_meta.empty and "model_number" in models_meta.columns:
        models_meta = models_meta.copy()
        models_meta["selected_model_number"] = int(selected_model_number)
        model_number_series = pd.to_numeric(models_meta["model_number"], errors="coerce").astype("Int64")
        models_meta["is_selected_model"] = model_number_series == int(selected_model_number)

        meta_cols = [
            column
            for column in [
                "model_number",
                "formula",
                "segment",
                "selected_model_number",
                "is_selected_model",
                "modeling_approach",
                "segment_var_used",
                "seg_vars_used",
                "segment_levels",
                "successful_segment_levels",
                "failed_segment_levels",
                "segment_formulas",
                "interacted_channels",
                "interacted_lags",
                "detected_channel_terms",
                "detected_lag_terms",
                "global_controls",
                "dropped_missing_features",
                "dropped_all_null_features",
                "dropped_zero_variance_features",
                "segmentation_applied",
                "segment_fallback_reason",
                "segment_context",
                "status",
                "error",
            ]
            if column in models_meta.columns
        ]
        if meta_cols:
            final_coefficients = final_coefficients.merge(
                models_meta[meta_cols].drop_duplicates(subset=["model_number"]),
                on="model_number",
                how="left",
            )
            if "segment" not in final_coefficients.columns:
                segment_left = final_coefficients.get("segment_x")
                segment_right = final_coefficients.get("segment_y")
                if segment_left is not None or segment_right is not None:
                    if segment_left is None:
                        final_coefficients["segment"] = segment_right
                    elif segment_right is None:
                        final_coefficients["segment"] = segment_left
                    else:
                        final_coefficients["segment"] = segment_left.fillna(segment_right)
            drop_segment_suffixes = [
                column for column in ["segment_x", "segment_y"] if column in final_coefficients.columns
            ]
            if drop_segment_suffixes:
                final_coefficients = final_coefficients.drop(columns=drop_segment_suffixes)

    lt_coefficients = update_fac(
        final_coefficients.copy(),
        adstock_lambda=adstock_lambda,
        adstock_months=adstock_months,
    )
    feature_df = df_full.copy()

    selected_coefficients = final_coefficients.loc[
        pd.to_numeric(final_coefficients["model_number"], errors="coerce") == selected_model_number
    ].copy()
    if selected_coefficients.empty:
        selected_coefficients = final_coefficients.copy()

    selected_formula = None
    selected_model_meta = {}
    if not models_meta.empty and "model_number" in models_meta.columns:
        selected_meta_rows = models_meta.loc[
            pd.to_numeric(models_meta["model_number"], errors="coerce") == selected_model_number
        ]
        if not selected_meta_rows.empty:
            selected_model_meta = selected_meta_rows.iloc[0].to_dict()
            selected_formula = selected_model_meta.get("formula")

    selected_df = df_full.copy()
    selected_segment = selected_model_meta.get("segment")
    if (
        selected_segment is not None
        and segment_col_name
        and segment_col_name in df_full.columns
    ):
        selected_df = df_full.loc[
            df_full[segment_col_name].astype(str) == str(selected_segment)
        ].copy()
        if selected_df.empty:
            selected_df = df_full.copy()

    selected_metrics = model_performance(
        result=selected_result,
        df=selected_df,
        target_col=target_col,
        model_features=model_features,
        segment_col=segment_col_name,
    )
    if not performance.empty and "model_number" in performance.columns:
        selected_perf_rows = performance.loc[
            pd.to_numeric(performance["model_number"], errors="coerce") == selected_model_number
        ].to_dict("records")
        if selected_perf_rows:
            for key, value in selected_perf_rows[0].items():
                selected_metrics.setdefault(key, value)

    lmm_performance = {
        **selected_metrics,
        "selected_model_number": int(selected_model_number),
        "selected_formula": selected_formula,
        "modeling_approach": selected_model_meta.get(
            "modeling_approach",
            DEFAULT_MODELING_APPROACH,
        ),
        "all_models_performance": performance.to_dict("records"),
        "available_models": sorted(
            pd.to_numeric(final_coefficients["model_number"], errors="coerce")
            .dropna()
            .astype(int)
            .unique()
            .tolist()
        ),
    }
    lmm_performance["segment_context"] = (
        _parse_debug_dict(selected_model_meta.get("segment_context"))
        if selected_model_meta.get("segment_context") is not None
        else (
            infer_segment_context_from_formula(selected_formula)
            if selected_formula
            else {
                "seg_vars": [],
                "channels_interacted": [],
                "interacted_lags": [],
                "interacted_terms": [],
                "global_controls": [],
                "segment_main_effects": [],
            }
        )
    )

    lmm_fixed_effects = fixed_effect_summary(selected_result)
    if not lmm_fixed_effects.empty:
        lmm_fixed_effects["model_number"] = int(selected_model_number)

    lmm_trend_seasonality = trend_seasonality_insight(selected_result)
    lmm_hcp_variability = hcp_variability(selected_result)
    lmm_residuals = residuals_df(selected_result, selected_df, target_col)

    contrib_ts, contrib_summary, contrib_hcp_month = channel_contribution(
        result=selected_result,
        df=selected_df,
        model_features=model_features,
        time_col=month_col,
        id_col=id_col,
        coefficients_df=selected_coefficients,
    )
    contrib_segment_summary = segment_channel_contribution(
        contrib_ts=contrib_ts,
        df=selected_df,
        id_col=id_col,
        segment_col=segment_col_name,
    )
    lmm_roi = channel_roi(
        contribution_df=contrib_summary,
        cost_dict=cost_dict,
        feature_df=selected_df,
    )

    model_results_json = {
        "meta": {
            "model_type": (
                "LME"
                if hasattr(selected_result, "fe_params") and hasattr(selected_result, "cov_re")
                else "OLS"
            ),
            "n_obs": int(len(selected_df)),
            "n_entities": int(selected_df[id_col].nunique()) if id_col in selected_df.columns else None,
            "target": target_col,
            "selected_model_number": int(selected_model_number),
            "selected_formula": selected_formula,
            "segment_context": lmm_performance["segment_context"],
        },
        "performance": lmm_performance,
        "trend_seasonality": lmm_trend_seasonality,
        "hcp_variability": lmm_hcp_variability,
        "selected_model_meta": selected_model_meta,
    }

    return (
        performance,
        final_coefficients,
        lt_coefficients,
        feature_df,
        models_meta,
        lmm_performance,
        lmm_fixed_effects,
        final_coefficients,
        contrib_ts,
        lmm_roi,
        lmm_trend_seasonality,
        lmm_hcp_variability,
        lmm_residuals,
        contrib_summary,
        contrib_ts,
        contrib_hcp_month,
        contrib_segment_summary,
        model_results_json,
    )


def build_model_results_csv(
    performance: pd.DataFrame,
    final_coefficients: pd.DataFrame,
    channel_cols: list[str] | None,
    feature_df: pd.DataFrame | None,
    target_col: str,
    id_col: str,
    month_col: str,
    segment_col: str | None,
    cost_dict: dict | None,
    reach_dict: dict | None = None,
) -> pd.DataFrame:
    """Build a flat CSV-friendly model summary."""
    coeff_df = final_coefficients.copy() if final_coefficients is not None else pd.DataFrame()
    perf_df = performance.copy() if performance is not None else pd.DataFrame()
    base_df = feature_df.copy() if feature_df is not None else pd.DataFrame()
    unit_costs = cost_dict if isinstance(cost_dict, dict) else {}
    reach_assumptions = reach_dict if isinstance(reach_dict, dict) else {}

    if coeff_df.empty:
        return pd.DataFrame(
            columns=[
                "model_number",
                "segment",
                "variable",
                "coefficient",
                "p_value",
                "is_intercept",
                "is_channel_variable",
                "impacted_sales",
                "activity",
                "reach",
                "time_period",
                "pre_outlier",
                "roi",
                "mroi",
                "spend",
                "r2",
                "adj_r2",
            ]
        )

    channel_set = set(_normalize_list(channel_cols))

    if month_col in base_df.columns:
        base_df[month_col] = pd.to_datetime(base_df[month_col], errors="coerce")

    def _resolve_subset(df: pd.DataFrame, parsed_term: dict) -> pd.DataFrame:
        if df.empty:
            return df
        seg_var = parsed_term.get("segment_var")
        seg_level = parsed_term.get("segment_level")
        if (
            seg_var
            and seg_level
            and seg_var != "__overall__"
            and seg_level != "__overall__"
            and seg_var in df.columns
        ):
            return df[df[seg_var].astype(str) == str(seg_level)]
        if segment_col and segment_col in df.columns and seg_level not in {"__overall__", None}:
            return df[df[segment_col].astype(str) == str(seg_level)]
        return df

    def _time_period(subset_df: pd.DataFrame) -> float:
        if subset_df.empty or month_col not in subset_df.columns:
            return np.nan
        return float(subset_df[month_col].dropna().nunique())

    def _reach_for_term(parsed_term: dict, subset_df: pd.DataFrame) -> float:
        channel = parsed_term.get("channel")
        base_feature = parsed_term.get("base_feature")

        if subset_df.empty or id_col not in subset_df.columns:
            return np.nan

        activity_col = None
        for candidate in [channel, base_feature]:
            if candidate and candidate in subset_df.columns:
                activity_col = candidate
                break

        if activity_col is not None:
            active_subset = subset_df.loc[subset_df[activity_col].fillna(0) > 0]
            if not active_subset.empty:
                return float(active_subset[id_col].nunique())

        channel_reach = reach_assumptions.get(channel, np.nan)
        seg_level = parsed_term.get("segment_level")
        if isinstance(channel_reach, dict):
            if seg_level not in {None, "__overall__"} and seg_level in channel_reach:
                return float(channel_reach[seg_level])
            if "default" in channel_reach:
                return float(channel_reach["default"])
            return np.nan
        if not pd.isna(channel_reach):
            return float(channel_reach)
        return np.nan

    rows = []
    for row in coeff_df.itertuples(index=False):
        feature = str(getattr(row, "feature", "")).strip()
        parsed = _parse_feature_term(feature)
        segment = (
            "National"
            if parsed["segment_var"] == "__overall__"
            else f"{parsed['segment_var']}={parsed['segment_level']}"
        )
        is_intercept = feature in {"Intercept", "const"}
        subset = _resolve_subset(base_df, parsed)
        sales = (
            float(subset[target_col].sum())
            if (not subset.empty and target_col in subset.columns)
            else np.nan
        )
        n_hcp = (
            float(subset[id_col].nunique())
            if (not subset.empty and id_col in subset.columns)
            else np.nan
        )
        time_period = _time_period(subset)
        pre_outlier = (
            float(time_period * n_hcp)
            if not (pd.isna(time_period) or pd.isna(n_hcp))
            else np.nan
        )

        activity = np.nan
        spend = np.nan
        roi = np.nan
        mroi = np.nan
        reach = np.nan
        coefficient = float(getattr(row, "coefficient", np.nan))

        if parsed["channel"] in channel_set:
            activity_col = parsed["channel"]
            if activity_col not in subset.columns and parsed.get("base_feature") in subset.columns:
                activity_col = parsed["base_feature"]
            if activity_col in subset.columns and not subset.empty:
                activity = float(subset[activity_col].sum())
            else:
                activity = 0.0

            reach = _reach_for_term(parsed, subset)
            unit_cost = float(unit_costs.get(parsed["channel"], np.nan))
            spend = float(activity * unit_cost) if not pd.isna(unit_cost) else np.nan
            impacted_sales = float(sales * coefficient) if not pd.isna(sales) else np.nan
            roi = (
                float(impacted_sales / spend)
                if (not pd.isna(spend) and spend > 0)
                else np.nan
            )
            mroi = (
                float(coefficient / unit_cost)
                if (not pd.isna(unit_cost) and unit_cost > 0)
                else np.nan
            )
        else:
            impacted_sales = float(sales * coefficient) if not pd.isna(sales) else np.nan

        rows.append(
            {
                "model_number": int(getattr(row, "model_number", 0)),
                "segment": segment,
                "variable": feature,
                "coefficient": coefficient,
                "p_value": float(getattr(row, "p_value", np.nan)),
                "is_intercept": bool(is_intercept),
                "is_channel_variable": parsed["channel"] in channel_set,
                "impacted_sales": impacted_sales,
                "activity": activity,
                "reach": reach,
                "time_period": time_period,
                "pre_outlier": pre_outlier,
                "roi": roi,
                "mroi": mroi,
                "spend": spend,
            }
        )

    out = pd.DataFrame(rows)

    if not perf_df.empty and "model_number" in perf_df.columns:
        perf_small = perf_df[
            [column for column in ["model_number", "r2", "adj_r2"] if column in perf_df.columns]
        ].copy()
        perf_small["model_number"] = pd.to_numeric(
            perf_small["model_number"], errors="coerce"
        ).astype("Int64")
        out["model_number"] = pd.to_numeric(out["model_number"], errors="coerce").astype(
            "Int64"
        )
        out = out.merge(perf_small, on="model_number", how="left")
        out["model_number"] = out["model_number"].astype(int)
    else:
        out["r2"] = np.nan
        out["adj_r2"] = np.nan

    return out[
        [
            "model_number",
            "segment",
            "variable",
            "coefficient",
            "p_value",
            "is_intercept",
            "is_channel_variable",
            "impacted_sales",
            "activity",
            "reach",
            "time_period",
            "pre_outlier",
            "roi",
            "mroi",
            "spend",
            "r2",
            "adj_r2",
        ]
    ]
