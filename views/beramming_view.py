import io
import re
from datetime import date
import pandas as pd
import streamlit as st

from db import (
    get_match_count,
    get_active_referees_list,
    get_active_observers_list
)
from views.kpi import render_kpi_dashboard


def render_beramming_view(conn, df_all, user_role):
    st.divider()

    if user_role == "lagleder":
        st.subheader(f"Lagleder Dashboard: {st.session_state.user_name}")

        with conn.cursor() as c:
            c.execute("SELECT selvbetjening FROM dommer_ansvar WHERE navn=%s", (st.session_state.user_name,))
            sb_status = c.fetchone()
            current_sb = bool(sb_status[0]) if sb_status else True

        ny_sb = st.toggle("La dommere melde interesse for mine kamper selv (Selvbetjening)", value=current_sb)
        if ny_sb != current_sb:
            with conn.cursor() as c:
                c.execute("UPDATE dommer_ansvar SET selvbetjening=%s WHERE navn=%s", (bool(ny_sb), st.session_state.user_name))
            st.success("Selvbetjeningsstatus oppdatert!")

        with conn.cursor() as c:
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
                    with conn.cursor() as c:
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
            with conn.cursor() as c:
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

        with conn.cursor() as c:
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
                @st.cache_data(show_spinner=False)
                def _lag_excel_eksport(df):
                    buf = io.BytesIO()
                    with pd.ExcelWriter(buf, engine='openpyxl') as writer:
                        df.to_excel(writer, index=False, sheet_name='Kamper')
                    return buf.getvalue()

                st.download_button(label="⬇️ Eksporter hele databasen til Excel", data=_lag_excel_eksport(df_all),
                                   file_name=f"dommeroppsett_eksport_{date.today().strftime('%Y%m%d')}.xlsx",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                   type="secondary")
    else:
        st.info("Fant ingen kamper.")
