# Poređenje očekivane i izmjerene (ili simulirane) dnevne proizvodnje i alarm.
# Kod je prebačen iz stare_skripte/obradaa.py (koraci 7 i 8).
# Formula iz prezentacije: D = (E_ocekivano − E_izmjereno) / E_ocekivano × 100
# Alarm ako je D > prag (20 %) I E_ocekivano > 0.

from config import PRAG_ALARMA, PRAG_NEOBICNO_VISOKO


def odstupanje(ocekivano, izmjereno):
    """Odstupanje D u procentima, zaokruženo na 2 decimale. None ako je očekivano 0."""
    if ocekivano < 0 or izmjereno < 0:
        raise ValueError("Proizvodnja ne može biti negativna.")
    if ocekivano == 0:
        return None  # dijeljenje nulom: noću/bez sunca odstupanje nema smisla
    # Zaokruživanje je bitno: računar npr. (18.69 - 14.952) / 18.69 * 100 računa kao
    # 20.000000000000007 umjesto 20, pa bi tačno 20 % pogrešno upalilo alarm.
    return round((ocekivano - izmjereno) / ocekivano * 100, 2)


def provjeri_alarm(ocekivano, izmjereno, prag=PRAG_ALARMA, prag_visoko=PRAG_NEOBICNO_VISOKO):
    """Vraća status 'OK', 'ALARM' ili 'NEMA_PROIZVODNJE', odstupanje D i poruku za korisnika.

    provjeri_unos=True: izmjereno je mnogo VEĆE od očekivanog (D < -prag_visoko).
    To nije alarm (status ostaje 'OK'), nego upozorenje da se provjeri unos ili prognoza.
    """
    d = odstupanje(ocekivano, izmjereno)
    provjeri_unos = d is not None and d < -prag_visoko

    if d is None:
        status = "NEMA_PROIZVODNJE"
        poruka = "Za ovaj dan nije očekivana proizvodnja, pa se odstupanje ne računa."
    elif d > prag:
        status = "ALARM"
        poruka = f"ALARM: proizvodnja je {d:.0f} % manja od očekivane. Provjerite sistem."
    else:
        status = "OK"
        if d >= 0:
            poruka = f"OK: proizvodnja je {d:.0f} % manja od očekivane (prag je {prag} %)."
        elif provjeri_unos:
            poruka = (f"Proizvodnja je {-d:.0f} % veća od očekivane, što je neobično mnogo. "
                      f"Provjerite da li ste unijeli proizvodnju samo za taj dan (ne ukupnu), "
                      f"ili se prognoza nije ostvarila (npr. bilo je sunčanije nego što je najavljeno).")
        else:
            poruka = f"OK: proizvodnja je {-d:.0f} % veća od očekivane."

    return {"status": status, "D": d, "prag": prag, "poruka": poruka, "provjeri_unos": provjeri_unos}


def simuliraj_izmjereno(ocekivano, gubitak_procenat):
    """SIMULATOR za testiranje alarma - NIJE stvarno mjerenje.

    Vraća očekivanu proizvodnju umanjenu za zadati procenat gubitka,
    uvijek sa oznakom vrsta='simulirano'.
    """
    if ocekivano < 0:
        raise ValueError("Očekivana proizvodnja ne može biti negativna.")
    if not 0 <= gubitak_procenat <= 100:
        raise ValueError("Gubitak mora biti između 0 i 100 %.")
    return {
        "kwh": ocekivano * (1 - gubitak_procenat / 100),
        "vrsta": "simulirano",
        "napomena": "Simulirano - nije stvarno mjerenje.",
    }
