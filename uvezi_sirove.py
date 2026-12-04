# Ponovo pravi bazu iz sirovih JSON fajlova u podaci/sirovi/.
# Koristi se kad bazu treba obnoviti (npr. nakon promjene šeme).
# Usput provjerava da upsert radi: nakon uvoza svaki sat mora postojati tačno jednom.
#
# Pokretanje:  python uvezi_sirove.py            (samo ako baza još ne postoji)
#              python uvezi_sirove.py --prepisi  (briše postojeću bazu i pravi novu)

import sys
import argparse
import glob
import json
import os

from config import SATNI_PARAMETRI
from kolektor.validacija import provjeri_odgovor
from baza.baza import (PUTANJA_BAZE, kreiraj_bazu, otvori_konekciju,
                       sacuvaj_preuzimanje, sacuvaj_satne_podatke)
from prikupljanje import FOLDER_SIROVI

# Stari fajlovi (prije nego što smo u zapis dodali tilt i azimuth) preuzeti su
# sa ovim vrijednostima - tako je pisalo u prikupljanje.py u to vrijeme.
STARI_TILT = 30
STARI_AZIMUTH = 0


def uvezi(folder=FOLDER_SIROVI, putanja_baze=PUTANJA_BAZE):
    """Uvozi sve JSON fajlove iz foldera u bazu. Vraća broj uvezenih i preskočenih fajlova."""
    kreiraj_bazu(putanja_baze)

    # Učitamo sve zapise pa ih poređamo po vremenu preuzimanja:
    # noviji se upisuju posljednji i zato "pobjeđuju" kod preklapajućih sati.
    zapisi = []
    for fajl in glob.glob(os.path.join(folder, "*.json")):
        with open(fajl, encoding="utf-8") as f:
            zapisi.append((fajl, json.load(f)))
    zapisi.sort(key=lambda par: par[1].get("preuzeto_utc", ""))

    uvezeno = 0
    preskoceno = 0
    for fajl, zapis in zapisi:
        naziv = os.path.basename(fajl)

        if "tilt" in zapis and "azimuth" in zapis:
            tilt, azimuth = zapis["tilt"], zapis["azimuth"]
        else:
            tilt, azimuth = STARI_TILT, STARI_AZIMUTH
            print(f"  napomena: {naziv} nema tilt/azimuth, koristim {tilt}°/{azimuth}° "
                  f"(vrijednosti iz prikupljanje.py u vrijeme preuzimanja)")

        odgovor = zapis.get("odgovor", {})
        try:
            provjeri_odgovor(odgovor, SATNI_PARAMETRI)
        except ValueError as greska:
            print(f"  preskočen: {naziv} - {greska}")
            preskoceno += 1
            continue

        satni = odgovor["hourly"]
        # Stari fajlovi prognoze nemaju ovo polje; istorijski ga imaju ("istorijski")
        vrsta = zapis.get("vrsta_podatka", "prognoza")
        pid = sacuvaj_preuzimanje(zapis["izvor"], zapis["lokacija"], zapis["lat"],
                                  zapis["lon"], tilt, azimuth, zapis["preuzeto_utc"],
                                  True, broj_zapisa=len(satni["time"]),
                                  putanja_json=fajl, putanja=putanja_baze)
        sacuvaj_satne_podatke(pid, zapis["lokacija"], tilt, azimuth, satni, vrsta,
                              odgovor["utc_offset_seconds"],
                              putanja=putanja_baze)
        print(f"  uvezen: {naziv} ({vrsta}, {len(satni['time'])} sati)")
        uvezeno += 1

    return uvezeno, preskoceno


def provjeri_jedinstvenost(putanja_baze=PUTANJA_BAZE):
    """Vraća (broj redova, broj različitih sati). Ako je upsert ispravan, brojevi su jednaki."""
    kon = otvori_konekciju(putanja_baze)
    try:
        return kon.execute(
            """SELECT COUNT(*),
                      (SELECT COUNT(*) FROM (SELECT DISTINCT lokacija, vrijeme,
                              vrsta_podatka, tilt, azimuth FROM satni_podaci))
               FROM satni_podaci"""
        ).fetchone()
    finally:
        kon.close()


def main():
    parser = argparse.ArgumentParser(description="Obnova baze iz sirovih JSON fajlova.")
    parser.add_argument("--prepisi", action="store_true",
                        help="obriši postojeću bazu i napravi novu")
    argumenti = parser.parse_args()

    if os.path.exists(PUTANJA_BAZE):
        if not argumenti.prepisi:
            print(f"Baza {PUTANJA_BAZE} već postoji. Za obnovu pokreni: python uvezi_sirove.py --prepisi")
            return
        os.remove(PUTANJA_BAZE)
        print(f"Obrisana stara baza {PUTANJA_BAZE}.")

    print(f"Uvoz iz {FOLDER_SIROVI}:")
    uvezeno, preskoceno = uvezi()
    redova, razlicitih = provjeri_jedinstvenost()

    print(f"\nUvezeno fajlova: {uvezeno}, preskočeno: {preskoceno}")
    print(f"Satnih redova u bazi: {redova}, različitih sati: {razlicitih}")
    if redova == razlicitih:
        print("Provjera OK: svaki sat postoji tačno jednom.")
    else:
        print("GREŠKA: neki sati postoje više puta!")


if __name__ == "__main__":
    # Windows bez ovoga ispisuje u cp1252 i padne na slovu "č" kad se izlaz
    # preusmjeri u fajl ili skriptu pokrene Task Scheduler.
    sys.stdout.reconfigure(encoding="utf-8")
    main()
