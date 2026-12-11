# Kolektor za javni sajt. Pokreće ga GitHub Actions svakog sata (.github/workflows/kolektor.yml).
#
# Zašto: Render (besplatni hosting) dijeli IP adrese sa mnogo drugih aplikacija, pa Open-Meteo
# njegovim zahtjevima vraća HTTP 429 (previše zahtjeva). Zato podatke preuzima NAŠ kolektor
# na GitHub-u, upiše ih u bazu, a sajt na Render-u samo preuzme gotovu bazu i prikazuje je.
#
# Šta radi (koristi iste funkcije kao lokalna aplikacija):
#   1. prognoza za svih 10 gradova (30°/jug) - kao osvjezavanje.py --jednom
#   2. prognoza za Podgoricu i za ostale položaje panela (poređenje položaja)
#   3. ERA5 za GODINA_PROCJENE: svi gradovi 30°/jug + Podgorica svi položaji
#      (preuzima samo ono čega još nema u bazi - u praksi samo pri prvom pokretanju)
#   4. upakuje bazu u podaci/solarcheck.db.gz (gzip, ugrađen u Python) za objavu
#
# Ako NIJEDNA prognoza nije uspjela, završava sa greškom: GitHub Actions tada ne objavljuje
# novu bazu, pa sajt i dalje prikazuje posljednje ispravne podatke.
#
# Pokretanje lokalno (za provjeru): python kolektor_za_sajt.py

import gzip
import shutil
import sys

from config import LOKACIJE, NAGIBI, ORIJENTACIJE, GODINA_PROCJENE
from baza.baza import PUTANJA_BAZE, kreiraj_bazu
from osvjezavanje import jedan_krug
from prikupljanje import prikupi
from preuzmi_istoriju import obezbijedi_istoriju

PUTANJA_PAKETA = PUTANJA_BAZE + ".gz"
REZERVNI_TILT, REZERVNI_AZIMUTH = 30, 0  # osnovni položaj, kao u app.py


def polozaji_podgorice():
    """Isti položaji kao u poređenju na sajtu: 5 nagiba za jug + 5 orijentacija za 30°."""
    polozaji = [(n, REZERVNI_AZIMUTH) for n in NAGIBI]
    polozaji += [(REZERVNI_TILT, a) for a in ORIJENTACIJE.values()
                 if (REZERVNI_TILT, a) not in polozaji]
    return polozaji


def main():
    kreiraj_bazu()

    print(f"--- Prognoza: {len(LOKACIJE)} gradova, 30°/jug ---", flush=True)
    uspjelo = jedan_krug()
    print(f"Uspješno: {uspjelo}/{len(LOKACIJE)}", flush=True)

    print("--- Prognoza: Podgorica, ostali položaji ---", flush=True)
    for tilt, azimuth in polozaji_podgorice():
        if (tilt, azimuth) != (REZERVNI_TILT, REZERVNI_AZIMUTH):
            r = prikupi("Podgorica", tilt=tilt, azimuth=azimuth)
            print(f"  {tilt}°/{azimuth}: {'OK' if r['uspjesno'] else r['poruka_greske']}", flush=True)

    print(f"--- ERA5 {GODINA_PROCJENE} (samo ono što fali) ---", flush=True)
    pocetak, kraj = f"{GODINA_PROCJENE}-01-01", f"{GODINA_PROCJENE}-12-31"
    zadaci = [(grad, REZERVNI_TILT, REZERVNI_AZIMUTH) for grad in LOKACIJE]
    zadaci += [("Podgorica", t, a) for t, a in polozaji_podgorice()
               if (t, a) != (REZERVNI_TILT, REZERVNI_AZIMUTH)]
    for grad, tilt, azimuth in zadaci:
        r = obezbijedi_istoriju(grad, pocetak, kraj, tilt, azimuth)
        stanje = "preuzeto" if r.get("preuzeto") else ("već u bazi" if r["uspjesno"] else r["poruka_greske"])
        print(f"  {grad} {tilt}°/{azimuth}: {stanje}", flush=True)

    if uspjelo == 0:
        print("GREŠKA: nijedna prognoza nije preuzeta - baza se ne objavljuje.", flush=True)
        sys.exit(1)

    with open(PUTANJA_BAZE, "rb") as ulaz, gzip.open(PUTANJA_PAKETA, "wb") as izlaz:
        shutil.copyfileobj(ulaz, izlaz)
    print(f"Baza upakovana: {PUTANJA_PAKETA}", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
