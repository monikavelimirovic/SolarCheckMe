# Faza 1: preuzimanje prognoze za Podgoricu i čuvanje sirovog odgovora.
# Dograđena verzija prvobitne skripte: preuzimanje je u kolektor/open_meteo.py,
# provjera u kolektor/validacija.py, a zapis ima isti format kao stari fajlovi
# u podaci/arhiva/ ({izvor, lokacija, preuzeto_utc, odgovor}) + lat i lon.

import json
import os
from datetime import datetime, timezone

from config import LOKACIJE, SATNI_PARAMETRI
from kolektor.open_meteo import preuzmi_prognozu
from kolektor.validacija import provjeri_odgovor

FOLDER_SIROVI = os.path.join("podaci", "sirovi")


def sacuvaj_json(zapis, lokacija):
    """Čuva zapis u podaci/sirovi/ i vraća putanju fajla."""
    os.makedirs(FOLDER_SIROVI, exist_ok=True)
    vrijeme = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    naziv = f"{lokacija.lower().replace(' ', '_')}_{vrijeme}.json"
    putanja = os.path.join(FOLDER_SIROVI, naziv)
    with open(putanja, "w", encoding="utf-8") as fajl:
        json.dump(zapis, fajl, indent=4, ensure_ascii=False)
    return putanja


def main():
    # 1. LOKACIJA
    lokacija = "Podgorica"
    lat = LOKACIJE[lokacija]["lat"]
    lon = LOKACIJE[lokacija]["lon"]

    # 2. PRIBAVLJANJE PODATAKA (nagib 30°, jug, 7 dana)
    preuzeto_utc = datetime.now(timezone.utc).isoformat()
    try:
        odgovor = preuzmi_prognozu(lat, lon, tilt=30, azimuth=0, dana=7)
    except Exception as greska:
        print("GREŠKA: podaci nisu preuzeti sa Open-Meteo API-ja.")
        print("Razlog:", greska)
        return

    # 3. PROVJERA ODGOVORA
    try:
        nedostajuce = provjeri_odgovor(odgovor, SATNI_PARAMETRI)
    except ValueError as greska:
        print("GREŠKA: odgovor API-ja nije ispravan:", greska)
        return

    # 4. ČUVANJE U JSON FAJL
    zapis = {
        "izvor": "Open-Meteo Forecast API",
        "lokacija": lokacija,
        "lat": lat,
        "lon": lon,
        "preuzeto_utc": preuzeto_utc,
        "odgovor": odgovor,
    }
    putanja = sacuvaj_json(zapis, lokacija)

    # 5. ISPIS
    satni = odgovor["hourly"]
    print("Podaci su uspješno preuzeti sa Open-Meteo API-ja.")
    print("Lokacija:", lokacija, f"({lat}, {lon})")
    print("Preuzeto (UTC):", preuzeto_utc)
    print("Broj satnih zapisa:", len(satni["time"]))
    print("Period:", satni["time"][0], "->", satni["time"][-1])
    print("Nedostajuće vrijednosti po polju:", nedostajuce)
    print("Sačuvano u:", putanja)


if __name__ == "__main__":
    main()
