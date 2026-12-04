import json

# 1. UCITAVANJE PODATAKA

with open("test.json", "r", encoding="utf-8") as fajl:
    podaci = json.load(fajl)

print(podaci.keys())
print(podaci["hourly"].keys())


# 2. PRIKAZ MJERNIH JEDINICA I LOKACIJE

print("\nMJERNE JEDINICE:")
print(podaci["hourly_units"])

print("\nLOKACIJA:")
print(podaci["latitude"])
print(podaci["longitude"])


# 3. PRIKAZ METEOROLOSKIH PODATAKA

print("\nMETEOROLOSKI PODACI:")

satni = podaci["hourly"]

for i in range(len(satni["time"])):

    print(
        satni["time"][i],
        "| Zracenje:", satni["global_tilted_irradiance"][i],
        "| Temperatura:", satni["temperature_2m"][i],
        "| Oblacnost:", satni["cloud_cover"][i],
        "| Vjetar:", satni["wind_speed_10m"][i]
    )


# 4. KARAKTERISTIKE SOLARNIH PANELA

print("\nOCEKIVANA PROIZVODNJA ENERGIJE:")

broj_panela = 10
snaga_panela = 500

ukupna_snaga = broj_panela * snaga_panela / 1000

faktor_performansi = 0.80
ukupna_proizvodnja = 0


# 5. PRORACUN SATNE PROIZVODNJE ENERGIJE

for i in range(len(satni["time"])):

    zracenje = satni["global_tilted_irradiance"][i]

    proizvodnja = ukupna_snaga * (zracenje / 1000) * faktor_performansi

    ukupna_proizvodnja += proizvodnja

    print(
        satni["time"][i],
        "| Proizvodnja:",
        round(proizvodnja, 2),
        "kWh"
    )


# 6. UKUPNA DNEVNA PROIZVODNJA

print("\nUKUPNA DNEVNA PROIZVODNJA:")
print(round(ukupna_proizvodnja, 2), "kWh")


# 7. SIMULACIJA RADA SOLARNIH PANELA

print("\nSIMULACIJA RADA SOLARNIH PANELA:")

simulirana_proizvodnja = ukupna_proizvodnja * 0.95

print("Ocekivana proizvodnja:",
      round(ukupna_proizvodnja, 2), "kWh")

print("Simulirana proizvodnja:",
      round(simulirana_proizvodnja, 2), "kWh")


# 8. DETEKCIJA ODSTUPANJA I ALARMIRANJE

if ukupna_proizvodnja > 0:

    odstupanje = (
        (ukupna_proizvodnja - simulirana_proizvodnja)
        / ukupna_proizvodnja
    ) * 100

    print("Odstupanje:", round(odstupanje, 2), "%")

    if odstupanje > 20:
        print("ALARM: Proizvodnja je manja od ocekivane!")
    else:
        print("Solarni paneli rade u prihvatljivim granicama.")

else:
    print("Nema ocekivane proizvodnje. Odstupanje se ne racuna.")