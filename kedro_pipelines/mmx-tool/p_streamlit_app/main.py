import streamlit as st
from ui import apply_enterprise_theme, render_hero

st.set_page_config(page_title="Pharma Promo Sales App", layout="wide")
apply_enterprise_theme()
render_hero(
    "Pharma Promotional Sales Forecasting",
    "Enterprise workflow for data onboarding, parameter design, and analytics outputs.",
)
st.info("Use the sidebar to move through the guided workflow: Upload → Parameters → Results.")
