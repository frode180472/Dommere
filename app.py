import streamlit as st

st.set_page_config(page_title="Freidig Dommere – Ny adresse", page_icon="⚽")
st.markdown("<meta http-equiv=\"refresh\" content=\"3; url=https://dommere.onrender.com\">", unsafe_allow_html=True)
st.title("⚽ Freidig Dommere har flyttet!")
st.info("Tjenesten kjører nå på ny og raskere server. Du blir videresendt automatisk om 3 sekunder...")
st.link_button("Gå til nye Freidig Dommere →", "https://dommere.onrender.com", type="primary")
