import secrets
import hashlib
from datetime import datetime, timedelta
import pandas as pd
import streamlit as st

from config import (
    ADMIN_PASSORD,
    LAGLEDER_PASSORD,
    DOMMER_PASSORD,
    OBSERVATOR_PASSORD,
    ADMIN_EPOST,
    KREVER_EPOST_INNLOGGING
)
from db import (
    get_active_referees_list,
    get_active_observers_list,
    registrer_siste_innlogging
)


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

        matcher = (lagret_hash and lagret_hash == skrevet_hash) or (lagret_kode and lagret_kode == skrevet_kode_clean)

        if matcher:
            c.execute("DELETE FROM engangskoder WHERE epost = %s", (mottaker_epost_clean,))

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


def render_sidebar_login(conn, df_ansvarlige, ansvarlig_navn_liste):
    """
    Tegner innlogging i sidemenyen for alle roller (Admin, Lagleder, Dommer, Observatør).
    """
    st.sidebar.image("FreidigCrest.avif", width=150)
    st.sidebar.title("Innlogging")

    if not st.session_state.logged_in:
        login_type = st.sidebar.radio("Logg inn som:",
                                      ["Administrator", "Dommerkontakt / Lagleder", "Dommer", "Observatør"])

        if login_type == "Administrator":
            if ADMIN_EPOST:
                st.sidebar.caption("Send engangskode til registrert administrator-adresse.")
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

                with conn.cursor() as c:
                    epost_val = ""
                    epost_aktivert = False
                    if valgt_navn:
                        c.execute("SELECT epost, epost_aktivert FROM dommer_ansvar WHERE navn=%s", (valgt_navn,))
                        r = c.fetchone()
                        if r:
                            epost_val, epost_aktivert = r[0] or "", bool(r[1])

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

                with conn.cursor() as c:
                    epost_val = ""
                    epost_aktivert = False
                    if valgt_dommer:
                        c.execute("SELECT epost, epost_aktivert FROM dommer_status WHERE navn=%s", (valgt_dommer,))
                        r = c.fetchone()
                        if r:
                            epost_val, epost_aktivert = r[0] or "", bool(r[1])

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
                st.sidebar.info("Ingen aktive observatører registrert ennå.")
            else:
                valgt_observator = st.sidebar.selectbox("Hvem er du?", aktiv_observator_liste)

                with conn.cursor() as c:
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
