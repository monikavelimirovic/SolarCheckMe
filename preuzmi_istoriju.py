# Faza 4a: istorijski satni podaci (Open-Meteo Historical Weather API, ERA5).
# Dograđena verzija stare_skripte/istorijski.py: svih 5 parametara, upis u bazu,
# i ne preuzima ponovo ono što već postoji u bazi.
#
# Pokretanje: python preuzmi_istoriju.py   (Podgorica, 2025, 30°/jug)

import sys
from datetime import date, datetime, timezone

import requests

from config import LOKACIJE, SATNI_PARAMETRI
from kolektor.open_meteo import preuzmi_istoriju, opis_greske
from kolektor.validacija import provjeri_odgovor
from baza.baza import (PUTANJA_BAZE, kreiraj_bazu, sacuvaj_preuzimanje,
                       sacuvaj_satne_podatke, broj_satnih_zapisa, procitaj_satne_podatke)
from prikupljanje import sacuvaj_json

IZVOR = "Open-Meteo Historical Weather API (ERA5)"


def ocekivani_broj_sati(pocetak, kraj):
    """Broj sati u periodu (uključujući oba dana). Za 2025: 365 × 24 = 8.760."""
    dana = (date.fromisoformat(kraj) - date.fromisoformat(pocetak)).days + 1
    return dana * 24


def obezbijedi_istoriju(lokacija, pocetak, kraj, tilt=30, azimuth=0,
                        putanja_baze=PUTANJA_BAZE):
    """Ako istorijski podaci za lokaciju, period i položaj panela nisu u bazi - preuzme ih.

    Vraća rječnik: uspjesno, preuzeto (False ako su podaci već bili u bazi), poruka_greske.
    """
    ocekivano = ocekivani_broj_sati(pocetak, kraj)
    postoji = broj_satnih_zapisa(lokacija, pocetak, kraj, "istorijski", tilt, azimuth,
                                 putanja=putanja_baze)
    if postoji >= ocekivano:
        return {"uspjesno": True, "preuzeto": False, "poruka_greske": None}

    lat = LOKACIJE[lokacija]["lat"]
    lon = LOKACIJE[lokacija]["lon"]
    preuzeto_utc = datetime.now(timezone.utc).isoformat()
    opis = dict(izvor=IZVOR, lokacija=lokacija, lat=lat, lon=lon, tilt=tilt,
                azimuth=azimuth, preuzeto_utc=preuzeto_utc, putanja=putanja_baze)

    # 1. PRIBAVLJANJE
    try:
        odgovor = preuzmi_istoriju(lat, lon, pocetak, kraj, tilt=tilt, azimuth=azimuth)
    except Exception as greska:
        poruka = f"Istorijski podaci nisu preuzeti: {opis_greske(greska)}"
        sacuvaj_preuzimanje(**opis, uspjesno=False, poruka_greske=poruka)
        return {"uspjesno": False, "preuzeto": False, "poruka_greske": poruka,
                "mrezna_greska": isinstance(greska, requests.RequestException)}

    # 2. SIROVI ODGOVOR (sa oznakom vrste, da ga uvezi_sirove.py prepozna)
    zapis = {"izvor": IZVOR, "vrsta_podatka": "istorijski", "lokacija": lokacija,
             "lat": lat, "lon": lon, "tilt": tilt, "azimuth": azimuth,
             "pocetak": pocetak, "kraj": kraj,
             "preuzeto_utc": preuzeto_utc, "odgovor": odgovor}
    putanja_json = sacuvaj_json(zapis, f"{lokacija}_istorija")

    # 3. PROVJERA
    try:
        provjeri_odgovor(odgovor, SATNI_PARAMETRI)
    except ValueError as greska:
        poruka = f"Odgovor API-ja nije ispravan: {greska}"
        sacuvaj_preuzimanje(**opis, uspjesno=False, poruka_greske=poruka,
                            putanja_json=putanja_json)
        return {"uspjesno": False, "preuzeto": False, "poruka_greske": poruka,
                "mrezna_greska": False}

    # 4. UPIS U BAZU
    satni = odgovor["hourly"]
    pid = sacuvaj_preuzimanje(**opis, uspjesno=True, broj_zapisa=len(satni["time"]),
                              putanja_json=putanja_json)
    sacuvaj_satne_podatke(pid, lokacija, tilt, azimuth, satni, "istorijski",
                          odgovor["utc_offset_seconds"],
                          putanja=putanja_baze)
    return {"uspjesno": True, "preuzeto": True, "poruka_greske": None}


def main():
    lokacija, pocetak, kraj, tilt, azimuth = "Podgorica", "2025-01-01", "2025-12-31", 30, 0
    kreiraj_bazu()

    print(f"Istorijski podaci: {lokacija}, {pocetak} - {kraj}, nagib {tilt}°, azimuth {azimuth}°")
    rezultat = obezbijedi_istoriju(lokacija, pocetak, kraj, tilt, azimuth)

    if not rezultat["uspjesno"]:
        print("GREŠKA:", rezultat["poruka_greske"])
        return
    if rezultat["preuzeto"]:
        print("Podaci su preuzeti sa API-ja i upisani u bazu.")
    else:
        print("Podaci već postoje u bazi - ne preuzimam ponovo.")

    # Provjera iz baze (radi i kad podaci nisu ponovo preuzimani)
    redovi = procitaj_satne_podatke(lokacija, pocetak, kraj, "istorijski", tilt, azimuth)
    nedostaje = sum(1 for r in redovi if r["zracenje_nagnuto"] is None)
    print("Broj satnih zapisa:", f"{len(redovi)} (očekivano {ocekivani_broj_sati(pocetak, kraj)})")
    print("Nedostajuće vrijednosti nagnutog zračenja:", nedostaje)
    print("Prvi zapis:", redovi[0]["vrijeme"])
    print("Posljednji zapis:", redovi[-1]["vrijeme"])


if __name__ == "__main__":
    # Windows bez ovoga ispisuje u cp1252 i padne na slovu "č" kad se izlaz
    # preusmjeri u fajl ili skriptu pokrene Task Scheduler.
    sys.stdout.reconfigure(encoding="utf-8")
    main()
