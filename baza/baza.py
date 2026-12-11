# Rad sa SQLite bazom: kreiranje, upis i čitanje.
# Svi upiti koriste parametre (?) - vrijednosti se nikad ne lijepe u SQL tekst.
# Svaka funkcija prima "putanja" da bi testovi mogli koristiti privremenu bazu.

import os
import sqlite3
from datetime import datetime, timedelta

from config import ZIMSKI_POMAK_S

PUTANJA_BAZE = os.path.join("podaci", "solarcheck.db")
PUTANJA_SEME = os.path.join(os.path.dirname(__file__), "sema.sql")


def otvori_konekciju(putanja=PUTANJA_BAZE):
    """Otvara konekciju; redovi se mogu čitati po nazivu kolone (red['lokacija'])."""
    folder = os.path.dirname(putanja)
    if folder:
        os.makedirs(folder, exist_ok=True)
    kon = sqlite3.connect(putanja)
    kon.row_factory = sqlite3.Row
    kon.execute("PRAGMA foreign_keys = ON")  # SQLite ih inače ne provjerava
    return kon


def kreiraj_bazu(putanja=PUTANJA_BAZE):
    """Pravi tabele iz sema.sql (ako već ne postoje)."""
    with open(PUTANJA_SEME, encoding="utf-8") as fajl:
        sema = fajl.read()
    kon = otvori_konekciju(putanja)
    try:
        kon.executescript(sema)
    finally:
        kon.close()


def sacuvaj_preuzimanje(izvor, lokacija, lat, lon, tilt, azimuth, preuzeto_utc,
                        uspjesno, poruka_greske=None, broj_zapisa=0,
                        putanja_json=None, putanja=PUTANJA_BAZE):
    """Upisuje jedno preuzimanje (uspjelo ili ne) i vraća njegov id."""
    kon = otvori_konekciju(putanja)
    try:
        with kon:  # "with" automatski radi commit (ili rollback pri grešci)
            kursor = kon.execute(
                """INSERT INTO preuzimanja
                   (izvor, lokacija, lat, lon, tilt, azimuth, preuzeto_utc,
                    uspjesno, poruka_greske, broj_zapisa, putanja_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (izvor, lokacija, lat, lon, tilt, azimuth, preuzeto_utc,
                 1 if uspjesno else 0, poruka_greske, broj_zapisa, putanja_json),
            )
        return kursor.lastrowid
    finally:
        kon.close()


def u_zimsko_vrijeme(vrijeme, utc_offset_seconds):
    """Pretvara vrijeme iz API odgovora u zimsko vrijeme (UTC+1).

    Primjer: odgovor preuzet ljeti ima pomak +2 h (7200 s), pa '2026-07-01T13:00'
    postaje '2026-07-01T12:00'. Odgovor preuzet zimi (3600 s) ostaje isti.
    """
    if utc_offset_seconds == ZIMSKI_POMAK_S:
        return vrijeme
    t = datetime.fromisoformat(vrijeme) - timedelta(seconds=utc_offset_seconds - ZIMSKI_POMAK_S)
    return t.strftime("%Y-%m-%dT%H:%M")


def sacuvaj_satne_podatke(preuzimanje_id, lokacija, tilt, azimuth, satni, vrsta_podatka,
                          utc_offset_seconds, putanja=PUTANJA_BAZE):
    """Upisuje satne podatke iz API odgovora ('hourly' dio). Vraća broj obrađenih sati.

    utc_offset_seconds je iz API odgovora; vremena se pretvaraju u zimsko vrijeme (UTC+1).
    Ako sat već postoji (ista lokacija, vrijeme, vrsta, tilt, azimuth), stare vrijednosti
    se PREPISUJU novim - za svaki sat čuvamo samo najnoviju vrijednost.
    """
    if vrsta_podatka not in ("prognoza", "istorijski"):
        raise ValueError("vrsta_podatka mora biti 'prognoza' ili 'istorijski'.")
    if tilt is None or azimuth is None:
        raise ValueError("tilt i azimuth su obavezni.")

    vremena = satni["time"]
    prazno = [None] * len(vremena)  # ako neko polje nije traženo od API-ja

    redovi = []
    for i in range(len(vremena)):
        redovi.append((
            preuzimanje_id,
            lokacija,
            u_zimsko_vrijeme(vremena[i], utc_offset_seconds),
            tilt,
            azimuth,
            satni.get("shortwave_radiation", prazno)[i],
            satni.get("global_tilted_irradiance", prazno)[i],
            satni.get("temperature_2m", prazno)[i],
            satni.get("cloud_cover", prazno)[i],
            satni.get("wind_speed_10m", prazno)[i],
            vrsta_podatka,
        ))

    kon = otvori_konekciju(putanja)
    try:
        with kon:  # svi redovi u jednoj transakciji: ili svi ili nijedan
            kon.executemany(
                """INSERT INTO satni_podaci
                   (preuzimanje_id, lokacija, vrijeme, tilt, azimuth, zracenje_horizontalno,
                    zracenje_nagnuto, temperatura, oblacnost, vjetar, vrsta_podatka)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT (lokacija, vrijeme, vrsta_podatka, tilt, azimuth)
                   DO UPDATE SET
                       preuzimanje_id        = excluded.preuzimanje_id,
                       zracenje_horizontalno = excluded.zracenje_horizontalno,
                       zracenje_nagnuto      = excluded.zracenje_nagnuto,
                       temperatura           = excluded.temperatura,
                       oblacnost             = excluded.oblacnost,
                       vjetar                = excluded.vjetar""",
                redovi,
            )
        return len(redovi)
    finally:
        kon.close()


def procitaj_posljednje_preuzimanje(lokacija, izvor=None, samo_uspjesna=False,
                                    putanja=PUTANJA_BAZE, tilt=None, azimuth=None):
    """Vraća posljednje preuzimanje za lokaciju (kao dict) ili None.

    izvor: npr. 'Open-Meteo Forecast API' (None = bilo koji izvor)
    samo_uspjesna: True = preskoči neuspjela preuzimanja
    tilt, azimuth: samo preuzimanja za taj položaj panela (None = bilo koji položaj)
    """
    upit = "SELECT * FROM preuzimanja WHERE lokacija = ?"
    parametri = [lokacija]
    if izvor is not None:
        upit += " AND izvor = ?"
        parametri.append(izvor)
    if tilt is not None and azimuth is not None:
        upit += " AND tilt = ? AND azimuth = ?"
        parametri += [tilt, azimuth]
    if samo_uspjesna:
        upit += " AND uspjesno = 1"
    upit += " ORDER BY id DESC LIMIT 1"

    kon = otvori_konekciju(putanja)
    try:
        red = kon.execute(upit, parametri).fetchone()
        return dict(red) if red else None
    finally:
        kon.close()


def procitaj_preuzimanje(preuzimanje_id, putanja=PUTANJA_BAZE):
    """Vraća jedno preuzimanje po id-u (kao dict) ili None."""
    kon = otvori_konekciju(putanja)
    try:
        red = kon.execute("SELECT * FROM preuzimanja WHERE id = ?", (preuzimanje_id,)).fetchone()
        return dict(red) if red else None
    finally:
        kon.close()


def procitaj_satne_podatke(lokacija, od, do, vrsta_podatka=None, tilt=None, azimuth=None,
                           putanja=PUTANJA_BAZE):
    """Vraća satne podatke za lokaciju od datuma 'od' do datuma 'do' (uključivo).

    Datumi se zadaju kao 'GGGG-MM-DD', npr. procitaj_satne_podatke('Podgorica', '2026-12-04', '2026-12-05').
    vrsta_podatka, tilt i azimuth su opcioni filteri (None = bez filtera).
    """
    uslovi, parametri = napravi_uslove(lokacija, od, do, vrsta_podatka, tilt, azimuth)
    kon = otvori_konekciju(putanja)
    try:
        redovi = kon.execute(
            f"SELECT * FROM satni_podaci WHERE {uslovi} ORDER BY vrijeme, id",
            parametri,
        ).fetchall()
        return [dict(red) for red in redovi]
    finally:
        kon.close()


def broj_satnih_zapisa(lokacija, od, do, vrsta_podatka=None, tilt=None, azimuth=None,
                       putanja=PUTANJA_BAZE):
    """Koliko satnih zapisa postoji u bazi (isti filteri kao procitaj_satne_podatke)."""
    uslovi, parametri = napravi_uslove(lokacija, od, do, vrsta_podatka, tilt, azimuth)
    kon = otvori_konekciju(putanja)
    try:
        return kon.execute(
            f"SELECT COUNT(*) FROM satni_podaci WHERE {uslovi}", parametri
        ).fetchone()[0]
    finally:
        kon.close()


def napravi_uslove(lokacija, od, do, vrsta_podatka, tilt, azimuth):
    """Pravi WHERE dio upita. U SQL tekst idu SAMO fiksni nazivi kolona i znakovi ?,
    a sve vrijednosti idu odvojeno kao parametri (zaštita od SQL injection-a)."""
    uslovi = ["lokacija = ?", "vrijeme >= ?", "vrijeme <= ?"]
    parametri = [lokacija, od, do + "T23:59"]
    if vrsta_podatka is not None:
        uslovi.append("vrsta_podatka = ?")
        parametri.append(vrsta_podatka)
    if tilt is not None:
        uslovi.append("tilt = ?")
        parametri.append(tilt)
    if azimuth is not None:
        uslovi.append("azimuth = ?")
        parametri.append(azimuth)
    return " AND ".join(uslovi), parametri


def sacuvaj_mjerenje(lokacija, snaga_kwp, tilt, azimuth, datum, izmjereno_kwh, vrsta,
                     ocekivano_kwh, uneseno_utc, putanja=PUTANJA_BAZE):
    """Upisuje dnevno mjerenje. Ako za isti sistem i dan već postoji, novo zamjenjuje staro.

    vrsta: 'uneseno' (korisnik je unio) ili 'simulirano' (simulator, NIJE stvarno mjerenje).
    """
    kon = otvori_konekciju(putanja)
    try:
        with kon:
            kon.execute(
                """INSERT INTO mjerenja
                   (lokacija, snaga_kwp, tilt, azimuth, datum, izmjereno_kwh, vrsta,
                    ocekivano_kwh, uneseno_utc)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT (lokacija, snaga_kwp, tilt, azimuth, datum)
                   DO UPDATE SET
                       izmjereno_kwh = excluded.izmjereno_kwh,
                       vrsta         = excluded.vrsta,
                       ocekivano_kwh = excluded.ocekivano_kwh,
                       uneseno_utc   = excluded.uneseno_utc""",
                (lokacija, snaga_kwp, tilt, azimuth, datum, izmjereno_kwh, vrsta,
                 ocekivano_kwh, uneseno_utc),
            )
    finally:
        kon.close()


def procitaj_mjerenja(lokacija, snaga_kwp, tilt, azimuth, od, do, putanja=PUTANJA_BAZE):
    """Mjerenja jednog sistema od datuma 'od' do 'do' (uključivo), sortirana po datumu."""
    kon = otvori_konekciju(putanja)
    try:
        redovi = kon.execute(
            """SELECT * FROM mjerenja
               WHERE lokacija = ? AND snaga_kwp = ? AND tilt = ? AND azimuth = ?
                 AND datum >= ? AND datum <= ?
               ORDER BY datum""",
            (lokacija, snaga_kwp, tilt, azimuth, od, do),
        ).fetchall()
        return [dict(red) for red in redovi]
    finally:
        kon.close()


def obrisi_simulirana_mjerenja(lokacija, snaga_kwp, tilt, azimuth, putanja=PUTANJA_BAZE):
    """Briše SAMO simulirana mjerenja jednog sistema (dugme na statistici).

    Stvarni unosi (vrsta 'uneseno') se nikad ne brišu. Vraća broj obrisanih redova.
    """
    kon = otvori_konekciju(putanja)
    try:
        with kon:
            kursor = kon.execute(
                """DELETE FROM mjerenja
                   WHERE lokacija = ? AND snaga_kwp = ? AND tilt = ? AND azimuth = ?
                     AND vrsta = 'simulirano'""",
                (lokacija, snaga_kwp, tilt, azimuth),
            )
            return kursor.rowcount
    finally:
        kon.close()
