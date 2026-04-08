import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path
import json
from ui import apply_enterprise_theme, render_hero, section_header

st.set_page_config(
    page_title="MMM Results Dashboard",
    layout="wide"
)

apply_enterprise_theme()
render_hero("Marketing Mix Model Results", "Executive-ready diagnostics, contribution signals, and ROI evidence.")
DATA_DIR = Path.cwd().parent / "Data" / "08_reporting"
# DATA_DIR = Path("Data/08_reporting")

# -----------------------------
# Utility loaders
# -----------------------------
# @st.cache_data
def load_parquet(name):
    return pd.read_parquet(DATA_DIR / name)
# @st.cache_data
def load_json(name):
    with open(DATA_DIR / name, "r") as f:
        return json.load(f)
performance = load_json("lmm_performance.json")
variability = load_json("lmm_hcp_variability.json")
trend = load_json("lmm_trend_seasonality.json")
# -----------------------------
# Load datasets
# -----------------------------
fixed_effects =  load_parquet("lmm_fixed_effects.parquet")
# contribution = load_parquet("lmm_contribution.parquet")
contribution_ts = load_parquet("lmm_contribution_ts.parquet")
contribution_summary = load_parquet("lmm_contribution_summary.parquet")
roi = load_parquet("lmm_roi.parquet")
residuals = load_parquet("lmm_residuals.parquet")

# =====================================================
# 1️⃣ MODEL PERFORMANCE
# =====================================================

section_header("1️⃣ Model Performance", "Core fit statistics for the deployed model.")

c1, c2, c3, c4 = st.columns(4)

c1.metric("R²", f"{performance['r2']:.3f}")
c2.metric("RMSE", f"{performance['rmse']:.2f}")
c3.metric("Mean Actual Sales", f"{performance['mean_actual']:.2f}")
c4.metric("Mean Predicted Sales", f"{performance['mean_predicted']:.2f}")

st.info(
    "The model explains variation in sales while accounting for "
    "both promotional activity and HCP-level differences."
)


# =====================================================
# 2️⃣ FIXED EFFECTS (PROMOTIONAL IMPACT)
# =====================================================
section_header("2️⃣ Promotional Channel Impact", "Coefficient-level impact and significance across channels.")

# Optional: remove non-promo features
exclude = ["Intercept", "time_idx", "month_sin", "month_cos"]

plot_df = fixed_effects[
    ~fixed_effects["feature"].isin(exclude)
].sort_values("coefficient")

fig = px.bar(
    plot_df,
    x="coefficient",
    y="feature",
    orientation="h",
    error_x="std_error",
    color="significance",
    title="Incremental Impact of Promotional Channels",
    labels={
        "coefficient": "Effect Size (Incremental Sales)",
        "feature": "Promotional Channel"
    }
)

fig.update_layout(
    legend_title_text="Statistical Significance",
    bargap=0.2
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Coefficients represent the incremental impact of each promotional channel "
    "after accounting for carryover, saturation, trend, seasonality, and HCP-level effects."
)



# =====================================================
# 3️⃣ CHANNEL CONTRIBUTION
# =====================================================
section_header("3️⃣ Contribution to Sales", "Time-series and aggregate contribution views.")

col1, col2 = st.columns([2, 1])

with col1:
    fig = px.area(
        contribution_ts,
        x=contribution_ts.columns[0],
        y="contribution",
        color="channel",
        title="Monthly Sales Contribution by Channel"
    )
    st.plotly_chart(fig, use_container_width=True)

with col2:
    fig = px.pie(
        contribution_summary,
        names="channel",
        values="sales_contribution",
        title="Total Contribution Share"
    )
    st.plotly_chart(fig, use_container_width=True)


# =====================================================
# 4️⃣ ROI ANALYSIS
# =====================================================
section_header("4️⃣ ROI & Spend Efficiency", "Channel return benchmarks and spend quality.")

roi_sorted = roi.sort_values("roi", ascending=False)

fig = px.bar(
    roi_sorted,
    x="roi",
    y="channel",
    orientation="h",
    title="Return on Investment by Channel",
    text="roi"
)
st.plotly_chart(fig, use_container_width=True)

st.success(
    "✅ Channels with **ROI > 1** generate more revenue than cost."
)

# =====================================================
# 5️⃣ TREND & SEASONALITY
# =====================================================

section_header("5️⃣ Trend & Seasonality", "Baseline structural components affecting sales.")

c1, c2 = st.columns(2)

c1.metric(
    "Underlying Trend (per period)",
    f"{trend['trend_per_period']:.3f}"
)

c2.metric(
    "Seasonality Strength",
    f"{trend['seasonality_strength']:.3f}"
)

st.caption(
    "Trend captures baseline growth over time, while seasonality strength "
    "quantifies recurring monthly prescribing patterns."
)


# =====================================================
# 6️⃣ HCP VARIABILITY
# =====================================================

section_header("6️⃣ HCP-Level Variability", "Random-effect variability across HCP entities.")

st.metric(
    "Random Intercept Variance",
    f"{variability['hcp_random_intercept_variance']:.3f}"
)

st.info(variability["interpretation"])

# =====================================================
# 7️⃣ MODEL DIAGNOSTICS
# =====================================================
section_header("7️⃣ Model Diagnostics", "Residual health checks and distribution behavior.")

col1, col2 = st.columns(2)

with col1:
    fig = px.scatter(
        residuals,
        x="predicted",
        y="residual",
        title="Residuals vs Fitted Values"
    )
    st.plotly_chart(fig, use_container_width=True)

with col2:
    fig = px.histogram(
        residuals,
        x="residual",
        nbins=50,
        title="Residual Distribution"
    )
    st.plotly_chart(fig, use_container_width=True)

# =====================================================
# 8️⃣ DOWNLOADS
# =====================================================
section_header("⬇️ Download Results", "Export governed artifacts for offline analysis.")

download_map = {
    "Channel Contribution": "lmm_contribution.parquet",
    "ROI Table": "lmm_roi.parquet",
    "Fixed Effects": "lmm_fixed_effects.parquet"
}

for label, file in download_map.items():
    with open(DATA_DIR / file, "rb") as f:
        st.download_button(
            label=f"Download {label}",
            data=f,
            file_name=file,
            mime="application/octet-stream"
        )
