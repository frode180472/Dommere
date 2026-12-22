import os
import re
import psycopg2
import pandas as pd
import streamlit as st
from datetime import datetime


@st.cache_resource(ttl=600)
def init_connection():
    db_url = st.secrets["supabase"]["db_url"]
    conn = psycopg2.connect(db_url)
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
    df = execute_query_to_df(
        "SELECT * FROM kamper WHERE (aktiv = TRUE OR aktiv IS NULL) ORDER BY dato ASC, tid ASC",
        _conn
    )
    if not df.empty:
        if 'krever_ekstra' not in df.columns:
            df['krever_ekstra'] = False
        df['krever_ekstra'] = df['krever_ekstra'].fillna(False).astype(bool)
        if 'krevende_merknad' not in df.columns:
            df['krevende_merknad'] = ''
        df['krevende_merknad'] = df['krevende_merknad'].fillna('')
    return df


@st.cache_data(ttl=300)
def load_ansvarlige(_conn):
    return execute_query_to_df("SELECT * FROM dommer_ansvar ORDER BY navn", _conn)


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
        except Exception as e:
            st.error(f"Kunne ikke lese dommerfil ({filepath}): {e}")

    with conn.cursor() as c:
        for navn, (dtype, epost, er_obs) in dommer_info.items():
            if epost:
                c.execute("""
                    INSERT INTO dommer_status (navn, aktiv, type_dommer, epost, kan_vaere_observator)
                    VALUES (%s, TRUE, %s, %s, %s)
                    ON CONFLICT (navn) DO UPDATE SET
                        type_dommer = CASE WHEN EXCLUDED.type_dommer != '' THEN EXCLUDED.type_dommer ELSE dommer_status.type_dommer END,
                        epost = CASE WHEN EXCLUDED.epost != '' THEN EXCLUDED.epost ELSE dommer_status.epost END,
                        kan_vaere_observator = EXCLUDED.kan_vaere_observator
                """, (navn, dtype, epost, er_obs))
            else:
                c.execute("""
                    INSERT INTO dommer_status (navn, aktiv, type_dommer, kan_vaere_observator)
                    VALUES (%s, TRUE, %s, %s)
                    ON CONFLICT (navn) DO UPDATE SET
                        type_dommer = CASE WHEN EXCLUDED.type_dommer != '' THEN EXCLUDED.type_dommer ELSE dommer_status.type_dommer END,
                        kan_vaere_observator = EXCLUDED.kan_vaere_observator
                """, (navn, dtype, er_obs))

        # Finn aktive dommere fra kampoppsettet
        if not db_df.empty:
            kamp_dommere = set()
            for col in ['dommer_1', 'dommer_2', 'observator']:
                if col in db_df.columns:
                    for d in db_df[col].dropna():
                        d_str = str(d).strip()
                        if d_str and d_str.lower() not in ['nan', 'none', '']:
                            kamp_dommere.add(d_str)

            for d in kamp_dommere:
                if d not in dommer_info:
                    c.execute("""
                        INSERT INTO dommer_status (navn, aktiv, type_dommer)
                        VALUES (%s, TRUE, 'Ukjent')
                        ON CONFLICT (navn) DO NOTHING
                    """, (d,))


@st.cache_data(ttl=300)
def get_active_referees_list(_conn):
    with _conn.cursor() as c:
        c.execute("SELECT navn FROM dommer_status WHERE aktiv=TRUE ORDER BY navn")
        return [""] + [row[0] for row in c.fetchall()]


@st.cache_data(ttl=300)
def get_active_observers_list(_conn):
    with _conn.cursor() as c:
        c.execute("SELECT navn FROM dommer_status WHERE aktiv=TRUE AND kan_vaere_observator=TRUE ORDER BY navn")
        return [""] + [row[0] for row in c.fetchall()]


def get_match_count(conn, dommer_navn):
    with conn.cursor() as c:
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


@st.cache_resource(ttl=3600)
def oppstart_databasesynk():
    c_conn = get_db_connection()
    init_db(c_conn)
    df_temp = load_data(c_conn)
    sync_referees_to_db(df_temp, c_conn, 'old/dommere.xlsx')
    return True
