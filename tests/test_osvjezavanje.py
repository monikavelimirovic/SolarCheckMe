# Testovi za osvjezavanje.py. Pravi API se ne poziva: funkciju prikupi()
# zamjenjujemo lažnom (monkeypatch), a time.sleep ne čeka stvarno.

import osvjezavanje

OK = {"uspjesno": True, "broj_zapisa": 168, "poruka_greske": None, "mrezna_greska": False}
MREZA = {"uspjesno": False, "broj_zapisa": 0, "poruka_greske": "nema interneta", "mrezna_greska": True}
LOS_ODGOVOR = {"uspjesno": False, "broj_zapisa": 0, "poruka_greske": "nema hourly", "mrezna_greska": False}


def pripremi(monkeypatch, odgovori):
    """Lažni prikupi() vraća redom zadate odgovore i pamti pozive."""
    pozivi = []

    def lazni_prikupi(lokacija):
        pozivi.append(lokacija)
        return odgovori.pop(0)

    monkeypatch.setattr(osvjezavanje, "prikupi", lazni_prikupi)
    monkeypatch.setattr(osvjezavanje.time, "sleep", lambda sekunde: None)
    return pozivi


def test_greska_mreze_pa_uspjeh_pri_drugom_pokusaju(monkeypatch):
    pozivi = pripremi(monkeypatch, [MREZA, OK])
    assert osvjezavanje.osvjezi_lokaciju("Bar")["uspjesno"] is True
    assert pozivi == ["Bar", "Bar"]


def test_samo_jedan_ponovni_pokusaj(monkeypatch):
    pozivi = pripremi(monkeypatch, [MREZA, MREZA])
    assert osvjezavanje.osvjezi_lokaciju("Bar")["uspjesno"] is False
    assert len(pozivi) == 2  # ne pokušava treći put


def test_bez_ponovnog_pokusaja_za_los_odgovor(monkeypatch):
    pozivi = pripremi(monkeypatch, [LOS_ODGOVOR])
    assert osvjezavanje.osvjezi_lokaciju("Bar")["uspjesno"] is False
    assert len(pozivi) == 1


def test_jedna_lokacija_padne_ostale_nastave(monkeypatch):
    monkeypatch.setattr(osvjezavanje, "LOKACIJE", {"Podgorica": {}, "Bar": {}, "Kotor": {}})

    def lazni_prikupi(lokacija):
        if lokacija == "Bar":
            raise RuntimeError("baza je zaključana")
        return OK

    monkeypatch.setattr(osvjezavanje, "prikupi", lazni_prikupi)
    assert osvjezavanje.jedan_krug() == 2  # Podgorica i Kotor uspjeli uprkos padu Bara
