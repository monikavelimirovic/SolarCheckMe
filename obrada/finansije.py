# Finansijska procjena isplativosti solarnog sistema.
# Kod je prebačen iz stare_skripte/godisnja_obrada.py (koraci 6 i 8) u funkciju.
# Svi rezultati su PROCJENA (jednostavan model), ne garantovana ušteda.

from config import UDIO_DIREKTNE_POTROSNJE


def finansijska_procjena(godisnja_proizvodnja, godisnja_potrosnja, cijena_kwh,
                         cijena_sistema, udio_direktne=UDIO_DIREKTNE_POTROSNJE):
    """Vraća odnos proizvodnje i potrošnje (%), godišnju uštedu (€) i period povrata (godine)."""

    # Provjera ulaza: sve mora biti broj, potrošnja i cijene veće od nule.
    if godisnja_proizvodnja < 0:
        raise ValueError("Godišnja proizvodnja ne može biti negativna.")
    if godisnja_potrosnja <= 0:
        raise ValueError("Godišnja potrošnja mora biti veća od nule.")
    if cijena_kwh <= 0:
        raise ValueError("Cijena kWh mora biti veća od nule.")
    if cijena_sistema <= 0:
        raise ValueError("Cijena sistema mora biti veća od nule.")
    if not 0 < udio_direktne <= 1:
        raise ValueError("Udio direktne potrošnje mora biti između 0 i 1.")

    odnos = godisnja_proizvodnja / godisnja_potrosnja * 100

    # Uštedu donosi samo energija koju domaćinstvo samo potroši,
    # i ne može biti veća od ukupne potrošnje.
    iskoriscena_energija = min(godisnja_proizvodnja * udio_direktne, godisnja_potrosnja)
    usteda = iskoriscena_energija * cijena_kwh

    if usteda > 0:
        povrat = cijena_sistema / usteda
    else:
        povrat = None  # bez uštede se povrat ne može izračunati

    return {
        "odnos_proizvodnje_i_potrosnje_%": round(odnos, 2),
        "godisnja_usteda_eur": round(usteda, 2),
        "period_povrata_god": round(povrat, 2) if povrat is not None else None,
        "vrsta": "procjena",
    }


def preporuka(odnos_procenat):
    """Tekst preporuke prema odnosu proizvodnje i potrošnje (iz godisnja_obrada.py, korak 7)."""
    if odnos_procenat >= 100:
        return "Visok energetski potencijal"
    elif odnos_procenat >= 70:
        return "Dobar energetski potencijal"
    elif odnos_procenat >= 40:
        return "Umjeren energetski potencijal"
    else:
        return "Nizak energetski potencijal za odabranu snagu sistema"
