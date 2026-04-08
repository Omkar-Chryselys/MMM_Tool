import streamlit as st


def apply_enterprise_theme() -> None:
    st.markdown(
        """
        <style>
            :root {
                --bg: #f4f7fb;
                --card: #ffffff;
                --ink: #0f172a;
                --muted: #475569;
                --primary: #2563eb;
                --primary-soft: #dbeafe;
                --border: #e2e8f0;
                --success: #16a34a;
            }
            .stApp {
                background: radial-gradient(circle at 0% 0%, #eff6ff 0%, var(--bg) 45%);
                color: var(--ink);
            }
            .hero-card {
                background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
                border-radius: 16px;
                padding: 1.5rem 1.5rem;
                margin-bottom: 1rem;
                color: #f8fafc;
                box-shadow: 0 8px 24px rgba(15, 23, 42, 0.2);
            }
            .hero-card h1,
            .hero-card h2,
            .hero-card p {
                color: #f8fafc !important;
                margin: 0;
            }
            .section-card {
                background: var(--card);
                border: 1px solid var(--border);
                border-radius: 14px;
                padding: 1rem 1.2rem;
                margin: 0.6rem 0 1rem;
                box-shadow: 0 4px 14px rgba(2, 6, 23, 0.06);
            }
            .section-title {
                font-weight: 700;
                color: var(--ink);
                margin-bottom: 0.35rem;
            }
            .section-subtitle {
                color: var(--muted);
                font-size: 0.95rem;
                margin-bottom: 0.9rem;
            }
            .kpi-chip {
                display: inline-block;
                border: 1px solid var(--border);
                background: var(--primary-soft);
                color: #1e3a8a;
                border-radius: 999px;
                padding: 0.2rem 0.65rem;
                font-size: 0.82rem;
                font-weight: 600;
                margin-right: 0.4rem;
            }
            div.stButton > button {
                border-radius: 10px;
                border: 1px solid var(--primary);
                font-weight: 600;
            }
            div[data-testid="stMetric"] {
                background: var(--card);
                border: 1px solid var(--border);
                padding: 0.75rem;
                border-radius: 12px;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="hero-card">
            <h2>{title}</h2>
            <p style="margin-top:0.45rem; opacity:0.9">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_header(title: str, subtitle: str = "") -> None:
    text = f'<div class="section-title">{title}</div>'
    if subtitle:
        text += f'<div class="section-subtitle">{subtitle}</div>'
    st.markdown(f'<div class="section-card">{text}</div>', unsafe_allow_html=True)
