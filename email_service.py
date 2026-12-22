import smtplib
from email.mime.text import MIMEText
import streamlit as st


def send_felles_epost(mottakere, emne, innhold):
    """
    Sender felles e-post til en liste over mottakere [(epost_streng, navn), ...]
    Håndterer semikolon- og komma-separerte adresser.
    """
    try:
        email_cfg = st.secrets.get("email", {})
        smtp_server = email_cfg.get("smtp_server", "smtp.gmail.com")
        smtp_port = email_cfg.get("smtp_port", 587)
        avsender = email_cfg.get("smtp_user", "")
        passord = email_cfg.get("smtp_password", "")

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
