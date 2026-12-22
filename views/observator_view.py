import pandas as pd
import streamlit as st
from db import get_active_observers_list


def render_observator_view(conn, df_all):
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
