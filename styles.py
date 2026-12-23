import streamlit as st


def inject_custom_css():
    st.markdown("""
    <style>
        /* Bruk mer av skjermbredden og reduser padding */
        .block-container {
            padding-top: 1.5rem !important;
            padding-bottom: 1rem !important;
            padding-left: 1rem !important;
            padding-right: 1rem !important;
            max-width: 100% !important;
        }
        header[data-testid="stHeader"] {
            height: 2.5rem;
        }

        /* Bakgrunn og generell tekst */
        .stApp { background: linear-gradient(135deg, #fdfbfb 0%, #f4f4f4 100%); }
        h1, h2, h3, h4, h5, h6 { color: #1f1f1f !important; font-family: sans-serif; letter-spacing: -0.5px; }

        /* Hovedtittel (Freidig-rød) */
        .main-title { 
            text-align: left; 
            font-size: 2.2rem; 
            font-weight: 800; 
            background: linear-gradient(90deg, #b81b24, #d32f2f);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 0px;
            padding-bottom: 0px;
        }
        
        .title-underline {
            height: 4px;
            background: #ffcc00; /* Freidig-gul */
            width: 100%;
            margin-top: 5px;
            margin-bottom: 12px;
            border-radius: 2px;
        }

        /* Sidebar Styling */
        section[data-testid="stSidebar"] {
            background-color: #ffffff;
            border-right: 1px solid #e0e0e0;
        }
        
        /* Knapper */
        .stButton button[kind="primary"] {
            background-color: #b81b24;
            color: white;
            border: none;
            font-weight: 600;
            border-radius: 6px;
            transition: all 0.2s ease;
        }
        .stButton button[kind="primary"]:hover {
            background-color: #90121a;
            color: #ffcc00;
        }
        .stButton button[kind="secondary"] {
            background-color: #f0f2f6;
            color: #31333F;
            border: 1px solid #dcdfe6;
            border-radius: 6px;
            transition: all 0.2s ease;
        }
        .stButton button[kind="secondary"]:hover {
            border-color: #b81b24;
            color: #b81b24;
        }

        /* Kort / Containere */
        div[data-testid="stExpander"] {
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            background-color: #ffffff;
            box-shadow: 0 2px 4px rgba(0,0,0,0.02);
            margin-bottom: 15px;
        }
        
        /* Dataframes & Tabeller */
        .stDataFrame {
            border-radius: 8px;
            overflow: hidden;
            border: 1px solid #e0e0e0;
        }
    </style>
    """, unsafe_allow_html=True)
