import streamlit as st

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

# Hent passord og e-post-konfigurasjon trygt fra secrets
passwords_sec = st.secrets.get("passwords", {}) if hasattr(st, "secrets") else {}
ADMIN_PASSORD = passwords_sec.get("admin", "admin123")
LAGLEDER_PASSORD = passwords_sec.get("lagleder", "dommer123")
DOMMER_PASSORD = passwords_sec.get("dommer", "fløyte")
OBSERVATOR_PASSORD = passwords_sec.get("observator", DOMMER_PASSORD)

email_sec = st.secrets.get("email", {}) if hasattr(st, "secrets") else {}
ADMIN_EPOST = email_sec.get("admin_epost", "")
