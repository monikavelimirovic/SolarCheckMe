# Testovi za baza/baza.py i upis u bazu iz prikupljanje.py.
# Svaki test koristi privremenu bazu (tmp_path), prava baza se ne dira.
# Brojevi su testni podaci, nisu meteorološki.

import pytest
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
    assert sacuvaj_satne_podatke(pid, "Podgorica", 30, 0, SATNI, "prognoza", 3600, putanja=putanja) == 3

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
    assert rezultat["mrezna_greska"] is True  # pad mreže -> ima smisla pokušati ponovo

    posljednje = procitaj_posljednje_preuzimanje("Podgorica", putanja=putanja)
    assert posljednje["uspjesno"] == 0
    assert posljednje["poruka_greske"] == ("Podaci nisu preuzeti: Nema veze sa Open-Meteo "
                                          "serverom (provjerite internet konekciju).")


def test_preklapanje_cuva_samo_najnoviju_vrijednost(tmp_path):
    putanja = nova_baza(tmp_path)

    # Prvo preuzimanje: sati 11 i 12
    starije = {"time": ["2026-12-04T11:00", "2026-12-04T12:00"],
               "global_tilted_irradiance": [500.0, 650.0]}
    pid1 = sacuvaj_preuzimanje("test", "Podgorica", 42.44, 19.26, 30, 0,
                               "2026-12-04T10:00:00+00:00", True, putanja=putanja)
    sacuvaj_satne_podatke(pid1, "Podgorica", 30, 0, starije, "prognoza", 3600, putanja=putanja)

    # Drugo (novije) preuzimanje: sati 12 i 13 -> sat 12 se preklapa
    novije = {"time": ["2026-12-04T12:00", "2026-12-04T13:00"],
              "global_tilted_irradiance": [600.0, 550.0]}
    pid2 = sacuvaj_preuzimanje("test", "Podgorica", 42.44, 19.26, 30, 0,
                               "2026-12-04T11:00:00+00:00", True, putanja=putanja)
    sacuvaj_satne_podatke(pid2, "Podgorica", 30, 0, novije, "prognoza", 3600, putanja=putanja)

    redovi = procitaj_satne_podatke("Podgorica", "2026-12-04", "2026-12-04", putanja=putanja)

    # Tri različita sata -> tačno tri reda (nema duplikata)
    assert [r["vrijeme"] for r in redovi] == ["2026-12-04T11:00", "2026-12-04T12:00", "2026-12-04T13:00"]

    # Sat 11 ostaje iz starijeg, sat 12 je PREPISAN vrijednošću iz novijeg preuzimanja
    assert (redovi[0]["zracenje_nagnuto"], redovi[0]["preuzimanje_id"]) == (500.0, pid1)
    assert (redovi[1]["zracenje_nagnuto"], redovi[1]["preuzimanje_id"]) == (600.0, pid2)
    assert (redovi[2]["zracenje_nagnuto"], redovi[2]["preuzimanje_id"]) == (550.0, pid2)


def test_drugi_polozaj_panela_je_poseban_podatak(tmp_path):
    # Isti sat, ali drugi nagib -> to NIJE duplikat, oba reda ostaju
    putanja = nova_baza(tmp_path)
    satni = {"time": ["2026-12-04T12:00"], "global_tilted_irradiance": [650.0]}
    pid = sacuvaj_preuzimanje("test", "Podgorica", 42.44, 19.26, 30, 0,
                              "2026-12-04T10:00:00+00:00", True, putanja=putanja)
    sacuvaj_satne_podatke(pid, "Podgorica", 30, 0, satni, "prognoza", 3600, putanja=putanja)
    sacuvaj_satne_podatke(pid, "Podgorica", 10, -90, satni, "prognoza", 3600, putanja=putanja)
    assert len(procitaj_satne_podatke("Podgorica", "2026-12-04", "2026-12-04", putanja=putanja)) == 2


def test_tilt_je_obavezan(tmp_path):
    putanja = nova_baza(tmp_path)
    with pytest.raises(ValueError):
        sacuvaj_satne_podatke(1, "Podgorica", None, 0, SATNI, "prognoza", 3600, putanja=putanja)


def test_u_zimsko_vrijeme():
    from baza.baza import u_zimsko_vrijeme
    assert u_zimsko_vrijeme("2026-07-01T13:00", 7200) == "2026-07-01T12:00"  # ljeto: -1 h
    assert u_zimsko_vrijeme("2026-07-02T00:00", 7200) == "2026-07-01T23:00"  # prelaz dana
    assert u_zimsko_vrijeme("2026-12-04T12:00", 3600) == "2026-12-04T12:00"  # zima: isto


def test_isti_sat_ljeti_i_zimi_je_jedan_red(tmp_path):
    # Isti stvarni trenutak: ljetni odgovor kaže 13:00 (+2), zimski 12:00 (+1)
    putanja = nova_baza(tmp_path)
    ljeto = {"time": ["2026-07-01T13:00"], "global_tilted_irradiance": [800.0]}
    zima = {"time": ["2026-07-01T12:00"], "global_tilted_irradiance": [790.0]}
    pid = sacuvaj_preuzimanje("test", "Podgorica", 42.44, 19.26, 30, 0,
                              "2026-06-30T10:00:00+00:00", True, putanja=putanja)
    sacuvaj_satne_podatke(pid, "Podgorica", 30, 0, ljeto, "prognoza", 7200, putanja=putanja)
    sacuvaj_satne_podatke(pid, "Podgorica", 30, 0, zima, "prognoza", 3600, putanja=putanja)
    redovi = procitaj_satne_podatke("Podgorica", "2026-07-01", "2026-07-01", putanja=putanja)
    assert [(r["vrijeme"], r["zracenje_nagnuto"]) for r in redovi] == [("2026-07-01T12:00", 790.0)]


# ---------- tabela mjerenja

def test_mjerenje_upis_zamjena_i_citanje(tmp_path):
    from baza.baza import sacuvaj_mjerenje, procitaj_mjerenja
    putanja = nova_baza(tmp_path)
    sistem = ("Podgorica", 5.0, 30, 0)
    sacuvaj_mjerenje(*sistem, "2026-12-07", 10.0, "uneseno", 18.0, "2026-12-07T18:00:00+00:00", putanja=putanja)
    sacuvaj_mjerenje(*sistem, "2026-12-08", 12.6, "simulirano", 18.0, "2026-12-08T12:00:00+00:00", putanja=putanja)
    # Isti dan ponovo -> zamjena, ne novi red
    sacuvaj_mjerenje(*sistem, "2026-12-07", 16.0, "uneseno", 18.5, "2026-12-07T19:00:00+00:00", putanja=putanja)
    # Drugi sistem (6 kWp) se ne smije pojaviti
    sacuvaj_mjerenje("Podgorica", 6.0, 30, 0, "2026-12-07", 1.0, "uneseno", 2.0, "x", putanja=putanja)

    redovi = procitaj_mjerenja(*sistem, "2026-12-01", "2026-12-08", putanja=putanja)
    assert [(r["datum"], r["izmjereno_kwh"], r["ocekivano_kwh"], r["vrsta"]) for r in redovi] == [
        ("2026-12-07", 16.0, 18.5, "uneseno"), ("2026-12-08", 12.6, 18.0, "simulirano")]
    assert procitaj_mjerenja(*sistem, "2026-12-08", "2026-12-08", putanja=putanja)[0]["datum"] == "2026-12-08"


def test_mjerenje_nepoznata_vrsta_odbijena(tmp_path):
    import sqlite3
    from baza.baza import sacuvaj_mjerenje
    putanja = nova_baza(tmp_path)
    with pytest.raises(sqlite3.IntegrityError):
        sacuvaj_mjerenje("Podgorica", 5.0, 30, 0, "2026-12-08", 10.0, "senzor", 18.0, "x", putanja=putanja)
