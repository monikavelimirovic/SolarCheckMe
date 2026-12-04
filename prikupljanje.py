# Preuzimanje prognoze, čuvanje sirovog odgovora i upis u bazu.
# Faza 1: preuzimanje (kolektor/open_meteo.py) i provjera (kolektor/validacija.py),
#         sirovi zapis u podaci/sirovi/ ({izvor, lokacija, lat, lon, tilt, azimuth, preuzeto_utc, odgovor}).
# Faza 2: svako preuzimanje (i neuspjelo) se upisuje u bazu, satni podaci takođe.

import sys
import json
import os
from datetime import datetime, timezone

import requests

from config import LOKACIJE, SATNI_PARAMETRI
from kolektor.open_meteo import preuzmi_prognozu, opis_greske
from kolektor.validacija import provjeri_odgovor
from baza.baza import (PUTANJA_BAZE, kreiraj_bazu, sacuvaj_preuzimanje,
                       sacuvaj_satne_podatke)

IZVOR = "Open-Meteo Forecast API"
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


def prikupi(lokacija, tilt=30, azimuth=0, dana=7, putanja_baze=PUTANJA_BAZE):
    """Preuzima prognozu za jednu lokaciju i upisuje sve u bazu.

    Vraća rječnik sa rezultatom: uspjesno, broj_zapisa, poruka_greske, mrezna_greska,
    nedostajuce, putanja_json. mrezna_greska = True znači da ima smisla pokušati ponovo
    (nema interneta, timeout, greška servera).
    """
    lat = LOKACIJE[lokacija]["lat"]
    lon = LOKACIJE[lokacija]["lon"]
    preuzeto_utc = datetime.now(timezone.utc).isoformat()

    # Zajednički podaci za upis u tabelu preuzimanja
    opis = dict(izvor=IZVOR, lokacija=lokacija, lat=lat, lon=lon, tilt=tilt,
                azimuth=azimuth, preuzeto_utc=preuzeto_utc, putanja=putanja_baze)

    # 1. PRIBAVLJANJE PODATAKA
    try:
        odgovor = preuzmi_prognozu(lat, lon, tilt=tilt, azimuth=azimuth, dana=dana)
    except Exception as greska:
        poruka = f"Podaci nisu preuzeti: {opis_greske(greska)}"
        sacuvaj_preuzimanje(**opis, uspjesno=False, poruka_greske=poruka)
        # requests.RequestException = greške mreže i HTTP greške servera
        mrezna = isinstance(greska, requests.RequestException)
        return {"uspjesno": False, "broj_zapisa": 0, "poruka_greske": poruka,
                "mrezna_greska": mrezna}

    # 2. ČUVANJE SIROVOG ODGOVORA (i kad nije ispravan - korisno za provjeru)
    # tilt i azimuth čuvamo jer ih API ne vraća u odgovoru, a od njih zavisi nagnuto zračenje
    zapis = {"izvor": IZVOR, "lokacija": lokacija, "lat": lat, "lon": lon,
             "tilt": tilt, "azimuth": azimuth,
             "preuzeto_utc": preuzeto_utc, "odgovor": odgovor}
    putanja_json = sacuvaj_json(zapis, lokacija)

    # 3. PROVJERA ODGOVORA
    try:
        nedostajuce = provjeri_odgovor(odgovor, SATNI_PARAMETRI)
    except ValueError as greska:
        poruka = f"Odgovor API-ja nije ispravan: {greska}"
        sacuvaj_preuzimanje(**opis, uspjesno=False, poruka_greske=poruka,
                            putanja_json=putanja_json)
        return {"uspjesno": False, "broj_zapisa": 0, "poruka_greske": poruka,
                "mrezna_greska": False}

    # 4. UPIS U BAZU
    satni = odgovor["hourly"]
    preuzimanje_id = sacuvaj_preuzimanje(**opis, uspjesno=True,
                                         broj_zapisa=len(satni["time"]),
                                         putanja_json=putanja_json)
    broj = sacuvaj_satne_podatke(preuzimanje_id, lokacija, tilt, azimuth, satni, "prognoza",
                                 odgovor["utc_offset_seconds"],
                                 putanja=putanja_baze)

    return {"uspjesno": True, "broj_zapisa": broj, "poruka_greske": None,
            "mrezna_greska": False,
            "nedostajuce": nedostajuce, "putanja_json": putanja_json,
            "period": (satni["time"][0], satni["time"][-1])}


def main():
    kreiraj_bazu()
    lokacija = "Podgorica"
    rezultat = prikupi(lokacija, tilt=30, azimuth=0, dana=7)

    if not rezultat["uspjesno"]:
        print("GREŠKA:", rezultat["poruka_greske"])
        print("Neuspjelo preuzimanje je zabilježeno u bazi.")
        return

    print("Podaci su uspješno preuzeti sa Open-Meteo API-ja.")
    print("Lokacija:", lokacija)
    print("Broj satnih zapisa:", rezultat["broj_zapisa"])
    print("Period:", rezultat["period"][0], "->", rezultat["period"][1])
    print("Nedostajuće vrijednosti po polju:", rezultat["nedostajuce"])
    print("Sirovi odgovor:", rezultat["putanja_json"])
    print("Upisano u bazu:", PUTANJA_BAZE)


if __name__ == "__main__":
    # Windows bez ovoga ispisuje u cp1252 i padne na slovu "č" kad se izlaz
    # preusmjeri u fajl ili skriptu pokrene Task Scheduler.
    sys.stdout.reconfigure(encoding="utf-8")
    main()
