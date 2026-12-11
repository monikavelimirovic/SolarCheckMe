# Podešavanja projekta SolarCheck ME.
# Sve "magične" vrijednosti držimo na jednom mjestu da ih lako nađemo i promijenimo.

# Gradovi u Crnoj Gori sa koordinatama (geografska širina, dužina).
# Koordinate su PRIBLIŽNE (centar grada, zaokruženo na 2 decimale).
LOKACIJE = {
    "Podgorica":    {"lat": 42.44, "lon": 19.26},
    "Nikšić":       {"lat": 42.77, "lon": 18.94},
    "Bar":          {"lat": 42.09, "lon": 19.10},
    "Budva":        {"lat": 42.29, "lon": 18.84},
    "Herceg Novi":  {"lat": 42.45, "lon": 18.53},
    "Pljevlja":     {"lat": 43.36, "lon": 19.36},
    "Bijelo Polje": {"lat": 43.04, "lon": 19.75},
    "Cetinje":      {"lat": 42.39, "lon": 18.92},
    "Ulcinj":       {"lat": 41.93, "lon": 19.22},
    "Kotor":        {"lat": 42.42, "lon": 18.77},
}

# Performance ratio — udio energije koji ostane nakon gubitaka (invertor, kablovi, temperatura...).
PR = 0.80

# PRETPOSTAVKA (procjena): koliki dio proizvedene energije domaćinstvo direktno potroši.
# Ostatak ide u mrežu i u našem jednostavnom modelu ne donosi uštedu.
UDIO_DIREKTNE_POTROSNJE = 0.70

# Alarm se pali ako je proizvodnja manja od očekivane za više od ovoliko procenata.
PRAG_ALARMA = 20

# Upozorenje (NIJE alarm): izmjereno je više od ovoliko procenata IZNAD očekivanog (D < -50 %).
# Tolika razlika obično znači pogrešan unos ili prognozu koja se nije ostvarila.
PRAG_NEOBICNO_VISOKO = 50

# Koliko često (u minutima) preuzimamo novu prognozu.
INTERVAL_OSVJEZAVANJA_MIN = 60

# Pri grešci mreže: koliko sekundi čekamo prije (jednog) ponovnog pokušaja.
PAUZA_PRIJE_PONOVNOG_POKUSAJA_S = 10

# Open-Meteo adrese (ne traže API ključ).
URL_PROGNOZA = "https://api.open-meteo.com/v1/forecast"
URL_ISTORIJA = "https://archive-api.open-meteo.com/v1/archive"

# Vremenska zona koju uvijek šaljemo API-ju.
TIMEZONE = "Europe/Podgorica"

# Sva vremena u bazi čuvamo u ZIMSKOM vremenu (UTC+1), cijele godine.
# Open-Meteo daje jedan fiksni pomak za cijeli odgovor (zimi +1, ljeti +2), pa bez ovoga
# isti sat preuzet u julu i u decembru dobio bi različitu oznaku. Vidi CLAUDE.md.
ZIMSKI_POMAK_S = 3600

# Satni parametri koje tražimo od API-ja.
SATNI_PARAMETRI = [
    "shortwave_radiation",
    "global_tilted_irradiance",
    "temperature_2m",
    "cloud_cover",
    "wind_speed_10m",
]

# Model za istorijske podatke (Historical Weather API). Kao u prezentaciji: čisti ERA5.
MODEL_ISTORIJA = "era5"

# Fiksne opcije položaja panela koje nudimo korisniku (vidi CLAUDE.md, "Otvorena pitanja / odluke").
NAGIBI = [0, 10, 20, 30, 40]  # stepeni, 0 = horizontalno
ORIJENTACIJE = {              # riječ -> azimuth za Open-Meteo (0 = jug, -90 = istok, 90 = zapad)
    "jug": 0,
    "jugoistok": -45,
    "jugozapad": 45,
    "istok": -90,
    "zapad": 90,
}

# Godina istorijskih podataka za godišnju procjenu (Analiza).
GODINA_PROCJENE = 2025

# Ako je posljednja uspješna prognoza starija od ovoliko sati, korisniku prikazujemo upozorenje.
PROGNOZA_STARA_NAKON_H = 3
