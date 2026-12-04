# Preuzimanje podataka sa Open-Meteo API-ja.
# Kod je nastao iz prvobitnog prikupljanje.py i stare_skripte/istorijski.py.
#
# Napomena iz dokumentacije (open-meteo.com/en/docs):
# - tilt: 0 = horizontalno, 90 = vertikalno
# - azimuth: 0 = jug, -90 = istok, 90 = zapad, ±180 = sjever
# - zračenje je PROSJEK PRETHODNOG SATA (vrijednost za 12:00 važi za period 11:00–12:00)

from datetime import date

import requests

from config import URL_PROGNOZA, URL_ISTORIJA, TIMEZONE, SATNI_PARAMETRI, MODEL_ISTORIJA

# Timeout je par (povezivanje, čitanje) u sekundama. Ako veza sa serverom ne uspije za 5 s,
# odustajemo odmah - korisnik ne čeka cijeli timeout kad interneta nema.
TIMEOUT_POVEZIVANJA_S = 5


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

    return posalji_zahtjev(URL_PROGNOZA, parametri, timeout=(TIMEOUT_POVEZIVANJA_S, 20))


def preuzmi_istoriju(lat, lon, pocetak, kraj, tilt=30, azimuth=0):
    """Preuzima satne istorijske podatke (ERA5) za period pocetak-kraj ('GGGG-MM-DD').

    Vraća sirovi JSON odgovor (dict). ERA5 kasni oko 5 dana za današnjim datumom.
    """
    # date.fromisoformat baca ValueError ako datum nije u formatu GGGG-MM-DD
    if date.fromisoformat(pocetak) > date.fromisoformat(kraj):
        raise ValueError("Početni datum mora biti prije krajnjeg.")

    parametri = {
        "latitude": lat,
        "longitude": lon,
        "start_date": pocetak,
        "end_date": kraj,
        "hourly": ",".join(SATNI_PARAMETRI),
        "models": MODEL_ISTORIJA,
        "tilt": tilt,
        "azimuth": azimuth,
        "timezone": TIMEZONE,
    }

    # Cijela godina je veliki odgovor (8.760 sati), zato duže vrijeme za čitanje
    return posalji_zahtjev(URL_ISTORIJA, parametri, timeout=(TIMEOUT_POVEZIVANJA_S, 60))


def posalji_zahtjev(url, parametri, timeout):
    """Šalje GET zahtjev Open-Meteo API-ju i vraća JSON odgovor."""
    odgovor = requests.get(url, params=parametri, timeout=timeout)

    # Kod pogrešnog zahtjeva Open-Meteo vraća HTTP 400 i objašnjenje u polju "reason".
    if odgovor.status_code == 400:
        razlog = odgovor.json().get("reason", "nepoznat razlog")
        raise ValueError(f"Open-Meteo je odbio zahtjev: {razlog}")

    odgovor.raise_for_status()  # ostale HTTP greške (npr. 500) -> izuzetak

    return odgovor.json()


def opis_greske(greska):
    """Kratka, razumljiva poruka o grešci pri preuzimanju (za bazu i ispis).

    Puna poruka biblioteke requests ima stotine znakova (cijeli URL, proxy...),
    pa je teško pročitati šta se desilo.
    """
    # ConnectionError prvo: i "veza nije uspostavljena za 5 s" (ConnectTimeout) je
    # problem sa vezom, a ne sporog servera.
    if isinstance(greska, requests.ConnectionError):
        return "Nema veze sa Open-Meteo serverom (provjerite internet konekciju)."
    if isinstance(greska, requests.Timeout):
        return "Open-Meteo nije odgovorio na vrijeme (timeout)."
    if isinstance(greska, requests.HTTPError):
        return f"Open-Meteo server je vratio grešku HTTP {greska.response.status_code}."
    if isinstance(greska, ValueError):
        return str(greska)  # naše poruke, npr. "Open-Meteo je odbio zahtjev: ..."
    return f"Neočekivana greška: {type(greska).__name__}: {greska}"
