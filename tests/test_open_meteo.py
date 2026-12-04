# Testovi za kratke poruke o greškama pri preuzimanju (kolektor/open_meteo.py).
# Internet se ne koristi: greške pravimo ručno.

import requests

from kolektor.open_meteo import opis_greske


def test_nema_interneta():
    poruka = opis_greske(requests.ConnectionError("HTTPSConnectionPool(host=...) dugačka poruka"))
    assert poruka == "Nema veze sa Open-Meteo serverom (provjerite internet konekciju)."


def test_timeout_citanja():
    assert "timeout" in opis_greske(requests.ReadTimeout())


def test_veza_nije_uspostavljena_na_vrijeme():
    # ConnectTimeout je i ConnectionError i Timeout -> korisniku je problem veza
    assert "Nema veze" in opis_greske(requests.ConnectTimeout())


def test_http_greska_servera():
    odgovor = requests.Response()
    odgovor.status_code = 502
    assert opis_greske(requests.HTTPError(response=odgovor)) == \
        "Open-Meteo server je vratio grešku HTTP 502."


def test_nasa_poruka_ostaje_ista():
    assert opis_greske(ValueError("Open-Meteo je odbio zahtjev: x")) == "Open-Meteo je odbio zahtjev: x"
