import streamlit as st


def inject_custom_css():
    st.markdown("""
    <style>
        /* Bruk hele skjermbredden og reduser dødplass */
        .block-container {
            padding-top: 1.2rem !important;
            padding-bottom: 1.5rem !important;
            padding-left: 1.25rem !important;
            padding-right: 1.25rem !important;
            max-width: 100% !important;
        }
        header[data-testid="stHeader"] {
            height: 2.5rem;
            background: transparent;
        }

        /* Ren og moderne bakgrunn */
        .stApp {
            background: linear-gradient(180deg, #f8f9fb 0%, #f1f3f6 100%);
        }
        h1, h2, h3, h4, h5, h6 {
            color: #1a1d21 !important;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            letter-spacing: -0.02em;
        }

        /* Hovedtittel (Freidig-rød) */
        .main-title {
            text-align: left;
            font-size: 2.1rem;
            font-weight: 800;
            background: linear-gradient(90deg, #b81b24, #dc2626);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 0px;
            padding-bottom: 0px;
        }

        .title-underline {
            height: 3px;
            background: linear-gradient(90deg, #ffcc00 0%, #fde047 60%, transparent 100%);
            width: 100%;
            margin-top: 4px;
            margin-bottom: 14px;
            border-radius: 2px;
        }

        /* Sidemeny */
        section[data-testid="stSidebar"] {
            background-color: #ffffff;
            border-right: 1px solid #e5e7eb;
            box-shadow: 2px 0 12px rgba(0, 0, 0, 0.03);
        }

        /* Knapper */
        .stButton button[kind="primary"],
        .stDownloadButton button[kind="primary"] {
            background: linear-gradient(135deg, #b81b24 0%, #991b1b 100%);
            color: #ffffff;
            border: none;
            font-weight: 600;
            border-radius: 8px;
            padding: 0.45rem 1rem;
            box-shadow: 0 2px 6px rgba(184, 27, 36, 0.25);
            transition: all 0.18s ease;
        }
        .stButton button[kind="primary"]:hover,
        .stDownloadButton button[kind="primary"]:hover {
            transform: translateY(-1px);
            box-shadow: 0 4px 10px rgba(184, 27, 36, 0.35);
            color: #ffcc00;
        }
        .stButton button[kind="secondary"],
        .stDownloadButton button[kind="secondary"] {
            background-color: #ffffff;
            color: #1f2937;
            border: 1px solid #d1d5db;
            font-weight: 500;
            border-radius: 8px;
            padding: 0.45rem 1rem;
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
            transition: all 0.18s ease;
        }
        .stButton button[kind="secondary"]:hover,
        .stDownloadButton button[kind="secondary"]:hover {
            border-color: #b81b24;
            color: #b81b24;
            background-color: #fef2f2;
        }

        /* Kort / Expanders */
        div[data-testid="stExpander"] {
            border: 1px solid #e5e7eb;
            border-radius: 10px;
            background-color: #ffffff;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.03);
            margin-bottom: 12px;
        }

        /* Sømløse tabeller (st.dataframe og st.data_editor) */
        div[data-testid="stDataFrame"],
        div[data-testid="stDataEditor"] {
            background-color: #ffffff;
            border: 1px solid #e5e7eb;
            border-radius: 12px;
            box-shadow: 0 4px 14px rgba(0, 0, 0, 0.04);
            overflow: hidden;
            padding: 2px;
        }

        /* Inputs, selectboxes og multiselect */
        div[data-baseweb="select"] > div,
        div[data-baseweb="input"] > div {
            border-radius: 8px !important;
            border-color: #d1d5db !important;
            background-color: #ffffff !important;
        }
        div[data-baseweb="select"] > div:focus-within,
        div[data-baseweb="input"] > div:focus-within {
            border-color: #b81b24 !important;
            box-shadow: 0 0 0 2px rgba(184, 27, 36, 0.12) !important;
        }

        /* Faner (tabs) */
        button[data-baseweb="tab"] {
            font-weight: 600 !important;
            color: #4b5563 !important;
            padding: 0.5rem 1rem !important;
        }
        button[data-baseweb="tab"][aria-selected="true"] {
            color: #b81b24 !important;
        }
        div[data-baseweb="tab-highlight"] {
            background-color: #b81b24 !important;
            height: 3px !important;
            border-radius: 3px 3px 0 0;
        }

        /* Metrics / nøkkeltall */
        div[data-testid="stMetric"] {
            background-color: #ffffff;
            border: 1px solid #e5e7eb;
            border-radius: 10px;
            padding: 0.75rem 1rem;
            box-shadow: 0 2px 6px rgba(0, 0, 0, 0.03);
        }

        /* Info / varselbokser */
        div[data-testid="stAlert"] {
            border-radius: 10px;
            border: none;
            box-shadow: 0 2px 6px rgba(0, 0, 0, 0.03);
        }
    </style>
    """, unsafe_allow_html=True)
