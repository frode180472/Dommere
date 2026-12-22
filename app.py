import os
import io
import re
import math
import random
import secrets
import hashlib
import psycopg2
import pandas as pd
import streamlit as st
import base64
from datetime import date, datetime, timedelta

# ==========================================
# 1. KONSTANTER & KONFIGURASJON
# ==========================================

KREVER_EPOST_INNLOGGING = False
OVERSTYR_NIVAA_KRAV = True

EXCEL_ALIASES = {
    'kampnr': ['Kampnr', 'Kampnummer', 'Match ID'],
    'runde': ['Runde', 'Round'],
    'dato': ['Dato', 'Date'],
    'tid': ['Tid', 'Time'],
    'hjemmelag': ['Hjemmelag', 'Hjemmelag '],
    'bortelag': ['Bortelag', 'Bortelag '],
    'bane': ['Bane', 'Spillested'],
    'arrangor': ['Arrangør', 'Host'],
    'dommer_1': ['Dommer ', 'Dommer 1', 'Dommer'],
    'dommer_2': ['Dommer 2', 'Dommer2'],
    'observator': ['Observatør ', 'Observatør', 'Observer'],
    'turnering': ['Turnering', 'Klasse', 'League']
}

ADMIN_PASSORD = st.secrets["passwords"]["admin"]
LAGLEDER_PASSORD = st.secrets["passwords"]["lagleder"]
DOMMER_PASSORD = st.secrets["passwords"]["dommer"]
OBSERVATOR_PASSORD = st.secrets["passwords"].get("observator", DOMMER_PASSORD)
ADMIN_EPOST = st.secrets.get("email", {}).get("admin_epost", "")


# ==========================================
# 2. STYLING (FREIDIG DESIGN)
# ==========================================
def inject_custom_css():
    st.markdown("""
    <style>
        
        /* Bakgrunn og generell tekst */
        .stApp { background: linear-gradient(135deg, #fdfbfb 0%, #f4f4f4 100%); }
        h1, h2, h3, h4, h5, h6 { color: #1f1f1f !important; font-family: sans-serif; letter-spacing: -0.5px; }

        /* Hovedtittel (Freidig-rød) */
        .main-title { 
            text-align: left; 
            font-size: 3rem; 
            font-weight: 800; 
            background: -webkit-linear-gradient(45deg, #E3000F, #9b0b20); 
            -webkit-background-clip: text; 
            -webkit-text-fill-color: transparent; 
            margin-bottom: 0.5rem; 
            padding-top: 1rem; 
        }

        /* Freidig-gul understrek */
        .title-underline {
            height: 5px;
            width: 120px;
            background: linear-gradient(90deg, #FFD700 0%, #FFB300 100%);
            margin-bottom: 2.5rem;
            border-radius: 3px;
        }

        /* Hovedknapper (Rød med gul hover) */
        .stButton > button[kind="primary"] { 
            background: linear-gradient(90deg, #E3000F 0%, #C2000B 100%); 
            color: white; 
            border: 2px solid #E3000F; 
            border-radius: 8px; 
            box-shadow: 0 4px 8px rgba(227, 0, 15, 0.25); 
            transition: all 0.3s ease; 
            font-family: 'Arial', sans-serif; 
            font-weight: bold; 
        }
        .stButton > button[kind="primary"]:hover { 
            transform: translateY(-2px); 
            box-shadow: 0 6px 14px rgba(227, 0, 15, 0.4); 
            color: white; 
            border: 2px solid #FFD700;
        }

        /* Sekundærknapper (Mørk med rød hover) */
        .stButton > button[kind="secondary"] { 
            border: 2px solid #1f1f1f; 
            color: #1f1f1f; 
            border-radius: 8px; 
            transition: all 0.3s ease; 
            background-color: white; 
            font-family: 'Arial', sans-serif; 
            font-weight: bold; 
        }
        .stButton > button[kind="secondary"]:hover { 
            border: 2px solid #E3000F; 
            color: #E3000F; 
            background-color: #fff9f9; 
            transform: translateY(-2px); 
            box-shadow: 0 4px 8px rgba(227, 0, 15, 0.1); 
        }

        /* Datatabeller (Stilig skygge og gul toppkant) */
        .stDataFrame { 
            border: none !important; 
            border-radius: 10px; 
            box-shadow: 0 4px 20px rgba(0,0,0,0.06); 
            background-color: white; 
            padding: 10px; 
            border-top: 4px solid #FFD700 !important; 
        }

        /* Expander / Trekkspill-menyer (Med rød kant til venstre) */
        .streamlit-expanderHeader { 
            font-size: 1.1rem; 
            font-family: sans-serif; 
            font-weight: 700; 
            color: #1f1f1f; 
            border-radius: 8px; 
            background-color: white; 
            box-shadow: 0 2px 5px rgba(0,0,0,0.02); 
            margin-bottom: 5px; 
            border-left: 5px solid #E3000F; 
        }
    </style>
    """, unsafe_allow_html=True)


# ==========================================
# ==========================================
# 3. DATABASE SETUP & HJELPEFUNKSJONER
# ==========================================
@st.cache_resource(ttl=600)
def init_connection():
    conn = psycopg2.connect(st.secrets["supabase"]["db_url"])
    conn.autocommit = True
    return conn


def get_db_connection():
    try:
        conn = init_connection()
        if conn.closed != 0:
            raise psycopg2.OperationalError("Tilkobling er lukket.")
        with conn.cursor() as c:
            c.execute("SELECT 1;")
        return conn
    except Exception:
        st.cache_resource.clear()
        conn = init_connection()
        return conn


def execute_query_to_df(query, conn, params=None):
    try:
        with conn.cursor() as c:
            c.execute(query, params)
            if c.description:
                cols = [desc[0] for desc in c.description]
                return pd.DataFrame(c.fetchall(), columns=cols)
            return pd.DataFrame()
    except (psycopg2.OperationalError, psycopg2.DatabaseError):
        fresh_conn = get_db_connection()
        with fresh_conn.cursor() as c:
            c.execute(query, params)
            if c.description:
                cols = [desc[0] for desc in c.description]
                return pd.DataFrame(c.fetchall(), columns=cols)
            return pd.DataFrame()


def init_db(conn):
    with conn.cursor() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS kamper
                     (
                         kampnr           TEXT PRIMARY KEY,
                         runde            TEXT,
                         dato             TEXT,
                         tid              TEXT,
                         hjemmelag        TEXT,
                         bortelag         TEXT,
                         bane             TEXT,
                         arrangor         TEXT,
                         dommer_1         TEXT,
                         dommer_2         TEXT,
                         observator       TEXT,
                         turnering        TEXT,
                         laast            BOOLEAN DEFAULT FALSE,
                         status           TEXT    DEFAULT '',
                         aktiv            BOOLEAN DEFAULT TRUE,
                         krever_ekstra    BOOLEAN DEFAULT FALSE,
                         krevende_merknad TEXT    DEFAULT ''
                     )''')
        c.execute('''CREATE TABLE IF NOT EXISTS dommer_status
                     (
                         navn                 TEXT PRIMARY KEY,
                         aktiv                BOOLEAN DEFAULT TRUE,
                         type_dommer          TEXT DEFAULT '',
                         epost                TEXT DEFAULT '',
                         siste_innlogging     TIMESTAMP,
                         antall_innlogginger  INT DEFAULT 0,
                         epost_aktivert       BOOLEAN DEFAULT FALSE,
                         epost_bekreftet      BOOLEAN DEFAULT FALSE,
                         motta_varsler        BOOLEAN DEFAULT TRUE,
                         kan_vaere_observator BOOLEAN DEFAULT FALSE
                     )''')
        c.execute('''CREATE TABLE IF NOT EXISTS dommer_ansvar
                     (
                         navn                 TEXT PRIMARY KEY,
                         epost                TEXT DEFAULT '',
                         telefon              TEXT DEFAULT '',
                         lag_liste            TEXT DEFAULT '',
                         selvbetjening        BOOLEAN DEFAULT TRUE,
                         siste_innlogging     TIMESTAMP,
                         antall_innlogginger  INT DEFAULT 0,
                         epost_aktivert       BOOLEAN DEFAULT FALSE,
                         epost_bekreftet      BOOLEAN DEFAULT FALSE,
                         motta_varsler        BOOLEAN DEFAULT TRUE
                     )''')
        c.execute('''CREATE TABLE IF NOT EXISTS dommer_onsker
                     (
                         kampnr      TEXT,
                         dommer_navn TEXT,
                         UNIQUE (kampnr, dommer_navn)
                     )''')
        c.execute('''CREATE TABLE IF NOT EXISTS godkjente_opprykk
                     (
                         dommer_navn TEXT PRIMARY KEY
                     )''')
        c.execute('''CREATE TABLE IF NOT EXISTS engangskoder
                     (
                         epost      TEXT PRIMARY KEY,
                         kode       TEXT,
                         kode_hash  TEXT,
                         forsok     INT DEFAULT 0,
                         sist_sendt TIMESTAMP,
                         utloper    TIMESTAMP
                     )''')

        # Bakoverkompatible tabellutvidelser
        c.execute("ALTER TABLE dommer_ansvar ADD COLUMN IF NOT EXISTS selvbetjening BOOLEAN DEFAULT TRUE")
        c.execute("ALTER TABLE kamper ADD COLUMN IF NOT EXISTS laast BOOLEAN DEFAULT FALSE")
        c.execute("ALTER TABLE kamper ADD COLUMN IF NOT EXISTS status TEXT DEFAULT ''")
        c.execute("ALTER TABLE kamper ADD COLUMN IF NOT EXISTS aktiv BOOLEAN DEFAULT TRUE")
        c.execute("ALTER TABLE kamper ADD COLUMN IF NOT EXISTS krever_ekstra BOOLEAN DEFAULT FALSE")
        c.execute("ALTER TABLE kamper ADD COLUMN IF NOT EXISTS krevende_merknad TEXT DEFAULT ''")

        c.execute("ALTER TABLE dommer_status ADD COLUMN IF NOT EXISTS epost TEXT")
        c.execute("ALTER TABLE dommer_status ADD COLUMN IF NOT EXISTS siste_innlogging TIMESTAMP")
        c.execute("ALTER TABLE dommer_status ADD COLUMN IF NOT EXISTS antall_innlogginger INT DEFAULT 0")
        c.execute("ALTER TABLE dommer_status ADD COLUMN IF NOT EXISTS epost_aktivert BOOLEAN DEFAULT FALSE")
        c.execute("ALTER TABLE dommer_status ADD COLUMN IF NOT EXISTS epost_bekreftet BOOLEAN DEFAULT FALSE")
        c.execute("ALTER TABLE dommer_status ADD COLUMN IF NOT EXISTS motta_varsler BOOLEAN DEFAULT TRUE")
        c.execute("ALTER TABLE dommer_status ADD COLUMN IF NOT EXISTS kan_vaere_observator BOOLEAN DEFAULT FALSE")

        c.execute("ALTER TABLE dommer_ansvar ADD COLUMN IF NOT EXISTS siste_innlogging TIMESTAMP")
        c.execute("ALTER TABLE dommer_ansvar ADD COLUMN IF NOT EXISTS antall_innlogginger INT DEFAULT 0")
        c.execute("ALTER TABLE dommer_ansvar ADD COLUMN IF NOT EXISTS epost_aktivert BOOLEAN DEFAULT FALSE")
        c.execute("ALTER TABLE dommer_ansvar ADD COLUMN IF NOT EXISTS epost_bekreftet BOOLEAN DEFAULT FALSE")
        c.execute("ALTER TABLE dommer_ansvar ADD COLUMN IF NOT EXISTS motta_varsler BOOLEAN DEFAULT TRUE")

        # Sikkerhetsutvidelser for engangskoder
        c.execute("ALTER TABLE engangskoder ADD COLUMN IF NOT EXISTS kode_hash TEXT")
        c.execute("ALTER TABLE engangskoder ADD COLUMN IF NOT EXISTS forsok INT DEFAULT 0")
        c.execute("ALTER TABLE engangskoder ADD COLUMN IF NOT EXISTS sist_sendt TIMESTAMP")


@st.cache_data(ttl=300)
def load_data(_conn):
    return execute_query_to_df(
        "SELECT * FROM kamper WHERE (aktiv = TRUE OR aktiv IS NULL) ORDER BY dato ASC, tid ASC",
        _conn
    )


def sync_referees_to_db(db_df, conn, filepath='dommere.xlsx'):
    dommer_info = {}
    if os.path.exists(filepath):
        try:
            df_dommere = pd.read_excel(filepath)
            if 'Fornavn' in df_dommere.columns and 'Etternavn' in df_dommere.columns:
                df_dommere['Fullt Navn'] = df_dommere['Fornavn'].astype(str).str.strip() + " " + df_dommere[
                    'Etternavn'].astype(str).str.strip()
                type_col = 'Dommer' if 'Dommer' in df_dommere.columns else None
                epost_col = 'E-post' if 'E-post' in df_dommere.columns else (
                    'Epost' if 'Epost' in df_dommere.columns else None)

                # Identifiser eventuell observatør-kolonne i Excel
                obs_col = None
                for col in df_dommere.columns:
                    if str(col).strip().lower() in ['observatør', 'observator', 'kan være observatør', 'is_observer']:
                        obs_col = col
                        break

                for _, row in df_dommere.iterrows():
                    navn = str(row['Fullt Navn']).strip()
                    if navn and navn.lower() not in ['nan', 'none']:
                        dtype = str(row[type_col]).strip() if type_col and pd.notna(row[type_col]) else ""
                        epost = str(row[epost_col]).strip() if epost_col and pd.notna(row[epost_col]) else ""

                        er_obs = False
                        if obs_col and pd.notna(row[obs_col]):
                            val = str(row[obs_col]).strip().lower()
                            er_obs = val in ['true', 'ja', '1', 'yes', 't']

                        dommer_info[navn] = (dtype, epost, er_obs)
        except Exception:
            pass

    if not db_df.empty:
        for col in ['dommer_1', 'dommer_2', 'observator']:
            if col in db_df.columns:
                for navn in db_df[col].dropna().tolist():
                    navn_clean = str(navn).strip()
                    if navn_clean and navn_clean.lower() not in ['nan', 'none', 'nat'] and navn_clean not in dommer_info:
                        dommer_info[navn_clean] = ("", "", False)
    c = conn.cursor()
    for navn, info in dommer_info.items():
        if isinstance(info, tuple):
            dtype, epost, er_obs = info
        else:
            dtype, epost, er_obs = info, "", False

        c.execute("""
                  INSERT INTO dommer_status (navn, type_dommer, epost, kan_vaere_observator, aktiv)
                  VALUES (%s, %s, %s, %s, TRUE)
                  ON CONFLICT (navn) DO UPDATE SET type_dommer          = COALESCE(NULLIF(EXCLUDED.type_dommer, ''),
                                                                                   dommer_status.type_dommer),
                                                   epost                = COALESCE(NULLIF(EXCLUDED.epost, ''), dommer_status.epost),
                                                   kan_vaere_observator = EXCLUDED.kan_vaere_observator
                  """, (navn, dtype, epost, er_obs))


@st.cache_data(ttl=300)
def get_active_referees_list(_conn):
    c = _conn.cursor()
    c.execute("SELECT navn FROM dommer_status WHERE aktiv=TRUE ORDER BY navn")
    return [""] + [row[0] for row in c.fetchall()]


@st.cache_data(ttl=300)
def get_active_observers_list(_conn):
    c = _conn.cursor()
    c.execute("SELECT navn FROM dommer_status WHERE aktiv=TRUE AND kan_vaere_observator=TRUE ORDER BY navn")
    return [""] + [row[0] for row in c.fetchall()]


def get_match_count(conn, dommer_navn):
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM kamper WHERE dommer_1=%s OR dommer_2=%s", (dommer_navn, dommer_navn))
    return c.fetchone()[0]


def get_age_from_turnering(turnering_str):
    match = re.search(r'(\d{1,2})', str(turnering_str))
    if match:
        return int(match.group(1))
    return None


def get_allowed_ages(nivå, match_count, is_approved):
    nivå = str(nivå).strip()
    if nivå == 'Nivå 11':
        return [9, 10, 11, 12] if (match_count >= 10 and is_approved) else [9, 10]
    elif nivå == 'Nivå 9':
        return [9, 10, 11, 12]
    elif nivå == 'Nivå 7':
        return [9, 10, 11, 12]
    return [9, 10, 11, 12]


# ==========================================
# 4. E-POST OG INNLOGGINGSKODE
# ==========================================
def generer_og_send_engangskode(conn, mottaker_epost, navn):
    mottaker_epost_clean = mottaker_epost.lower().strip()

    with conn.cursor() as c:
        # Sjekk cooldown (60 sekunder) for å forhindre spam
        c.execute("SELECT sist_sendt FROM engangskoder WHERE epost = %s", (mottaker_epost_clean,))
        rad = c.fetchone()
        if rad and rad[0]:
            sist_sendt = rad[0]
            sekunder_siden = (datetime.now() - sist_sendt).total_seconds()
            if sekunder_siden < 60:
                sekunder_igjen = int(60 - sekunder_siden)
                return False, f"Vennligst vent {sekunder_igjen} sekunder før du ber om en ny kode."

        # Generer kryptografisk sikker 6-sifret kode
        kode = f"{secrets.randbelow(900000) + 100000}"
        kode_hash = hashlib.sha256(kode.encode('utf-8')).hexdigest()
        utloper = datetime.now() + timedelta(minutes=15)

        c.execute("""
            INSERT INTO engangskoder (epost, kode, kode_hash, forsok, sist_sendt, utloper)
            VALUES (%s, %s, %s, 0, NOW(), %s)
            ON CONFLICT (epost) DO UPDATE
            SET kode = EXCLUDED.kode,
                kode_hash = EXCLUDED.kode_hash,
                forsok = 0,
                sist_sendt = NOW(),
                utloper = EXCLUDED.utloper
        """, (mottaker_epost_clean, kode, kode_hash, utloper))

    try:
        import smtplib
        from email.mime.text import MIMEText

        smtp_server = st.secrets["email"]["smtp_server"]
        smtp_port = st.secrets["email"]["smtp_port"]
        avsender = st.secrets["email"]["smtp_user"]
        passord = st.secrets["email"]["smtp_password"]

        tekst = f"Hei {navn}!\n\nDin engangskode for innlogging på Dommerberamming Freidig Håndball er: {kode}\n\nKoden er gyldig i 15 minutter."
        msg = MIMEText(tekst)
        msg['From'] = avsender
        msg['To'] = mottaker_epost_clean
        msg['Subject'] = f"Innloggingskode: {kode}"

        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()
        server.login(avsender, passord)
        server.send_message(msg)
        server.quit()
        return True, "Koden er sendt til din e-post!"
    except Exception as e:
        return False, f"Feil ved sending av e-post: {e}"


def verifiser_engangskode(conn, mottaker_epost, skrevet_kode):
    mottaker_epost_clean = mottaker_epost.lower().strip()
    skrevet_kode_clean = skrevet_kode.strip()
    skrevet_hash = hashlib.sha256(skrevet_kode_clean.encode('utf-8')).hexdigest()

    with conn.cursor() as c:
        c.execute("SELECT kode, kode_hash, forsok, utloper FROM engangskoder WHERE epost = %s", (mottaker_epost_clean,))
        rad = c.fetchone()
        if not rad:
            return False, "Ingen aktiv kode funnet. Be om ny kode."

        lagret_kode, lagret_hash, forsok, utloper = rad
        forsok = forsok or 0

        if forsok >= 3:
            c.execute("DELETE FROM engangskoder WHERE epost = %s", (mottaker_epost_clean,))
            return False, "For mange feilede forsøk. Koden er sperret av sikkerhetshensyn. Be om ny kode."

        if utloper and datetime.now() > utloper:
            c.execute("DELETE FROM engangskoder WHERE epost = %s", (mottaker_epost_clean,))
            return False, "Koden har utløpt. Be om ny kode."

        # Valider mot SHA-256 hash eller klartekst
        matcher = (lagret_hash and lagret_hash == skrevet_hash) or (lagret_kode and lagret_kode == skrevet_kode_clean)

        if matcher:
            c.execute("DELETE FROM engangskoder WHERE epost = %s", (mottaker_epost_clean,))

            # Eksakt matching per adresse etter splitting av semikolon/komma
            c.execute("SELECT navn, epost FROM dommer_status WHERE epost IS NOT NULL AND epost != ''")
            for d_navn, d_epost in c.fetchall():
                adresser = [e.strip().lower() for e in str(d_epost).replace(',', ';').split(';') if e.strip()]
                if mottaker_epost_clean in adresser:
                    c.execute("UPDATE dommer_status SET epost_bekreftet = TRUE WHERE navn = %s", (d_navn,))

            c.execute("SELECT navn, epost FROM dommer_ansvar WHERE epost IS NOT NULL AND epost != ''")
            for a_navn, a_epost in c.fetchall():
                adresser = [e.strip().lower() for e in str(a_epost).replace(',', ';').split(';') if e.strip()]
                if mottaker_epost_clean in adresser:
                    c.execute("UPDATE dommer_ansvar SET epost_bekreftet = TRUE WHERE navn = %s", (a_navn,))

            return True, "Vellykket innlogging!"
        else:
            nytt_antall = forsok + 1
            if nytt_antall >= 3:
                c.execute("DELETE FROM engangskoder WHERE epost = %s", (mottaker_epost_clean,))
                return False, "Feil kode! Koden er nå sperret etter 3 mislykkede forsøk. Be om ny kode."
            else:
                c.execute("UPDATE engangskoder SET forsok = %s WHERE epost = %s", (nytt_antall, mottaker_epost_clean))
                igjen = 3 - nytt_antall
                return False, f"Feil kode. Du har {igjen} forsøk igjen."


def registrer_siste_innlogging(conn, tabell, navn):
    if tabell not in ["dommer_status", "dommer_ansvar"]:
        return
    with conn.cursor() as c:
        c.execute(f"""
            UPDATE {tabell} 
            SET siste_innlogging = NOW(), 
                antall_innlogginger = COALESCE(antall_innlogginger, 0) + 1 
            WHERE navn = %s
        """, (navn,))


def send_felles_epost(mottakere, emne, innhold):
    import smtplib
    from email.mime.text import MIMEText

    try:
        smtp_server = st.secrets["email"]["smtp_server"]
        smtp_port = st.secrets["email"]["smtp_port"]
        avsender = st.secrets["email"]["smtp_user"]
        passord = st.secrets["email"]["smtp_password"]

        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()
        server.login(avsender, passord)

        sendt_antall = 0
        feil_liste = []

        bunntekst = "\n\n---\nDu mottar denne e-posten fordi du er registrert i Dommerberamming Freidig Håndball.\nVil du reservere deg mot e-poster? Svar 'Avmeld' på denne e-posten."
        fullt_innhold = innhold + bunntekst

        for epost_streng, navn in mottakere:
            if not epost_streng or str(epost_streng).strip().lower() in ['nan', 'none', '']:
                continue

            epost_liste = [e.strip() for e in str(epost_streng).replace(',', ';').split(';') if e.strip()]

            for epost in epost_liste:
                try:
                    tekst = f"Hei {navn}!\n\n{fullt_innhold}"
                    msg = MIMEText(tekst)
                    msg['From'] = avsender
                    msg['To'] = epost
                    msg['Subject'] = emne

                    server.send_message(msg)
                    sendt_antall += 1
                except Exception as ex:
                    feil_liste.append(f"{navn} ({epost}): {ex}")

        server.quit()
        return sendt_antall, feil_liste
    except Exception as e:
        return 0, [f"SMTP-feil: {e}"]


# ==========================================
# 5. STREAMLIT APP LOGIKK
# ==========================================
st.set_page_config(page_title="Kampoppsett", layout="wide")
inject_custom_css()

conn = get_db_connection()


@st.cache_resource(ttl=3600)
def oppstart_databasesynk():
    c_conn = get_db_connection()
    init_db(c_conn)
    df_temp = load_data(c_conn)
    sync_referees_to_db(df_temp, c_conn, 'dommere.xlsx')
    return True


oppstart_databasesynk()
df_all = load_data(conn)
if not df_all.empty:
    if 'krever_ekstra' not in df_all.columns:
        df_all['krever_ekstra'] = False
    df_all['krever_ekstra'] = df_all['krever_ekstra'].fillna(False).astype(bool)
    if 'krevende_merknad' not in df_all.columns:
        df_all['krevende_merknad'] = ''
    df_all['krevende_merknad'] = df_all['krevende_merknad'].fillna('')


def render_kpi_dashboard(df_kamper, role_title="Klubben"):
    if df_kamper.empty:
        return

    totalt = len(df_kamper)
    m_obs = len(df_kamper[df_kamper['observator'].fillna('').str.strip() != ''])
    obs_pct = (m_obs / totalt * 100) if totalt > 0 else 0.0

    krevende = len(df_kamper[df_kamper['krever_ekstra'] == True]) if 'krever_ekstra' in df_kamper.columns else 0
    krevende_m_obs = len(df_kamper[(df_kamper['krever_ekstra'] == True) & (df_kamper['observator'].fillna('').str.strip() != '')]) if 'krever_ekstra' in df_kamper.columns else 0
    krevende_pct = (krevende_m_obs / krevende * 100) if krevende > 0 else 0.0

    with st.container(border=True):
        st.markdown(f"**📈 Nøkkeltall og Veiledningsgrad ({role_title}):**")
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Totalt kamper", totalt)
        col2.metric("Med observatør", f"{m_obs} ({obs_pct:.1f} %)", help="Andel kamper som har fått tildelt observatør")
        col3.metric("Krevende kamper 🔥", krevende, help="Kamper markert som krever ekstra erfaring")
        col4.metric("Krevende m/observatør", f"{krevende_m_obs} ({krevende_pct:.1f} %)", help="Andel krevende kamper som er sikret observatør")
if not df_all.empty:
    turneringer = df_all['turnering'].dropna().unique().tolist()
    turnering_liste = sorted(list(set(turneringer)))

@st.cache_data(ttl=300)
def load_ansvarlige(_conn):
    return execute_query_to_df("SELECT * FROM dommer_ansvar ORDER BY navn", _conn)

df_ansvarlige = load_ansvarlige(conn)
ansvarlig_navn_liste = df_ansvarlige['navn'].tolist() if not df_ansvarlige.empty else []

if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user_role = "none"
    st.session_state.user_name = None
    st.session_state.user_teams = []
    st.session_state.venter_paa_kode = False
    st.session_state.epost_for_kode = ""

# -- SIDEBAR INNLOGGING --
st.sidebar.image("FreidigCrest.avif", width=150)
st.sidebar.title("Innlogging")

if not st.session_state.logged_in:
    login_type = st.sidebar.radio("Logg inn som:",
                                  ["Administrator", "Dommerkontakt / Lagleder", "Dommer", "Observatør"])

    if login_type == "Administrator":
        if ADMIN_EPOST:
            st.sidebar.caption(f"Send engangskode til registrert administrator-adresse.")
            if st.sidebar.button("Send meg innloggingskode", key="btn_admin_send_kode", type="secondary"):
                ok, msg = generer_og_send_engangskode(conn, ADMIN_EPOST, "Administrator")
                if ok:
                    st.session_state.venter_paa_kode = True
                    st.session_state.epost_for_kode = ADMIN_EPOST
                    st.sidebar.success(msg)
                else:
                    st.sidebar.error(msg)

            if st.session_state.venter_paa_kode and st.session_state.epost_for_kode == ADMIN_EPOST:
                skrevet_kode = st.sidebar.text_input("Skriv inn 6-sifret kode fra e-post", key="admin_kode_input")
                if st.sidebar.button("Bekreft kode og logg inn", key="btn_admin_verify", type="primary"):
                    suksess, meld = verifiser_engangskode(conn, ADMIN_EPOST, skrevet_kode)
                    if suksess:
                        st.session_state.logged_in = True
                        st.session_state.user_role = "admin"
                        st.session_state.venter_paa_kode = False
                        st.cache_data.clear()
                        st.rerun()
                    else:
                        st.sidebar.error(meld)

        # Fallback-løsning for administrator (sikrer tilgang dersom SMTP feiler)
        with st.sidebar.expander("🔐 Nødinnlogging med passord", expanded=not bool(ADMIN_EPOST)):
            pwd = st.text_input("Administrator passord", type="password", key="admin_pwd_input")
            if st.button("Logg inn med passord", key="btn_admin_pwd", type="primary" if not ADMIN_EPOST else "secondary"):
                if pwd.strip() == ADMIN_PASSORD:
                    st.session_state.logged_in = True
                    st.session_state.user_role = "admin"
                    st.session_state.venter_paa_kode = False
                    st.cache_data.clear()
                    st.rerun()
                else:
                    st.error("Feil passord!")

    elif login_type == "Dommerkontakt / Lagleder":
        if not ansvarlig_navn_liste:
            st.sidebar.info("Ingen dommerkontakter er registrert ennå. Admin må opprette disse.")
        else:
            valgt_navn = st.sidebar.selectbox("Hvem er du?", [""] + ansvarlig_navn_liste)

            c = conn.cursor()
            epost_val = ""
            epost_aktivert = False
            if valgt_navn:
                c.execute("SELECT epost, epost_aktivert FROM dommer_ansvar WHERE navn=%s", (valgt_navn,))
                r = c.fetchone()
                if r:
                    epost_val, epost_aktivert = r[0] or "", bool(r[1])

            bruk_epost_innlogging = KREVER_EPOST_INNLOGGING or epost_aktivert or bool(epost_val)

            if valgt_navn and epost_val:
                st.sidebar.caption(f"E-postinnlogging tilgjengelig for {valgt_navn}")
                if st.sidebar.button("Send meg innloggingskode", key="btn_ll_send_kode", type="secondary"):
                    første_epost = [e.strip() for e in epost_val.replace(',', ';').split(';') if e.strip()][0]
                    ok, msg = generer_og_send_engangskode(conn, første_epost, valgt_navn)
                    if ok:
                        st.session_state.venter_paa_kode = True
                        st.session_state.epost_for_kode = første_epost
                        st.sidebar.success(msg)
                    else:
                        st.sidebar.error(msg)

                if st.session_state.venter_paa_kode and st.session_state.epost_for_kode in [e.strip().lower() for e in epost_val.replace(',', ';').split(';')]:
                    skrevet_kode = st.sidebar.text_input("Skriv inn 6-sifret kode fra e-post", key="ll_kode_input")
                    if st.sidebar.button("Bekreft kode og logg inn", key="btn_ll_verify", type="primary"):
                        suksess, meld = verifiser_engangskode(conn, st.session_state.epost_for_kode, skrevet_kode)
                        if suksess:
                            lag_string = df_ansvarlige[df_ansvarlige['navn'] == valgt_navn]['lag_liste'].iloc[0]
                            mine_lag = [l.strip() for l in lag_string.split("|")] if pd.notna(lag_string) and lag_string else []

                            registrer_siste_innlogging(conn, "dommer_ansvar", valgt_navn)

                            st.session_state.logged_in = True
                            st.session_state.user_role = "lagleder"
                            st.session_state.user_name = valgt_navn
                            st.session_state.user_teams = mine_lag
                            st.session_state.venter_paa_kode = False
                            st.cache_data.clear()
                            st.rerun()
                        else:
                            st.sidebar.error(meld)

            if not KREVER_EPOST_INNLOGGING:
                with st.sidebar.expander("🔑 Logg inn med passord (alternativ)", expanded=not bool(epost_val)):
                    pwd = st.text_input("Passord", type="password", key="ll_pwd_input")
                    if st.button("Logg inn med passord", key="btn_ll_pwd", type="primary" if not epost_val else "secondary"):
                        if valgt_navn and pwd.strip() == LAGLEDER_PASSORD:
                            lag_string = df_ansvarlige[df_ansvarlige['navn'] == valgt_navn]['lag_liste'].iloc[0]
                            mine_lag = [l.strip() for l in lag_string.split("|")] if pd.notna(lag_string) and lag_string else []

                            registrer_siste_innlogging(conn, "dommer_ansvar", valgt_navn)

                            st.session_state.logged_in = True
                            st.session_state.user_role = "lagleder"
                            st.session_state.user_name = valgt_navn
                            st.session_state.user_teams = mine_lag
                            st.cache_data.clear()
                            st.rerun()
                        else:
                            st.error("Feil passord eller manglende navn!")

    elif login_type == "Dommer":
        aktiv_dommer_liste = get_active_referees_list(conn)
        if len(aktiv_dommer_liste) <= 1:
            st.sidebar.info("Ingen aktive dommere registrert ennå.")
        else:
            valgt_dommer = st.sidebar.selectbox("Hvem er du?", aktiv_dommer_liste)

            c = conn.cursor()
            epost_val = ""
            epost_aktivert = False
            if valgt_dommer:
                c.execute("SELECT epost, epost_aktivert FROM dommer_status WHERE navn=%s", (valgt_dommer,))
                r = c.fetchone()
                if r:
                    epost_val, epost_aktivert = r[0] or "", bool(r[1])

            bruk_epost_innlogging = KREVER_EPOST_INNLOGGING or epost_aktivert or bool(epost_val)

            if valgt_dommer and epost_val:
                st.sidebar.caption(f"E-postinnlogging tilgjengelig for {valgt_dommer}")
                if st.sidebar.button("Send meg innloggingskode", key="btn_dommer_send_kode", type="secondary"):
                    første_epost = [e.strip() for e in epost_val.replace(',', ';').split(';') if e.strip()][0]
                    ok, msg = generer_og_send_engangskode(conn, første_epost, valgt_dommer)
                    if ok:
                        st.session_state.venter_paa_kode = True
                        st.session_state.epost_for_kode = første_epost
                        st.sidebar.success(msg)
                    else:
                        st.sidebar.error(msg)

                if st.session_state.venter_paa_kode and st.session_state.epost_for_kode in [e.strip().lower() for e in epost_val.replace(',', ';').split(';')]:
                    skrevet_kode = st.sidebar.text_input("Skriv inn 6-sifret kode fra e-post", key="dommer_kode_input")
                    if st.sidebar.button("Bekreft kode og logg inn", key="btn_dommer_verify", type="primary"):
                        suksess, meld = verifiser_engangskode(conn, st.session_state.epost_for_kode, skrevet_kode)
                        if suksess:
                            registrer_siste_innlogging(conn, "dommer_status", valgt_dommer)

                            st.session_state.logged_in = True
                            st.session_state.user_role = "dommer"
                            st.session_state.user_name = valgt_dommer
                            st.session_state.user_teams = []
                            st.session_state.venter_paa_kode = False
                            st.cache_data.clear()
                            st.rerun()
                        else:
                            st.sidebar.error(meld)

            if not KREVER_EPOST_INNLOGGING:
                with st.sidebar.expander("🔑 Logg inn med passord (alternativ)", expanded=not bool(epost_val)):
                    pwd = st.text_input("Passord", type="password", key="dommer_pwd_input")
                    if st.button("Logg inn med passord", key="btn_dommer_pwd", type="primary" if not epost_val else "secondary"):
                        if valgt_dommer and pwd.strip() == DOMMER_PASSORD:
                            registrer_siste_innlogging(conn, "dommer_status", valgt_dommer)

                            st.session_state.logged_in = True
                            st.session_state.user_role = "dommer"
                            st.session_state.user_name = valgt_dommer
                            st.session_state.user_teams = []
                            st.cache_data.clear()
                            st.rerun()
                        else:
                            st.error("Feil passord eller manglende navn!")

    elif login_type == "Observatør":
        aktiv_observator_liste = get_active_observers_list(conn)
        if len(aktiv_observator_liste) <= 1:
            st.sidebar.info(
                "Ingen aktive observatører registrert ennå. Sett opp rettigheter i admin-panelet eller importer fra Excel.")
        else:
            valgt_observator = st.sidebar.selectbox("Hvem er du?", aktiv_observator_liste)

            c = conn.cursor()
            epost_val = ""
            if valgt_observator:
                c.execute("SELECT epost FROM dommer_status WHERE navn=%s", (valgt_observator,))
                r = c.fetchone()
                if r:
                    epost_val = r[0] or ""

            if valgt_observator and epost_val:
                st.sidebar.caption(f"E-postinnlogging tilgjengelig for {valgt_observator}")
                if st.sidebar.button("Send meg innloggingskode", key="btn_obs_send_kode", type="secondary"):
                    første_epost = [e.strip() for e in epost_val.replace(',', ';').split(';') if e.strip()][0]
                    ok, msg = generer_og_send_engangskode(conn, første_epost, valgt_observator)
                    if ok:
                        st.session_state.venter_paa_kode = True
                        st.session_state.epost_for_kode = første_epost
                        st.sidebar.success(msg)
                    else:
                        st.sidebar.error(msg)

                if st.session_state.venter_paa_kode and st.session_state.epost_for_kode in [e.strip().lower() for e in epost_val.replace(',', ';').split(';')]:
                    skrevet_kode = st.sidebar.text_input("Skriv inn 6-sifret kode fra e-post", key="obs_kode_input")
                    if st.sidebar.button("Bekreft kode og logg inn", key="btn_obs_verify", type="primary"):
                        suksess, meld = verifiser_engangskode(conn, st.session_state.epost_for_kode, skrevet_kode)
                        if suksess:
                            registrer_siste_innlogging(conn, "dommer_status", valgt_observator)

                            st.session_state.logged_in = True
                            st.session_state.user_role = "observator"
                            st.session_state.user_name = valgt_observator
                            st.session_state.user_teams = []
                            st.session_state.venter_paa_kode = False
                            st.cache_data.clear()
                            st.rerun()
                        else:
                            st.sidebar.error(meld)

            if not KREVER_EPOST_INNLOGGING:
                with st.sidebar.expander("🔑 Logg inn med passord (alternativ)", expanded=not bool(epost_val)):
                    pwd = st.text_input("Observatør passord", type="password", key="obs_pwd_input")
                    if st.button("Logg inn med passord", key="btn_obs_pwd", type="primary" if not epost_val else "secondary"):
                        if valgt_observator and pwd.strip() == OBSERVATOR_PASSORD:
                            registrer_siste_innlogging(conn, "dommer_status", valgt_observator)

                            st.session_state.logged_in = True
                            st.session_state.user_role = "observator"
                            st.session_state.user_name = valgt_observator
                            st.session_state.user_teams = []
                            st.cache_data.clear()
                            st.rerun()
                        else:
                            st.error("Feil passord eller manglende navn!")

else:
    rolle_navn = "Administrator" if st.session_state.user_role == "admin" else st.session_state.user_name
    st.sidebar.success(f"Logget inn som: {rolle_navn} ({st.session_state.user_role.capitalize()})")
    if st.session_state.user_role == "lagleder":
        st.sidebar.caption(f"Ansvar for: {', '.join(st.session_state.user_teams)}")
    if st.sidebar.button("Logg ut", type="secondary"):
        st.session_state.logged_in = False
        st.session_state.user_role = "none"
        st.session_state.user_name = None
        st.session_state.user_teams = []
        st.session_state.venter_paa_kode = False
        st.cache_data.clear()
        st.rerun()

user_role = st.session_state.user_role

# Hovedtittel og den Freidig-gule streken under
st.markdown('''
    <h1 class="main-title">Dommerberamming Freidig Håndball DBH og D1</h1>
    <div class="title-underline"></div>
''', unsafe_allow_html=True)

if user_role == "none":
    st.info("Vennligst logg inn via menyen til venstre for å få tilgang til systemet.")
    st.stop()

# ==========================================
# OBSERVATØR-VISNING
# ==========================================
if user_role == "observator":
    st.subheader(f"Velkommen, {st.session_state.user_name} 🔍")
    st.markdown("Her har du oversikt over kamper. Du kan skrive deg på som observatør på kamper der feltet er ledig, og spesielt prioritere kamper som krever litt ekstra erfaring.")

    # Personlige og klubbens KPI-er
    mine_oppdrag = len(df_all[df_all['observator'] == st.session_state.user_name])
    totalt_klubb_obs = len(df_all[df_all['observator'].fillna('').str.strip() != ''])
    krevende_uten_obs = len(df_all[(df_all['krever_ekstra'] == True) & (df_all['observator'].fillna('').str.strip() == '')])

    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        c1.metric("Dine observasjonsoppdrag", mine_oppdrag, help="Antall kamper du er tildelt som observatør")
        c2.metric("Totalt veiledet i klubben", totalt_klubb_obs, help="Totalt antall kamper med observatør i klubben")
        c3.metric("Krevende kamper som venter 🔥", krevende_uten_obs, help="Krevende kamper som mangler observatør")

    # Hurtigfiltre
    col_filter_dato, col_filter_status = st.columns([1, 2])
    with col_filter_dato:
        filter_options = ["Alle"] + sorted(df_all['dato'].dropna().unique().tolist())
        filter_date = st.selectbox("Filtrer på dato:", filter_options)
    with col_filter_status:
        filter_status = st.segmented_control(
            "Visning:",
            ["Alle kamper", "Krevende kamper 🔥", "Trenger observatør ⚠️", "Mine oppdrag 🙋‍♂️"],
            default="Alle kamper"
        )

    display_df = df_all.copy()
    if filter_date != "Alle":
        display_df = display_df[display_df['dato'] == filter_date]

    if filter_status == "Krevende kamper 🔥":
        display_df = display_df[display_df['krever_ekstra'] == True]
    elif filter_status == "Trenger observatør ⚠️":
        display_df = display_df[display_df['observator'].fillna('').str.strip() == '']
    elif filter_status == "Mine oppdrag 🙋‍♂️":
        display_df = display_df[display_df['observator'] == st.session_state.user_name]

    aktive_observatorer = get_active_observers_list(conn)

    edited_obs_df = st.data_editor(
        display_df,
        hide_index=True,
        width="stretch",
        disabled=["kampnr", "runde", "dato", "tid", "hjemmelag", "bortelag", "bane", "arrangor", "dommer_1", "dommer_2",
                  "turnering", "laast", "status", "krever_ekstra", "krevende_merknad"],
        column_config={
            "kampnr": None,
            "runde": None,
            "arrangor": None,
            "krever_ekstra": st.column_config.CheckboxColumn("Krevende 🔥", disabled=True),
            "krevende_merknad": st.column_config.TextColumn("Merknad 📝", disabled=True),
            "dommer_1": st.column_config.TextColumn("Dommer 1 (Skrivebeskyttet)"),
            "dommer_2": st.column_config.TextColumn("Dommer 2 (Skrivebeskyttet)"),
            "observator": st.column_config.SelectboxColumn(
                "Observatør 👁️",
                help="Velg ditt navn dersom du skal observere kampen.",
                options=aktive_observatorer
            ),
        }
    )

    if st.button("Lagre Observatør-endringer", type="primary"):
        with conn.cursor() as c:
            endret_antall = 0
            for idx, row in edited_obs_df.iterrows():
                orig_row = display_df.loc[idx]
                ny_obs = str(row.get('observator', '')).strip()
                gammel_obs = str(orig_row.get('observator', '')).strip()

                if ny_obs != gammel_obs:
                    c.execute("UPDATE kamper SET observator=%s WHERE kampnr=%s", (ny_obs, str(row['kampnr'])))
                    endret_antall += 1

        if endret_antall > 0:
            st.success(f"Oppdatert observatør på {endret_antall} kamp(er)!")
            st.cache_data.clear()
            st.rerun()
        else:
            st.info("Ingen endringer å lagre.")

    st.stop()

# ==========================================
# DOMMER-VISNING (TILDELTE KAMPER & SELVBETJENING)
# ==========================================
if user_role == "dommer":
    c = conn.cursor()
    c.execute("SELECT type_dommer FROM dommer_status WHERE navn=%s", (st.session_state.user_name,))
    nivaa_row = c.fetchone()
    nivaa = nivaa_row[0] if nivaa_row else "Ukjent"

    antall_kamper = get_match_count(conn, st.session_state.user_name)

    c.execute("""
        SELECT COUNT(*) FROM kamper
        WHERE (dommer_1=%s OR dommer_2=%s)
          AND (observator IS NOT NULL AND observator != '')
    """, (st.session_state.user_name, st.session_state.user_name))
    kamper_med_obs = c.fetchone()[0]

    c.execute("SELECT 1 FROM godkjente_opprykk WHERE dommer_navn=%s", (st.session_state.user_name,))
    er_godkjent = bool(c.fetchone())

    tillatte_aldre = get_allowed_ages(nivaa, antall_kamper, er_godkjent)

    st.subheader(f"Velkommen, {st.session_state.user_name} 🟨")

    with st.container(border=True):
        k1, k2, k3 = st.columns(3)
        k1.metric("Ditt nivå", nivaa)
        k2.metric("Kamper dømt totalt", antall_kamper)
        k3.metric("Kamper med observatør", kamper_med_obs, help="Antall kamper du har dømt sammen med veileder/observatør")

        if nivaa == 'Nivå 11':
            fremgang = min(1.0, antall_kamper / 10.0)
            st.progress(fremgang, text=f"Progresjon mot opprykk: {antall_kamper}/10 kamper ({int(fremgang*100)}%)")

        merker = []
        if antall_kamper >= 20:
            merker.append("🥇 Gullfløyte (20+ kamper)")
        elif antall_kamper >= 10:
            merker.append("🥈 Sølvfløyte (10+ kamper)")
        elif antall_kamper >= 5:
            merker.append("🥉 Bronsefløyte (5+ kamper)")
        if kamper_med_obs > 0:
            merker.append(f"👁️ Veiledet erfaring ({kamper_med_obs} kamper)")
        if merker:
            st.caption("Dine utmerkelser: " + " • ".join([f"**{m}**" for m in merker]))

    # 1. MINE TILDELTE KAMPER (Skrivebeskyttet visning inkl. observatør)
    st.markdown("### 📋 Mine tildelte kamper")
    i_dag = date.today().strftime('%Y-%m-%d')

    c.execute("""
              SELECT dato,
                     tid,
                     bane,
                     turnering,
                     hjemmelag,
                     bortelag,
                     dommer_1,
                     dommer_2,
                     observator,
                     krever_ekstra,
                     krevende_merknad
              FROM kamper
              WHERE (dommer_1 = %s OR dommer_2 = %s)
                AND (aktiv = TRUE OR aktiv IS NULL)
                AND dato >= %s
              ORDER BY dato ASC, tid ASC
              """, (st.session_state.user_name, st.session_state.user_name, i_dag))
    mine_tildelte = c.fetchall()

    if mine_tildelte:
        df_mine = pd.DataFrame(mine_tildelte, columns=[
            'Dato', 'Tid', 'Bane', 'Turnering', 'Hjemmelag', 'Bortelag', 'Dommer 1', 'Dommer 2', 'observator',
            'krever_ekstra', 'krevende_merknad'
        ])

        def finn_makker(row):
            if row['Dommer 1'] == st.session_state.user_name:
                return row['Dommer 2'] if row['Dommer 2'] else "Ikke satt"
            return row['Dommer 1'] if row['Dommer 1'] else "Ikke satt"

        df_mine['Makker'] = df_mine.apply(finn_makker, axis=1)
        df_mine['Observatør 👁️'] = df_mine['observator'].apply(lambda x: f"👁️ {x}" if x and str(x).strip() else "Ingen")
        df_mine['Krevende 🔥'] = df_mine.apply(
            lambda r: f"🔥 {r['krevende_merknad']}" if r['krever_ekstra'] and r['krevende_merknad'] else ("🔥 Ja" if r['krever_ekstra'] else "-"),
            axis=1
        )

        visning_mine = df_mine[['Dato', 'Tid', 'Bane', 'Turnering', 'Hjemmelag', 'Bortelag', 'Makker', 'Observatør 👁️', 'Krevende 🔥']]

        antall_m_obs = len(df_mine[df_mine['Observatør 👁️'] != "Ingen"])
        if antall_m_obs > 0:
            st.info(f"💡 Du har {antall_m_obs} oppsatt(e) kamp(er) med observatør. Observatøren er der for å hjelpe, veilede og støtte deg!")

        antall_krevende = len(df_mine[df_mine['krever_ekstra'] == True])
        if antall_krevende > 0:
            st.warning(f"🔥 Du er satt opp på {antall_krevende} kamp(er) markert som krevende. Ta gjerne kontakt med dommerkontakt eller observatør om du lurer på noe.")

        st.dataframe(
            visning_mine,
            hide_index=True,
            width="stretch"
        )
    else:
        st.info("Du har ingen kommende berammede kamper for øyeblikket.")

    st.divider()

    # 2. LEDIGE KAMPER FOR INTERESSEPÅMELDING (Selvbetjening)
    st.markdown("### 🙋 Ledige kamper – meld interesse")

    if OVERSTYR_NIVAA_KRAV:
        st.warning(
            "⚠️ **Midlertidig unntakstilstand:** Alle nivå- og alderssperrer er midlertidig deaktivert. Du kan nå se og melde interesse på alle åpne kamper. **Vennligst meld kun interesse på kamper du er trygg på at du kan dømme.**")
    elif nivaa == 'Nivå 11' and antall_kamper >= 10:
        if er_godkjent:
            st.success("Du er godkjent for å dømme 11-årskamper!")
        else:
            st.info("Du har passert 10 kamper og avventer godkjenning fra lagleder for å dømme 11-årskamper.")

    c.execute("""
              SELECT k.kampnr,
                     k.dato,
                     k.tid,
                     k.hjemmelag,
                     k.bortelag,
                     k.bane,
                     k.turnering,
                     k.arrangor,
                     k.observator,
                     k.krever_ekstra,
                     k.krevende_merknad
              FROM kamper k
              WHERE (k.laast = FALSE OR k.laast IS NULL)
                AND (k.aktiv = TRUE OR k.aktiv IS NULL)
                AND k.dato >= %s
              ORDER BY k.dato, k.tid
              """, (i_dag,))
    alle_ulåste = c.fetchall()

    c.execute("SELECT lag_liste FROM dommer_ansvar WHERE selvbetjening=TRUE")
    selvbetjening_lag = []
    for row in c.fetchall():
        if row[0]:
            selvbetjening_lag.extend([re.sub(r'\s+', '', str(l).lower()) for l in row[0].split("|")])

    tilgjengelige_kamper = []
    for kamp in alle_ulåste:
        alder = get_age_from_turnering(kamp[6])
        renset_turnering = re.sub(r'\s+', '', str(kamp[6]).lower())

        har_alders_tilgang = OVERSTYR_NIVAA_KRAV or (alder in tillatte_aldre)

        if har_alders_tilgang and renset_turnering in selvbetjening_lag:
            tilgjengelige_kamper.append(kamp)

    if tilgjengelige_kamper:
        kamper_df = pd.DataFrame(tilgjengelige_kamper,
                                 columns=['kampnr', 'dato', 'tid', 'hjemmelag', 'bortelag', 'bane', 'turnering',
                                          'arrangor', 'observator', 'krever_ekstra', 'krevende_merknad'])

        kamper_df['Veileder 👁️'] = kamper_df['observator'].apply(lambda x: f"👁️ {x}" if x and str(x).strip() else "Ikke satt")
        kamper_df['Krevende 🔥'] = kamper_df.apply(
            lambda r: f"🔥 {r['krevende_merknad']}" if r['krever_ekstra'] and r['krevende_merknad'] else ("🔥 Ja" if r['krever_ekstra'] else "-"),
            axis=1
        )

        c.execute("SELECT COUNT(*) FROM dommer_status WHERE type_dommer=%s AND aktiv=TRUE", (nivaa,))
        antall_dommere_samme_nivaa = c.fetchone()[0] or 1
        antall_plasser = len(tilgjengelige_kamper) * 2
        maks_kvote = 99

        st.info(
            f"Basert på kapasitet og rettferdig fordeling kan du melde interesse på inntil **{maks_kvote}** av disse kampene.")
        st.caption("ℹ️ **Veiledning:** Kamper merket med `👁️` har observatør på plass for å veilede deg underveis. Kamper merket med `🔥` krever litt ekstra erfaring.")

        c.execute("SELECT kampnr FROM dommer_onsker WHERE dommer_navn=%s", (st.session_state.user_name,))
        mine_onsker = [row[0] for row in c.fetchall()]
        kamper_df['Ønsker å dømme'] = kamper_df['kampnr'].isin(mine_onsker)

        edited_onsker = st.data_editor(
            kamper_df, hide_index=True,
            disabled=["dato", "tid", "hjemmelag", "bortelag", "bane", "turnering", "Veileder 👁️", "Krevende 🔥"],
            width="stretch",
            column_config={
                "Ønsker å dømme": st.column_config.CheckboxColumn("Meld interesse", default=False),
                "Veileder 👁️": st.column_config.TextColumn("Observatør 👁️", disabled=True),
                "Krevende 🔥": st.column_config.TextColumn("Krevende 🔥", disabled=True),
                "arrangor": None,
                "kampnr": None,
                "runde": None,
                "observator": None,
                "krever_ekstra": None,
                "krevende_merknad": None
            }
        )

        if st.button("Lagre mine ønsker", type="primary"):
            valgte_kampnr = edited_onsker[edited_onsker['Ønsker å dømme'] == True]['kampnr'].tolist()
            if len(valgte_kampnr) > maks_kvote:
                st.error(
                    f"Du har valgt {len(valgte_kampnr)} kamper, men kvoten din er {maks_kvote}. Vennligst fjern noen ønsker før du lagrer.")
            else:
                c.execute("DELETE FROM dommer_onsker WHERE dommer_navn=%s", (st.session_state.user_name,))
                for knr in valgte_kampnr:
                    c.execute("INSERT INTO dommer_onsker (kampnr, dommer_navn) VALUES (%s, %s)",
                              (knr, st.session_state.user_name))
                st.success("Dine ønsker er lagret!")
    else:
        st.info(
            "Det er for øyeblikket ingen ledige kamper som passer ditt nivå (eller årskullene har stengt for selvbetjening).")
    st.stop()

# ==========================================
# ADMIN-VISNING (IMPORT, REGISTER OG STATISTIKK)
# ==========================================
if user_role == "admin":
    with st.expander("📈 Brukerstatistikk & E-post-styring"):
        st.subheader("Send e-post og administrer e-post-innlogging")
        st.info(
            "Huk av for 'Velg' på personene du vil sende e-post til, eller huk av for 'E-post Innlogging' for å aktivere kode-innlogging.")

        tab_lagledere, tab_dommere = st.tabs(["👥 Dommerkontakter / Lagledere", "🏃‍♂️ Dommere"])
        mottakere_valgt = []

        with tab_lagledere:
            df_ansvar_stat = execute_query_to_df(
                "SELECT navn, epost, epost_bekreftet, motta_varsler, epost_aktivert, siste_innlogging, antall_innlogginger FROM dommer_ansvar ORDER BY navn",
                conn)
            if not df_ansvar_stat.empty:
                df_ansvar_stat['epost_aktivert'] = df_ansvar_stat['epost_aktivert'].astype(bool)
                df_ansvar_stat['Velg'] = False

                df_ansvar_stat['epost_bekreftet'] = df_ansvar_stat['epost_bekreftet'].astype(bool)
                df_ansvar_stat['motta_varsler'] = df_ansvar_stat['motta_varsler'].astype(bool)

                edited_ansvar = st.data_editor(
                    df_ansvar_stat, hide_index=True, width="stretch",
                    column_config={
                        "Velg": st.column_config.CheckboxColumn("Velg 📩", default=False),
                        "navn": st.column_config.TextColumn("Navn", disabled=True),
                        "epost": st.column_config.TextColumn("E-post (Sema-separert)"),
                        "epost_bekreftet": st.column_config.CheckboxColumn("Bekreftet ✅", disabled=True),
                        "motta_varsler": st.column_config.CheckboxColumn("Motta Varsler 🔔", default=True),
                        "epost_aktivert": st.column_config.CheckboxColumn("E-post Innlogging"),
                        "siste_innlogging": st.column_config.DatetimeColumn("Sist Logget Inn", disabled=True),
                        "antall_innlogginger": st.column_config.NumberColumn("Antall", disabled=True)
                    }
                )
                if st.button("Lagre Endringer for Kontakter", type="secondary"):
                    c = conn.cursor()
                    for _, row in edited_ansvar.iterrows():
                        c.execute(
                            "UPDATE dommer_ansvar SET epost=%s, epost_aktivert=%s, motta_varsler=%s WHERE navn=%s",
                            (row['epost'], bool(row['epost_aktivert']), bool(row['motta_varsler']), row['navn']))
                    st.success("Oppdatert!")
                    st.cache_data.clear()
                    st.rerun()

                for _, r in edited_ansvar[edited_ansvar['Velg'] == True].iterrows():
                    if r['epost']:
                        mottakere_valgt.append((r['epost'], r['navn']))

        with tab_dommere:
            df_dommer_stat = execute_query_to_df(
                "SELECT navn, epost, epost_bekreftet, motta_varsler, epost_aktivert, siste_innlogging, antall_innlogginger FROM dommer_status WHERE aktiv=TRUE ORDER BY navn",
                conn)
            if not df_dommer_stat.empty:
                df_dommer_stat['epost_aktivert'] = df_dommer_stat['epost_aktivert'].astype(bool)
                df_dommer_stat['Velg'] = False

                df_dommer_stat['epost_bekreftet'] = df_dommer_stat['epost_bekreftet'].astype(bool)
                df_dommer_stat['motta_varsler'] = df_dommer_stat['motta_varsler'].astype(bool)

                edited_dommer_stat = st.data_editor(
                    df_dommer_stat, hide_index=True, width="stretch",
                    column_config={
                        "Velg": st.column_config.CheckboxColumn("Velg 📩", default=False),
                        "navn": st.column_config.TextColumn("Navn", disabled=True),
                        "epost": st.column_config.TextColumn("E-post (Sema-separert)"),
                        "epost_bekreftet": st.column_config.CheckboxColumn("Bekreftet ✅", disabled=True),
                        "motta_varsler": st.column_config.CheckboxColumn("Motta Varsler 🔔", default=True),
                        "epost_aktivert": st.column_config.CheckboxColumn("E-post Innlogging"),
                        "siste_innlogging": st.column_config.DatetimeColumn("Sist Logget Inn", disabled=True),
                        "antall_innlogginger": st.column_config.NumberColumn("Antall", disabled=True)
                    }
                )
                if st.button("Lagre Endringer for Dommere", type="secondary"):
                    c = conn.cursor()
                    for _, row in edited_dommer_stat.iterrows():
                        c.execute(
                            "UPDATE dommer_status SET epost=%s, epost_aktivert=%s, motta_varsler=%s WHERE navn=%s",
                            (row['epost'], bool(row['epost_aktivert']), bool(row['motta_varsler']), row['navn']))
                    st.success("Oppdatert!")
                    st.cache_data.clear()
                    st.rerun()

                for _, r in edited_dommer_stat[edited_dommer_stat['Velg'] == True].iterrows():
                    if r['epost']:
                        mottakere_valgt.append((r['epost'], r['navn']))

        st.divider()
        st.markdown(f"### 📧 Send e-post til valgte brukere ({len(mottakere_valgt)} valgt)")

        if mottakere_valgt:
            st.caption("Valgte mottakere: " + ", ".join([f"{n} ({e})" for e, n in mottakere_valgt]))
            epost_emne = st.text_input("E-post emne", value="Viktig melding fra Dommerberamming Freidig Håndball")
            epost_innhold = st.text_area("Meldingstekst",
                                         value="Hei!\n\nHusk å gå inn på https://dommere.onrender.com og sjekke dine kamper.\n\nMed vennlig hilsen\nAdministrator",
                                         height=150)

            if st.button("🚀 Send e-post til valgte brukere nå", type="primary"):
                with st.spinner(f"Sender e-post til {len(mottakere_valgt)} mottaker(e)..."):
                    sendt_ant, feil = send_felles_epost(mottakere_valgt, epost_emne, epost_innhold)
                    if sendt_ant > 0:
                        st.success(f"Vellykket! Sendte {sendt_ant} e-post(er).")
                    if feil:
                        for f_msg in feil:
                            st.error(f_msg)
        else:
            st.info("Huk av i boksene for 'Velg 📩' i tabellene ovenfor for å velge hvem som skal motta e-post.")

    with st.expander("Importér kamper fra Excel"):
        uploaded_file = st.file_uploader("Last opp Kamper (Excel)", type=["xlsx", "xls", "csv"])
        if uploaded_file and st.button("Importér Kamper", type="primary"):
            try:
                df_import = pd.read_csv(uploaded_file, sep=None, engine='python') if uploaded_file.name.endswith(
                    '.csv') else pd.read_excel(uploaded_file)
                rename_dict = {col: db_col for col in df_import.columns for db_col, aliases in EXCEL_ALIASES.items() if
                               str(col).strip().lower() in [a.lower() for a in aliases]}
                df_final = df_import.rename(columns=rename_dict)[
                    [col for col in df_import.rename(columns=rename_dict).columns if col in EXCEL_ALIASES.keys()]]
                if 'dato' in df_final.columns:
                    df_final['dato'] = pd.to_datetime(df_final['dato'], errors='coerce').dt.strftime('%Y-%m-%d')
                if 'tid' in df_final.columns:
                    df_final['tid'] = df_final['tid'].astype(str).str[:5]
                if 'kampnr' in df_final.columns:
                    df_final['kampnr'] = df_final['kampnr'].astype(str).str.replace(".0", "", regex=False)

                # Klipper bort alt etter første komma
                if 'turnering' in df_final.columns:
                    df_final['turnering'] = df_final['turnering'].astype(str).apply(lambda x: x.split(',')[0].strip())

                df_final = df_final.fillna('')

                imported_count = 0
                c = conn.cursor()

                importerte_kampnr = [str(k).replace(".0", "").strip() for k in df_final['kampnr'].dropna().tolist() if
                                     str(k).strip()]
                if importerte_kampnr:
                    c.execute("""
                              UPDATE kamper
                              SET aktiv  = FALSE,
                                  status = '❌ Kansellert/Flyttet'
                              WHERE kampnr NOT IN %s
                                AND (aktiv = TRUE OR aktiv IS NULL)
                              """, (tuple(importerte_kampnr),))

                for _, row in df_final.iterrows():
                    knr = str(row.get('kampnr', '')).strip()
                    if not knr:
                        continue

                    c.execute("SELECT dato, tid, bane, status FROM kamper WHERE kampnr=%s", (knr,))
                    eksisterende = c.fetchone()

                    if eksisterende:
                        ex_dato, ex_tid, ex_bane, ex_status = eksisterende
                        ny_dato, ny_tid, ny_bane = row.get('dato', ''), row.get('tid', ''), row.get('bane', '')
                        ny_status = ex_status
                        if ex_dato != ny_dato or ex_tid != ny_tid or ex_bane != ny_bane:
                            ny_status = "🔄 Endret"

                        c.execute('''UPDATE kamper
                                     SET runde=%s,
                                         dato=%s,
                                         tid=%s,
                                         hjemmelag=%s,
                                         bortelag=%s,
                                         bane=%s,
                                         arrangor=%s,
                                         turnering=%s,
                                         status=%s,
                                         aktiv=TRUE
                                     WHERE kampnr = %s''',
                                  (row.get('runde'), ny_dato, ny_tid, row.get('hjemmelag'), row.get('bortelag'),
                                   ny_bane, row.get('arrangor'), row.get('turnering'), ny_status, knr))
                    else:
                        c.execute('''INSERT INTO kamper (kampnr, runde, dato, tid, hjemmelag, bortelag, bane, arrangor,
                                                         dommer_1, dommer_2, observator, turnering, status, aktiv)
                                     VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)''',
                                  (knr, row.get('runde'), row.get('dato'), row.get('tid'),
                                   row.get('hjemmelag'), row.get('bortelag'), row.get('bane'), row.get('arrangor'),
                                   row.get('dommer_1'), row.get('dommer_2'), row.get('observator'),
                                   row.get('turnering'), '🆕 Ny'))
                    imported_count += 1

                df_all = load_data(conn)
                st.success(f"Suksess! Synkroniserte {imported_count} kamper.")
            except Exception as e:
                st.error(f"Feil ved import: {e}")

    with st.expander("Importér Dommerregister fra Excel"):
        uploaded_dommere = st.file_uploader("Last opp Dommere (Excel)", type=["xlsx", "xls"])
        if uploaded_dommere and st.button("Importér Dommere", type="primary"):
            try:
                temp_filename = "temp_dommere_upload.xlsx"
                with open(temp_filename, "wb") as f:
                    f.write(uploaded_dommere.getbuffer())
                sync_referees_to_db(df_all, conn, temp_filename)
                os.remove(temp_filename)
                st.success("Suksess! Dommerregisteret ble oppdatert.")
                st.cache_data.clear()
                st.rerun()
            except Exception as e:
                st.error(f"Feil ved import av dommere: {e}")

    st.divider()
    st.subheader("Administrer Dommere og Observatører")
    with st.expander("Aktiver / Deaktiver Dommere og Observatørrettigheter"):
        df_dommere_status = execute_query_to_df("SELECT * FROM dommer_status ORDER BY navn", conn)
        df_dommere_status['aktiv'] = df_dommere_status['aktiv'].astype(bool)
        if 'kan_vaere_observator' not in df_dommere_status.columns:
            df_dommere_status['kan_vaere_observator'] = False
        else:
            df_dommere_status['kan_vaere_observator'] = df_dommere_status['kan_vaere_observator'].astype(bool)

        edited_dommere = st.data_editor(
            df_dommere_status, hide_index=True, width="stretch",
            column_config={
                "navn": st.column_config.TextColumn("Navn", disabled=True),
                "type_dommer": st.column_config.TextColumn("Type / Nivå", disabled=True),
                "kan_vaere_observator": st.column_config.CheckboxColumn("Er Observatør 👁️", default=False),
                "aktiv": st.column_config.CheckboxColumn("Aktiv", default=True)
            }
        )
        if st.button("Lagre Dommer- og Observatørstatus", type="secondary"):
            c = conn.cursor()
            for _, row in edited_dommere.iterrows():
                c.execute("UPDATE dommer_status SET aktiv=%s, kan_vaere_observator=%s WHERE navn=%s",
                          (bool(row['aktiv']), bool(row['kan_vaere_observator']), row['navn']))
            st.success("Status oppdatert!")
            st.cache_data.clear()
            st.rerun()

    st.divider()
    st.subheader("Register for Dommerkontakter")
    with st.expander("Opprett eller rediger dommerkontakt"):
        valgt_handling = st.selectbox("Hvem vil du redigere?", ["-- Opprett ny kontakt --"] + ansvarlig_navn_liste)

        with st.form("kontakt_form", clear_on_submit=True):
            col1, col2 = st.columns(2)

            if valgt_handling == "-- Opprett ny kontakt --":
                ny_navn = col1.text_input("Navn på dommerkontakt")
            else:
                ny_navn = valgt_handling
                col1.text_input("Navn på dommerkontakt", value=ny_navn, disabled=True)

            ny_epost = col1.text_input("E-post (La stå tom for å beholde eksisterende)")
            ny_tlf = col2.text_input("Telefon (La stå tom for å beholde eksisterende)")
            valgte_lag = col2.multiselect("Velg årskull/turnering de har ansvar for:", turnering_liste)

            if st.form_submit_button("Lagre Kontakt"):
                if ny_navn and valgte_lag:
                    c = conn.cursor()
                    lag_str = "|".join(valgte_lag)

                    if valgt_handling == "-- Opprett ny kontakt --":
                        c.execute('''INSERT INTO dommer_ansvar (navn, epost, telefon, lag_liste)
                                     VALUES (%s, %s, %s, %s)''', (ny_navn, ny_epost, ny_tlf, lag_str))
                    else:
                        epost_som_brukes = ny_epost if ny_epost else \
                            df_ansvarlige[df_ansvarlige['navn'] == ny_navn]['epost'].values[0]
                        ny_tlf_val = ny_tlf if ny_tlf else \
                            df_ansvarlige[df_ansvarlige['navn'] == ny_navn]['telefon'].values[0]
                        c.execute('''UPDATE dommer_ansvar
                                     SET epost=%s,
                                         telefon=%s,
                                         lag_liste=%s
                                     WHERE navn = %s''', (epost_som_brukes, ny_tlf_val, lag_str, ny_navn))

                    st.success(f"Oppdatert ansvar for {ny_navn}!")
                    st.cache_data.clear()
                    st.rerun()
                else:
                    st.warning("Du må fylle inn navn og velge minst ett årskull.")

        if not df_ansvarlige.empty:
            st.markdown("**Oversikt over eksisterende kontakter:**")
            st.info("Bruk nedtrekksmenyen over for å redigere årskullene, så formatet lagres riktig.")
            edited_kontakter = st.data_editor(
                df_ansvarlige.drop(columns=['selvbetjening'], errors='ignore'),
                hide_index=True, width="stretch", disabled=["lag_liste"]
            )
            if st.button("Oppdater endringer gjort i tabellen", type="secondary"):
                c = conn.cursor()
                for _, row in edited_kontakter.iterrows():
                    c.execute("UPDATE dommer_ansvar SET epost=%s, telefon=%s WHERE navn=%s",
                              (row['epost'], row['telefon'], row['navn']))
                st.success("Kontaktliste oppdatert.")
                st.cache_data.clear()
                st.rerun()

# ==========================================
# FELLES FOR ADMIN OG LAGLEDER: BERAMMING
# ==========================================
st.divider()
c = conn.cursor()

if user_role == "lagleder":
    st.subheader(f"Lagleder Dashboard: {st.session_state.user_name}")

    # 1. SELVBETJENING TOGGLE
    c.execute("SELECT selvbetjening FROM dommer_ansvar WHERE navn=%s", (st.session_state.user_name,))
    sb_status = c.fetchone()
    current_sb = bool(sb_status[0]) if sb_status else True
    ny_sb = st.toggle("La dommere melde interesse for mine kamper selv (Selvbetjening)", value=current_sb)
    if ny_sb != current_sb:
        c.execute("UPDATE dommer_ansvar SET selvbetjening=%s WHERE navn=%s", (bool(ny_sb), st.session_state.user_name))
        st.success("Selvbetjeningsstatus oppdatert!")

    c.execute("""
              SELECT ds.navn
              FROM dommer_status ds
              WHERE ds.type_dommer = 'Nivå 11'
                AND ds.navn NOT IN (SELECT dommer_navn FROM godkjente_opprykk)
              """)
    potensielle_opprykk = c.fetchall()
    kandidater_til_godkjenning = [row[0] for row in potensielle_opprykk if get_match_count(conn, row[0]) >= 10]

    if kandidater_til_godkjenning:
        st.warning("🔔 Følgende Nivå 11-dommere har dømt 10+ kamper og avventer godkjenning for 11-årskamper:")
        for kand in kandidater_til_godkjenning:
            if st.button(f"Godkjenn {kand} for 11-årskamper", key=kand):
                c.execute("INSERT INTO godkjente_opprykk (dommer_navn) VALUES (%s)", (kand,))
                st.success(f"{kand} er nå godkjent!")
                st.cache_data.clear()
                st.rerun()
    st.divider()

if user_role == "admin":
    st.subheader("Beramming av dommere og observatører (Alle kamper)")
    view_df = df_all.copy()
else:
    st.subheader("Mine kamper")
    renset_ansvar = [re.sub(r'\s+', '', str(t).lower()) for t in st.session_state.user_teams]
    mask = df_all['turnering'].apply(lambda x: re.sub(r'\s+', '', str(x).lower()) in renset_ansvar)
    view_df = df_all[mask].copy()

    vis_laaste = st.checkbox("Vis også låste kamper (TA)", value=False)
    if not vis_laaste:
        view_df = view_df[view_df['laast'] == False]

if not view_df.empty:
    render_kpi_dashboard(view_df, role_title="Dine lag" if user_role == "lagleder" else "Klubben totalt")

    with st.expander("📊 Vis dommerstatistikk (Antall tildelte kamper)"):
        c.execute("""
                  SELECT dommer, COUNT(*) as antall
                  FROM (SELECT dommer_1 as dommer
                        FROM kamper
                        WHERE dommer_1 != ''
                          AND dommer_1 IS NOT NULL
                        UNION ALL
                        SELECT dommer_2 as dommer
                        FROM kamper
                        WHERE dommer_2 != ''
                          AND dommer_2 IS NOT NULL) as subquery
                  GROUP BY dommer
                  ORDER BY antall DESC
                  """)
        stats = c.fetchall()
        if stats:
            st.dataframe(pd.DataFrame(stats, columns=["Dommer", "Antall kamper"]), hide_index=True)
        else:
            st.info("Ingen kamper er tildelt ennå.")

    c.execute("""
              SELECT dommer, COUNT(*)
              FROM (SELECT dommer_1 as dommer
                    FROM kamper
                    WHERE dommer_1 != ''
                      AND dommer_1 IS NOT NULL
                    UNION ALL
                    SELECT dommer_2 as dommer
                    FROM kamper
                    WHERE dommer_2 != ''
                      AND dommer_2 IS NOT NULL) sub
              GROUP BY dommer
              """)
    match_count_dict = dict(c.fetchall())

    c.execute("SELECT navn, type_dommer FROM dommer_status")
    nivaa_dict = {row[0]: row[1] for row in c.fetchall()}

    c.execute("SELECT kampnr, dommer_navn FROM dommer_onsker")
    onsker_data = c.fetchall()

    onsker_dict = {}
    for knr, dnavn in onsker_data:
        nivaa = nivaa_dict.get(dnavn, "Ukjent")
        kamper_dømt = match_count_dict.get(dnavn, 0)
        formatert_navn = f"{dnavn} ({nivaa} | {kamper_dømt} kamper)"
        onsker_dict.setdefault(knr, []).append(formatert_navn)

    view_df['Interesserte dommere'] = view_df['kampnr'].map(lambda x: onsker_dict.get(x, []))
    if 'laast' not in view_df.columns:
        view_df['laast'] = False
    view_df['laast'] = view_df['laast'].astype(bool)
    if 'status' not in view_df.columns:
        view_df['status'] = ''

    if 'krever_ekstra' not in view_df.columns:
        view_df['krever_ekstra'] = False
    view_df['krever_ekstra'] = view_df['krever_ekstra'].fillna(False).astype(bool)
    if 'krevende_merknad' not in view_df.columns:
        view_df['krevende_merknad'] = ''
    view_df['krevende_merknad'] = view_df['krevende_merknad'].fillna('')

    aktiv_dommer_liste = get_active_referees_list(conn)
    aktiv_observator_liste = get_active_observers_list(conn)

    col_f1, col_f2, col_f3 = st.columns([1.2, 1.2, 1])
    with col_f1:
        filter_options = ["Alle"] + sorted(view_df['dato'].dropna().unique().tolist())
        filter_date = st.selectbox("Filtrer på dato:", filter_options)
    with col_f2:
        filter_obs = st.selectbox("Observatør-filter:", ["Alle kamper", "Med observatør 👁️", "Uten observatør (Trenger veileder) ⚠️"])
    with col_f3:
        filter_krevende = st.checkbox("Vis kun krevende kamper 🔥", value=False)

    display_df = view_df.copy()
    if filter_date != "Alle":
        display_df = display_df[display_df['dato'] == filter_date]
    if filter_obs == "Med observatør 👁️":
        display_df = display_df[display_df['observator'].fillna('').str.strip() != '']
    elif filter_obs == "Uten observatør (Trenger veileder) ⚠️":
        display_df = display_df[display_df['observator'].fillna('').str.strip() == '']
    if filter_krevende:
        display_df = display_df[display_df['krever_ekstra'] == True]

    if user_role == "admin":
        st.markdown(
            "Fyll inn dommere og observatører. **Huk av for 'Låst (TA)'** når kampen er ferdig berammet i MinIdrett/TA. **Marker 'Krevende 🔥'** for kamper som krever ekstra oppfølging.")
    else:
        st.markdown(
            "Sett opp dommere på dine kamper. **Marker 'Krevende 🔥'** hvis kampen krever erfarne dommere eller observatør. **Admin vil låse kampen** når den er ferdig berammet i TA.")

    kampnr_konfig = (
        st.column_config.TextColumn("Kamp-ID", disabled=True)
        if user_role == "admin"
        else None
    )

    edited_df = st.data_editor(
        display_df, num_rows="dynamic" if user_role == "admin" else "fixed", width="stretch",
        disabled=["kampnr", "dato", "hjemmelag", "bortelag", "turnering", "Interesserte dommere",
                  "status"], hide_index=True,
        column_config={
            "kampnr": kampnr_konfig,
            "dommer_1": st.column_config.SelectboxColumn("Dommer 1 🔽",
                                                         help="Klikk to ganger for å velge fra listen over aktive dommere.",
                                                         options=aktiv_dommer_liste),
            "dommer_2": st.column_config.SelectboxColumn("Dommer 2 🔽",
                                                         help="Klikk to ganger for å velge fra listen over aktive dommere.",
                                                         options=aktiv_dommer_liste),
            "observator": st.column_config.SelectboxColumn("Observatør 👁️",
                                                           options=aktiv_observator_liste),
            "krever_ekstra": st.column_config.CheckboxColumn("Krevende 🔥",
                                                             help="Huk av dersom kampen krever ekstra erfaring eller oppfølging"),
            "krevende_merknad": st.column_config.TextColumn("Merknad 📝",
                                                            help="F.eks. lokaloppgjør, høyt tempo"),
            "Interesserte dommere": st.column_config.ListColumn("🙋‍♂️ Ønsker (Nivå | Kamper)", width="large"),
            "laast": st.column_config.CheckboxColumn("Låst (TA) 🔒"),
            "status": st.column_config.TextColumn("Status"),
            "arrangor": None,
            "runde": None
        }
    )
    col_save, col_clear, col_export = st.columns([1.5, 1.5, 2])
    with col_save:
        if st.button("Lagre Beramming", type="primary"):
            with conn.cursor() as c:
                endret_antall = 0
                for idx, row in edited_df.iterrows():
                    orig_row = display_df.loc[idx]

                    har_endring = (
                            str(row.get('dommer_1', '')) != str(orig_row.get('dommer_1', '')) or
                            str(row.get('dommer_2', '')) != str(orig_row.get('dommer_2', '')) or
                            str(row.get('observator', '')) != str(orig_row.get('observator', '')) or
                            str(row.get('bane', '')) != str(orig_row.get('bane', '')) or
                            str(row.get('tid', '')) != str(orig_row.get('tid', '')) or
                            bool(row.get('laast', False)) != bool(orig_row.get('laast', False)) or
                            bool(row.get('krever_ekstra', False)) != bool(orig_row.get('krever_ekstra', False)) or
                            str(row.get('krevende_merknad', '')).strip() != str(orig_row.get('krevende_merknad', '')).strip()
                    )

                    if har_endring:
                        c.execute('''UPDATE kamper
                                     SET dommer_1=%s,
                                         dommer_2=%s,
                                         observator=%s,
                                         bane=%s,
                                         tid=%s,
                                         laast=%s,
                                         krever_ekstra=%s,
                                         krevende_merknad=%s
                                     WHERE kampnr = %s''',
                                  (str(row.get('dommer_1', '')), str(row.get('dommer_2', '')),
                                   str(row.get('observator', '')),
                                   str(row.get('bane', '')), str(row.get('tid', '')), bool(row.get('laast', False)),
                                   bool(row.get('krever_ekstra', False)), str(row.get('krevende_merknad', '')).strip(),
                                   str(row['kampnr'])))
                        endret_antall += 1

            if endret_antall > 0:
                st.success(f"Oppdatert {endret_antall} kamp(er)!")
                st.cache_data.clear()
                st.rerun()
            else:
                st.info("Ingen endringer å lagre.")

    with col_clear:
        if st.button("Fjern 'Ny/Endret'-varsler", type="secondary"):
            with conn.cursor() as c:
                for kampnr in view_df['kampnr']:
                    c.execute("UPDATE kamper SET status='' WHERE kampnr=%s", (kampnr,))
            st.cache_data.clear()
            st.rerun()

    with col_export:
        if user_role == "admin":
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                df_all.to_excel(writer, index=False, sheet_name='Kamper')
            st.download_button(label="⬇️ Eksporter hele databasen til Excel", data=buffer.getvalue(),
                               file_name=f"dommeroppsett_eksport_{date.today().strftime('%Y%m%d')}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               type="secondary")
else:
    st.info("Fant ingen kamper.")