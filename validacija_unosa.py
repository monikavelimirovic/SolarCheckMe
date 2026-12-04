# Provjera KORISNIČKOG unosa (forma / API zahtjev).
# (Provjera odgovora meteorološkog API-ja je posebno, u kolektor/validacija.py.)
# Svaka funkcija vraća ispravnu vrijednost ili baca ValueError sa porukom za korisnika.

import math
from datetime import date

from config import LOKACIJE, NAGIBI, ORIJENTACIJE


def procitaj_broj(vrijednost, naziv, najmanje, najvise):
    """Pretvara unos u broj i provjerava da je u dozvoljenom opsegu."""
    if vrijednost is None or vrijednost == "":
        raise ValueError(f"Polje '{naziv}' je obavezno.")
    if isinstance(vrijednost, bool):  # u Pythonu je True isto što i 1 - to ne želimo
        raise ValueError(f"Polje '{naziv}' mora biti broj.")
    if isinstance(vrijednost, str):
        vrijednost = vrijednost.strip().replace(",", ".")  # dozvoli i decimalni zarez: 5,5
    try:
        broj = float(vrijednost)
    except (TypeError, ValueError):
        raise ValueError(f"Polje '{naziv}' mora biti broj.")
    if math.isnan(broj) or math.isinf(broj):
        raise ValueError(f"Polje '{naziv}' mora biti broj.")
    if not najmanje <= broj <= najvise:
        raise ValueError(f"Polje '{naziv}' mora biti između {najmanje} i {najvise}.")
    return broj


def provjeri_lokaciju(vrijednost):
    if vrijednost not in LOKACIJE:
        raise ValueError("Nepoznata lokacija. Izaberite grad sa liste.")
    return vrijednost


def provjeri_nagib(vrijednost):
    """Dozvoljeni su samo nagibi iz config.NAGIBI (dogovor iz CLAUDE.md)."""
    nagib = procitaj_broj(vrijednost, "nagib", 0, 90)
    if nagib not in NAGIBI:
        dozvoljeni = ", ".join(str(n) for n in NAGIBI)
        raise ValueError(f"Nagib mora biti jedan od: {dozvoljeni} stepeni.")
    return int(nagib)


def provjeri_orijentaciju(vrijednost):
    """Vraća azimuth za Open-Meteo (npr. 'jug' -> 0)."""
    if vrijednost not in ORIJENTACIJE:
        dozvoljene = ", ".join(ORIJENTACIJE)
        raise ValueError(f"Orijentacija mora biti jedna od: {dozvoljene}.")
    return ORIJENTACIJE[vrijednost]


def provjeri_datum(vrijednost):
    """Datum u formatu GGGG-MM-DD, vraća ga kao tekst."""
    try:
        return date.fromisoformat(str(vrijednost)).isoformat()
    except ValueError:
        raise ValueError("Datum mora biti u formatu GGGG-MM-DD, npr. 2026-12-04.")
