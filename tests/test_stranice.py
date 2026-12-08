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
    ("/analiza", "Izračunaj procjenu"),
    ("/pracenje", "Simuliraj gubitak"),
])
def test_stranica_se_ucitava(klijent, putanja, tekst):
    odgovor = klijent.get(putanja)
    assert odgovor.status_code == 200
    html = odgovor.get_data(as_text=True)
    assert tekst in html
    assert "stil.css" in html and "app.js" in html
    assert "cdn.tailwindcss.com" not in html  # Tailwind je zamijenjen običnim CSS-om


@pytest.mark.parametrize("putanja", ["/analiza", "/pracenje"])
def test_svako_polje_ima_labelu(klijent, putanja):
    html = klijent.get(putanja).get_data(as_text=True)
    id_polja = re.findall(r'<(?:input|select)[^>]*\bid="([^"]+)"', html)
    assert id_polja
    for id_ in id_polja:
        assert f'for="{id_}"' in html, f"polje '{id_}' nema labelu"


@pytest.mark.parametrize("putanja", ["/", "/analiza", "/pracenje"])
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
