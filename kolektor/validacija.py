# Provjera odgovora sa Open-Meteo API-ja prije nego što ga sačuvamo i koristimo.


def provjeri_odgovor(podaci, obavezna_polja):
    """Provjerava satne podatke iz API odgovora.

    Ako nešto nije u redu, baca ValueError sa porukom.
    Ako je sve u redu, vraća rječnik: polje -> broj nedostajućih (None) vrijednosti.
    """

    # 1. API je sam prijavio grešku
    if podaci.get("error"):
        raise ValueError(f"API je vratio grešku: {podaci.get('reason', 'bez objašnjenja')}")

    # 2. Bez pomaka vremenske zone ne znamo kako da pretvorimo vremena u zimsko vrijeme
    if "utc_offset_seconds" not in podaci:
        raise ValueError("U odgovoru nedostaje 'utc_offset_seconds' (pomak vremenske zone).")

    # 3. Nema satnih podataka
    if "hourly" not in podaci:
        raise ValueError("U odgovoru nema satnih podataka ('hourly').")

    satni = podaci["hourly"]

    if "time" not in satni:
        raise ValueError("U satnim podacima nedostaje polje 'time'.")

    broj_sati = len(satni["time"])
    if broj_sati == 0:
        raise ValueError("Satni podaci su prazni (nema nijednog sata).")

    nedostajuce = {}

    for polje in obavezna_polja:
        # 3. Nedostaje polje
        if polje not in satni:
            raise ValueError(f"U odgovoru nedostaje polje '{polje}'.")

        vrijednosti = satni[polje]

        # 4. Niz nije iste dužine kao niz vremena
        if len(vrijednosti) != broj_sati:
            raise ValueError(
                f"Polje '{polje}' ima {len(vrijednosti)} vrijednosti, a vremena ima {broj_sati}."
            )

        # 5. Sve vrijednosti su None
        broj_none = vrijednosti.count(None)
        if broj_none == broj_sati:
            raise ValueError(f"Polje '{polje}' nema nijednu vrijednost (sve su None).")

        # 6. Zračenje ne može biti negativno
        if "radiation" in polje or "irradiance" in polje:
            for v in vrijednosti:
                if v is not None and v < 0:
                    raise ValueError(f"Polje '{polje}' sadrži negativno zračenje ({v}).")

        nedostajuce[polje] = broj_none

    return nedostajuce
