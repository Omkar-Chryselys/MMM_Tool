import streamlit as st
import yaml
from pathlib import Path
from kedro.framework.session import KedroSession
from kedro.framework.startup import bootstrap_project
from ui import apply_enterprise_theme, render_hero, section_header

def sync_channel_parameters(parameters: dict, channels: list[str]) -> dict:
    channels = list(dict.fromkeys(channels))

    existing_adstock = parameters.get("adstock_lambda", {})
    existing_cost = parameters.get("promo_cost_assumptions", {})
    existing_saturation = parameters.get("saturation", {})

    parameters["channel_cols"] = channels
    parameters["adstock_lambda"] = {
        ch: float(existing_adstock.get(ch, 0.5))
        for ch in channels
    }
    parameters["promo_cost_assumptions"] = {
        ch: float(existing_cost.get(ch, 1.0))
        for ch in channels
    }
    default_saturation = existing_saturation.get("default", {"method": "log", "c": 0.5})
    parameters["saturation"] = {
        "default": {
            "method": default_saturation.get("method", "log"),
            "c": float(default_saturation.get("c", 0.5)),
        },
        **{
            ch: {
                "method": existing_saturation.get(ch, {}).get("method", default_saturation.get("method", "log")),
                "c": float(existing_saturation.get(ch, {}).get("c", default_saturation.get("c", 0.5))),
            }
            for ch in channels
        },
    }
    parameters.setdefault("model_features", [f"{ch}_adstock" for ch in channels])

    return parameters


@st.cache_data
def get_feature_dataset(_session):
    df = _session.load_context().catalog.load("feature_mmm_data")
    return df

PROJECT_ROOT = Path.cwd()
PARAMS_PATH = PROJECT_ROOT.parent / "conf" / "base" / "parameters.yml"
col1, col2 = st.columns([8, 3])

with col2:
    if st.button("🔄 Refresh parameters"):
        with open(PARAMS_PATH, "r") as f:
            st.session_state["params"] = yaml.safe_load(f)

apply_enterprise_theme()
render_hero("Step 2 · Parameter Studio", "Configure transformations, costs, and model features with governed controls.")

# Initialize session state with defaults
if "promo_columns" not in st.session_state:
    st.session_state["promo_columns"] = []
    print("Initialising promo again")
if "target_column" not in st.session_state:
    st.session_state["target_column"] = None
    print("Initialising target again")
if "columns_saved" not in st.session_state:
    st.session_state["columns_saved"] = False

if not st.session_state.get("columns_saved", False):
    st.warning("⚠️ Please go to Step 1 and save your target and promotional columns first!")
    st.stop()

promo_cols = st.session_state.get('promo_columns', [])
if not promo_cols:
    st.error("No promotional columns found. Please go back to Step 1.")
    st.stop()




session=st.session_state.get('kedro_session', None)

# -----------------------------
# Load existing parameters
# -----------------------------
if not PARAMS_PATH.exists():
    st.error(f"Parameters file not found at {PARAMS_PATH}")
    st.stop()

if "params" not in st.session_state:
    with open(PARAMS_PATH, "r") as f:
        st.session_state["params"] = yaml.safe_load(f)

params = st.session_state["params"]
params = sync_channel_parameters(params, promo_cols)
st.session_state["params"] = params

st.success("Loaded Kedro parameters successfully")



# ======================================================
# Adstock Lambda
# ======================================================
section_header("Adstock Lambda", "Tune carry-over intensity per promotional channel.")

for channel in promo_cols:
    value = params["adstock_lambda"][channel]
    params["adstock_lambda"][channel] = st.slider(
        f"{channel} adstock lambda",
        min_value=0.0,
        max_value=1.0,
        value=float(value),
        step=0.01
    )

# ======================================================
# Saturation Alpha
# ======================================================
@st.cache_data
def load_raw_data(_session):
    return _session.load_context().catalog.load("cleaned_promotional_data")

@st.cache_data
def load_feature_data(_session):
    return _session.load_context().catalog.load("feature_mmm_data")


import pandas as pd
import altair as alt

# ======================================================
# Channel Transformation & Sales Relationship
# ======================================================
section_header("Channel Transformation Impact on Sales", "Compare raw vs transformed relationship to sales.")

SAT_METHODS = {
    "log": ["alpha"],
    "power": ["alpha", "beta"],
    "exp": ["alpha", "beta"],
    "hill": ["alpha", "gamma", "theta"],
}

params.setdefault("saturation", {})

session = st.session_state.get("kedro_session")
target_col = st.session_state["target_column"]

# ------------------------------------------------------
# Channel selector
# ------------------------------------------------------
selected_channel = st.selectbox(
    "Select Channel",
    promo_cols,
    key="channel_transform_view"
)

params["saturation"].setdefault(selected_channel, {})

# ------------------------------------------------------
# Transformation controls (per channel)
# ------------------------------------------------------
st.subheader(f"Transformation Settings – {selected_channel}")

method = st.selectbox(
    "Transformation Function",
    options=list(SAT_METHODS.keys()),
    index=list(SAT_METHODS.keys()).index(
        params["saturation"][selected_channel].get("method", "log")
    ),
    key=f"{selected_channel}_method"
)

params["saturation"][selected_channel]["method"] = method

for p in SAT_METHODS[method]:
    max_val = 2.0 if p != "theta" else 100.0
    params["saturation"][selected_channel][p] = st.slider(
        p,
        min_value=0.0,
        max_value=max_val,
        value=float(params["saturation"][selected_channel].get(p, 0.5)),
        step=0.01,
        key=f"{selected_channel}_{p}"
    )

# ------------------------------------------------------
# Prepare RAW data (LEFT chart — always visible)
# ------------------------------------------------------
raw_df = load_raw_data(session)

raw_plot_df = (
    raw_df[[selected_channel, target_col]]
    .dropna()
    .assign(
        bin=lambda d: pd.qcut(
            d[selected_channel],
            q=20,
            duplicates="drop"
        )
    )
    .groupby("bin")
    .agg(
        channel_mean=(selected_channel, "mean"),
        sales_mean=(target_col, "mean")
    )
    .reset_index(drop=True)
)

# ------------------------------------------------------
# Layout
# ------------------------------------------------------
col_left, col_right = st.columns(2)

# ---------------- LEFT: Raw ----------------
with col_left:
    st.markdown("### 📈 Sales vs Channel (Current)")

    raw_line = (
        alt.Chart(raw_plot_df)
        .mark_line(point=True)
        .encode(
            x=alt.X("channel_mean", title="Channel"),
            y=alt.Y("sales_mean", title="Sales")
        )
        .properties(height=350)
    )

    st.altair_chart(raw_line, use_container_width=True)

# ---------------- RIGHT: Transformed ----------------
with col_right:
    st.markdown("### 📉 Sales vs Transformed Channel")

    if st.session_state.get("feature_engineering_pipline_state", False):
        feature_df = load_feature_data(session)
        sat_col = f"{selected_channel}_sat"

        if sat_col not in feature_df.columns:
            st.warning("Transformation not available for this channel.")
        else:
            sat_plot_df = (
                feature_df[[sat_col, target_col]]
                .dropna()
                .assign(
                    bin=lambda d: pd.qcut(
                        d[sat_col],
                        q=20,
                        duplicates="drop"
                    )
                )
                .groupby("bin")
                .agg(
                    channel_mean=(sat_col, "mean"),
                    sales_mean=(target_col, "mean")
                )
                .reset_index(drop=True)
            )

            sat_line = (
                alt.Chart(sat_plot_df)
                .mark_line(point=True)
                .encode(
                    x=alt.X("channel_mean", title="Transformed Channel"),
                    y=alt.Y("sales_mean", title="Sales")
                )
                .properties(height=350)
            )

            st.altair_chart(sat_line, use_container_width=True)

            st.caption(
                f"Transformation applied: **{method}** "
                f"({', '.join(SAT_METHODS[method])})"
            )

    else:
        st.info("Run Feature Engineering to view transformed relationship.")




# ======================================================
# Promo Cost Assumptions
# ======================================================
section_header("Promotion Cost Assumptions", "Set spend assumptions used for ROI and optimization outputs.")

for cost_key in promo_cols:
    value = params["promo_cost_assumptions"][cost_key]
    params["promo_cost_assumptions"][cost_key] = st.number_input(
        cost_key.replace("_", " ").title(),
        min_value=0.0,
        value=float(value),
        step=0.1
    )



if st.button("Run Feature Engineering"):
    with open(PARAMS_PATH, "w") as f:
        yaml.safe_dump(params, f, sort_keys=False)

    st.success("Parameters saved successfully!")

    with st.spinner("Running Kedro feature engineering pipeline..."):
        try:
            st.info("Running data_engineering pipeline...")
            project_path = PROJECT_ROOT.parent
            bootstrap_project(project_path)
            session = KedroSession.create(
                project_path=project_path,
                env="base"
            )
            st.session_state["kedro_session"] = session
            session.run(pipeline_name="feature_engineering")
            

            st.session_state["feature_engineering_pipline_state"] = True

            st.success("Feature Engineering completed successfully!")

        except Exception as e:
            st.error("Pipeline execution failed")
            st.exception(e)

section_header("Model Feature Selection", "Pick engineered variables to include in model training.")

if st.session_state.get("feature_engineering_pipline_state", False) is True:
    feature_df=get_feature_dataset(session)
    all_columns=feature_df.columns
    # all_columns = feature_df.columns.tolist()
    promo_cols=st.session_state.get('promo_columns',[])
    if promo_cols:
        filtered_columns = all_columns[all_columns.str.startswith(tuple(promo_cols))]
    else:
        st.warning("No promotional columns selected in Step 1")
        filtered_columns = all_columns

    selected_features = st.multiselect(
    "Choose columns to include in the model",
    options=filtered_columns
    )
    st.write(feature_df.head())
    if st.button("Save Parameters an Run model"):
        params.setdefault("model_features", {})
        params["model_features"] = selected_features
        params['channel_cols']=list(st.session_state.get('promo_columns'))
        params['target_col']=st.session_state.get("target_column", "")
        params['ID_column']=st.session_state.get("ID_column", "")
        params['time_split']='2025-02-01'
        with open(PARAMS_PATH, "w") as f:
            yaml.safe_dump(params, f, sort_keys=False)

        st.success("Parameters saved successfully!")
        with st.spinner("Running Kedro model pipeline..."):
            project_path = PROJECT_ROOT.parent
            bootstrap_project(project_path)
            session = KedroSession.create(
                    project_path=project_path,
                    env="base"
                )
            session.run(pipeline_name="modeling")
            st.success("model run sucessfully!")

    
else:
    st.warning("Please run the Feature Engineering pipeline first from the button above.")

