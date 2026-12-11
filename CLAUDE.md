# SolarCheck ME — uputstvo za Claude Code

> Ovaj fajl stoji u korijenu projekta (`SolarCheckME/CLAUDE.md`). Claude Code ga čita na početku svake sesije.

## O projektu

SolarCheck ME je web aplikacija za domaćinstva u Crnoj Gori. Rješava dvije potrebe:

1. **Prije ugradnje** — da li se solarni paneli isplate? Korisnik bira lokaciju, unosi snagu panela, nagib, orijentaciju, potrošnju i troškove, a dobija energetsku i finansijsku procjenu.
2. **Nakon ugradnje** — da li sistem proizvodi koliko bi trebalo? Aplikacija upoređuje očekivanu proizvodnju sa (simuliranom) izmjerenom i daje upozorenje kad je odstupanje preveliko.

Studentski projekat: Jovana Ljepavić i Monika Velimirović, UDG FIST, predmet Savremene tehnologije.

**Centralna vrijednost projekta:** ne pozivamo gotov kalkulator koji vraća broj. Naš sistem SAM preuzima meteorološke podatke, čuva ih, obrađuje i računa rezultate.

## Ko piše kod sa tobom

- Studentkinja IT-a, početni do srednji nivo (HTML, CSS, JavaScript, osnovni React; Python uči kroz ovaj projekat).
- Kod mora biti takav da ga ona razumije, objasni profesoru i samostalno održava.

## Pravila rada (obavezno)

1. **Radi fazu po fazu.** Ne prelazi na sljedeću fazu dok trenutna ne radi i dok te ne pitam. Na kraju svake faze napiši kratak rezime: šta je urađeno, kako se pokreće, kako se provjerava.
2. **Jednostavnost ispred elegancije.** Bez nepotrebnih apstrakcija, klasa i dizajn-šablona. Obične funkcije, jasni nazivi, kratki fajlovi.
3. **Komentari i poruke na crnogorskom (latinica, ijekavica).** Nazivi funkcija i promjenljivih mogu biti na našem jeziku bez kvačica (`preuzmi_prognozu`, `ocekivana_energija`), kao u postojećem kodu.
4. **Nikad ne izmišljaj meteorološke podatke.** Sve meteorološke vrijednosti dolaze iz stvarnih API odgovora. Ako API ne radi — prikaži grešku i posljednje sačuvane podatke, ne lažne brojeve.
5. **Tri vrste podataka uvijek su jasno označene** (u bazi, u API-ju i u interfejsu):
   - `meteoroloski` — stvarni podaci iz API-ja (izvor + period + vrijeme preuzimanja),
   - `procjena` — naši proračuni,
   - `simulirano` — simulirana "izmjerena" proizvodnja za testiranje alarma (NIJE stvarni senzor).
6. **Ne tvrdi da nešto radi dok to nije pokrenuto.** Nakon pisanja koda pokreni ga (ili test) i pokaži stvarni izlaz.
7. **Objasni prije većih izmjena.** Ako mijenjaš strukturu, bazu ili dodaješ biblioteku — prvo kratko objasni zašto.
8. **Drži se tehnologija prijavljenih profesoru** (tabela ispod). Ne uvodi nove frameworke, ORM, React, bazu drugog tipa niti dodatne Python biblioteke bez pitanja. SQLite koristi preko ugrađenog modula `sqlite3`.
9. **Sigurnost i privatnost:** nema API ključeva u kodu (Open-Meteo ih ne traži), čuvamo minimum korisničkih podataka, svaki korisnički unos se validira.

## Tehnologije (prijavljene profesoru)

| Tehnologija | Namjena | Status prije početka rada sa Claude Code-om |
|---|---|---|
| Python | Prikupljanje i obrada podataka, algoritmi | Postoje skripte (testirane pri pokretanju) |
| Requests | Komunikacija sa meteorološkim API-jem | Koristi se u postojećim skriptama |
| JSON | Razmjena i čuvanje podataka | Koristi se (`json.dump` / `json.load`) |
| SQLite | Baza podataka | Planirana integracija |
| Flask | Backend web aplikacije | Planirana integracija |
| HTML | Struktura korisničkog interfejsa | Postoji interaktivni prototip |
| CSS | Dizajn aplikacije | Postoji u prototipu |
| JavaScript | Interaktivnost i dinamički prikaz | Postoji u prototipu |
| Open-Meteo | Izvor meteoroloških podataka | Forecast i Historical (ERA5) API |

**Dozvoljena pomoćna sredstva** (nisu nove tehnologije aplikacije, pa ih ne treba posebno prijavljivati):
- `pytest`: samo za testiranje koda, ne ulazi u aplikaciju.
- Grafikoni: prvo pokušaj običnim JavaScript-om (`<canvas>` ili CSS stubići). Ako je to previše komplikovano, predloži Chart.js preko CDN-a i **pitaj prije nego ga uvedeš**.

**Važno:** posao nije pisanje aplikacije od nule. Python skripte su nadograđene u module, a HTML prototip je povezan sa Flask backendom i SQLite bazom. Izgled prati prototip (krem pozadina, bijele kartice, svijetli bočni meni, tamnozelena i zlatna), a tok ekrana je podijeljen na **dva toka za dva tipa korisnika**:

- Početna `/` → izbor režima („Planiram ugradnju panela" / „Već imam panele"), pamti se u `localStorage`
- **Tok A:** `/planiram/unos` (forma u 3 koraka) → `/planiram/rezultati` (kartice, grafikoni, poređenje položaja, prognoza)
- **Tok B:** `/imam/sistem` → `/imam/pracenje` (OK/ALARM) → `/imam/statistika` (7/30 dana)
- `/o-podacima`: izvori, formule, pretpostavke, ograničenja, privatnost
- Stare adrese `/analiza` i `/pracenje` trajno (301) preusmjeravaju na `/planiram/unos` i `/imam/pracenje`.

## Izvori podataka

| Izvor | URL | Za šta |
|---|---|---|
| Open-Meteo Forecast API | `https://api.open-meteo.com/v1/forecast` | Satna prognoza — redovno osvježavanje (svakih sat vremena) |
| Open-Meteo Historical Weather API (ERA5) | `https://archive-api.open-meteo.com/v1/archive` | Satni podaci za cijelu 2025. — godišnja procjena (ERA5 kasni oko 5 dana) |
| Korisnički unos + simulator | — | Lokacija, paneli, potrošnja, troškovi; simulirani kWh za test alarma |

Satni parametri: `shortwave_radiation` (W/m²), `global_tilted_irradiance` (W/m², uz `tilt` i `azimuth`), `temperature_2m` (°C), `cloud_cover` (%), `wind_speed_10m` (km/h). Uvijek šalji `timezone=Europe/Podgorica`.

Napomena o orijentaciji u Open-Meteo: `azimuth` 0 = jug, −90 = istok, 90 = zapad. `tilt` 0 = horizontalno, 90 = vertikalno. U interfejsu korisniku prikazuj riječi (jug, jugoistok...), a u kodu pretvaraj u broj. Prije upotrebe provjeri ovo u zvaničnoj dokumentaciji (open-meteo.com/en/docs).

## Formule (iz prezentacije — koristi tačno ove)

**Očekivana satna energija:**
```
E = P × (G / 1000) × PR × Δt
```
- `P` — instalisana snaga sistema u kWp
- `G` — zračenje na površinu panela u W/m² (`global_tilted_irradiance`; ako nije dostupno, `shortwave_radiation` uz jasnu napomenu)
- `PR` — performance ratio, podrazumijevano 0,80
- `Δt` — 1 h

**Odstupanje proizvodnje (dnevno):**
```
D = (E_ocekivano − E_simulirano) / E_ocekivano × 100
```
Alarm ako je `D > 20 %` **i** `E_ocekivano > 0`.
Upozorenje (nije alarm, status ostaje OK): ako je `D < −50 %` (`PRAG_NEOBICNO_VISOKO` u `config.py`), izmjereno je neobično visoko → „provjerite unos ili prognoza se nije ostvarila". Polje `provjeri_unos` u odgovoru `provjeri_alarm()`.

**Finansije (godišnje):**
- odnos proizvodnje i potrošnje = godišnja proizvodnja / godišnja potrošnja × 100 %
- godišnja ušteda = min(proizvodnja × UDIO_DIREKTNE_POTROSNJE, potrošnja) × cijena kWh
  - `UDIO_DIREKTNE_POTROSNJE = 0.70` (u `config.py`) je **pretpostavka**: dio proizvodnje koji domaćinstvo direktno potroši; višak predat mreži u ovom modelu ne donosi uštedu.
  - Rezultat je **procjena** (jednostavan model) i tako se označava u bazi, API-ju i interfejsu.
  - Provjera iz prezentacije: 6.818,75 kWh, potrošnja 6.000 kWh, 0,10 €/kWh → **477,31 €**.
- period povrata = cijena sistema / godišnja ušteda

Referentni rezultat iz prezentacije za provjeru (Podgorica, 2025, 5 kWp): oko **6.818,75 kWh** godišnje, 8.760 satnih zapisa. Ako naš kod da bitno drugačiji broj za iste ulaze — istraži zašto prije nego nastaviš.

## Struktura projekta (cilj)

```
SolarCheckME/
├── CLAUDE.md
├── README.md
├── requirements.txt
├── config.py                 # lokacije, PR, URL-ovi, interval osvježavanja
├── prikupljanje.py           # Faza 1 — postojeća skripta (zadržati i dograditi)
├── stare_skripte/            # postojeće Python skripte, dok se ne prebace u module
├── prototip/                 # postojeći HTML/CSS/JS prototip, original se ne dira
├── baza/
│   ├── __init__.py
│   ├── sema.sql              # CREATE TABLE naredbe
│   └── baza.py               # konekcija, upis, čitanje
├── kolektor/
│   ├── __init__.py
│   ├── open_meteo.py         # preuzmi_prognozu(), preuzmi_istoriju()
│   └── validacija.py         # provjera API odgovora
├── obrada/
│   ├── __init__.py
│   ├── proizvodnja.py        # satna i agregirana proizvodnja
│   ├── finansije.py          # ušteda, povrat
│   └── alarm.py              # odstupanje i simulator
├── osvjezavanje.py           # Faza 3 — automatsko preuzimanje svakog sata
├── app.py                    # Faza 5 — Flask
├── validacija_unosa.py       # provjera korisničkog unosa
├── preuzmi_istoriju.py       # ERA5 za 2025. (obezbijedi_istoriju)
├── templates/                # osnova.html + stranice; dijelovi/ (Soli, ilustracija kuće)
├── static/
│   ├── css/stil.css          # dizajn sistem: vrijednosti SAMO u :root
│   ├── js/app.js             # zajedničko: API, pamćenje, navigacija, grafikoni, Početna
│   ├── js/planiram.js        # tok A
│   ├── js/imam.js            # tok B
│   └── fonts/                # Inter (woff2, latin + latin-ext) + OFL.txt
├── podaci/
│   ├── sirovi/               # sirovi JSON odgovori (ne commitovati)
│   └── solarcheck.db         # SQLite baza (ne commitovati)
└── tests/                    # pytest: validacija, proizvodnja, finansije, alarm, baza,
                              # api, stranice, istorija, open_meteo, osvjezavanje
```

## Pokretanje (Windows, VS Code terminal)

```
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python prikupljanje.py
python -m pytest
python app.py
```

## Otvorena pitanja / odluke

**Odlučeno:**

- **Ušteda (Faza 0):** `usteda = min(proizvodnja × UDIO_DIREKTNE_POTROSNJE, potrosnja) × cijena_kwh`, sa `UDIO_DIREKTNE_POTROSNJE = 0.70` (pretpostavka). Daje 477,31 € iz prezentacije.
- **Preklapanje prognoza (Faza 2):** za svaki sat čuvamo samo najnoviju vrijednost: `UNIQUE(lokacija, vrijeme, vrsta_podatka, tilt, azimuth)` + upsert. `tilt` i `azimuth` su `NOT NULL`. Detalji u README.
- **Položaj panela (Faza 4a i 5):** nagnuto zračenje zavisi od `tilt`/`azimuth`, i za prognozu i za istorijske podatke.
  - U interfejsu nudimo **samo fiksne opcije**, bez slobodnog unosa, da baza ne raste bez kontrole:
    - nagib: 0, 10, 20, 30, 40°
    - orijentacija: jug (0), jugoistok (−45), jugozapad (45), istok (−90), zapad (90)
    (lista je u `config.py`: `NAGIBI`, `ORIJENTACIJE`).
  - Kad korisnik izabere položaj za koji nema podataka u bazi, Flask **jednom** preuzme podatke za taj položaj i sačuva ih; sljedeći put se čitaju iz baze.
  - Ako API tada ne radi: prikaži podatke za **30°/jug** uz jasnu napomenu korisniku.
  - `preuzmi_istoriju()` prima `tilt` i `azimuth` i ne preuzima ponovo ono što već postoji u bazi.
- **Istorijski model:** šaljemo `models=era5` (kao stara skripta i prezentacija), jer je podrazumijevani "Best match" mješavina više modela.

- **Dva toka i adrese (Korak 3):** vidi „Važno" gore. Ulazi toka A i sistem toka B prenose se **u adresi** (`?lokacija=...`), a `localStorage` služi samo za pamćenje između posjeta (uvijek u `try/catch`). Zato sve radi i u privatnom režimu; B1 tada kaže da se sistem neće zapamtiti.
- **Tabela `mjerenja` (tok B):** `lokacija, snaga_kwp, tilt, azimuth, datum, izmjereno_kwh, vrsta ('uneseno'/'simulirano', CHECK), ocekivano_kwh, uneseno_utc`, `UNIQUE(lokacija, snaga_kwp, tilt, azimuth, datum)` + upsert (novi unos za isti dan zamjenjuje stari).
  - D i alarm se **ne čuvaju**, nego se računaju pri čitanju (`/api/mjerenja`).
  - `/api/pracenje` **ne čuva** unos kad je očekivanje izračunato za rezervni položaj 30°/jug ili za budući dan (i kaže to korisniku).
  - Demo na statistici: „Popuni demo podatke" šalje 7 simuliranih unosa (gubici 3, 8, 12, 25, 5, 35, 10 %) preko `/api/pracenje` i preskače dane sa stvarnim unosom; „Obriši simulirane unose" (`POST /api/mjerenja/obrisi-simulirana`) briše samo `vrsta='simulirano'`.
  - Bez naloga i ličnih podataka: dva korisnika sa istim parametrima sistema vide ista mjerenja. To je **prihvaćeno ograničenje**, upisano u README i na `/o-podacima`.
- **Poređenje položaja (`GET /api/poredjenje`):** 9 kombinacija (5 nagiba za izabranu orijentaciju + 5 orijentacija za izabrani nagib). Na A2 se pokreće **tek na klik** „Uporedi položaje", uz poruku da prvi put može potrajati do 30 s. Poslije prve mrežne greške ruta ne pokušava dalje preuzimanje, nego koristi samo bazu.
- **Dizajn sistem:** paleta „Maslina i sunce" (tamnozelena osnova, zlatni akcenat, krem pozadina), približena prototipu. Boje, razmaci, zaobljenja, sjenke i veličine fonta postoje **samo u `:root`** u `stil.css` (test to provjerava). Kontrast teksta ≥ 4,5:1; alarm nikad samo bojom; vidljiv fokus; poštuje „smanji animacije". Grafikoni su običan HTML/CSS i SVG, bez biblioteka.
- **Font:** Inter, serviran lokalno iz `static/fonts/` (privatnost, radi bez interneta), 400/600/800, podskupovi `latin` + `latin-ext` (č, ć, š, ž, đ su u `latin-ext`), licenca `OFL.txt`. Tabelarne cifre (`tabular-nums`) u karticama i tabelama.
- **Brojevi na stranicama:** nijedan rezultat nije upisan u šablon. Rezultati dolaze iz API-ja; na `/o-podacima` vrijednosti dolaze iz `config.py`, a primjeri se računaju funkcijama aplikacije. Povrat se prikazuje na jednu decimalu.
- **Vrijeme u bazi (prije Faze 5):** sva vremena čuvamo u **zimskom vremenu (UTC+1)** cijele godine. Open-Meteo daje jedan fiksni pomak za cijeli odgovor (onaj koji važi u trenutku zahtjeva: zimi +1, ljeti +2). Provjereno na podacima za 2025: 30.03. ima sat 02:00, 26.10. ima 24 sata, svih 8.760 sati jedinstveno, vrh zračenja u 12 h i ljeti. Pri upisu se vrijeme pretvara pomoću `utc_offset_seconds` iz odgovora (`u_zimsko_vrijeme()` u `baza/baza.py`). U interfejsu i README piše: "Sva vremena su prikazana u zimskom vremenu (UTC+1)."

- **Osvježavanje pri otvaranju stranice:** `obezbijedi_prognozu()` u `app.py` ponovo preuzme prognozu za grad i položaj ako je posljednji pokušaj (uspješan ili ne) stariji od `INTERVAL_OSVJEZAVANJA_MIN` (60 min). Unutar intervala čita se iz baze. Isto radi i `/api/status` (Početna, 30°/jug). `osvjezavanje.py` i dalje osvježava sve gradove u pozadini.

**Otvoreno:**

- (trenutno ništa)
