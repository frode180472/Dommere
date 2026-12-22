# 🟨 Dommerberamming Freidig Håndball

En Streamlit-basert webapplikasjon bygget for Freidig Håndball (DBH og D1) for å forenkle og automatisere prosessen med dommerberamming. Applikasjonen lar administratorer og lagledere beramme kamper, mens dommere og observatører kan melde interesse og administrere sine oppdrag.

## 🌟 Nøkkelfunksjoner

Applikasjonen har rollebasert tilgangskontroll med fire hovedvisninger:

### 1. Administrator (`admin`)
* **Import/Eksport:** Last opp kampoppsett og dommerregister direkte fra Excel-filer (MinIdrett-eksport). Appen oppdaterer kun endringer (f.eks. flyttede kamper) og bevarer eksisterende beramming.
* **Full oversikt:** Beram dommere og observatører på tvers av alle årskull, merk kamper som "Låst i TA", og hold oversikt over dommerstatistikk.
* **Krevende kamper & Observatører:** Merk eller filtrer ut krevende kamper, og sikre at observatører og erfarne dommere prioriteres der behovet er størst.
* **Brukeradministrasjon & E-post:** Aktiver/deaktiver dommere, administrer dommerkontakter, og send felles e-postvarsler.
* **Eksport til Excel:** Komplett eksport av databasen til Excel for videre bearbeiding.

### 2. Dommerkontakt / Lagleder (`lagleder`)
* **Årskull-fokus:** Får kun opp kamper for de lagene/årskullene de har fått tildelt ansvar for.
* **Selvbetjening:** Kan styre om dommere kan melde interesse for sine kamper.
* **Krevende kamper:** Kan flagge kamper som krever litt ekstra erfaring av dommerne med merknad til dommer/observatør.
* **Godkjenning (Opprykk):** Får automatisk varsel når en Nivå 11-dommer har dømt 10 kamper, og kan godkjenne dem for å dømme eldre klasser.

### 3. Observatør (`observator`)
* **Veiledningsoversikt:** Se hvilke kamper som trenger observatør, med spesiell prioritering av krevende kamper.
* **Meld deg på:** Skriv deg på som observatør på ledige kamper for å veilede unge dommere.

### 4. Dommer (`dommer`)
* **Personlig oversikt:** Se kommende tildelte kamper, hvem du dømmer sammen med (makker), og om det er satt opp observatør på kampen.
* **Selvbetjening:** Se ledige kamper som matcher dommerens godkjente nivå. Tydelig merking av kamper som har observatør eller som er markert som krevende.
* **Meld interesse:** Velg hvilke kamper som passer. Systemet viser disse ønskene direkte i berammingstabellen til admin/lagleder.

---

## 🛠 Teknologi og Avhengigheter

* **Frontend:** [Streamlit](https://streamlit.io/) (Python)
* **Database:** PostgreSQL via [Supabase](https://supabase.com/) (`psycopg2`)
* **Datahåndtering:** `pandas`, `openpyxl`
* **E-post:** `smtplib` (Innebygd Python-bibliotek)

### Nødvendige Python-pakker (`requirements.txt`)

```text
streamlit
pandas
openpyxl
psycopg2-binary
```

---

## 🚀 Oppsett og Installasjon

**1. Klon repository og installer avhengigheter:**

```bash
git clone <din-repo-url>
cd Dommere
pip install -r requirements.txt
```

**2. Konfigurer Secrets:**
Opprett en fil kalt `secrets.toml` inne i en `.streamlit/`-mappe i rotkatalogen. Denne må inneholde databasetilkobling, innloggingsparametre og e-postinnstillinger:

```toml
# .streamlit/secrets.toml

[passwords]
admin = "ditt-sikre-adminpassord"

[supabase]
db_url = "postgresql://bruker:passord@db.supabase.co:5432/postgres"

[email]
smtp_server = "smtp.gmail.com"
smtp_port = 587
smtp_user = "din.epost@gmail.com"
smtp_password = "app-spesifikt-passord"
admin_epost = "admin.epost@freidig.no"
```

**3. Kjør applikasjonen lokalt:**

```bash
streamlit run app.py
```

---

## 🗄 Databasestruktur (PostgreSQL)

Appen genererer og vedlikeholder følgende tabeller automatisk ved oppstart:

* `kamper`: Lagrer alle kampdetaljer (kampnr, lag, tid, bane, tildelte dommere, observatør, krevende-flagg, status).
* `dommer_status`: Register over alle dommere og observatører, kontaktinfo, innloggingsstatus og dommernivå.
* `dommer_ansvar`: Håndterer lagledere/dommerkontakter og hvilke årskull de styrer.
* `dommer_onsker`: Koblingstabell for dommere som har meldt interesse for spesifikke kamper.
* `godkjente_opprykk`: Holder oversikt over Nivå 11-dommere som er godkjent for å dømme eldre klasser.
* `engangskoder`: Sikker lagring av tidsbegrensede 6-sifrede engangskoder (OTP) for innlogging.

---

## 💡 Brukerveiledning for Excel-import

1. Eksporter kamper eller dommerliste fra MinIdrett/TurneringsAdmin i Excel-format (`.xlsx`).
2. Appen bruker fleksible aliaser for å kjenne igjen kolonner (f.eks. `Kampnr`, `Dato`, `Tid`, `Dommer 1`, `Klasse`).
3. Logg inn som Administrator i appen.
4. Åpne **"Importér kamper fra Excel"** eller **"Importér Dommerregister fra Excel"**, velg filen og trykk import. Alt synkroniseres til databasen på få sekunder.
