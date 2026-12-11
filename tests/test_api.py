# Testovi Flask API-ja (Flask test_client - server se ne pokreće, internet se ne koristi).
# Baza je privremena i puni se malim TESTNIM podacima (nisu meteorološki).
# Funkcije koje bi zvale Open-Meteo zamijenjene su lažnim: glume da API ne radi.

from datetime import datetime, timedelta, timezone

import pytest

import app as aplikacija
from baza.baza import kreiraj_bazu, sacuvaj_preuzimanje, sacuvaj_satne_podatke

DANAS = aplikacija.danas_zimsko().isoformat()  # kao u bazi: zimsko vrijeme (UTC+1)
SUTRA = (aplikacija.danas_zimsko() + timedelta(days=1)).isoformat()


def dan_podataka(datum, zracenje_podne):
    """24 testna sata: zračenje samo od 8 do 16 h."""
    sati = [f"{datum}T{h:02d}:00" for h in range(24)]
    g = [zracenje_podne if 8 <= h <= 16 else 0.0 for h in range(24)]
    return {"time": sati, "global_tilted_irradiance": g, "shortwave_radiation": g,
            "temperature_2m": [10.0] * 24, "cloud_cover": [20] * 24, "wind_speed_10m": [5.0] * 24}


def upisi(putanja, izvor, vrsta, satni, uspjesno=True):
    pid = sacuvaj_preuzimanje(izvor, "Podgorica", 42.44, 19.26, 30, 0,
                              "2026-12-04T10:00:00+00:00", uspjesno, broj_zapisa=24,
                              putanja=putanja)
    sacuvaj_satne_podatke(pid, "Podgorica", 30, 0, satni, vrsta, 3600, putanja=putanja)


@pytest.fixture
def klijent(tmp_path, monkeypatch):
    putanja = str(tmp_path / "test.db")
    kreiraj_bazu(putanja)
    # Prognoza za danas i sutra (30°/jug): 9 sati × 500 W/m²
    upisi(putanja, "Open-Meteo Forecast API", "prognoza", dan_podataka(DANAS, 500.0))
    upisi(putanja, "Open-Meteo Forecast API", "prognoza", dan_podataka(SUTRA, 500.0))
    # "Istorijski" podaci: samo dva testna dana 2025.
    upisi(putanja, "Open-Meteo Historical Weather API (ERA5)", "istorijski", dan_podataka("2025-06-01", 800.0))
    upisi(putanja, "Open-Meteo Historical Weather API (ERA5)", "istorijski", dan_podataka("2025-12-01", 200.0))

    aplikacija.app.config["PUTANJA_BAZE"] = putanja
    # Glumimo da Open-Meteo ne radi (nema interneta u testovima)
    monkeypatch.setattr(aplikacija, "prikupi", lambda *a, **k: {"uspjesno": False})

    def istorija(lokacija, pocetak, kraj, tilt, azimuth, putanja_baze):
        # Za 30°/jug "podaci postoje", za ostale položaje API "ne radi"
        return {"uspjesno": (tilt, azimuth) == (30, 0)}
    monkeypatch.setattr(aplikacija, "obezbijedi_istoriju", istorija)

    yield aplikacija.app.test_client()
    aplikacija.app.config["PUTANJA_BAZE"] = aplikacija.PUTANJA_BAZE


# ---------- /api/lokacije

def test_lokacije(klijent):
    odgovor = klijent.get("/api/lokacije")
    assert odgovor.status_code == 200
    podaci = odgovor.get_json()
    assert len(podaci["lokacije"]) == 10 and "jugoistok" in podaci["orijentacije"]


def test_nepostojeca_ruta(klijent):
    assert klijent.get("/api/nepostoji").status_code == 404


# ---------- /api/status

def test_status_ok(klijent):
    podaci = klijent.get("/api/status?lokacija=Podgorica").get_json()
    assert podaci["status"] == "OK" and podaci["izvor"] == "Open-Meteo Forecast API"


def preuzimanje_prije(sati):
    """Upiše uspješno preuzimanje prognoze za Podgoricu staro zadati broj sati."""
    vrijeme = (datetime.now(timezone.utc) - timedelta(hours=sati)).isoformat()
    sacuvaj_preuzimanje("Open-Meteo Forecast API", "Podgorica", 42.44, 19.26, 30, 0, vrijeme,
                        True, broj_zapisa=168, putanja=aplikacija.app.config["PUTANJA_BAZE"])


def test_status_svjezi_podaci_bez_upozorenja(klijent):
    preuzimanje_prije(1)
    podaci = klijent.get("/api/status?lokacija=Podgorica").get_json()
    assert podaci["status"] == "OK" and podaci["upozorenje"] is None


def test_status_stari_podaci_upozorenje(klijent):
    # Preuzimanje je uspjelo, ali prije 5 h (osvježavanje ne radi) -> korisnik mora znati
    preuzimanje_prije(5)
    podaci = klijent.get("/api/status?lokacija=Podgorica").get_json()
    assert podaci["status"] == "OK"
    assert podaci["upozorenje"].startswith("Podaci su stari 5 h")


def test_status_nepoznata_lokacija(klijent):
    odgovor = klijent.get("/api/status?lokacija=Pariz")
    assert odgovor.status_code == 400
    assert "Nepoznata lokacija" in odgovor.get_json()["greska"]


def test_status_bez_podataka(klijent):
    assert klijent.get("/api/status?lokacija=Bar").get_json()["status"] == "NEMA_PODATAKA"


# ---------- /api/prognoza

def test_prognoza_ok(klijent):
    odgovor = klijent.get("/api/prognoza?lokacija=Podgorica&snaga=5&tilt=30&orijentacija=jug")
    assert odgovor.status_code == 200
    podaci = odgovor.get_json()
    assert podaci["meteoroloski"]["oznaka"] == "meteoroloski"
    assert podaci["dnevno"]["oznaka"] == "procjena"
    # 9 sati × 5 kWp × 0,5 × 0,8 = 18 kWh po danu
    assert podaci["dnevno"]["dani"][0] == {"datum": DANAS, "ocekivano_kwh": 18.0}
    assert podaci["sati"][12]["procjena"]["ocekivano_kwh"] == 2.0
    assert "zimskom vremenu" in podaci["napomena_vrijeme"]


def test_prognoza_drugi_polozaj_api_ne_radi_prelazi_na_30_jug(klijent):
    podaci = klijent.get("/api/prognoza?lokacija=Podgorica&snaga=5&tilt=10&orijentacija=istok").get_json()
    assert podaci["tilt"] == 30 and podaci["orijentacija"] == "jug"
    assert "nagib 30° i jug" in podaci["napomena"]


@pytest.mark.parametrize("upit", [
    "lokacija=Podgorica&snaga=500",            # snaga van opsega
    "lokacija=Podgorica&snaga=abc",            # nije broj
    "lokacija=Podgorica&snaga=5&tilt=35",      # nagib nije sa liste
    "lokacija=Podgorica&snaga=5&orijentacija=sjever",
    "snaga=5",                                 # nema lokacije
])
def test_prognoza_neispravan_unos(klijent, upit):
    assert klijent.get(f"/api/prognoza?{upit}").status_code == 400


def test_prognoza_nema_podataka_i_api_ne_radi(klijent):
    odgovor = klijent.get("/api/prognoza?lokacija=Bar&snaga=5")
    assert odgovor.status_code == 503
    assert "Pokušajte ponovo" in odgovor.get_json()["greska"]


# ---------- /api/procjena

PROCJENA = {"lokacija": "Podgorica", "snaga_kwp": 5, "tilt": 30, "orijentacija": "jug",
            "godisnja_potrosnja_kwh": 6000, "cijena_kwh": 0.10, "cijena_sistema": 5000}


def test_procjena_ok(klijent):
    odgovor = klijent.post("/api/procjena", json=PROCJENA)
    assert odgovor.status_code == 200
    p = odgovor.get_json()["procjena"]
    # Jun: 9 × 5 × 0,8 × 0,8 = 28,8; Dec: 9 × 5 × 0,2 × 0,8 = 7,2 -> ukupno 36 kWh
    assert p["godisnja_proizvodnja_kwh"] == 36.0
    assert p["mjesecna_proizvodnja"] == [{"mjesec": "2025-06", "kwh": 28.8},
                                         {"mjesec": "2025-12", "kwh": 7.2}]
    assert p["oznaka"] == "procjena" and len(p["prosjek_po_satu_kwh"]) == 24


def test_procjena_drugi_polozaj_api_ne_radi(klijent):
    podaci = klijent.post("/api/procjena", json={**PROCJENA, "orijentacija": "istok"}).get_json()
    assert podaci["ulazi"]["orijentacija"] == "jug"
    assert "nagib 30° i jug" in podaci["napomena"]


@pytest.mark.parametrize("izmjena", [
    {"snaga_kwp": 0},
    {"godisnja_potrosnja_kwh": -100},
    {"cijena_kwh": "skupo"},
    {"lokacija": "Beograd"},
    {"snaga_kwp": True},
])
def test_procjena_neispravan_unos(klijent, izmjena):
    assert klijent.post("/api/procjena", json={**PROCJENA, **izmjena}).status_code == 400


def test_procjena_nije_json(klijent):
    assert klijent.post("/api/procjena", data="nije json").status_code == 400


# ---------- /api/poredjenje

POREDJENJE = "/api/poredjenje?lokacija=Podgorica&snaga=5&tilt=30&orijentacija=jug"


def test_poredjenje_devet_polozaja(klijent):
    podaci = klijent.get(POREDJENJE).get_json()
    p = podaci["procjena"]
    assert p["oznaka"] == "procjena"
    # 5 nagiba za jug + 5 orijentacija za 30° (30°/jug je u obje grupe)
    assert [x["tilt"] for x in p["nagibi"]] == [0, 10, 20, 30, 40]
    assert [x["orijentacija"] for x in p["orijentacije"]] == ["jug", "jugoistok", "jugozapad", "istok", "zapad"]
    polozaji = {(x["tilt"], x["azimuth"]) for x in p["nagibi"] + p["orijentacije"]}
    assert len(polozaji) == 9
    # U testnoj bazi postoji samo 30°/jug (36 kWh, kao u test_procjena_ok)
    assert p["najbolje"]["tilt"] == 30 and p["najbolje"]["izabrano"]
    assert p["najbolje"]["godisnja_proizvodnja_kwh"] == 36.0
    assert "8 od 9" in podaci["napomena"]
    assert podaci["meteoroloski"]["oznaka"] == "meteoroloski"


def test_poredjenje_najbolji_i_razlika(klijent):
    # Dodamo "istorijske" testne podatke za 20°/jug sa jačim zračenjem -> 20° je najbolji
    putanja = aplikacija.app.config["PUTANJA_BAZE"]
    pid = sacuvaj_preuzimanje("Open-Meteo Historical Weather API (ERA5)", "Podgorica", 42.44, 19.26,
                              20, 0, "2026-12-04T10:00:00+00:00", True, broj_zapisa=48, putanja=putanja)
    sacuvaj_satne_podatke(pid, "Podgorica", 20, 0, dan_podataka("2025-06-01", 1000.0), "istorijski", 3600, putanja=putanja)
    sacuvaj_satne_podatke(pid, "Podgorica", 20, 0, dan_podataka("2025-12-01", 250.0), "istorijski", 3600, putanja=putanja)

    p = klijent.get(POREDJENJE).get_json()["procjena"]
    assert p["najbolje"]["tilt"] == 20 and not p["najbolje"]["izabrano"]
    assert p["najbolje"]["godisnja_proizvodnja_kwh"] == 45.0       # 36 × 1,25
    assert p["najbolje"]["u_odnosu_na_izabrano_posto"] == 25.0
    bez_podataka = [x for x in p["nagibi"] if x["tilt"] in (0, 10, 40)]
    assert all(x["godisnja_proizvodnja_kwh"] is None for x in bez_podataka)


def test_poredjenje_poslije_mrezne_greske_ne_preuzima_dalje(klijent, monkeypatch):
    pozivi = []

    def istorija(lokacija, pocetak, kraj, tilt, azimuth, putanja_baze):
        pozivi.append((tilt, azimuth))
        return {"uspjesno": False, "mrezna_greska": True}
    monkeypatch.setattr(aplikacija, "obezbijedi_istoriju", istorija)

    odgovor = klijent.get(POREDJENJE)
    assert len(pozivi) == 1             # ne čekamo timeout 9 puta
    assert odgovor.status_code == 200   # 30°/jug je već u bazi i prikazuje se
    assert odgovor.get_json()["procjena"]["najbolje"]["tilt"] == 30


def test_poredjenje_bez_ikakvih_podataka(klijent):
    odgovor = klijent.get("/api/poredjenje?lokacija=Bar&snaga=5&tilt=30&orijentacija=jug")
    assert odgovor.status_code == 503
    assert "nisu dostupni" in odgovor.get_json()["greska"]


@pytest.mark.parametrize("upit", ["lokacija=Beograd&snaga=5", "lokacija=Podgorica&snaga=0",
                                  "lokacija=Podgorica&snaga=5&tilt=33",
                                  "lokacija=Podgorica&snaga=5&orijentacija=sjever"])
def test_poredjenje_neispravan_unos(klijent, upit):
    assert klijent.get(f"/api/poredjenje?{upit}").status_code == 400


# ---------- /api/pracenje

def test_pracenje_simulirani_gubitak_alarm(klijent):
    podaci = klijent.post("/api/pracenje", json={
        "lokacija": "Podgorica", "snaga_kwp": 5, "datum": DANAS, "simuliraj_gubitak": 30}).get_json()
    assert podaci["ocekivano"] == {"oznaka": "procjena", "kwh": 18.0}
    assert podaci["izmjereno"]["oznaka"] == "simulirano"
    assert podaci["izmjereno"]["kwh"] == 12.6
    assert podaci["alarm"]["status"] == "ALARM"
    assert podaci["alarm"]["poruka"].startswith("ALARM: proizvodnja je 30 % manja")


def test_pracenje_uneseno_ok(klijent):
    podaci = klijent.post("/api/pracenje", json={
        "lokacija": "Podgorica", "snaga_kwp": 5, "datum": DANAS, "izmjereno_kwh": 17.5}).get_json()
    assert podaci["izmjereno"]["oznaka"] == "uneseno"
    assert podaci["alarm"]["status"] == "OK"


def test_pracenje_istorijski_dan(klijent):
    podaci = klijent.post("/api/pracenje", json={
        "lokacija": "Podgorica", "snaga_kwp": 5, "datum": "2025-06-01", "izmjereno_kwh": 28}).get_json()
    assert podaci["ocekivano"]["kwh"] == 28.8
    assert "Historical" in podaci["meteoroloski"]["izvor"]


@pytest.mark.parametrize("tijelo", [
    {"lokacija": "Podgorica", "snaga_kwp": 5, "datum": DANAS},  # ni izmjereno ni simulacija
    {"lokacija": "Podgorica", "snaga_kwp": 5, "datum": DANAS, "izmjereno_kwh": 10, "simuliraj_gubitak": 5},
    {"lokacija": "Podgorica", "snaga_kwp": 5, "datum": "04.12.2026", "izmjereno_kwh": 10},
    {"lokacija": "Podgorica", "snaga_kwp": 5, "datum": SUTRA, "izmjereno_kwh": 10},  # budući dan
    {"lokacija": "Podgorica", "snaga_kwp": 5, "datum": DANAS, "izmjereno_kwh": 9999},
    {"lokacija": "Podgorica", "snaga_kwp": 5, "datum": DANAS, "simuliraj_gubitak": 150},
])
def test_pracenje_neispravan_unos(klijent, tijelo):
    assert klijent.post("/api/pracenje", json=tijelo).status_code == 400


def test_pracenje_nema_podataka_za_datum(klijent):
    odgovor = klijent.post("/api/pracenje", json={
        "lokacija": "Podgorica", "snaga_kwp": 5, "datum": "2024-01-01", "izmjereno_kwh": 5})
    assert odgovor.status_code == 404


def test_poruka_greske_razumljiva_korisniku(klijent):
    greska = klijent.post("/api/procjena", json={**PROCJENA, "snaga_kwp": 500}).get_json()["greska"]
    assert greska == "Polje „Snaga sistema (kWp)“ mora biti između 0,1 i 100."
    greska = klijent.post("/api/procjena", json={**PROCJENA, "cijena_kwh": "skupo"}).get_json()["greska"]
    assert "mora biti broj" in greska and "cijena_kwh" not in greska


def test_pracenje_upozorava_kad_osvjezavanje_nije_uspjelo(klijent):
    # Novo preuzimanje prognoze nije uspjelo -> praćenje koristi stare podatke i to kaže
    sacuvaj_preuzimanje("Open-Meteo Forecast API", "Podgorica", 42.44, 19.26, 30, 0,
                        "2026-12-04T12:00:00+00:00", False, poruka_greske="Nema veze",
                        putanja=aplikacija.app.config["PUTANJA_BAZE"])
    podaci = klijent.post("/api/pracenje", json={
        "lokacija": "Podgorica", "snaga_kwp": 5, "datum": DANAS, "simuliraj_gubitak": 30}).get_json()
    assert "osvježavanje podataka nije uspjelo" in podaci["upozorenje"]
    assert podaci["ocekivano"]["kwh"] == 18.0  # i dalje se računa iz sačuvanih podataka


# ---------- čuvanje mjerenja i /api/mjerenja

SISTEM = {"lokacija": "Podgorica", "snaga_kwp": 5, "tilt": 30, "orijentacija": "jug"}
MJERENJA = "/api/mjerenja?lokacija=Podgorica&snaga=5&tilt=30&orijentacija=jug"


def test_pracenje_cuva_mjerenje_a_statistika_racuna_d(klijent):
    r = klijent.post("/api/pracenje", json={**SISTEM, "datum": DANAS, "simuliraj_gubitak": 30}).get_json()
    assert r["statistika"]["sacuvano"] is True

    podaci = klijent.get(MJERENJA).get_json()
    assert podaci["period"]["dana"] == 7 and podaci["period"]["do"] == DANAS
    [m] = podaci["mjerenja"]
    assert m["datum"] == DANAS
    assert m["ocekivano"] == {"oznaka": "procjena", "kwh": 18.0}
    assert m["izmjereno"] == {"oznaka": "simulirano", "kwh": 12.6}
    assert m["D"] == 30.0 and m["status"] == "ALARM"      # računato pri čitanju
    assert podaci["ukupno"] == {"dana_sa_unosom": 1, "alarma": 1, "dana_bez_alarma": 0, "simuliranih": 1}


def test_novi_unos_za_isti_dan_zamjenjuje_stari(klijent):
    klijent.post("/api/pracenje", json={**SISTEM, "datum": DANAS, "simuliraj_gubitak": 30})
    klijent.post("/api/pracenje", json={**SISTEM, "datum": DANAS, "izmjereno_kwh": 17.5})
    podaci = klijent.get(MJERENJA).get_json()
    [m] = podaci["mjerenja"]
    assert m["izmjereno"] == {"oznaka": "uneseno", "kwh": 17.5} and m["status"] == "OK"
    assert podaci["ukupno"]["dana_bez_alarma"] == 1 and podaci["ukupno"]["simuliranih"] == 0


def test_mjerenja_drugog_sistema_se_ne_mijesaju(klijent):
    klijent.post("/api/pracenje", json={**SISTEM, "datum": DANAS, "izmjereno_kwh": 10})
    drugi = klijent.get("/api/mjerenja?lokacija=Podgorica&snaga=6&tilt=30&orijentacija=jug").get_json()
    assert drugi["mjerenja"] == []


def test_ne_cuva_kad_je_ocekivanje_za_drugi_polozaj(klijent):
    # Za istok nema prognoze, API "ne radi" -> očekivano je za 30°/jug -> ne ide u statistiku
    r = klijent.post("/api/pracenje", json={**SISTEM, "orijentacija": "istok", "datum": DANAS,
                                            "izmjereno_kwh": 10}).get_json()
    assert r["statistika"]["sacuvano"] is False and "položaj" in r["statistika"]["razlog"]
    for upit in (MJERENJA, MJERENJA.replace("jug", "istok")):
        assert klijent.get(upit).get_json()["mjerenja"] == []


def test_ne_cuva_simulaciju_za_buduci_dan(klijent):
    r = klijent.post("/api/pracenje", json={**SISTEM, "datum": SUTRA, "simuliraj_gubitak": 30}).get_json()
    assert r["alarm"]["status"] == "ALARM"
    assert r["statistika"]["sacuvano"] is False
    assert klijent.get(MJERENJA).get_json()["mjerenja"] == []


def test_brisanje_simuliranih_ne_dira_stvarne_unose(klijent):
    from baza.baza import sacuvaj_mjerenje
    juce = (aplikacija.danas_zimsko() - timedelta(days=1)).isoformat()
    klijent.post("/api/pracenje", json={**SISTEM, "datum": DANAS, "simuliraj_gubitak": 30})
    sacuvaj_mjerenje("Podgorica", 5.0, 30, 0, juce, 10.0, "uneseno", 18.0, "x", putanja=aplikacija.baza())
    # Simulirani unos drugog sistema (6 kWp) ostaje
    sacuvaj_mjerenje("Podgorica", 6.0, 30, 0, DANAS, 1.0, "simulirano", 2.0, "x", putanja=aplikacija.baza())

    r = klijent.post("/api/mjerenja/obrisi-simulirana", json=SISTEM).get_json()
    assert r == {"obrisano": 1, "vrsta": "simulirano"}
    [m] = klijent.get(MJERENJA).get_json()["mjerenja"]
    assert m["datum"] == juce and m["izmjereno"]["oznaka"] == "uneseno"
    drugi = klijent.get("/api/mjerenja?lokacija=Podgorica&snaga=6&tilt=30&orijentacija=jug").get_json()
    assert len(drugi["mjerenja"]) == 1


def test_brisanje_simuliranih_neispravan_unos(klijent):
    assert klijent.post("/api/mjerenja/obrisi-simulirana", json={**SISTEM, "lokacija": "Beograd"}).status_code == 400
    assert klijent.post("/api/mjerenja/obrisi-simulirana", data="nije json").status_code == 400


@pytest.mark.parametrize("adresa", [f"{MJERENJA}&dana=14", f"{MJERENJA}&dana=abc",
                                    MJERENJA.replace("Podgorica", "Beograd"),
                                    MJERENJA.replace("snaga=5", "snaga=0")])
def test_mjerenja_neispravan_unos(klijent, adresa):
    assert klijent.get(adresa).status_code == 400


# ---------- automatsko osvježavanje prognoze pri otvaranju stranice

def brojac_preuzimanja(monkeypatch):
    """Zamijeni prikupi() funkcijom koja samo broji pozive (bez interneta)."""
    pozivi = []
    monkeypatch.setattr(aplikacija, "prikupi", lambda *a, **k: pozivi.append(k) or {"uspjesno": False})
    return pozivi


def test_stara_prognoza_se_osvjezava(klijent, monkeypatch):
    preuzimanje_prije(5)   # starije od intervala (60 min)
    pozivi = brojac_preuzimanja(monkeypatch)
    klijent.get("/api/status?lokacija=Podgorica")
    assert len(pozivi) == 1 and (pozivi[0]["tilt"], pozivi[0]["azimuth"]) == (30, 0)


def test_svjeza_prognoza_se_ne_preuzima_ponovo(klijent, monkeypatch):
    preuzimanje_prije(0.2)   # prije 12 minuta
    pozivi = brojac_preuzimanja(monkeypatch)
    klijent.get("/api/status?lokacija=Podgorica")
    klijent.get("/api/prognoza?lokacija=Podgorica&snaga=5&tilt=30&orijentacija=jug")
    assert pozivi == []


def test_osvjezavanje_ne_uspije_stari_podaci_ostaju(klijent, monkeypatch):
    preuzimanje_prije(5)
    pozivi = brojac_preuzimanja(monkeypatch)   # glumi da API ne radi
    odgovor = klijent.get("/api/prognoza?lokacija=Podgorica&snaga=5&tilt=30&orijentacija=jug")
    assert len(pozivi) == 1
    assert odgovor.status_code == 200 and odgovor.get_json()["tilt"] == 30
