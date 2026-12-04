# Testovi za obrada/finansije.py.
# Brojevi su testni ulazi iz prezentacije (nisu novi meteorološki podaci).

import pytest

from obrada.finansije import finansijska_procjena


def test_primjer_iz_prezentacije():
    # Podgorica 2025, 5 kWp: 6.818,75 kWh; potrošnja 6.000 kWh; 0,10 €/kWh; sistem 5.000 €
    rezultat = finansijska_procjena(6818.75, 6000, 0.10, 5000)
    assert rezultat["odnos_proizvodnje_i_potrosnje_%"] == 113.65
    assert rezultat["godisnja_usteda_eur"] == 477.31
    assert rezultat["period_povrata_god"] == 10.48
    assert rezultat["vrsta"] == "procjena"


def test_usteda_ne_prelazi_potrosnju():
    # Ogromna proizvodnja: ušteda je ograničena potrošnjom (1000 kWh × 0,10 €)
    rezultat = finansijska_procjena(100000, 1000, 0.10, 5000)
    assert rezultat["godisnja_usteda_eur"] == 100.0


def test_bez_proizvodnje_nema_povrata():
    rezultat = finansijska_procjena(0, 6000, 0.10, 5000)
    assert rezultat["godisnja_usteda_eur"] == 0
    assert rezultat["period_povrata_god"] is None


@pytest.mark.parametrize("ulazi", [
    (-1, 6000, 0.10, 5000),   # negativna proizvodnja
    (6818.75, 0, 0.10, 5000),  # potrošnja nula
    (6818.75, 6000, 0, 5000),  # cijena kWh nula
    (6818.75, 6000, 0.10, -5),  # negativna cijena sistema
])
def test_neispravni_ulazi(ulazi):
    with pytest.raises(ValueError):
        finansijska_procjena(*ulazi)


def test_preporuka():
    from obrada.finansije import preporuka
    assert preporuka(113.65) == "Visok energetski potencijal"
    assert preporuka(70) == "Dobar energetski potencijal"
    assert preporuka(40) == "Umjeren energetski potencijal"
    assert preporuka(39.9).startswith("Nizak")
