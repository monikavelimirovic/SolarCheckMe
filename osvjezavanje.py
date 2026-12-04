# Faza 3: automatsko osvježavanje prognoze za sve lokacije iz config.py.
#
# Pokretanje:  python osvjezavanje.py           (radi stalno, svakih INTERVAL_OSVJEZAVANJA_MIN minuta)
#              python osvjezavanje.py --jednom  (jedan krug pa kraj - za testiranje i Task Scheduler)
# Zaustavljanje: Ctrl+C

import sys
import argparse
import time
from datetime import datetime

from config import LOKACIJE, INTERVAL_OSVJEZAVANJA_MIN, PAUZA_PRIJE_PONOVNOG_POKUSAJA_S
from baza.baza import kreiraj_bazu
from prikupljanje import prikupi


def osvjezi_lokaciju(lokacija):
    """Preuzima prognozu za jednu lokaciju; pri grešci mreže pokuša još jednom."""
    rezultat = prikupi(lokacija)

    if not rezultat["uspjesno"] and rezultat["mrezna_greska"]:
        print(f"{sada()}  {lokacija:<13} greška mreže, novi pokušaj za "
              f"{PAUZA_PRIJE_PONOVNOG_POKUSAJA_S} s...")
        time.sleep(PAUZA_PRIJE_PONOVNOG_POKUSAJA_S)
        rezultat = prikupi(lokacija)  # samo jedan ponovni pokušaj

    return rezultat


def jedan_krug():
    """Prolazi kroz sve lokacije. Vraća broj uspjelih preuzimanja."""
    uspjelo = 0
    for lokacija in LOKACIJE:
        try:
            rezultat = osvjezi_lokaciju(lokacija)
        except Exception as greska:
            # Neočekivana greška (npr. baza zaključana) ne smije zaustaviti ostale lokacije
            rezultat = {"uspjesno": False, "broj_zapisa": 0,
                        "poruka_greske": f"Neočekivana greška: {greska}"}

        if rezultat["uspjesno"]:
            uspjelo += 1
            print(f"{sada()}  {lokacija:<13} OK      {rezultat['broj_zapisa']} zapisa")
        else:
            print(f"{sada()}  {lokacija:<13} GREŠKA  0 zapisa  ({rezultat['poruka_greske']})")
    return uspjelo


def sada():
    """Trenutno lokalno vrijeme za ispis."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def main():
    parser = argparse.ArgumentParser(description="Automatsko preuzimanje prognoze za sve lokacije.")
    parser.add_argument("--jednom", action="store_true",
                        help="preuzmi jednom za sve lokacije i završi")
    argumenti = parser.parse_args()

    kreiraj_bazu()

    try:
        while True:
            pocetak = time.time()
            print(f"--- Osvježavanje {sada()} ({len(LOKACIJE)} lokacija) ---")
            uspjelo = jedan_krug()
            print(f"--- Gotovo: {uspjelo}/{len(LOKACIJE)} uspješno ---")

            if argumenti.jednom:
                break

            # Čekamo do sljedećeg kruga (oduzmemo vrijeme koje je krug trajao)
            cekanje = max(0, INTERVAL_OSVJEZAVANJA_MIN * 60 - (time.time() - pocetak))
            print(f"Sljedeće osvježavanje za {cekanje / 60:.0f} min. (Ctrl+C za kraj)\n")
            time.sleep(cekanje)
    except KeyboardInterrupt:
        print("\nOsvježavanje je zaustavljeno (Ctrl+C). Doviđenja!")


if __name__ == "__main__":
    # Windows bez ovoga ispisuje u cp1252 i padne na slovu "č" kad se izlaz
    # preusmjeri u fajl ili skriptu pokrene Task Scheduler.
    sys.stdout.reconfigure(encoding="utf-8")
    main()
