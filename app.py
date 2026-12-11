# Faza 5a: Flask backend - API rute koje vraćaju JSON.
# Podaci se čitaju iz BAZE. API se poziva samo kad za izabrani položaj panela
# podataka još nema (dogovor iz CLAUDE.md, "Otvorena pitanja / odluke").
#
# Pokretanje: python app.py   ->  http://127.0.0.1:5000
# Na hostingu (Render) je postavljen PORT: tada se baza napravi, preuzme ERA5 za Podgoricu
# i server sluša na 0.0.0.0 bez debug režima (vidi pripremi_hosting na dnu fajla).
#
# Oznake podataka u odgovorima:
#   meteoroloski - stvarni podaci iz Open-Meteo API-ja (izvor + period + vrijeme preuzimanja)
#   procjena     - naši proračuni
#   simulirano   - simulirana "izmjerena" proizvodnja (NIJE stvarno mjerenje)

import gzip
import os
import sqlite3
import threading
from datetime import datetime, timedelta, timezone

import requests
from flask import Flask, jsonify, redirect, request, render_template, url_for

from config import (LOKACIJE, NAGIBI, ORIJENTACIJE, PR, UDIO_DIREKTNE_POTROSNJE,
                    GODINA_PROCJENE, PROGNOZA_STARA_NAKON_H, PRAG_ALARMA, PRAG_NEOBICNO_VISOKO, ZIMSKI_POMAK_S,
                    INTERVAL_OSVJEZAVANJA_MIN, SATNI_PARAMETRI, MODEL_ISTORIJA,
                    URL_PROGNOZA, URL_ISTORIJA)
from baza.baza import (PUTANJA_BAZE, kreiraj_bazu, otvori_konekciju, procitaj_satne_podatke,
                       broj_satnih_zapisa, procitaj_posljednje_preuzimanje,
                       procitaj_preuzimanje, sacuvaj_mjerenje, procitaj_mjerenja,
                       obrisi_simulirana_mjerenja)
from obrada.proizvodnja import (proizvodnja_po_satima, broj_upozorenja, agregiraj,
                                prosjek_po_satu, ocekivana_satna_energija)
from obrada.finansije import finansijska_procjena, preporuka
from obrada.alarm import provjeri_alarm, simuliraj_izmjereno
from prikupljanje import prikupi, IZVOR as IZVOR_PROGNOZA
from preuzmi_istoriju import obezbijedi_istoriju, ocekivani_broj_sati
from validacija_unosa import (procitaj_broj, provjeri_lokaciju, provjeri_nagib,
                              provjeri_orijentaciju, provjeri_datum)

app = Flask(__name__)
app.config["PUTANJA_BAZE"] = PUTANJA_BAZE  # testovi ovo mijenjaju u privremenu bazu
app.json.ensure_ascii = False             # naša slova (č, ć, š...) ostaju čitljiva u JSON-u
# Hosting (Render): adresa gotove baze koju puni kolektor na GitHub Actions (kolektor_za_sajt.py).
# Ako je postavljena, aplikacija NIKAD ne zove Open-Meteo, nego samo preuzima tu bazu.
# Lokalno nije postavljena i sve radi kao ranije.
app.config["IZVOR_BAZE_URL"] = os.environ.get("IZVOR_BAZE_URL")

NAPOMENA_VRIJEME = "Sva vremena su prikazana u zimskom vremenu (UTC+1)."
REZERVNI_TILT, REZERVNI_AZIMUTH = 30, 0  # ako API ne radi: podaci za 30°/jug


def baza():
    return app.config["PUTANJA_BAZE"]


@app.errorhandler(ValueError)
def neispravan_unos(greska):
    """Svaka ValueError iz validacije postaje HTTP 400 sa porukom za korisnika."""
    return jsonify({"greska": str(greska)}), 400


def greska(poruka, kod):
    return jsonify({"greska": poruka}), kod


def danas_zimsko():
    """Današnji datum u zimskom vremenu (UTC+1), kao u bazi.

    Ne koristimo date.today(): ono zavisi od sata računara (ljeti UTC+2, ili druga zona),
    pa bi između 00:00 i 01:00 ljeti "danas" bio drugi dan nego u bazi.
    """
    return (datetime.now(timezone.utc) + timedelta(seconds=ZIMSKI_POMAK_S)).date()


def naziv_orijentacije(azimuth):
    for naziv, vrijednost in ORIJENTACIJE.items():
        if vrijednost == azimuth:
            return naziv
    return str(azimuth)


def opis_izvora(satni):
    """Podaci o porijeklu meteoroloških podataka: izvor i vrijeme preuzimanja."""
    posljednje_id = max(red["preuzimanje_id"] for red in satni)
    preuzimanje = procitaj_preuzimanje(posljednje_id, putanja=baza())
    return {
        "oznaka": "meteoroloski",
        "izvor": preuzimanje["izvor"],
        "preuzeto_utc": preuzimanje["preuzeto_utc"],
        "period": f"{satni[0]['vrijeme']} – {satni[-1]['vrijeme']}",
    }


# ---------- Režim "samo čitanje" (hosting)

TABELE_METEO = ("preuzimanja", "satni_podaci")  # mjerenja korisnika se NE diraju
_sinhronizacija = {"posljednja": None}             # vrijeme posljednjeg pokušaja (UTC)
_brava = threading.Lock()                          # dva zahtjeva ne sinhronizuju istovremeno


def samo_citanje():
    return bool(app.config["IZVOR_BAZE_URL"])


def sinhronizuj_bazu(odmah=False):
    """Preuzme gotovu bazu (gzip) sa IZVOR_BAZE_URL i zamijeni meteorološke tabele.

    Radi najviše jednom u INTERVAL_OSVJEZAVANJA_MIN minuta (osim kad je odmah=True).
    Preuzeta baza se prvo provjeri (ispravan SQLite, postoje tabele); tek onda se tabele
    preuzimanja i satni_podaci zamijene u JEDNOJ transakciji. Tabela mjerenja ostaje.
    Ako bilo šta ne uspije, ostaju stari podaci. Vraća True ako je baza zamijenjena.
    """
    sada = datetime.now(timezone.utc)
    posljednja = _sinhronizacija["posljednja"]
    if not odmah and posljednja and (sada - posljednja).total_seconds() < INTERVAL_OSVJEZAVANJA_MIN * 60:
        return False
    if not _brava.acquire(blocking=False):
        return False  # drugi zahtjev već sinhronizuje; ovaj čita postojeće podatke
    privremena = baza() + ".novo"
    try:
        _sinhronizacija["posljednja"] = sada
        odgovor = requests.get(app.config["IZVOR_BAZE_URL"], timeout=60)
        odgovor.raise_for_status()
        with open(privremena, "wb") as f:
            f.write(gzip.decompress(odgovor.content))

        # Provjera preuzete baze prije nego išta promijenimo
        provjera = sqlite3.connect(privremena)
        try:
            if provjera.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("preuzeta baza nije ispravna")
            for tabela in TABELE_METEO:
                provjera.execute(f"SELECT COUNT(*) FROM {tabela}")  # greška ako tabele nema
        finally:
            provjera.close()

        kon = otvori_konekciju(baza())
        try:
            kon.execute("ATTACH DATABASE ? AS nova", (privremena,))
            with kon:  # jedna transakcija: ili sve ili ništa
                kon.execute("DELETE FROM satni_podaci")
                kon.execute("DELETE FROM preuzimanja")
                for tabela in TABELE_METEO:
                    kolone = ", ".join(red["name"] for red in kon.execute(f"PRAGMA table_info({tabela})"))
                    kon.execute(f"INSERT INTO {tabela} ({kolone}) SELECT {kolone} FROM nova.{tabela}")
            kon.execute("DETACH DATABASE nova")
        finally:
            kon.close()
        print(f"Baza sinhronizovana sa {app.config['IZVOR_BAZE_URL']}", flush=True)
        return True
    except (requests.RequestException, OSError, ValueError, sqlite3.Error) as e:
        print(f"Sinhronizacija baze nije uspjela: {e}", flush=True)
        return False
    finally:
        if os.path.exists(privremena):
            os.remove(privremena)
        _brava.release()


def istorija(lokacija, pocetak, kraj, tilt, azimuth):
    """Istorijski podaci za položaj: lokalno ih preuzme ako fale; na hostingu samo provjeri bazu."""
    if not samo_citanje():
        return obezbijedi_istoriju(lokacija, pocetak, kraj, tilt, azimuth, putanja_baze=baza())
    sinhronizuj_bazu()
    postoji = broj_satnih_zapisa(lokacija, pocetak, kraj, "istorijski", tilt, azimuth, putanja=baza())
    return {"uspjesno": postoji >= ocekivani_broj_sati(pocetak, kraj), "preuzeto": False,
            "poruka_greske": None if postoji else "Podaci za ovaj položaj nisu u bazi sajta."}


def obezbijedi_prognozu(lokacija, tilt, azimuth):
    """Osvježava prognozu za položaj kad korisnik otvori stranicu, ako je potrebno.

    Preuzima ponovo ako za položaj još nije preuzimana ili je posljednji pokušaj (uspješan ili ne)
    stariji od INTERVAL_OSVJEZAVANJA_MIN minuta. Tako i bez osvjezavanje.py podaci budu svježi,
    a Open-Meteo ne dobija zahtjev pri svakom osvježavanju stranice.

    Vraća (tilt, azimuth, napomena) koji se stvarno koriste. Ako preuzimanje ne uspije, a za
    današnji dan nema ni starih podataka za taj položaj, prelazi na 30°/jug uz napomenu.
    """
    if samo_citanje():
        sinhronizuj_bazu()  # hosting: Open-Meteo ne zovemo, samo osvježimo gotovu bazu
    else:
        posljednje = procitaj_posljednje_preuzimanje(lokacija, izvor=IZVOR_PROGNOZA, putanja=baza(),
                                                     tilt=tilt, azimuth=azimuth)
        if posljednje:
            starost_min = (datetime.now(timezone.utc)
                           - datetime.fromisoformat(posljednje["preuzeto_utc"])).total_seconds() / 60
        if posljednje is None or starost_min >= INTERVAL_OSVJEZAVANJA_MIN:
            prikupi(lokacija, tilt=tilt, azimuth=azimuth, putanja_baze=baza())

    # Ima li (novih ili starih) podataka za danas za ovaj položaj?
    danas = danas_zimsko().isoformat()
    if (broj_satnih_zapisa(lokacija, danas, danas, "prognoza", tilt, azimuth, putanja=baza())
            or (tilt, azimuth) == (REZERVNI_TILT, REZERVNI_AZIMUTH)):
        return tilt, azimuth, None

    napomena = (f"Prognozu za nagib {tilt}° i orijentaciju {naziv_orijentacije(azimuth)} "
                f"trenutno nije moguće preuzeti. Prikazani su podaci za nagib 30° i jug.")
    return REZERVNI_TILT, REZERVNI_AZIMUTH, napomena


def citljivo_vrijeme(iso_utc):
    """'2026-12-04T10:39:17+00:00' -> '04.12.2026. 11:39 (UTC+1)' - zimsko vrijeme, kao ostatak aplikacije."""
    t = datetime.fromisoformat(iso_utc) + timedelta(seconds=ZIMSKI_POMAK_S)
    return t.strftime("%d.%m.%Y. %H:%M") + " (UTC+1)"


def upozorenje_o_starosti(lokacija, preuzeto_utc):
    """Upozorenje ako posljednje osvježavanje nije uspjelo ili su podaci stari."""
    posljednje = procitaj_posljednje_preuzimanje(lokacija, izvor=IZVOR_PROGNOZA, putanja=baza())
    starost_h = (datetime.now(timezone.utc) - datetime.fromisoformat(preuzeto_utc)).total_seconds() / 3600

    if posljednje and not posljednje["uspjesno"]:
        return (f"Posljednje osvježavanje podataka nije uspjelo. Prikazani su posljednji "
                f"sačuvani podaci, preuzeti {citljivo_vrijeme(preuzeto_utc)}.")
    if starost_h > PROGNOZA_STARA_NAKON_H:
        return f"Podaci su stari {starost_h:.0f} h (preuzeti {citljivo_vrijeme(preuzeto_utc)})."
    return None


# ---------------------------------------------------------------- STRANICE (HTML)
# Stranice su samo "okvir": brojeve JavaScript (static/js/app.js) preuzima sa /api ruta.

def prikazi_stranicu(sablon, stranica, tok=None):
    # tok: 'planiram', 'imam' ili None — osnova.html po njemu bira linkove u navigaciji
    return render_template(sablon, stranica=stranica, tok=tok, lokacije=list(LOKACIJE),
                           nagibi=NAGIBI, orijentacije=list(ORIJENTACIJE),
                           godina=GODINA_PROCJENE, prag=PRAG_ALARMA)


@app.get("/")
def pocetna():
    return prikazi_stranicu("pocetna.html", "pocetna")


# ---------------------------------------------------------------- TOK A: "Planiram ugradnju"

@app.get("/planiram/unos")
def planiram_unos():
    # Ako se korisnik vraća sa rezultata ("Izmijeni unos"), forma se popuni iz adrese.
    # Vrijednosti se ovdje NE provjeravaju: provjerava ih /api/procjena pri računanju.
    return render_template("planiram_unos.html", stranica="planiram_unos", tok="planiram",
                           lokacije=list(LOKACIJE), nagibi=NAGIBI,
                           orijentacije=list(ORIJENTACIJE), unos=request.args)


@app.get("/planiram/rezultati")
def planiram_rezultati():
    # Ulazi su u adresi (?lokacija=...); rezultate računa /api/procjena (app.js ih traži)
    return prikazi_stranicu("planiram_rezultati.html", "planiram_rezultati", tok="planiram")


@app.get("/analiza")
def analiza():
    # Stara adresa (prije podjele na tokove) — trajno preusmjerenje
    return redirect(url_for("planiram_unos"), code=301)


# ---------------------------------------------------------------- TOK B: "Već imam panele"
# Sistem (lokacija, snaga, nagib, orijentacija) je u adresi (?lokacija=...) i u localStorage
# preglednika — server ga ne pamti. Podatke stranicama daju /api/pracenje i /api/mjerenja.

@app.get("/imam/sistem")
def imam_sistem():
    return render_template("imam_sistem.html", stranica="imam_sistem", tok="imam",
                           lokacije=list(LOKACIJE), nagibi=NAGIBI,
                           orijentacije=list(ORIJENTACIJE), unos=request.args)


@app.get("/imam/pracenje")
def imam_pracenje():
    return prikazi_stranicu("imam_pracenje.html", "imam_pracenje", tok="imam")


@app.get("/imam/statistika")
def imam_statistika():
    return prikazi_stranicu("imam_statistika.html", "imam_statistika", tok="imam")


@app.get("/pracenje")
def pracenje():
    # Stara adresa (prije podjele na tokove) — trajno preusmjerenje
    return redirect(url_for("imam_pracenje"), code=301)


# ---------------------------------------------------------------- O PODACIMA

@app.template_filter("broj")
def broj_filter(x, decimale=2):
    """Broj u našem formatu za šablone: 6818.75 -> '6.818,75', 0.8 -> '0,80'."""
    tekst = f"{x:,.{decimale}f}"  # '6,818.75'
    return tekst.replace(",", " ").replace(".", ",").replace(" ", ".")


@app.get("/o-podacima")
def o_podacima():
    """Izvori, formule, pretpostavke i ograničenja. Ništa nije upisano ručno: vrijednosti su
    iz config.py, a primjeri se računaju istim funkcijama koje koristi aplikacija."""
    # Primjer iz prezentacije (Podgorica 2025, 5 kWp): ULAZI za provjeru formula
    primjer = {"proizvodnja": 6818.75, "potrosnja": 6000, "cijena_kwh": 0.10, "cijena_sistema": 5000}
    finansije = finansijska_procjena(primjer["proizvodnja"], primjer["potrosnja"],
                                     primjer["cijena_kwh"], primjer["cijena_sistema"])
    primjer_e = {"snaga": 5, "zracenje": 800}
    primjer_e["kwh"] = ocekivana_satna_energija(primjer_e["snaga"], primjer_e["zracenje"], PR)
    primjer_d = {"ocekivano": 18.0, "izmjereno": 12.6}
    primjer_d["alarm"] = provjeri_alarm(primjer_d["ocekivano"], primjer_d["izmjereno"])

    return render_template(
        "o_podacima.html", stranica="o_podacima", tok=None,
        pr=PR, udio=UDIO_DIREKTNE_POTROSNJE, prag=PRAG_ALARMA, prag_visoko=PRAG_NEOBICNO_VISOKO,
        godina=GODINA_PROCJENE,
        interval=INTERVAL_OSVJEZAVANJA_MIN, parametri=SATNI_PARAMETRI, model=MODEL_ISTORIJA,
        url_prognoza=URL_PROGNOZA, url_istorija=URL_ISTORIJA, broj_gradova=len(LOKACIJE),
        nagibi=NAGIBI, orijentacije=ORIJENTACIJE, napomena_vrijeme=NAPOMENA_VRIJEME,
        primjer=primjer, finansije=finansije, primjer_e=primjer_e, primjer_d=primjer_d)


# ---------------------------------------------------------------- API RUTE (JSON)

@app.get("/api/lokacije")
def api_lokacije():
    return jsonify({
        "lokacije": [{"naziv": naziv, "lat": k["lat"], "lon": k["lon"]}
                     for naziv, k in LOKACIJE.items()],
        "nagibi": NAGIBI,
        "orijentacije": list(ORIJENTACIJE),
        "napomena": "Koordinate gradova su približne (centar grada).",
    })


@app.get("/api/status")
def api_status():
    lokacija = provjeri_lokaciju(request.args.get("lokacija"))
    # Status na Početnoj: i ovdje osvježi prognozu (osnovni položaj 30°/jug) ako je starija od intervala
    obezbijedi_prognozu(lokacija, REZERVNI_TILT, REZERVNI_AZIMUTH)
    posljednje = procitaj_posljednje_preuzimanje(lokacija, izvor=IZVOR_PROGNOZA, putanja=baza())
    uspjesno = procitaj_posljednje_preuzimanje(lokacija, izvor=IZVOR_PROGNOZA,
                                               samo_uspjesna=True, putanja=baza())
    if posljednje is None:
        return jsonify({"lokacija": lokacija, "status": "NEMA_PODATAKA",
                        "poruka": "Za ovu lokaciju podaci još nisu preuzimani."})

    odgovor = {
        "lokacija": lokacija,
        "izvor": posljednje["izvor"],
        "preuzeto_utc": posljednje["preuzeto_utc"],
        "status": "OK" if posljednje["uspjesno"] else "GRESKA",
        "broj_zapisa": posljednje["broj_zapisa"],
        "poruka_greske": posljednje["poruka_greske"],
        "posljednje_uspjesno_utc": uspjesno["preuzeto_utc"] if uspjesno else None,
    }
    if posljednje["uspjesno"]:
        # Uspjelo, ali možda davno (npr. osvjezavanje.py ne radi) -> upozorenje o starosti
        odgovor["upozorenje"] = upozorenje_o_starosti(lokacija, posljednje["preuzeto_utc"])
    else:
        odgovor["upozorenje"] = ("Posljednje preuzimanje nije uspjelo. "
                                 + (f"Posljednji ispravni podaci su od {citljivo_vrijeme(uspjesno['preuzeto_utc'])}."
                                    if uspjesno else "Ispravnih podataka još nema."))
    return jsonify(odgovor)


@app.get("/api/prognoza")
def api_prognoza():
    lokacija = provjeri_lokaciju(request.args.get("lokacija"))
    snaga = procitaj_broj(request.args.get("snaga"), "Snaga sistema (kWp)", 0.1, 100)
    tilt = provjeri_nagib(request.args.get("tilt", 30))
    azimuth = provjeri_orijentaciju(request.args.get("orijentacija", "jug"))

    tilt, azimuth, napomena = obezbijedi_prognozu(lokacija, tilt, azimuth)

    danas = danas_zimsko()
    satni = procitaj_satne_podatke(lokacija, danas.isoformat(),
                                   (danas + timedelta(days=6)).isoformat(),
                                   "prognoza", tilt, azimuth, putanja=baza())
    if not satni:
        return greska("Za ovu lokaciju još nema sačuvane prognoze, a preuzimanje trenutno "
                      "nije uspjelo. Pokušajte ponovo za nekoliko minuta.", 503)

    lista = proizvodnja_po_satima(satni, snaga, PR)
    izvor = opis_izvora(satni)

    return jsonify({
        "lokacija": lokacija, "snaga_kwp": snaga, "tilt": tilt,
        "orijentacija": naziv_orijentacije(azimuth), "azimuth": azimuth,
        "meteoroloski": izvor,
        "napomena_vrijeme": NAPOMENA_VRIJEME,
        "napomena": napomena,
        "upozorenje": upozorenje_o_starosti(lokacija, izvor["preuzeto_utc"]),
        "sati": [{
            "vrijeme": red["vrijeme"],
            "meteoroloski": {
                "zracenje_nagnuto_wm2": red["zracenje_nagnuto"],
                "zracenje_horizontalno_wm2": red["zracenje_horizontalno"],
                "temperatura_c": red["temperatura"],
                "oblacnost_posto": red["oblacnost"],
                "vjetar_kmh": red["vjetar"],
            },
            "procjena": {"ocekivano_kwh": round(sat["kwh"], 3)},
        } for red, sat in zip(satni, lista)],
        "dnevno": {
            "oznaka": "procjena",
            "dani": [{"datum": d, "ocekivano_kwh": round(kwh, 2)}
                     for d, kwh in agregiraj(lista, "dan").items()],
        },
    })


@app.post("/api/procjena")
def api_procjena():
    podaci = request.get_json(silent=True)
    if not isinstance(podaci, dict):
        return greska("Zahtjev mora biti JSON objekat.", 400)

    lokacija = provjeri_lokaciju(podaci.get("lokacija"))
    snaga = procitaj_broj(podaci.get("snaga_kwp"), "Snaga sistema (kWp)", 0.1, 100)
    tilt = provjeri_nagib(podaci.get("tilt", 30))
    azimuth = provjeri_orijentaciju(podaci.get("orijentacija", "jug"))
    potrosnja = procitaj_broj(podaci.get("godisnja_potrosnja_kwh"), "Godišnja potrošnja (kWh)", 1, 100000)
    cijena_kwh = procitaj_broj(podaci.get("cijena_kwh"), "Cijena struje (€/kWh)", 0.01, 2)
    cijena_sistema = procitaj_broj(podaci.get("cijena_sistema"), "Cijena sistema (€)", 100, 1000000)

    pocetak, kraj = f"{GODINA_PROCJENE}-01-01", f"{GODINA_PROCJENE}-12-31"
    napomena = None

    # Istorijski podaci za izabrani položaj; ako ih nema i API ne radi -> 30°/jug
    rezultat = istorija(lokacija, pocetak, kraj, tilt, azimuth)
    if not rezultat["uspjesno"] and (tilt, azimuth) != (REZERVNI_TILT, REZERVNI_AZIMUTH):
        napomena = (f"Podatke za nagib {tilt}° i orijentaciju {naziv_orijentacije(azimuth)} "
                    f"trenutno nije moguće preuzeti. Procjena je urađena za nagib 30° i jug.")
        tilt, azimuth = REZERVNI_TILT, REZERVNI_AZIMUTH
        rezultat = istorija(lokacija, pocetak, kraj, tilt, azimuth)

    satni = procitaj_satne_podatke(lokacija, pocetak, kraj, "istorijski", tilt, azimuth,
                                   putanja=baza())
    if not satni:
        return greska("Istorijski meteorološki podaci trenutno nisu dostupni. "
                      "Pokušajte ponovo za nekoliko minuta.", 503)

    lista = proizvodnja_po_satima(satni, snaga, PR)
    godisnje = sum(sat["kwh"] for sat in lista)
    mjesecno = agregiraj(lista, "mjesec")
    finansije = finansijska_procjena(godisnje, potrosnja, cijena_kwh, cijena_sistema)

    return jsonify({
        "ulazi": {"lokacija": lokacija, "snaga_kwp": snaga, "tilt": tilt,
                  "orijentacija": naziv_orijentacije(azimuth),
                  "godisnja_potrosnja_kwh": potrosnja, "cijena_kwh": cijena_kwh,
                  "cijena_sistema": cijena_sistema},
        "meteoroloski": {**opis_izvora(satni), "broj_sati": len(satni),
                         "sati_bez_zracenja": broj_upozorenja(lista)},
        "napomena_vrijeme": NAPOMENA_VRIJEME,
        "napomena": napomena,
        "procjena": {
            "oznaka": "procjena",
            "godisnja_proizvodnja_kwh": round(godisnje, 2),
            "mjesecna_proizvodnja": [{"mjesec": m, "kwh": round(kwh, 2)}
                                     for m, kwh in mjesecno.items()],
            "prosjek_po_satu_kwh": [round(v, 3) for v in prosjek_po_satu(lista).values()],
            "odnos_proizvodnje_i_potrosnje_posto": finansije["odnos_proizvodnje_i_potrosnje_%"],
            "godisnja_usteda_eur": finansije["godisnja_usteda_eur"],
            "period_povrata_god": finansije["period_povrata_god"],
            "preporuka": preporuka(finansije["odnos_proizvodnje_i_potrosnje_%"]),
            "pretpostavke": {"pr": PR, "udio_direktne_potrosnje": UDIO_DIREKTNE_POTROSNJE,
                             "godina_podataka": GODINA_PROCJENE},
        },
    })


@app.get("/api/poredjenje")
def api_poredjenje():
    """Poređenje položaja panela: godišnja proizvodnja za GODINA_PROCJENE.

    9 kombinacija: svih 5 nagiba za izabranu orijentaciju + svih 5 orijentacija za izabrani
    nagib (izabrani položaj je u obje grupe, pa se računa jednom). Položaji kojih nema u bazi
    preuzimaju se JEDNOM (prvi put može potrajati); sljedeći put se čitaju iz baze.
    Formula je ista kao u /api/procjena.
    """
    lokacija = provjeri_lokaciju(request.args.get("lokacija"))
    snaga = procitaj_broj(request.args.get("snaga"), "Snaga sistema (kWp)", 0.1, 100)
    tilt = provjeri_nagib(request.args.get("tilt", 30))
    azimuth = provjeri_orijentaciju(request.args.get("orijentacija", "jug"))
    pocetak, kraj = f"{GODINA_PROCJENE}-01-01", f"{GODINA_PROCJENE}-12-31"

    kombinacije = [(n, azimuth) for n in NAGIBI]
    kombinacije += [(tilt, a) for a in ORIJENTACIJE.values() if (tilt, a) not in kombinacije]

    api_radi = True
    polozaji, izvor = [], None
    for t, a in kombinacije:
        if api_radi:
            rezultat = istorija(lokacija, pocetak, kraj, t, a)
            # Poslije mrežne greške ne pokušavamo dalje: svaki pokušaj bi čekao isti timeout.
            # Ostali položaji se čitaju samo iz baze.
            if rezultat.get("mrezna_greska"):
                api_radi = False
        satni = procitaj_satne_podatke(lokacija, pocetak, kraj, "istorijski", t, a, putanja=baza())
        godisnje = None
        if satni:
            godisnje = round(sum(sat["kwh"] for sat in proizvodnja_po_satima(satni, snaga, PR)), 2)
            if izvor is None or (t, a) == (tilt, azimuth):
                izvor = opis_izvora(satni)
        polozaji.append({"tilt": t, "azimuth": a, "orijentacija": naziv_orijentacije(a),
                         "izabrano": (t, a) == (tilt, azimuth), "broj_sati": len(satni),
                         "godisnja_proizvodnja_kwh": godisnje})

    dostupni = [p for p in polozaji if p["godisnja_proizvodnja_kwh"] is not None]
    if not dostupni:
        return greska("Istorijski meteorološki podaci trenutno nisu dostupni. "
                      "Pokušajte ponovo za nekoliko minuta.", 503)

    najbolji = max(dostupni, key=lambda p: p["godisnja_proizvodnja_kwh"])
    izabrani = next((p for p in dostupni if p["izabrano"]), None)
    for p in polozaji:
        p["najbolje"] = p is najbolji
        # Koliko % više/manje od izabranog položaja (procjena)
        p["u_odnosu_na_izabrano_posto"] = (
            round((p["godisnja_proizvodnja_kwh"] - izabrani["godisnja_proizvodnja_kwh"])
                  / izabrani["godisnja_proizvodnja_kwh"] * 100, 1)
            if izabrani and izabrani["godisnja_proizvodnja_kwh"] and p["godisnja_proizvodnja_kwh"] is not None
            else None)

    nedostaje = len(polozaji) - len(dostupni)
    return jsonify({
        "lokacija": lokacija, "snaga_kwp": snaga, "tilt": tilt,
        "orijentacija": naziv_orijentacije(azimuth), "godina_podataka": GODINA_PROCJENE,
        "meteoroloski": izvor,
        "napomena": (f"Za {nedostaje} od {len(polozaji)} položaja podaci trenutno nisu dostupni."
                     if nedostaje else None),
        "procjena": {
            "oznaka": "procjena",
            "nagibi": [p for p in polozaji if p["azimuth"] == azimuth],
            "orijentacije": [p for p in polozaji if p["tilt"] == tilt],
            "najbolje": najbolji,
        },
    })


@app.post("/api/pracenje")
def api_pracenje():
    podaci = request.get_json(silent=True)
    if not isinstance(podaci, dict):
        return greska("Zahtjev mora biti JSON objekat.", 400)

    lokacija = provjeri_lokaciju(podaci.get("lokacija"))
    snaga = procitaj_broj(podaci.get("snaga_kwp"), "Snaga sistema (kWp)", 0.1, 100)
    tilt = provjeri_nagib(podaci.get("tilt", 30))
    azimuth = provjeri_orijentaciju(podaci.get("orijentacija", "jug"))
    datum = provjeri_datum(podaci.get("datum"))
    sistem_tilt, sistem_azimuth = tilt, azimuth  # položaj korisnikovog sistema (za čuvanje)

    ima_izmjereno = podaci.get("izmjereno_kwh") not in (None, "")
    ima_simulaciju = podaci.get("simuliraj_gubitak") not in (None, "")
    if ima_izmjereno == ima_simulaciju:
        return greska("Unesite ili izmjerenu proizvodnju (izmjereno_kwh) "
                      "ili procenat simuliranog gubitka (simuliraj_gubitak), ne oba.", 400)
    if ima_izmjereno and datum > danas_zimsko().isoformat():
        return greska("Izmjerena proizvodnja se ne može unijeti za budući dan.", 400)

    # Očekivana proizvodnja za taj dan: prvo prognoza, pa istorijski podaci
    napomena = None
    satni = procitaj_satne_podatke(lokacija, datum, datum, "prognoza", tilt, azimuth, putanja=baza())
    if not satni:
        satni = procitaj_satne_podatke(lokacija, datum, datum, "istorijski", tilt, azimuth,
                                       putanja=baza())
    danas = danas_zimsko()
    if not satni and danas.isoformat() <= datum <= (danas + timedelta(days=6)).isoformat():
        tilt, azimuth, napomena = obezbijedi_prognozu(lokacija, tilt, azimuth)
        satni = procitaj_satne_podatke(lokacija, datum, datum, "prognoza", tilt, azimuth,
                                       putanja=baza())
    if not satni:
        return greska("Za izabrani datum nema meteoroloških podataka u bazi. Izaberite "
                      "datum iz perioda za koji postoje podaci (npr. narednih 7 dana).", 404)

    ocekivano = sum(sat["kwh"] for sat in proizvodnja_po_satima(satni, snaga, PR))

    if ima_simulaciju:
        gubitak = procitaj_broj(podaci.get("simuliraj_gubitak"), "Simulirani gubitak (%)", 0, 100)
        izmjereno = simuliraj_izmjereno(ocekivano, gubitak)
    else:
        kwh = procitaj_broj(podaci.get("izmjereno_kwh"), "Izmjerena proizvodnja (kWh)", 0, snaga * 24)
        izmjereno = {"kwh": kwh, "vrsta": "uneseno",
                     "napomena": "Vrijednost koju je unio korisnik."}

    alarm = provjeri_alarm(round(ocekivano, 2), round(izmjereno["kwh"], 2))
    izvor = opis_izvora(satni)
    upozorenja = []
    if len(satni) < 24:
        upozorenja.append(f"Za ovaj dan postoji samo {len(satni)} od 24 sata podataka, "
                          f"pa je očekivana proizvodnja nepotpuna.")
    # Za današnji i budući dan prognoza treba da je svježa (kao na Analizi i Početnoj)
    if izvor["izvor"] == IZVOR_PROGNOZA and datum >= danas.isoformat():
        starost = upozorenje_o_starosti(lokacija, izvor["preuzeto_utc"])
        if starost:
            upozorenja.append(starost)

    # Čuvanje za statistiku (B3). Ne čuvamo kad bi statistika bila pogrešna:
    # očekivanje za drugi položaj (30°/jug) ili budući dan (simulacija iz prognoze).
    if (tilt, azimuth) != (sistem_tilt, sistem_azimuth):
        sacuvano = {"sacuvano": False, "razlog": "Mjerenje nije sačuvano u statistiku jer očekivana "
                    "proizvodnja nije izračunata za položaj vašeg sistema."}
    elif datum > danas.isoformat():
        sacuvano = {"sacuvano": False, "razlog": "Simulacije za buduće dane se ne čuvaju u statistiku."}
    else:
        sacuvaj_mjerenje(lokacija, snaga, tilt, azimuth, datum, round(izmjereno["kwh"], 2),
                         izmjereno["vrsta"], round(ocekivano, 2),
                         datetime.now(timezone.utc).isoformat(), putanja=baza())
        sacuvano = {"sacuvano": True, "razlog": None}

    return jsonify({
        "lokacija": lokacija, "datum": datum, "snaga_kwp": snaga, "tilt": tilt,
        "orijentacija": naziv_orijentacije(azimuth),
        "meteoroloski": izvor,
        "napomena_vrijeme": NAPOMENA_VRIJEME,
        "napomena": napomena,
        "upozorenje": " ".join(upozorenja) or None,
        "ocekivano": {"oznaka": "procjena", "kwh": round(ocekivano, 2)},
        "izmjereno": {"oznaka": izmjereno["vrsta"], "kwh": round(izmjereno["kwh"], 2),
                      "napomena": izmjereno["napomena"]},
        "alarm": alarm,
        "statistika": sacuvano,
    })


@app.get("/api/mjerenja")
def api_mjerenja():
    """Sačuvana mjerenja jednog sistema za posljednjih 7 ili 30 dana (do danas).

    D i alarm se računaju SADA (obrada/alarm.py), ne čitaju se iz baze.
    """
    lokacija = provjeri_lokaciju(request.args.get("lokacija"))
    snaga = procitaj_broj(request.args.get("snaga"), "Snaga sistema (kWp)", 0.1, 100)
    tilt = provjeri_nagib(request.args.get("tilt", 30))
    azimuth = provjeri_orijentaciju(request.args.get("orijentacija", "jug"))
    dana = request.args.get("dana", "7")
    if dana not in ("7", "30"):
        return greska("Period može biti 7 ili 30 dana.", 400)
    dana = int(dana)

    danas = danas_zimsko()
    od = (danas - timedelta(days=dana - 1)).isoformat()
    redovi = procitaj_mjerenja(lokacija, snaga, tilt, azimuth, od, danas.isoformat(), putanja=baza())

    mjerenja = []
    for red in redovi:
        alarm = provjeri_alarm(red["ocekivano_kwh"], red["izmjereno_kwh"])
        mjerenja.append({
            "datum": red["datum"],
            "ocekivano": {"oznaka": "procjena", "kwh": red["ocekivano_kwh"]},
            "izmjereno": {"oznaka": red["vrsta"], "kwh": red["izmjereno_kwh"]},
            "D": alarm["D"], "status": alarm["status"], "provjeri_unos": alarm["provjeri_unos"],
        })

    return jsonify({
        "lokacija": lokacija, "snaga_kwp": snaga, "tilt": tilt,
        "orijentacija": naziv_orijentacije(azimuth),
        "period": {"od": od, "do": danas.isoformat(), "dana": dana},
        "prag": PRAG_ALARMA,
        "napomena_vrijeme": NAPOMENA_VRIJEME,
        "mjerenja": mjerenja,
        "ukupno": {
            "dana_sa_unosom": len(mjerenja),
            "alarma": sum(1 for m in mjerenja if m["status"] == "ALARM"),
            "dana_bez_alarma": sum(1 for m in mjerenja if m["status"] == "OK"),
            "simuliranih": sum(1 for m in mjerenja if m["izmjereno"]["oznaka"] == "simulirano"),
        },
    })


@app.post("/api/mjerenja/obrisi-simulirana")
def api_obrisi_simulirana():
    """Briše simulirane (demo) unose jednog sistema. Stvarni unosi ostaju."""
    podaci = request.get_json(silent=True)
    if not isinstance(podaci, dict):
        return greska("Zahtjev mora biti JSON objekat.", 400)
    lokacija = provjeri_lokaciju(podaci.get("lokacija"))
    snaga = procitaj_broj(podaci.get("snaga_kwp"), "Snaga sistema (kWp)", 0.1, 100)
    tilt = provjeri_nagib(podaci.get("tilt", 30))
    azimuth = provjeri_orijentaciju(podaci.get("orijentacija", "jug"))
    obrisano = obrisi_simulirana_mjerenja(lokacija, snaga, tilt, azimuth, putanja=baza())
    return jsonify({"obrisano": obrisano, "vrsta": "simulirano"})


def pripremi_hosting():
    """Pokretanje na hostingu (Render): baza nije u gitu.

    Ako je postavljen IZVOR_BAZE_URL: preuzme gotovu bazu koju puni kolektor na GitHub Actions
    (Open-Meteo se sa hostinga ne zove). Inače preuzme ERA5 za Podgoricu, 30°/jug.
    Ako ne uspije, aplikacija se ipak pokreće i korisnik vidi poruku o grešci (bez izmišljenih brojeva).
    """
    if samo_citanje():
        sinhronizuj_bazu(odmah=True)
        return
    rezultat = obezbijedi_istoriju("Podgorica", f"{GODINA_PROCJENE}-01-01", f"{GODINA_PROCJENE}-12-31",
                                   REZERVNI_TILT, REZERVNI_AZIMUTH, putanja_baze=baza())
    if rezultat["uspjesno"]:
        print("Istorijski podaci za Podgoricu su spremni.", flush=True)
    else:
        print(f"Istorijski podaci nisu preuzeti: {rezultat['poruka_greske']}", flush=True)


if __name__ == "__main__":
    kreiraj_bazu()
    port = os.environ.get("PORT")
    if port:
        # Hosting (Render postavlja PORT): javna adresa, BEZ debug režima
        pripremi_hosting()
        app.run(host="0.0.0.0", port=int(port), debug=False)
    else:
        app.run(debug=True)  # lokalno: debug, sluša samo na 127.0.0.1
