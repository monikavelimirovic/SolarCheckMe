# Proračun očekivane proizvodnje solarnog sistema.
# Kod je prebačen iz stare_skripte/obradaa.py (satna proizvodnja) i
# stare_skripte/analiza_istorije.py (zbir po mjesecima, prosjek po satima).
# Sve funkcije su ČISTE: primaju podatke, vraćaju rezultat, ne čitaju bazu.
# Rezultati su PROCJENA (naš proračun), ne mjerenje.

from config import PR


def ocekivana_satna_energija(snaga_kwp, zracenje_wm2, pr=PR, dt_h=1):
    """Formula iz prezentacije: E = P × (G / 1000) × PR × Δt  [kWh].

    None ili negativno zračenje -> 0 (pozivalac to broji kao upozorenje).
    """
    if snaga_kwp <= 0:
        raise ValueError("Snaga sistema mora biti veća od nule.")
    if not 0 < pr <= 1:
        raise ValueError("PR mora biti između 0 i 1.")

    if zracenje_wm2 is None or zracenje_wm2 < 0:
        return 0.0
    return snaga_kwp * (zracenje_wm2 / 1000) * pr * dt_h


def proizvodnja_po_satima(satni_podaci, snaga_kwp, pr=PR):
    """Za svaki sat iz baze računa očekivanu proizvodnju.

    satni_podaci: lista rječnika sa ključevima 'vrijeme' i 'zracenje_nagnuto' (kao iz baze).
    Vraća listu {vrijeme, kwh, upozorenje}; upozorenje=True znači da je zračenje
    nedostajalo ili bilo negativno, pa je uzeto 0.
    """
    rezultat = []
    for red in satni_podaci:
        g = red["zracenje_nagnuto"]
        rezultat.append({
            "vrijeme": red["vrijeme"],
            "kwh": ocekivana_satna_energija(snaga_kwp, g, pr),
            "upozorenje": g is None or g < 0,
        })
    return rezultat


def broj_upozorenja(lista):
    """Koliko sati je imalo nedostajuće ili negativno zračenje."""
    return sum(1 for sat in lista if sat["upozorenje"])


def agregiraj(lista, period="dan"):
    """Sabira satnu proizvodnju po danu, mjesecu ili godini.

    Ključ se uzima iz vremena '2025-06-01T12:00':
      dan -> '2025-06-01', mjesec -> '2025-06', godina -> '2025'
    """
    duzina_kljuca = {"dan": 10, "mjesec": 7, "godina": 4}
    if period not in duzina_kljuca:
        raise ValueError("Period mora biti 'dan', 'mjesec' ili 'godina'.")

    zbirovi = {}
    for sat in lista:
        kljuc = sat["vrijeme"][:duzina_kljuca[period]]
        zbirovi[kljuc] = zbirovi.get(kljuc, 0) + sat["kwh"]
    return zbirovi


def prosjek_po_satu(lista):
    """Prosječna proizvodnja za svaki sat u danu (0-23), kao u analiza_istorije.py."""
    zbir = [0.0] * 24
    broj = [0] * 24
    for sat in lista:
        h = int(sat["vrijeme"][11:13])
        zbir[h] += sat["kwh"]
        broj[h] += 1
    return {h: (zbir[h] / broj[h] if broj[h] else 0.0) for h in range(24)}
