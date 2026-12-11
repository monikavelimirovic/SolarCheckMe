# Testovi za obrada/alarm.py. Dnevni primjer je iz prezentacije (slajd 6).

import pytest

from obrada.alarm import odstupanje, provjeri_alarm, simuliraj_izmjereno


def test_prezentacija_5_posto_ok():
    # Očekivano 18,69 kWh, izmjereno 17,75 kWh -> ~5 %, OK
    rezultat = provjeri_alarm(18.69, 17.75)
    assert rezultat["D"] == pytest.approx(5.03, abs=0.01)
    assert rezultat["status"] == "OK"


def test_prezentacija_30_posto_alarm():
    # Očekivano 18,69 kWh, izmjereno 13,08 kWh -> ~30 %, ALARM
    rezultat = provjeri_alarm(18.69, 13.08)
    assert rezultat["D"] == pytest.approx(30.02, abs=0.01)
    assert rezultat["status"] == "ALARM"
    assert rezultat["poruka"].startswith("ALARM: proizvodnja je 30 % manja")


def test_tacno_20_posto_nije_alarm():
    # Uslov je D > 20, pa tačno 20 % NIJE alarm.
    # Bez zaokruživanja računar daje (18.69 - 14.952) / 18.69 * 100 = 20.000000000000007 -> lažni alarm.
    assert (18.69 - 14.952) / 18.69 * 100 > 20  # dokaz da problem postoji
    assert odstupanje(18.69, 14.952) == 20.0
    assert provjeri_alarm(18.69, 14.952)["status"] == "OK"
    assert provjeri_alarm(100, 80)["status"] == "OK"


def test_malo_preko_20_posto_je_alarm():
    assert provjeri_alarm(100, 79.9)["status"] == "ALARM"


def test_ocekivano_nula():
    assert odstupanje(0, 0) is None
    assert provjeri_alarm(0, 1.5)["status"] == "NEMA_PROIZVODNJE"


def test_vise_od_ocekivanog_je_ok():
    rezultat = provjeri_alarm(10, 11)
    assert rezultat["D"] == -10.0 and rezultat["status"] == "OK"


def test_mnogo_vise_od_ocekivanog_je_ok_uz_upozorenje():
    # Primjer iz aplikacije: očekivano 1,22 kWh (100 % oblačno), uneseno 7 kWh -> D = -473,77 %
    rezultat = provjeri_alarm(1.22, 7.0)
    assert rezultat["status"] == "OK"            # pravilo alarma (D > 20 %) se ne mijenja
    assert rezultat["provjeri_unos"] is True
    assert "Provjerite" in rezultat["poruka"]


def test_granica_upozorenja_50_posto():
    assert provjeri_alarm(10.0, 15.0)["provjeri_unos"] is False   # D = -50 %: još bez upozorenja
    assert provjeri_alarm(10.0, 15.1)["provjeri_unos"] is True    # D = -51 %
    assert provjeri_alarm(10.0, 5.0)["provjeri_unos"] is False    # alarm, ne upozorenje
    assert provjeri_alarm(0.0, 5.0)["provjeri_unos"] is False     # bez očekivane proizvodnje


def test_negativne_vrijednosti_nisu_dozvoljene():
    with pytest.raises(ValueError):
        odstupanje(10, -1)


def test_simulator_nosi_oznaku_simulirano():
    sim = simuliraj_izmjereno(18.69, 30)
    assert sim["vrsta"] == "simulirano"
    assert sim["kwh"] == pytest.approx(13.083)
    assert provjeri_alarm(18.69, sim["kwh"])["status"] == "ALARM"


def test_simulator_neispravan_gubitak():
    with pytest.raises(ValueError):
        simuliraj_izmjereno(18.69, 120)
