import os
import re
import pandas as pd
import streamlit as st

from config import EXCEL_ALIASES
from db import execute_query_to_df, sync_referees_to_db, load_data
from email_service import send_felles_epost


def render_admin_management_view(conn, df_all, df_ansvarlige, ansvarlig_navn_liste, turnering_liste):
    with st.expander("📈 Brukerstatistikk & E-post-styring"):
        st.subheader("Send e-post og administrer e-post-innlogging")
        st.info("Huk av for 'Velg' på personene du vil sende e-post til, eller huk av for 'E-post Innlogging' for å aktivere kode-innlogging.")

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
                    with conn.cursor() as c:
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

                edited_dommere_stat = st.data_editor(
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
                    with conn.cursor() as c:
                        for _, row in edited_dommere_stat.iterrows():
                            c.execute(
                                "UPDATE dommer_status SET epost=%s, epost_aktivert=%s, motta_varsler=%s WHERE navn=%s",
                                (row['epost'], bool(row['epost_aktivert']), bool(row['motta_varsler']), row['navn']))
                    st.success("Oppdatert!")
                    st.cache_data.clear()
                    st.rerun()

                for _, r in edited_dommere_stat[edited_dommere_stat['Velg'] == True].iterrows():
                    if r['epost']:
                        mottakere_valgt.append((r['epost'], r['navn']))

        st.divider()
        st.markdown(f"**Utsending av felles e-post ({len(mottakere_valgt)} mottakere valgt):**")
        with st.form("epost_form"):
            emne = st.text_input("Emne:")
            innhold = st.text_area("Innhold i e-posten:", height=150)
            send_knapp = st.form_submit_button("Send E-post til Valgte", type="primary")

            if send_knapp:
                if not mottakere_valgt:
                    st.warning("Ingen mottakere er valgt!")
                elif not emne or not innhold:
                    st.warning("Både emne og innhold må fylles ut.")
                else:
                    with st.spinner("Sender e-post..."):
                        antall, feil = send_felles_epost(mottakere_valgt, emne, innhold)
                        if antall > 0:
                            st.success(f"E-post ble sendt til {antall} adresser!")
                        if feil:
                            st.error(f"Det oppstod feil ved sending til noen mottakere: {', '.join(feil)}")

    with st.expander("Importér kamper fra Excel (MinIdrett / TA)"):
        uploaded_file = st.file_uploader("Last opp terminliste (Excel)", type=["xlsx", "xls"])
        if uploaded_file and st.button("Synkroniser Kamper", type="primary"):
            try:
                df_excel = pd.read_excel(uploaded_file)
                mapping = {}
                for standard_navn, alias_liste in EXCEL_ALIASES.items():
                    for kolonne in df_excel.columns:
                        if kolonne.strip().lower() in [a.strip().lower() for a in alias_liste]:
                            mapping[kolonne] = standard_navn
                            break
                df_mapped = df_excel.rename(columns=mapping)

                pakrevde = ['kampnr', 'hjemmelag', 'bortelag', 'dato', 'tid']
                mangler = [k for k in pakrevde if k not in df_mapped.columns]
                if mangler:
                    st.error(f"Excel-arket mangler nødvendige kolonner: {mangler}")
                    st.stop()

                df_final = df_mapped[[k for k in EXCEL_ALIASES.keys() if k in df_mapped.columns]].copy()
                df_final['dato'] = pd.to_datetime(df_final['dato'], errors='coerce').dt.strftime('%Y-%m-%d')
                df_final['tid'] = pd.to_datetime(df_final['tid'], format='%H:%M:%S',
                                                 errors='coerce').dt.strftime('%H:%M').fillna(
                    df_final['tid'].astype(str))

                with conn.cursor() as c:
                    imported_count = 0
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
            with conn.cursor() as c:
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
                    with conn.cursor() as c:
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
                with conn.cursor() as c:
                    for _, row in edited_kontakter.iterrows():
                        c.execute("UPDATE dommer_ansvar SET epost=%s, telefon=%s WHERE navn=%s",
                                  (row['epost'], row['telefon'], row['navn']))
                st.success("Kontaktliste oppdatert.")
                st.cache_data.clear()
                st.rerun()
