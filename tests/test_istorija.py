# Testovi za preuzmi_istoriju.py: preuzima samo ono što nema u bazi.
# API se ne poziva (monkeypatch); odgovor je mali TESTNI rječnik za 1 dan, nije meteorološki.

import pytest

import preuzmi_istoriju as skripta
from baza.baza import kreiraj_bazu, procitaj_satne_podatke, broj_satnih_zapisa


def lazni_odgovor():
    sati = [f"2025-06-01T{h:02d}:00" for h in range(24)]
    return {"utc_offset_seconds": 3600, "hourly": {
        "time": sati,
        "shortwave_radiation": [0.0] * 24,
        "global_tilted_irradiance": [100.0] * 24,
        "temperature_2m": [20.0] * 24,
        "cloud_cover": [0] * 24,
        "wind_speed_10m": [5.0] * 24,
    }}


@pytest.fixture
def okruzenje(tmp_path, monkeypatch):
    """Privremena baza + lažni API koji broji pozive."""
    putanja = str(tmp_path / "test.db")
    kreiraj_bazu(putanja)
    pozivi = []

    def lazni_api(lat, lon, pocetak, kraj, tilt=30, azimuth=0):
        pozivi.append((tilt, azimuth))
        return lazni_odgovor()

    monkeypatch.setattr(skripta, "preuzmi_istoriju", lazni_api)
    monkeypatch.setattr(skripta, "sacuvaj_json", lambda zapis, lokacija: "test.json")
    return putanja, pozivi


def test_ocekivani_broj_sati_2025():
    assert skripta.ocekivani_broj_sati("2025-01-01", "2025-12-31") == 8760


def test_preuzima_pa_drugi_put_cita_iz_baze(okruzenje):
    putanja, pozivi = okruzenje
    prvi = skripta.obezbijedi_istoriju("Podgorica", "2025-06-01", "2025-06-01", 30, 0, putanja)
    drugi = skripta.obezbijedi_istoriju("Podgorica", "2025-06-01", "2025-06-01", 30, 0, putanja)

    assert prvi["preuzeto"] is True
    assert drugi["preuzeto"] is False and drugi["uspjesno"] is True
    assert len(pozivi) == 1  # API pozvan samo jednom
    redovi = procitaj_satne_podatke("Podgorica", "2025-06-01", "2025-06-01", "istorijski",
                                    30, 0, putanja=putanja)
    assert len(redovi) == 24


def test_drugi_polozaj_panela_preuzima_ponovo(okruzenje):
    putanja, pozivi = okruzenje
    skripta.obezbijedi_istoriju("Podgorica", "2025-06-01", "2025-06-01", 30, 0, putanja)
    skripta.obezbijedi_istoriju("Podgorica", "2025-06-01", "2025-06-01", 10, -90, putanja)
    assert pozivi == [(30, 0), (10, -90)]
    assert broj_satnih_zapisa("Podgorica", "2025-06-01", "2025-06-01", "istorijski",
                              10, -90, putanja=putanja) == 24


def test_greska_api_ja_se_biljezi(tmp_path, monkeypatch):
    putanja = str(tmp_path / "test.db")
    kreiraj_bazu(putanja)

    def pad(*args, **kwargs):
        raise ValueError("Open-Meteo je odbio zahtjev")
    monkeypatch.setattr(skripta, "preuzmi_istoriju", pad)

    rezultat = skripta.obezbijedi_istoriju("Podgorica", "2025-06-01", "2025-06-01", 30, 0, putanja)
    assert rezultat["uspjesno"] is False
    assert "odbio" in rezultat["poruka_greske"]
