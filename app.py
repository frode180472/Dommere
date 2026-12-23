import streamlit as st

from styles import inject_custom_css
from db import get_db_connection, oppstart_databasesynk, load_data, load_ansvarlige
from auth import render_sidebar_login
from views.observator_view import render_observator_view
from views.dommer_view import render_dommer_view
from views.admin_view import render_admin_management_view
from views.beramming_view import render_beramming_view

# ==========================================
# 1. STREAMLIT KONFIGURASJON & STYLING
# ==========================================
st.set_page_config(
    page_title="Dommerberamming Freidig Håndball",
    page_icon="FreidigCrest.avif",
    layout="wide",
    initial_sidebar_state="auto"
)

inject_custom_css()

# ==========================================
# 2. DATABASE INITIALISERING & SYNK
# ==========================================
@st.cache_resource
def init_app_once():
    oppstart_databasesynk()
    return True

init_app_once()
conn = get_db_connection()
df_all = load_data(conn)

turnering_liste = []
if not df_all.empty:
    turneringer = df_all['turnering'].dropna().unique().tolist()
    turnering_liste = sorted(list(set(turneringer)))

df_ansvarlige = load_ansvarlige(conn)
ansvarlig_navn_liste = df_ansvarlige['navn'].tolist() if not df_ansvarlige.empty else []

# ==========================================
# 3. SESJONSHÅNDTERING & INNLOGGING
# ==========================================
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user_role = "none"
    st.session_state.user_name = None
    st.session_state.user_teams = []
    st.session_state.venter_paa_kode = False
    st.session_state.epost_for_kode = ""

render_sidebar_login(conn, df_ansvarlige, ansvarlig_navn_liste)

# ==========================================
# 4. HOVEDTITTEL OG RUTING
# ==========================================
st.markdown('''
    <h1 class="main-title">Dommerberamming Freidig Håndball DBH og D1</h1>
    <div class="title-underline"></div>
''', unsafe_allow_html=True)

user_role = st.session_state.user_role

if user_role == "none":
    st.info("Vennligst logg inn via menyen til venstre for å få tilgang til systemet.")
    st.stop()

# 4.1 Observatør-visning
if user_role == "observator":
    render_observator_view(conn, df_all)
    st.stop()

# 4.2 Dommer-visning
if user_role == "dommer":
    render_dommer_view(conn, df_all)
    st.stop()

# 4.3 Administrator-administrasjon (import, e-post, dommer/kontaktregister)
if user_role == "admin":
    render_admin_management_view(conn, df_all, df_ansvarlige, ansvarlig_navn_liste, turnering_liste)

# 4.4 Felles beramming for Admin og Lagledere
render_beramming_view(conn, df_all, user_role)
