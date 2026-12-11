# Testovi HTML stranica: učitavaju se, imaju labele na poljima i ne sadrže upisane brojeve
# iz prototipa (svi meteorološki i izračunati brojevi stižu sa /api ruta).

import re

import pytest

import app as aplikacija


@pytest.fixture
def klijent():
    return aplikacija.app.test_client()


@pytest.mark.parametrize("putanja, tekst", [
    ("/", "Planiram ugradnju"),
    ("/planiram/unos", "Izračunaj procjenu"),
    ("/planiram/rezultati", "Uporedi položaje"),
    ("/imam/sistem", "Sačuvaj i prati sistem"),
    ("/imam/pracenje", "Simuliraj gubitak"),
    ("/imam/statistika", "Posljednjih 30 dana"),
])
def test_stranica_se_ucitava(klijent, putanja, tekst):
    odgovor = klijent.get(putanja)
    assert odgovor.status_code == 200
    html = odgovor.get_data(as_text=True)
    assert tekst in html
    assert "stil.css" in html and "app.js" in html
    assert "cdn.tailwindcss.com" not in html  # Tailwind je zamijenjen običnim CSS-om


@pytest.mark.parametrize("putanja", ["/planiram/unos", "/imam/sistem", "/imam/pracenje"])
def test_svako_polje_ima_labelu(klijent, putanja):
    html = klijent.get(putanja).get_data(as_text=True)
    id_polja = re.findall(r'<(?:input|select)[^>]*\bid="([^"]+)"', html)
    assert id_polja
    for id_ in id_polja:
        assert f'for="{id_}"' in html, f"polje '{id_}' nema labelu"


@pytest.mark.parametrize("putanja", ["/", "/planiram/unos", "/planiram/rezultati",
                                     "/imam/sistem", "/imam/pracenje", "/imam/statistika"])
def test_nema_upisanih_brojeva_iz_prototipa(klijent, putanja):
    html = klijent.get(putanja).get_data(as_text=True)
    for broj in ["6.818,75", "113,65", "477,31", "10,48", "18,69", "17,75", "13,08", "10,9°C", "893,58", "2,65"]:
        assert broj not in html


def test_napomena_o_vremenu(klijent):
    assert "zimskom vremenu (UTC+1)" in klijent.get("/").get_data(as_text=True)


# ---------------------------------------------------------------- Početna i dizajn sistem

def test_pocetna_vodi_u_oba_toka(klijent):
    html = klijent.get("/").get_data(as_text=True)
    assert 'href="/planiram/unos"' in html and 'data-rezim="planiram"' in html
    assert 'href="/imam/sistem"' in html and 'data-rezim="imam"' in html
    assert "Promijeni režim" in html
    assert 'class="soli' in html  # maskota Soli


def test_fontovi_lokalno_bez_google_servera(klijent):
    html = klijent.get("/").get_data(as_text=True)
    assert "fonts.googleapis.com" not in html and "fonts.gstatic.com" not in html
    css = klijent.get("/static/css/stil.css").get_data(as_text=True)
    for debljina in (400, 600, 800):
        for podskup in ("latin", "latin-ext"):  # latin-ext sadrži č, ć, š, ž, đ
            fajl = f"inter-{debljina}-{podskup}.woff2"
            assert fajl in css
            assert klijent.get(f"/static/fonts/{fajl}").status_code == 200
    licenca = klijent.get("/static/fonts/OFL.txt")
    assert licenca.status_code == 200 and b"SIL Open Font License" in licenca.data


def test_css_boje_samo_u_root():
    # Dizajn sistem: boje su definisane samo u :root, ostatak fajla koristi var(--...)
    with open("static/css/stil.css", encoding="utf-8") as f:
        css = f.read()
    pocetak = css.index(":root {")
    kraj = css.index("\n}", pocetak)
    van_root = css[:pocetak] + css[kraj:]
    assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|rgba?\(", van_root)


# ---------------------------------------------------------------- Tok A: "Planiram ugradnju"

def test_stara_adresa_analiza_preusmjerava(klijent):
    odgovor = klijent.get("/analiza")
    assert odgovor.status_code == 301
    assert odgovor.headers["Location"].endswith("/planiram/unos")


def test_unos_ima_tri_koraka_i_salje_na_rezultate(klijent):
    html = klijent.get("/planiram/unos").get_data(as_text=True)
    assert html.count('<fieldset class="korak"') == 3
    assert 'action="/planiram/rezultati" method="get"' in html
    assert "planiram.js" in html


def test_unos_se_popuni_iz_adrese(klijent):
    # "Izmijeni unos" na rezultatima vraća korisnika na popunjenu formu
    html = klijent.get("/planiram/unos?lokacija=Bar&snaga_kwp=7,5&tilt=20&orijentacija=istok"
                       "&godisnja_potrosnja_kwh=4000&cijena_kwh=0,12&cijena_sistema=6000").get_data(as_text=True)
    assert 'value="7,5"' in html and 'value="4000"' in html and 'value="6000"' in html
    assert '<option value="Bar" selected' in html
    assert '<option value="20" selected' in html
    assert '<option value="istok" selected' in html


def test_unos_iz_adrese_je_bezbjedan(klijent):
    # Tekst iz adrese se ne smije izvršiti kao HTML (Jinja ga escape-uje)
    html = klijent.get('/planiram/unos?snaga_kwp="><script>alert(1)</script>').get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_rezultati_nemaju_upisanih_rezultata(klijent):
    # Kartice čekaju podatke sa API-ja (skeleton), a poređenje se pokreće tek na klik
    html = klijent.get("/planiram/rezultati").get_data(as_text=True)
    assert html.count('class="skeleton skeleton-srednje"') == 4
    assert 'id="dugmePoredjenje"' in html and "do 30 sekundi" in html


# ---------------------------------------------------------------- Tok B: "Već imam panele"

def test_stara_adresa_pracenje_preusmjerava(klijent):
    odgovor = klijent.get("/pracenje")
    assert odgovor.status_code == 301
    assert odgovor.headers["Location"].endswith("/imam/pracenje")


def test_sistem_salje_na_pracenje_i_upozorava_bez_pamcenja(klijent):
    html = klijent.get("/imam/sistem").get_data(as_text=True)
    assert 'action="/imam/pracenje" method="get"' in html
    assert 'id="bezPamcenja"' in html and "Praćenje i dalje radi" in html
    assert "imam.js" in html


def test_sistem_se_popuni_iz_adrese_bezbjedno(klijent):
    html = klijent.get("/imam/sistem?lokacija=Kotor&snaga_kwp=3,2&tilt=10&orijentacija=zapad").get_data(as_text=True)
    assert 'value="3,2"' in html
    assert '<option value="Kotor" selected' in html and '<option value="zapad" selected' in html
    html = klijent.get('/imam/sistem?snaga_kwp="><script>alert(1)</script>').get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html


def test_pracenje_alarm_nije_samo_boja(klijent):
    # Uz status u JS-u ide i tekst; na stranici: oznaka simulacije i prag alarma
    html = klijent.get("/imam/pracenje").get_data(as_text=True)
    assert "nije stvarno mjerenje" in html and "Alarm je iznad 20 %" in html


def test_statistika_ima_prazno_stanje(klijent):
    html = klijent.get("/imam/statistika").get_data(as_text=True)
    assert "Još nema unesenih mjerenja" in html
    assert 'aria-pressed="true"' in html


# ---------------------------------------------------------------- O podacima

def test_o_podacima_sadrzaj(klijent):
    html = klijent.get("/o-podacima").get_data(as_text=True)
    assert "Open-Meteo Forecast API" in html and "Historical Weather API (ERA5)" in html
    assert "zimskom vremenu (UTC+1)" in html
    assert "Mjerenja su zajednička za isti sistem" in html          # ograničenje (dogovor)
    assert "477,31 €" in html and "10,5 god" in html                # provjera iz prezentacije


def test_o_podacima_brojevi_nisu_upisani_rucno():
    # Brojevi dolaze iz config.py i naših funkcija, ne iz šablona
    with open("templates/o_podacima.html", encoding="utf-8") as f:
        sablon = f.read()
    for broj in ["477,31", "0,80", "0,70", "10,5", "113,65", "3,20", "6.818,75"]:
        assert broj not in sablon


def test_o_podacima_prati_config(klijent, monkeypatch):
    # Promjena PR-a i praga u konfiguraciji odmah se vidi na stranici
    monkeypatch.setattr(aplikacija, "PR", 0.75)
    monkeypatch.setattr(aplikacija, "PRAG_ALARMA", 25)
    html = klijent.get("/o-podacima").get_data(as_text=True)
    assert "PR = 0,75" in html and "E = 3,00 kWh" in html
    assert "D &gt; 25 %" in html


@pytest.mark.parametrize("putanja", ["/", "/planiram/unos", "/imam/statistika", "/o-podacima"])
def test_link_o_podacima_na_svakoj_stranici(klijent, putanja):
    assert 'href="/o-podacima"' in klijent.get(putanja).get_data(as_text=True)


def test_pracenje_ispisuje_datum_u_nasem_formatu(klijent):
    # Polje za datum prikazuje format preglednika; ispod je mjesto za "petak, 11.12.2026."
    html = klijent.get("/imam/pracenje").get_data(as_text=True)
    assert 'id="datumIspis"' in html


def test_podnozje_bez_fonta_licenca_na_o_podacima(klijent):
    assert "Font: Inter" not in klijent.get("/").get_data(as_text=True)
    assert "OFL" in klijent.get("/o-podacima").get_data(as_text=True)
