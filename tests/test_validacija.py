# Testovi za kolektor/validacija.py.
# Rječnici ispod su mali TESTNI podaci napravljeni ručno, nisu meteorološki podaci.

import pytest

from kolektor.validacija import provjeri_odgovor

POLJA = ["global_tilted_irradiance", "temperature_2m"]


def napravi_odgovor():
    """Ispravan mini-odgovor sa 3 sata."""
    return {
        "utc_offset_seconds": 3600,
        "hourly": {
            "time": ["2025-06-01T11:00", "2025-06-01T12:00", "2025-06-01T13:00"],
            "global_tilted_irradiance": [500.0, 700.0, None],
            "temperature_2m": [25.0, 27.0, 28.0],
        }
    }


def test_ispravan_odgovor_vraca_broj_nedostajucih():
    rezultat = provjeri_odgovor(napravi_odgovor(), POLJA)
    assert rezultat == {"global_tilted_irradiance": 1, "temperature_2m": 0}


def test_api_greska():
    with pytest.raises(ValueError, match="grešku"):
        provjeri_odgovor({"error": True, "reason": "pogrešan parametar"}, POLJA)


def test_nema_hourly():
    with pytest.raises(ValueError, match="hourly"):
        provjeri_odgovor({"latitude": 42.44, "utc_offset_seconds": 3600}, POLJA)


def test_nema_pomaka_vremenske_zone():
    podaci = napravi_odgovor()
    del podaci["utc_offset_seconds"]
    with pytest.raises(ValueError, match="utc_offset_seconds"):
        provjeri_odgovor(podaci, POLJA)


def test_nedostaje_polje():
    podaci = napravi_odgovor()
    del podaci["hourly"]["temperature_2m"]
    with pytest.raises(ValueError, match="nedostaje polje"):
        provjeri_odgovor(podaci, POLJA)


def test_razlicite_duzine():
    podaci = napravi_odgovor()
    podaci["hourly"]["temperature_2m"] = [25.0, 27.0]
    with pytest.raises(ValueError, match="vremena ima 3"):
        provjeri_odgovor(podaci, POLJA)


def test_negativno_zracenje():
    podaci = napravi_odgovor()
    podaci["hourly"]["global_tilted_irradiance"] = [500.0, -5.0, 0.0]
    with pytest.raises(ValueError, match="negativno"):
        provjeri_odgovor(podaci, POLJA)


def test_sve_vrijednosti_none():
    podaci = napravi_odgovor()
    podaci["hourly"]["temperature_2m"] = [None, None, None]
    with pytest.raises(ValueError, match="sve su None"):
        provjeri_odgovor(podaci, POLJA)


def test_prazni_podaci():
    podaci = {"utc_offset_seconds": 3600, "hourly": {"time": [], "global_tilted_irradiance": [], "temperature_2m": []}}
    with pytest.raises(ValueError, match="prazni"):
        provjeri_odgovor(podaci, POLJA)
