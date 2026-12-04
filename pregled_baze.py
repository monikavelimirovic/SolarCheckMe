# Kratak pregled sadržaja baze: koliko preuzimanja, posljednje preuzimanje,
# koliko satnih zapisa po lokaciji.

import sys
import os

from baza.baza import PUTANJA_BAZE, otvori_konekciju


def main():
    if not os.path.exists(PUTANJA_BAZE):
        print("Baza još ne postoji. Prvo pokreni: python prikupljanje.py")
        return

    kon = otvori_konekciju()
    try:
        # 1. Broj preuzimanja (uspjelih i neuspjelih)
        ukupno, uspjelo = kon.execute(
            "SELECT COUNT(*), COALESCE(SUM(uspjesno), 0) FROM preuzimanja"
        ).fetchone()
        print(f"Preuzimanja ukupno: {ukupno} (uspjelo: {uspjelo}, neuspjelo: {ukupno - uspjelo})")

        # 2. Posljednje preuzimanje
        red = kon.execute("SELECT * FROM preuzimanja ORDER BY id DESC LIMIT 1").fetchone()
        if red:
            status = "OK" if red["uspjesno"] else f"GREŠKA ({red['poruka_greske']})"
            print(f"Posljednje preuzimanje: #{red['id']} {red['lokacija']}, "
                  f"{red['preuzeto_utc']} UTC, {status}, {red['broj_zapisa']} zapisa")

        # 3. Satni zapisi po lokaciji i vrsti
        print("\nSatni zapisi po lokaciji (vrsta, nagib/azimuth):")
        redovi = kon.execute(
            """SELECT lokacija, vrsta_podatka, tilt, azimuth, COUNT(*) AS broj,
                      COUNT(DISTINCT vrijeme) AS razlicitih_sati,
                      MIN(vrijeme) AS od, MAX(vrijeme) AS do
               FROM satni_podaci GROUP BY lokacija, vrsta_podatka, tilt, azimuth
               ORDER BY lokacija, vrsta_podatka, tilt, azimuth"""
        ).fetchall()
        if not redovi:
            print("  (nema satnih podataka)")
        for r in redovi:
            print(f"  {r['lokacija']} [{r['vrsta_podatka']}, {r['tilt']:g}°/{r['azimuth']:g}°]: {r['broj']} zapisa, "
                  f"{r['razlicitih_sati']} različitih sati ({r['od']} -> {r['do']})")
    finally:
        kon.close()


if __name__ == "__main__":
    # Windows bez ovoga ispisuje u cp1252 i padne na slovu "č" kad se izlaz
    # preusmjeri u fajl ili skriptu pokrene Task Scheduler.
    sys.stdout.reconfigure(encoding="utf-8")
    main()
