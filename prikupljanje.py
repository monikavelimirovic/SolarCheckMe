import requests
import json

# 1. ADRESA API-JA

url = "https://api.open-meteo.com/v1/forecast"


# 2. PARAMETRI ZAHTJEVA

parametri = {
    "latitude": 42.43,
    "longitude": 19.26,
    "hourly": "global_tilted_irradiance,temperature_2m,cloud_cover,wind_speed_10m",
    "tilt": 30,
    "azimuth": 0,
    "forecast_days": 1,
    "timezone": "Europe/Podgorica"
}


# 3. PRIBAVLJANJE PODATAKA

odgovor = requests.get(url, params=parametri, timeout=30)

odgovor.raise_for_status()

podaci = odgovor.json()


# 4. CUVANJE PODATAKA U JSON FAJL

with open("test.json", "w", encoding="utf-8") as fajl:
    json.dump(podaci, fajl, indent=4, ensure_ascii=False)


print("Podaci su uspjesno preuzeti sa Open-Meteo API-ja!")
print("Podaci su sacuvani u fajlu test.json.")