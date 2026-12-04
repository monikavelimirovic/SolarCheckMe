import json

# 1. UCITAVANJE ISTORIJSKIH PODATAKA

with open("istorijski.json", "r", encoding="utf-8") as fajl:
    podaci = json.load(fajl)

satni = podaci["hourly"]


# 2. KARAKTERISTIKE SOLARNIH PANELA

broj_panela = 10
snaga_panela = 500

ukupna_snaga = broj_panela * snaga_panela / 1000

faktor_performansi = 0.80

godisnja_proizvodnja = 0


# 3. PRORACUN GODISNJE PROIZVODNJE

for zracenje in satni["global_tilted_irradiance"]:

    proizvodnja = ukupna_snaga * (zracenje / 1000) * faktor_performansi

    godisnja_proizvodnja += proizvodnja


# 4. PRIKAZ REZULTATA

print("PROCJENA GODISNJE PROIZVODNJE")

print("Broj panela:", broj_panela)

print("Ukupna snaga sistema:", ukupna_snaga, "kWp")

print("Godisnja proizvodnja:",
      round(godisnja_proizvodnja, 2), "kWh")

print("Prosjecna mjesecna proizvodnja:",
      round(godisnja_proizvodnja / 12, 2), "kWh")

print("Prosjecna dnevna proizvodnja:",
      round(godisnja_proizvodnja / 365, 2), "kWh")


# 5. POTROSNJA DOMACINSTVA

mjesecna_potrosnja = 500
godisnja_potrosnja = mjesecna_potrosnja * 12

# 6. POREDJENJE PROIZVODNJE I POTROSNJE

pokrivenost = (
    godisnja_proizvodnja / godisnja_potrosnja
) * 100

print("\nANALIZA SOLARNOG POTENCIJALA:")

print("Godisnja potrosnja domacinstva:",
      godisnja_potrosnja, "kWh")

print("Odnos proizvodnje i potrosnje:",
      round(pokrivenost, 2), "%")

# 7. PREPORUKA KORISNIKU

if pokrivenost >= 100:
    print("PREPORUKA: Visok energetski potencijal.")

elif pokrivenost >= 70:
    print("PREPORUKA: Dobar energetski potencijal.")

elif pokrivenost >= 40:
    print("PREPORUKA: Umjeren energetski potencijal.")

else:
    print("PREPORUKA: Nizak energetski potencijal za odabranu snagu sistema.")

    # 8. PROCJENA FINANSIJSKE ISPLATIVOSTI

cijena_ugradnje = 5000
cijena_struje = 0.10
udio_sopstvene_potrosnje = 0.70

iskoriscena_energija = min(
    godisnja_proizvodnja * udio_sopstvene_potrosnje,
    godisnja_potrosnja
)

godisnja_usteda = iskoriscena_energija * cijena_struje

print("\nPROCJENA FINANSIJSKE ISPLATIVOSTI:")

print("Cijena investicije:", cijena_ugradnje, "EUR")

print("Procijenjena godisnja usteda:",
      round(godisnja_usteda, 2), "EUR")

if godisnja_usteda > 0:

    period_povrata = cijena_ugradnje / godisnja_usteda

    print("Procijenjeni period povrata investicije:",
          round(period_povrata, 2), "godina")

else:
    print("Nije moguce izracunati period povrata.")

# 8. PROCJENA FINANSIJSKE ISPLATIVOSTI

cijena_ugradnje = 5000
cijena_struje = 0.10
udio_sopstvene_potrosnje = 0.70