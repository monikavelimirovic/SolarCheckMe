# Testovi za obrada/proizvodnja.py. Brojevi su ručno izračunati TESTNI primjeri.

import pytest

from obrada.proizvodnja import (ocekivana_satna_energija, proizvodnja_po_satima,
                                broj_upozorenja, agregiraj, prosjek_po_satu)


def test_rucni_primjer_5kwp_800wm2():
    # 5 × (800 / 1000) × 0,80 × 1 = 3,2 kWh
    assert ocekivana_satna_energija(5, 800) == pytest.approx(3.2)


def test_puno_sunce_1000wm2():
    # 5 × 1 × 0,80 = 4 kWh
    assert ocekivana_satna_energija(5, 1000, pr=0.80) == pytest.approx(4.0)


def test_noc_nema_proizvodnje():
    assert ocekivana_satna_energija(5, 0) == 0


def test_none_i_negativno_zracenje_daju_nulu():
    assert ocekivana_satna_energija(5, None) == 0
    assert ocekivana_satna_energija(5, -3) == 0


def test_neispravna_snaga_i_pr():
    with pytest.raises(ValueError):
        ocekivana_satna_energija(0, 800)
    with pytest.raises(ValueError):
        ocekivana_satna_energija(5, 800, pr=1.5)


def test_proizvodnja_po_satima_broji_upozorenja():
    satni = [
        {"vrijeme": "2025-06-01T11:00", "zracenje_nagnuto": 500.0},
        {"vrijeme": "2025-06-01T12:00", "zracenje_nagnuto": None},
        {"vrijeme": "2025-06-01T13:00", "zracenje_nagnuto": -1.0},
    ]
    lista = proizvodnja_po_satima(satni, 5)
    assert lista[0]["kwh"] == pytest.approx(2.0)  # 5 × 0,5 × 0,8
    assert lista[1]["kwh"] == 0 and lista[2]["kwh"] == 0
    assert broj_upozorenja(lista) == 2


LISTA = [
    {"vrijeme": "2025-06-01T12:00", "kwh": 2.0},
    {"vrijeme": "2025-06-01T13:00", "kwh": 1.0},
    {"vrijeme": "2025-06-02T12:00", "kwh": 4.0},
    {"vrijeme": "2025-07-01T12:00", "kwh": 3.0},
]


def test_agregiraj_po_danu_mjesecu_godini():
    assert agregiraj(LISTA, "dan") == {"2025-06-01": 3.0, "2025-06-02": 4.0, "2025-07-01": 3.0}
    assert agregiraj(LISTA, "mjesec") == {"2025-06": 7.0, "2025-07": 3.0}
    assert agregiraj(LISTA, "godina") == {"2025": 10.0}


def test_agregiraj_nepoznat_period():
    with pytest.raises(ValueError):
        agregiraj(LISTA, "sedmica")


def test_prosjek_po_satu():
    prosjek = prosjek_po_satu(LISTA)
    assert prosjek[12] == pytest.approx(3.0)  # (2 + 4 + 3) / 3
    assert prosjek[13] == pytest.approx(1.0)
    assert prosjek[0] == 0.0  # nema podataka za ponoć
