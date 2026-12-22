import re
from datetime import date
import pandas as pd
import streamlit as st

from config import OVERSTYR_NIVAA_KRAV
from db import get_match_count, get_allowed_ages, get_age_from_turnering


def render_dommer_view(conn, df_all):
    with conn.cursor() as c:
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

    # 1. MINE TILDELTE KAMPER
    st.markdown("### 📋 Mine tildelte kamper")
    i_dag = date.today().strftime('%Y-%m-%d')

    with conn.cursor() as c:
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

    with conn.cursor() as c:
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

        with conn.cursor() as c:
            c.execute("SELECT COUNT(*) FROM dommer_status WHERE type_dommer=%s AND aktiv=TRUE", (nivaa,))
            antall_dommere_samme_nivaa = c.fetchone()[0] or 1
        maks_kvote = 99

        st.info(
            f"Basert på kapasitet og rettferdig fordeling kan du melde interesse på inntil **{maks_kvote}** av disse kampene.")
        st.caption("ℹ️ **Veiledning:** Kamper merket med `👁️` har observatør på plass for å veilede deg underveis. Kamper merket med `🔥` krever litt ekstra erfaring.")

        with conn.cursor() as c:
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
                with conn.cursor() as c:
                    c.execute("DELETE FROM dommer_onsker WHERE dommer_navn=%s", (st.session_state.user_name,))
                    for knr in valgte_kampnr:
                        c.execute("INSERT INTO dommer_onsker (kampnr, dommer_navn) VALUES (%s, %s)",
                                  (knr, st.session_state.user_name))
                st.success("Dine ønsker er lagret!")
    else:
        st.info(
            "Det er for øyeblikket ingen ledige kamper som passer ditt nivå (eller årskullene har stengt for selvbetjening).")
