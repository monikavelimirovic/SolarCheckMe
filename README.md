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

**Vrijeme:** Sva vremena su prikazana u zimskom vremenu (UTC+1). Open-Meteo svaki odgovor
daje sa jednim fiksnim pomakom (zimi +1, ljeti +2), pa pri upisu sva vremena pretvaramo u UTC+1.
Tako isti sat uvijek ima istu oznaku, bez preskočenih i dupliranih sati pri promjeni na ljetnje
vrijeme. Ljeti je prikazano vrijeme za sat "ranije" od sata na zidu; dnevni zbirovi se ne mijenjaju
jer noću nema proizvodnje.

**Obnova baze:** `python uvezi_sirove.py --prepisi` pravi bazu ispočetka iz `podaci/sirovi/`
i na kraju provjerava da svaki sat postoji tačno jednom.
**Pregled baze:** `python pregled_baze.py`.

## Automatsko osvježavanje prognoze

```
python osvjezavanje.py            # radi stalno: svakih 60 min preuzme prognozu za svih 10 gradova
python osvjezavanje.py --jednom   # jedan krug pa kraj (za testiranje)
```
Zaustavlja se sa **Ctrl+C**. Ako jedan grad ne uspije, ostali nastavljaju; pri grešci mreže
pokušava još jednom nakon 10 s, pa odustaje do sljedećeg kruga. Svaki pokušaj (i neuspio)
upisuje se u bazu, pa se rad provjerava sa `python pregled_baze.py`.
Interval i pauza su u `config.py` (`INTERVAL_OSVJEZAVANJA_MIN`, `PAUZA_PRIJE_PONOVNOG_POKUSAJA_S`).

### Alternativa: Windows Task Scheduler (bez otvorenog terminala)

Umjesto da terminal stalno stoji otvoren, Windows može sam svakog sata pokrenuti `--jednom`:

1. Start meni → **Task Scheduler** → desno **Create Task...**
2. **General**: ime `SolarCheck ME osvjezavanje`; označi *Run whether user is logged on or not*
   samo ako želiš da radi i kad nisi prijavljena.
3. **Triggers** → *New...* → *Daily*, početak npr. danas u 00:00 → označi
   **Repeat task every: 1 hour**, *for a duration of: Indefinitely* → OK.
4. **Actions** → *New...* → *Start a program*:
   - **Program/script:** `C:\Users\Korisnik\Documents\solarCheck me\.venv\Scripts\python.exe`
   - **Add arguments:** `osvjezavanje.py --jednom`
   - **Start in:** `C:\Users\Korisnik\Documents\solarCheck me`
     (obavezno: bez ovoga skripta ne nalazi folder `podaci/`)
5. **Conditions** → po želji isključi *Start the task only if the computer is on AC power* (laptop).
6. OK. Provjera: desni klik na zadatak → **Run**, pa `python pregled_baze.py`
   (broj preuzimanja treba da poraste za 10).

Napomena: Task Scheduler ne prikazuje ispis iz terminala; rezultat se vidi u bazi.
Zadatak se gasi desnim klikom → **Disable** ili **Delete**.

## Istorijski podaci (ERA5) za godišnju procjenu

```
python preuzmi_istoriju.py   # Podgorica, 01.01.–31.12.2025, nagib 30°, jug
```
Koristi Open-Meteo Historical Weather API sa `models=era5` (kao u prezentaciji). Podaci se
preuzimaju **samo ako ih još nema u bazi** za tu lokaciju, period i položaj panela (`tilt`,
`azimuth`); drugo pokretanje čita iz baze. Rezultat provjere: 8.760 satnih zapisa,
0 nedostajućih vrijednosti, identično podacima iz prezentacije.

## Flask API

```
python app.py      # http://127.0.0.1:5000
```

| Ruta | Šta vraća |
|---|---|
| `GET /api/lokacije` | gradovi, dozvoljeni nagibi (0–40°) i orijentacije |
| `GET /api/status?lokacija=Podgorica` | posljednje preuzimanje prognoze (OK/greška, vrijeme, broj zapisa) |
| `GET /api/prognoza?lokacija=Podgorica&snaga=5&tilt=30&orijentacija=jug` | satna prognoza iz baze + očekivana proizvodnja po satu i danu |
| `POST /api/procjena` | godišnja i mjesečna proizvodnja (ERA5 2025) + finansijska procjena |
| `POST /api/pracenje` | očekivano vs izmjereno (`izmjereno_kwh`) ili simulirano (`simuliraj_gubitak`) + alarm |

Svaki odgovor označava podatke: `meteoroloski` (Open-Meteo, sa izvorom i vremenom
preuzimanja), `procjena` (naš proračun), `simulirano` (nije stvarno mjerenje).
Neispravan unos vraća HTTP 400 sa porukom. Za položaj panela kojeg nema u bazi podaci se
preuzimaju jednom; ako API tada ne radi, prikazuju se podaci za 30°/jug uz napomenu.

## Web interfejs

Interfejs je prototip iz `prototip/` (original se ne mijenja) povezan sa Flaskom:
`templates/` (HTML stranice), `static/css/stil.css` (Tailwind prepisan u običan CSS),
`static/js/app.js` (poziva API rute iznad i crta grafikone običnim JavaScript-om, bez biblioteka).

| Stranica | Adresa | Podaci iz rute |
|---|---|---|
| Početna | `/` | `/api/status` (status preuzimanja), `/api/prognoza` (trenutna temperatura) |
| Analiza isplativosti | `/analiza` | `/api/procjena` (KPI kartice, mjesečni i satni grafikon), `/api/prognoza` (7 dana) |
| Praćenje rada i alarm | `/pracenje` | `/api/pracenje` (očekivano, izmjereno/simulirano, alarm) |

Sva vremena su prikazana u zimskom vremenu (UTC+1).

> Projekat se gradi fazu po fazu; neki od fajlova iznad još ne postoje.
