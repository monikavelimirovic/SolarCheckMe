# Faza 4b: godišnja i mjesečna procjena proizvodnje iz istorijskih podataka u bazi.
# Zamjenjuje stare_skripte/analiza_istorije.py i godisnja_obrada.py, ali koristi
# module iz obrada/ i podatke iz baze umjesto istorijski.json.
#
# Pokretanje: python analiza_2025.py

import sys
from baza.baza import kreiraj_bazu, procitaj_satne_podatke
from obrada.proizvodnja import (proizvodnja_po_satima, broj_upozorenja, agregiraj,
                                prosjek_po_satu)
from obrada.finansije import finansijska_procjena, preporuka
from preuzmi_istoriju import obezbijedi_istoriju

# Ulazi kao u prezentaciji (testni sistem: 10 × 500 W)
LOKACIJA, POCETAK, KRAJ = "Podgorica", "2025-01-01", "2025-12-31"
SNAGA_KWP, PR, TILT, AZIMUTH = 5, 0.80, 30, 0
GODISNJA_POTROSNJA, CIJENA_KWH, CIJENA_SISTEMA = 6000, 0.10, 5000
REFERENCA_KWH = 6818.75  # rezultat iz prezentacije

MJESECI = ["Januar", "Februar", "Mart", "April", "Maj", "Jun",
           "Jul", "Avgust", "Septembar", "Oktobar", "Novembar", "Decembar"]


def main():
    kreiraj_bazu()

    # 1. PODACI (iz baze; preuzimaju se samo ako ih nema)
    rezultat = obezbijedi_istoriju(LOKACIJA, POCETAK, KRAJ, TILT, AZIMUTH)
    if not rezultat["uspjesno"]:
        print("GREŠKA:", rezultat["poruka_greske"])
        return
    satni = procitaj_satne_podatke(LOKACIJA, POCETAK, KRAJ, "istorijski", TILT, AZIMUTH)

    # 2. PRORAČUN
    lista = proizvodnja_po_satima(satni, SNAGA_KWP, PR)
    po_mjesecima = agregiraj(lista, "mjesec")
    godisnje = agregiraj(lista, "godina")["2025"]
    prosjek = prosjek_po_satu(lista)

    # 3. ISPIS
    print(f"PROCJENA PROIZVODNJE: {LOKACIJA}, 2025, {SNAGA_KWP} kWp, PR {PR}, "
          f"nagib {TILT}°, azimuth {AZIMUTH}°")
    print(f"Podaci: ERA5, {len(satni)} satnih zapisa, "
          f"{broj_upozorenja(lista)} sati bez zračenja (uzeto 0)\n")

    print("PROIZVODNJA PO MJESECIMA:")
    for mjesec in sorted(po_mjesecima):  # ključ npr. '2025-06'
        naziv = MJESECI[int(mjesec[5:7]) - 1]
        print(f"  {naziv:<10} {po_mjesecima[mjesec]:8.2f} kWh")

    najbolji = max(po_mjesecima, key=po_mjesecima.get)
    najbolji_sat = max(prosjek, key=prosjek.get)
    print(f"\nNajbolji mjesec: {MJESECI[int(najbolji[5:7]) - 1]}")
    print(f"Sat najveće prosječne proizvodnje: {najbolji_sat} h ({prosjek[najbolji_sat]:.2f} kWh)")

    print(f"\nGODIŠNJA PROIZVODNJA: {godisnje:.2f} kWh")
    razlika = (godisnje - REFERENCA_KWH) / REFERENCA_KWH * 100
    print(f"Referenca iz prezentacije: {REFERENCA_KWH:.2f} kWh (razlika {razlika:+.3f} %)")

    # 4. FINANSIJE (procjena)
    f = finansijska_procjena(godisnje, GODISNJA_POTROSNJA, CIJENA_KWH, CIJENA_SISTEMA)
    print(f"\nFINANSIJSKA PROCJENA (potrošnja {GODISNJA_POTROSNJA} kWh, "
          f"{CIJENA_KWH} €/kWh, sistem {CIJENA_SISTEMA} €):")
    print(f"  Odnos proizvodnje i potrošnje: {f['odnos_proizvodnje_i_potrosnje_%']} %")
    print(f"  Godišnja ušteda: {f['godisnja_usteda_eur']} €")
    print(f"  Period povrata: {f['period_povrata_god']} god.")
    print(f"  Preporuka: {preporuka(f['odnos_proizvodnje_i_potrosnje_%'])}")


if __name__ == "__main__":
    # Windows bez ovoga ispisuje u cp1252 i padne na slovu "č" kad se izlaz
    # preusmjeri u fajl ili skriptu pokrene Task Scheduler.
    sys.stdout.reconfigure(encoding="utf-8")
    main()
