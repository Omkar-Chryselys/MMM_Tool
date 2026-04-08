import pandas as pd
import numpy as np

from mmx_tool.pipelines.modeling.node import _parse_feature_term, saturation_derivative


def _select_model_result(model):

    if isinstance(model, dict) and "models" in model:

        models = model.get("models", {})

        if not models:
            raise ValueError("No fitted models available in model bundle.")

        selected_model_number = model.get("selected_model_number")

        if selected_model_number in models:
            return models[selected_model_number]

        if 0 in models:
            return models[0]

        first_key = sorted(models.keys())[0]

        return models[first_key]

    return model


# -------------------------------------------------
# ROI
# -------------------------------------------------

def compute_roi(
    feature_df: pd.DataFrame,
    model,
    channel_cols: list[str],
    promo_cost_assumptions: dict,
):

    selected_model = _select_model_result(model)

    coefs = selected_model.params

    rows = []
    for ch in channel_cols:
        incremental_sales = 0.0
        found_term = False

        for feature, coefficient in coefs.items():
            parsed = _parse_feature_term(feature)
            if parsed["channel"] != ch:
                continue

            base_feature = parsed["base_feature"]
            if base_feature not in feature_df.columns:
                continue

            if (
                parsed["segment_var"] != "__overall__"
                and parsed["segment_var"] in feature_df.columns
            ):
                scope_mask = (
                    feature_df[parsed["segment_var"]].astype(str)
                    == str(parsed["segment_level"])
                )
            else:
                scope_mask = pd.Series(True, index=feature_df.index)

            scoped = feature_df.loc[scope_mask, base_feature]
            if scoped.empty:
                continue

            incremental_sales += float((scoped.astype(float) * float(coefficient)).sum())
            found_term = True

        if not found_term:
            continue

        unit_cost = promo_cost_assumptions.get(ch, 1.0)
        spend = (
            float(feature_df[ch].sum()) * float(unit_cost)
            if ch in feature_df.columns
            else np.nan
        )

        rows.append(
            {
                "channel": ch,
                "incremental_sales": incremental_sales,
                "spend": spend,
                "ROI": incremental_sales / spend if spend > 0 else np.nan,
            }
        )

    return pd.DataFrame(rows)


# -------------------------------------------------
# MARGINAL ROI
# -------------------------------------------------

def compute_marginal_roi(
    feature_df: pd.DataFrame,
    model,
    saturation_alpha: dict,
    saturation_method: dict,
    channel_cols: list[str],
):

    selected_model = _select_model_result(model)

    coefs = selected_model.params

    rows = []
    for ch in channel_cols:
        alpha = saturation_alpha.get(ch, 1.0)
        method = str((saturation_method or {}).get(ch, "log"))
        activity_feature = f"{ch}_adstock"
        activity_col = activity_feature if activity_feature in feature_df.columns else ch
        if activity_col not in feature_df.columns:
            continue

        weighted_marginal_roi = 0.0
        total_weight = 0.0

        for feature, coefficient in coefs.items():
            parsed = _parse_feature_term(feature)
            if parsed["channel"] != ch:
                continue

            if (
                parsed["segment_var"] != "__overall__"
                and parsed["segment_var"] in feature_df.columns
            ):
                scope_mask = (
                    feature_df[parsed["segment_var"]].astype(str)
                    == str(parsed["segment_level"])
                )
            else:
                scope_mask = pd.Series(True, index=feature_df.index)

            scoped = feature_df.loc[scope_mask, activity_col]
            if scoped.empty:
                continue

            avg_activity = float(scoped.mean())
            weight = float(scoped.fillna(0).sum())
            marginal_roi = float(coefficient) * saturation_derivative(
                avg_activity,
                alpha=alpha,
                method=method,
            )
            weighted_marginal_roi += marginal_roi * max(weight, 1.0)
            total_weight += max(weight, 1.0)

        if np.isclose(total_weight, 0.0):
            continue

        rows.append(
            {
                "channel": ch,
                "marginal_roi": weighted_marginal_roi / total_weight,
            }
        )

    return pd.DataFrame(rows)
