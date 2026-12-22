import streamlit as st


def render_kpi_dashboard(df_kamper, role_title="Klubben"):
    """
    Tegner et responsivt KPI-panel som viser nøkkeltall og veiledningsgrad.
    """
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
