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
