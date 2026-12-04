# SolarCheck ME

Web aplikacija za domaćinstva u Crnoj Gori koja odgovara na dva pitanja:

1. **Prije ugradnje:** da li se solarni paneli isplate?
2. **Nakon ugradnje:** da li sistem proizvodi koliko bi trebalo?

Aplikacija sama preuzima meteorološke podatke sa Open-Meteo API-ja, čuva ih u SQLite bazi,
računa očekivanu proizvodnju i finansijsku procjenu, i daje upozorenje kad je proizvodnja
značajno manja od očekivane.

Studentski projekat: Jovana Ljepavić i Monika Velimirović, UDG FIST, predmet Savremene tehnologije.

## Tehnologije

Python, Requests, JSON, SQLite (`sqlite3`), Flask, HTML, CSS, JavaScript, Open-Meteo API.
`pytest` se koristi samo za testiranje.

## Pokretanje (Windows, VS Code terminal)

```
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python prikupljanje.py
python -m pytest
python app.py
```

> Projekat se gradi fazu po fazu; neki od fajlova iznad još ne postoje.
