# Testovi režima "samo čitanje" (hosting): sajt preuzima gotovu bazu, Open-Meteo ne zove.
# Internet se ne koristi: requests.get je zamijenjen lažnim koji vraća bazu napravljenu u testu.
# Podaci u bazama su TESTNI (nisu meteorološki).

import gzip

import pytest

import app as aplikacija
from baza.baza import (kreiraj_bazu, sacuvaj_preuzimanje, sacuvaj_satne_podatke,
                       sacuvaj_mjerenje, procitaj_mjerenja, broj_satnih_zapisa)

DANAS = aplikacija.danas_zimsko().isoformat()


def dan_podataka(datum):
    return {"time": [f"{datum}T{h:02d}:00" for h in range(24)],
            "global_tilted_irradiance": [100.0] * 24, "shortwave_radiation": [100.0] * 24,
            "temperature_2m": [10.0] * 24, "cloud_cover": [0] * 24, "wind_speed_10m": [1.0] * 24}


def napravi_izvornu_bazu(putanja):
    """Baza kakvu objavljuje kolektor: jedno preuzimanje prognoze za danas."""
    kreiraj_bazu(putanja)
    pid = sacuvaj_preuzimanje("Open-Meteo Forecast API", "Podgorica", 42.44, 19.26, 30, 0,
                              "2026-12-11T10:00:00+00:00", True, broj_zapisa=24, putanja=putanja)
    sacuvaj_satne_podatke(pid, "Podgorica", 30, 0, dan_podataka(DANAS), "prognoza", 3600, putanja=putanja)
    with open(putanja, "rb") as f:
        return gzip.compress(f.read())


class LazniOdgovor:
    def __init__(self, sadrzaj):
        self.content = sadrzaj

    def raise_for_status(self):
        pass


@pytest.fixture
def hosting(tmp_path, monkeypatch):
    """Aplikacija u režimu samo-čitanje, sa praznom lokalnom bazom."""
    putanja = str(tmp_path / "sajt.db")
    kreiraj_bazu(putanja)
    paket = napravi_izvornu_bazu(str(tmp_path / "izvor.db"))

    aplikacija.app.config["PUTANJA_BAZE"] = putanja
    aplikacija.app.config["IZVOR_BAZE_URL"] = "https://primjer.test/solarcheck.db.gz"
    aplikacija._sinhronizacija["posljednja"] = None
    preuzimanja = []
    monkeypatch.setattr(aplikacija.requests, "get",
                        lambda url, timeout: preuzimanja.append(url) or LazniOdgovor(paket))
    # Open-Meteo se u ovom režimu NE smije zvati
    monkeypatch.setattr(aplikacija, "prikupi", lambda *a, **k: pytest.fail("pozvan Open-Meteo"))
    monkeypatch.setattr(aplikacija, "obezbijedi_istoriju", lambda *a, **k: pytest.fail("pozvan Open-Meteo"))

    yield putanja, preuzimanja
    aplikacija.app.config["PUTANJA_BAZE"] = aplikacija.PUTANJA_BAZE
    aplikacija.app.config["IZVOR_BAZE_URL"] = None
    aplikacija._sinhronizacija["posljednja"] = None


def test_sinhronizacija_preuzme_podatke(hosting):
    putanja, _ = hosting
    assert aplikacija.sinhronizuj_bazu(odmah=True) is True
    assert broj_satnih_zapisa("Podgorica", DANAS, DANAS, "prognoza", 30, 0, putanja=putanja) == 24


def test_sinhronizacija_cuva_mjerenja_korisnika(hosting):
    putanja, _ = hosting
    sacuvaj_mjerenje("Podgorica", 5, 30, 0, DANAS, 10.0, "uneseno", 12.0,
                     "2026-12-11T10:00:00+00:00", putanja=putanja)
    aplikacija.sinhronizuj_bazu(odmah=True)
    assert len(procitaj_mjerenja("Podgorica", 5, 30, 0, DANAS, DANAS, putanja=putanja)) == 1


def test_ponovna_sinhronizacija_ne_duplira(hosting):
    putanja, _ = hosting
    aplikacija.sinhronizuj_bazu(odmah=True)
    aplikacija.sinhronizuj_bazu(odmah=True)
    assert broj_satnih_zapisa("Podgorica", DANAS, DANAS, "prognoza", 30, 0, putanja=putanja) == 24


def test_unutar_intervala_ne_preuzima_ponovo(hosting):
    _, preuzimanja = hosting
    aplikacija.sinhronizuj_bazu(odmah=True)
    aplikacija.sinhronizuj_bazu()
    assert len(preuzimanja) == 1


def test_neispravan_fajl_ne_mijenja_bazu(hosting, monkeypatch):
    putanja, _ = hosting
    aplikacija.sinhronizuj_bazu(odmah=True)
    monkeypatch.setattr(aplikacija.requests, "get",
                        lambda url, timeout: LazniOdgovor(gzip.compress(b"ovo nije baza")))
    assert aplikacija.sinhronizuj_bazu(odmah=True) is False
    assert broj_satnih_zapisa("Podgorica", DANAS, DANAS, "prognoza", 30, 0, putanja=putanja) == 24


def test_status_na_hostingu_ne_zove_open_meteo(hosting):
    odgovor = aplikacija.app.test_client().get("/api/status?lokacija=Podgorica")
    assert odgovor.status_code == 200
    assert odgovor.get_json()["status"] == "OK"


def test_procjena_na_hostingu_bez_podataka_ne_zove_open_meteo(hosting):
    # U testnoj bazi nema istorijskih podataka -> jasna greška 503, bez poziva Open-Meteo
    odgovor = aplikacija.app.test_client().post("/api/procjena", json={
        "lokacija": "Podgorica", "snaga_kwp": 5, "tilt": 30, "orijentacija": "jug",
        "godisnja_potrosnja_kwh": 6000, "cijena_kwh": 0.10, "cijena_sistema": 5000})
    assert odgovor.status_code == 503
