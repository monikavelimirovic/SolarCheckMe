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

## Baza podataka (SQLite)

Baza je u `podaci/solarcheck.db` (ne ide u git). Ima dvije tabele:

- `preuzimanja`: svako preuzimanje sa API-ja, **i uspjelo i neuspjelo** (sa porukom greške).
- `satni_podaci`: satne meteorološke vrijednosti (zračenje, temperatura, oblačnost, vjetar).

**Preklapanje prognoza — odluka:** svako preuzimanje donosi 7 dana (168 sati), pa se
uzastopna preuzimanja skoro potpuno preklapaju. Za svaki sat čuvamo **samo najnoviju
vrijednost**, jer je prognoza napravljena bliže tom satu tačnija. Tehnički:
`UNIQUE(lokacija, vrijeme, vrsta_podatka, tilt, azimuth)` + `INSERT ... ON CONFLICT DO UPDATE`,
uz ažuriranje `preuzimanje_id` (znamo iz kog preuzimanja je vrijednost).
`tilt` i `azimuth` su dio ključa jer nagnuto zračenje zavisi od položaja panela, i `NOT NULL`
su jer SQLite NULL vrijednosti ne smatra jednakim (duplikati bi prošli UNIQUE pravilo).
Razlog: baza ostaje mala, a čitanje jednostavno. Istorija preuzimanja ostaje u tabeli
`preuzimanja` i u sirovim JSON fajlovima u `podaci/sirovi/`.

**Obnova baze:** `python uvezi_sirove.py --prepisi` pravi bazu ispočetka iz `podaci/sirovi/`
i na kraju provjerava da svaki sat postoji tačno jednom.
**Pregled baze:** `python pregled_baze.py`.

> Projekat se gradi fazu po fazu; neki od fajlova iznad još ne postoje.
