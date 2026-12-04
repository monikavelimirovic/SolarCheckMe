# Preuzimanje podataka sa Open-Meteo API-ja.
# Kod je nastao iz prikupljanja (prikupljanje.py) i stare_skripte/istorijski.py.
#
# Napomena iz dokumentacije (open-meteo.com/en/docs):
# - tilt: 0 = horizontalno, 90 = vertikalno
# - azimuth: 0 = jug, -90 = istok, 90 = zapad, ±180 = sjever
# - zračenje je PROSJEK PRETHODNOG SATA (vrijednost za 12:00 važi za period 11:00–12:00)

import requests

from config import URL_PROGNOZA, TIMEZONE, SATNI_PARAMETRI


def preuzmi_prognozu(lat, lon, tilt=30, azimuth=0, dana=7):
    """Preuzima satnu prognozu i vraća sirovi JSON odgovor (dict)."""

    if not 1 <= dana <= 16:
        raise ValueError("Broj dana prognoze mora biti između 1 i 16.")

    parametri = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(SATNI_PARAMETRI),
        "tilt": tilt,
        "azimuth": azimuth,
        "forecast_days": dana,
        "timezone": TIMEZONE,
    }

    odgovor = requests.get(URL_PROGNOZA, params=parametri, timeout=20)

    # Kod pogrešnog zahtjeva Open-Meteo vraća HTTP 400 i objašnjenje u polju "reason".
    if odgovor.status_code == 400:
        razlog = odgovor.json().get("reason", "nepoznat razlog")
        raise ValueError(f"Open-Meteo je odbio zahtjev: {razlog}")

    odgovor.raise_for_status()  # ostale HTTP greške (npr. 500) -> izuzetak

    return odgovor.json()
