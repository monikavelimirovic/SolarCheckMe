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


# 3. PRIPREMA NIZOVA ZA ANALIZU

mjesecna_proizvodnja = [0] * 12
satna_proizvodnja = [0] * 24
broj_zapisa = [0] * 24

mjeseci = [
    "Januar", "Februar", "Mart",
    "April", "Maj", "Jun",
    "Jul", "Avgust", "Septembar",
    "Oktobar", "Novembar", "Decembar"
]


# 4. OBRADA SVIH ISTORIJSKIH PODATAKA

for i in range(len(satni["time"])):

    vrijeme = satni["time"][i]
    zracenje = satni["global_tilted_irradiance"][i]

    mjesec = int(vrijeme[5:7])
    sat = int(vrijeme[11:13])

    proizvodnja = (
        ukupna_snaga * (zracenje / 1000)
        * faktor_performansi
    )

    mjesecna_proizvodnja[mjesec - 1] += proizvodnja

    satna_proizvodnja[sat] += proizvodnja

    broj_zapisa[sat] += 1


# 5. PRIKAZ PROIZVODNJE PO MJESECIMA

print("\nPROIZVODNJA PO MJESECIMA:")

for i in range(12):

    print(
        mjeseci[i],
        "|",
        round(mjesecna_proizvodnja[i], 2),
        "kWh"
    )


# 6. PROSJECNA PROIZVODNJA PO SATIMA

print("\nPROSJECNA PROIZVODNJA PO SATIMA:")

prosjek_po_satima = []

for i in range(24):

    prosjek = satna_proizvodnja[i] / broj_zapisa[i]

    prosjek_po_satima.append(prosjek)

    print(
        i, "h |",
        round(prosjek, 2),
        "kWh"
    )


# 7. NAJBOLJI I NAJSLABIJI MJESEC

najbolji = mjesecna_proizvodnja.index(
    max(mjesecna_proizvodnja)
)

najslabiji = mjesecna_proizvodnja.index(
    min(mjesecna_proizvodnja)
)

print("\nNAJBOLJI MJESEC:", mjeseci[najbolji])
print("NAJSLABIJI MJESEC:", mjeseci[najslabiji])


# 8. SAT SA NAJVECOM PROSJECNOM PROIZVODNJOM

najbolji_sat = prosjek_po_satima.index(
    max(prosjek_po_satima)
)

print("SAT NAJVECE PROIZVODNJE:", najbolji_sat, "h")


# 9. PROVJERA UKUPNE GODISNJE PROIZVODNJE

print("\nUKUPNA GODISNJA PROIZVODNJA:")

print(round(sum(mjesecna_proizvodnja), 2), "kWh")