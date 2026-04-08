import streamlit as st
import pandas as pd
from pathlib import Path
from kedro.framework.session import KedroSession
from kedro.framework.startup import bootstrap_project
from ydata_profiling import ProfileReport
from ui import apply_enterprise_theme, render_hero, section_header


import yaml
from pathlib import Path
from typing import List

def _standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
        .str.replace("-", "_")
        .str.replace("[", "")
        .str.replace("]", "")
        .str.replace("(", "")
        .str.replace(")", "")

    )
    return df
def _standardize_string(string: str) -> str:
    string = string.strip().lower()
    string = string.replace(" ", "_").replace("-", "_")
    return string

@st.cache_data
def generate_profiling_report(df: pd.DataFrame, file_name: str):
    """Generate and cache the pandas profiling report"""
    profile = ProfileReport(df, explorative=True)
    return profile.to_html()

def store_value(key):
    st.session_state[key] = st.session_state["_"+key]
def load_value(key):
    st.session_state["_"+key] = st.session_state[key]


@st.cache_data
def get_clean_columns(_session):
    df = _session.load_context().catalog.load("clean_mmm_data")
    return df.columns.tolist()


apply_enterprise_theme()
render_hero("Step 1 · Data Upload & Preview", "Onboard source data, profile quality, and define modeling controls.")

PROJECT_ROOT = Path.cwd()
FILE_PATH = PROJECT_ROOT.parent / "Data" / "Raw" / "raw_file.csv"


def create_parameters_yaml(
    channels: List[str],
    output_path: Path,
    adstock_value: float = 0.5,
    promo_cost_value: int = 100,
    saturation_value: float = 0.7,
    sales_lag_months: int = 0,
    target_col: str = "",
    ID_column: str = "",
    month: str = "month"
):

    params = {
        "adstock_lambda": {ch: adstock_value for ch in channels},
        "promo_cost_assumptions": {ch: promo_cost_value for ch in channels},
        "channel_cols": channels,
        "sales_lag_months": sales_lag_months,
        "target_col": target_col,
        "ID_column": ID_column,
        "month_column": month,
        "saturation": {
            "default": {"method": "log", "c": 0.5},
            **{ch: {"method": "log", "c": 0.5} for ch in channels},
        },
        "model_features": [f"{ch}_adstock" for ch in channels],
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w") as f:
        yaml.safe_dump(params, f, sort_keys=False)

    return params


# ----------------------------------
# File Upload
# ----------------------------------
uploaded_file = st.file_uploader(
    "Upload your CSV or Excel file",
    type=["csv", "xlsx"]
)

if uploaded_file:
    if uploaded_file.name.endswith(".csv"):
        df = pd.read_csv(uploaded_file)
    else:
        df = pd.read_excel(uploaded_file)
    df = df.replace(",", "", regex=True)
    df = df.apply(
    lambda col: pd.to_numeric(col, errors="ignore")
)
    df=_standardize_columns(df.copy())
    section_header("Data Preview", "Validate schema and inspect raw records before pipeline execution.")
    st.dataframe(df.head())
    st.subheader("Summary")
        # Pandas Profiling Report
    section_header("Exploratory Profiling", "Comprehensive quality diagnostics and distribution checks.")
    with st.spinner("Generating profiling report..."):
        profile_html = generate_profiling_report(df, uploaded_file.name)
        
        # Display the report
        st.components.v1.html(profile_html, height=800, scrolling=True)
        
        # Download button for the HTML report
        st.download_button(
            label="📥 Download Profiling Report (HTML)",
            data=profile_html,
            file_name=f"profiling_report_{uploaded_file.name.split('.')[0]}.html",
            mime="text/html"
        )
    
    st.write(df.describe())
    st.write(pd.concat([df[(df==0)| (df=="0")| (df.isna())].count(),df[~((df==0) | (df=="0")| (df.isna()))].count()],axis=1,keys=["Zero Count","Non-Zero Count"]).T)
    # numeric_columns = df.select_dtypes(include=['number']).columns.tolist()
    # st.write("Numeric Columns:", numeric_columns)
    if "target_column" not in st.session_state:
        st.session_state["target_column"] = df.columns[1] if len(df.columns)>=1 else None
    if "ID_column" not in st.session_state:
        st.session_state["ID_column"] = df.columns[0] if len(df.columns)>=1 else None
    if "promo_columns" not in st.session_state:
        st.session_state["promo_columns"] = df.columns[0] if len(df.columns)>=1 else None
    if "month_column" not in st.session_state:
        st.session_state["month_column"] = df.columns[2] if len(df.columns)>=2 else None
    load_value("ID_column")
    load_value("target_column")
    load_value("promo_columns")
    load_value("month_column")
    st.selectbox("Select ID Column", options=df.columns, key="_ID_column",on_change=store_value,args=["ID_column"])
    st.selectbox("Select Target Column", options=df.columns, key="_target_column",on_change=store_value,args=["target_column"])
    st.selectbox("Select Month column", options=df.columns, key="_month_column",on_change=store_value,args=["month_column"])
    st.multiselect("Select Promotional Columns", options=df.columns, key="_promo_columns",on_change=store_value, default=st.session_state.get("promo_columns", []),args=["promo_columns"])
    st.number_input(
        "Sales lag months",
        min_value=0,
        value=st.session_state.get("sales_lag_months", 0),
        step=1,
        key="sales_lag_months",
    )
    df = df.apply(
    lambda col: pd.to_numeric(col, errors="ignore")
)   
    df[st.session_state.get("month_column","month")] = pd.to_datetime(
        df[st.session_state.get("month_column","month")],
        errors="coerce",dayfirst=True
    )

    st.write(df.dtypes)

    # ----------------------------------
    # Annual Trend Charts - Channel Sales & Promotional Metrics
    # ----------------------------------
    section_header("Annual Trend Analysis", "Monitor yearly sales and promotional activity trends.")
    
    try:
        month_col = st.session_state.get("month_column", "month")
        target_col = st.session_state.get("target_column", "sales")
        promo_cols = st.session_state.get("promo_columns", [])
        
        if month_col in df.columns and promo_cols and target_col in df.columns:
            # Create a copy for analysis
            trend_df = df.copy()
            
            # Extract year from month column
            trend_df["year"] = pd.to_datetime(trend_df[month_col], errors="coerce").dt.year
            
            # ===== GRAPH 1: Sales by Each Promotional Column =====
            st.subheader("Graph 1: Annual Sales by Promotional Channel")
            
            # Create DataFrame with sales for each promotional column
            annual_sales = pd.DataFrame({promo_col: trend_df.groupby("year")[target_col].sum() for promo_col in promo_cols})
            
            st.line_chart(annual_sales)
            st.write("**Annual Sales Summary by Channel:**")
            st.dataframe(annual_sales)
            
            # ===== GRAPH 2: Sum of Promotional Column Values =====
            st.subheader("Graph 2: Annual Promotional Channel Volume")
            
            annual_promo = trend_df.groupby("year")[promo_cols].sum()
            
            st.line_chart(annual_promo)
            st.write("**Annual Promotional Channel Volume Summary:**")
            st.dataframe(annual_promo)
            
        else:
            st.warning("Please select month column, target column, and promotional columns to view trend charts")
    except Exception as e:
        st.error(f"Error generating trend charts: {str(e)}")



    # ----------------------------------
    # Save file
    # ----------------------------------
    section_header("Persist Configuration", "Save uploaded data and baseline parameters to Kedro.")
    if st.button("Save File to Kedro and Save Initial Parameters"):
        with open(FILE_PATH, "wb") as f:
            f.write(uploaded_file.getbuffer())
        params_path = PROJECT_ROOT.parent / "conf" / "base" / "parameters.yml"
        create_parameters_yaml(
                channels=st.session_state.get("promo_columns",df.columns[0] ),
                output_path=params_path,
                adstock_value=0.5,
                promo_cost_value=1.0,
                saturation_value=0.7,
                sales_lag_months=st.session_state.get("sales_lag_months", 0),
                target_col=st.session_state.get("target_column",""),
                ID_column=st.session_state.get("ID_column",""),
                month=st.session_state.get("month_column","month")
            )

        st.success(f"File saved to: {FILE_PATH}")
        st.success(f"parameters saved to: {params_path}")

        st.session_state["uploaded_df"] = df
        st.session_state["raw_file_path"] = str(FILE_PATH)

# ----------------------------------
# Run Kedro Pipeline (ONLY ONCE)
# ----------------------------------
section_header("Pipeline Execution", "Run foundational data engineering before parameter tuning.")
if st.button("Run Data & Feature Engineering"):
    with st.spinner("Running Kedro pipelines..."):

        try:
            project_path = PROJECT_ROOT.parent
            bootstrap_project(project_path)

            session = KedroSession.create(
                project_path=project_path,
                env="base"
            )

            st.info("Running data_engineering pipeline...")
            session.run(pipeline_name="general_data_engineering")

            st.session_state["kedro_session"] = session
            st.session_state["pipelines_completed"] = True
            st.session_state["columns_saved"] = True

            st.success("Data Engineering completed successfully!")

        except Exception as e:
            st.error("Pipeline execution failed")
            st.exception(e)

# ----------------------------------
# Column Selection (AFTER pipeline)
# ----------------------------------

# if st.session_state.get("pipelines_completed"):

#     st.subheader("Target & Promotional Column Selection")

#     session = st.session_state["kedro_session"]
#     all_columns =get_clean_columns(session)

#     # Initialize defaults only if not already set by widgets
#     if "promo_columns" not in st.session_state:
#         st.session_state["promo_columns"] = None
#     load_value("promo_columns")
#     st.multiselect("Select Promotional Columns", options=all_columns, key="_promo_columns",on_change=store_value, default=st.session_state.get("promo_columns", []),args=["promo_columns"])
#     # st.session_state["promo_columns"] = promo_cols
#     # st.session_state["target_column"] = target
        
#     if st.button("Save target and promotional columns"):
#         promo_cols = st.session_state.get("promo_columns", [])
#         target = st.session_state.get("target_column", "")
        
#         # Validate selection
#         if not promo_cols:
#             st.error("Please select at least one promotional column!")
#             st.stop()
#         if not target:
#             st.error("Please select a target column!")
#             st.stop()

#         st.write(f"**Target Column:** {target}")
#         st.write(f"**Promotional Columns:** {', '.join(promo_cols)}")
        
#         params_path = PROJECT_ROOT.parent / "conf" / "base" / "parameters.yml"
#         print("page 1 state - promo_columns:", promo_cols)
#         print("page 1 state - target_column:", target)
        
#         # Save parameters to YAML
#         create_parameters_yaml(
#             channels=promo_cols,
#             output_path=params_path,
#             adstock_value=0.5,
#             promo_cost_value=1.0,
#             saturation_value=0.7
#         )
        
#         # Mark columns as saved
        # st.session_state["columns_saved"] = True

#         st.success("Target and promotional columns selected successfully!")

