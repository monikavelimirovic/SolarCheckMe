import requests
import json

url = "https://archive-api.open-meteo.com/v1/archive"

parametri = {
    "latitude": 42.43,
    "longitude": 19.26,
    "start_date": "2025-01-01",
    "end_date": "2025-12-31",
    "hourly": "global_tilted_irradiance",
    "models": "era5",
    "tilt": 30,
    "azimuth": 0,
    "timezone": "Europe/Podgorica"
}

odgovor = requests.get(url, params=parametri, timeout=60)

odgovor.raise_for_status()

podaci = odgovor.json()

with open("istorijski.json", "w", encoding="utf-8") as fajl:
    json.dump(podaci, fajl, indent=4, ensure_ascii=False)

print("Istorijski podaci su uspjesno preuzeti!")

satni = podaci["hourly"]

print("Broj satnih zapisa:", len(satni["time"]))

print("Prvi datum:", satni["time"][0])
print("Posljednji datum:", satni["time"][-1])

print("Broj nedostajucih vrijednosti:",
      satni["global_tilted_irradiance"].count(None))