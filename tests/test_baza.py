# Testovi za baza/baza.py i upis u bazu iz prikupljanje.py.
# Svaki test koristi privremenu bazu (tmp_path), prava baza se ne dira.
# Brojevi su testni podaci, nisu meteorološki.

import requests

import prikupljanje
from baza.baza import (kreiraj_bazu, sacuvaj_preuzimanje, sacuvaj_satne_podatke,
                       procitaj_posljednje_preuzimanje, procitaj_satne_podatke)

SATNI = {
    "time": ["2026-12-04T11:00", "2026-12-04T12:00", "2026-12-05T12:00"],
    "shortwave_radiation": [300.0, 380.0, 200.0],
    "global_tilted_irradiance": [500.0, 650.0, 350.0],
    "temperature_2m": [8.0, 10.0, 6.0],
    "cloud_cover": [10, 20, 90],
    "wind_speed_10m": [5.0, 6.0, 12.0],
}


def nova_baza(tmp_path):
    putanja = str(tmp_path / "test.db")
    kreiraj_bazu(putanja)
    return putanja


def test_upis_i_citanje(tmp_path):
    putanja = nova_baza(tmp_path)
    pid = sacuvaj_preuzimanje("test", "Podgorica", 42.44, 19.26, 30, 0,
                              "2026-12-04T10:00:00+00:00", True, broj_zapisa=3,
                              putanja=putanja)
    assert sacuvaj_satne_podatke(pid, "Podgorica", SATNI, "prognoza", putanja=putanja) == 3

    posljednje = procitaj_posljednje_preuzimanje("Podgorica", putanja=putanja)
    assert posljednje["id"] == pid and posljednje["uspjesno"] == 1 and posljednje["tilt"] == 30

    # Samo 4. decembar -> 2 sata
    redovi = procitaj_satne_podatke("Podgorica", "2026-12-04", "2026-12-04", putanja=putanja)
    assert [r["vrijeme"] for r in redovi] == ["2026-12-04T11:00", "2026-12-04T12:00"]
    assert redovi[1]["zracenje_nagnuto"] == 650.0


def test_nepoznata_lokacija_nema_podataka(tmp_path):
    putanja = nova_baza(tmp_path)
    assert procitaj_posljednje_preuzimanje("Nepostojeći grad", putanja=putanja) is None


def test_neuspjelo_preuzimanje_se_biljezi(tmp_path, monkeypatch):
    putanja = nova_baza(tmp_path)

    # Glumimo pad mreže: preuzmi_prognozu baca grešku umjesto da zove internet
    def pad_mreze(*args, **kwargs):
        raise requests.ConnectionError("nema interneta")
    monkeypatch.setattr(prikupljanje, "preuzmi_prognozu", pad_mreze)

    rezultat = prikupljanje.prikupi("Podgorica", putanja_baze=putanja)
    assert rezultat["uspjesno"] is False

    posljednje = procitaj_posljednje_preuzimanje("Podgorica", putanja=putanja)
    assert posljednje["uspjesno"] == 0
    assert "nema interneta" in posljednje["poruka_greske"]
