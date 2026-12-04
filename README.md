# SolarCheck ME

Web aplikacija za domaćinstva u Crnoj Gori koja odgovara na dva pitanja:

1. **Prije ugradnje:** da li se solarni paneli isplate?
2. **Nakon ugradnje:** da li sistem proizvodi koliko bi trebalo?

Aplikacija sama preuzima meteorološke podatke sa Open-Meteo API-ja, čuva ih u SQLite bazi,
računa očekivanu proizvodnju i finansijsku procjenu, i daje upozorenje kad je proizvodnja
značajno manja od očekivane.

Studentski projekat: Jovana Ljepavić i Monika Velimirović, UDG FIST, predmet Savremene tehnologije.

## Pokretanje (Windows, VS Code terminal)

```
python -m venv .venv                      # samo prvi put
.venv\Scripts\activate
python -m pip install -r requirements.txt # samo prvi put
python prikupljanje.py                    # prognoza za Podgoricu -> baza
python preuzmi_istoriju.py                # ERA5 2025 za Podgoricu (samo ako još nije u bazi)
python -m pytest                          # testovi (internet nije potreban)
python app.py                             # otvori http://127.0.0.1:5000
```
Za redovno osvježavanje prognoze vidi „Automatsko osvježavanje prognoze“ ispod.
Ako baza ne postoji, `app.py` je napravi; podaci za izabrani položaj panela preuzimaju se
pri prvom zahtjevu.

## Arhitektura

```
            Open-Meteo Forecast API            Open-Meteo Historical API (ERA5)
                     |                                    |
                     |  HTTP GET (requests), JSON         |
                     v                                    v
   kolektor/open_meteo.py  -->  kolektor/validacija.py  (provjera odgovora)
                     |
   prikupljanje.py / preuzmi_istoriju.py / osvjezavanje.py (svakih 60 min)
          |                                  |
          v                                  v
   podaci/sirovi/*.json             baza/baza.py  -->  podaci/solarcheck.db (SQLite)
   (sirovi odgovori)                (upis, čitanje,      preuzimanja, satni_podaci
                                     zimsko vrijeme)
                                             |
                                             v
                        obrada/proizvodnja.py, finansije.py, alarm.py
                        (očekivana energija, ušteda, povrat, odstupanje, simulator)
                                             |
                                             v
                        app.py (Flask)  --  validacija_unosa.py (provjera korisničkog unosa)
                         |                 \
              HTML stranice (templates/)    JSON API (/api/...)
                         |                 /
                         v                v
                 Pregledač: static/js/app.js + static/css/stil.css
                 (Početna -> Analiza -> Praćenje rada -> Alarm)
```

Tok podataka: kolektor preuzme podatke → provjeri ih → sačuva sirovi JSON i upiše satne
vrijednosti u bazu → Flask čita bazu, računa (`obrada/`) i vraća JSON → JavaScript prikazuje
rezultate. Meteorološki podaci se nikad ne upisuju ručno; ako API ne radi, prikazuju se
posljednji sačuvani podaci uz upozorenje.

Glavni fajlovi:

| Fajl / folder | Uloga |
|---|---|
| `config.py` | sve postavke na jednom mjestu: gradovi, PR, prag alarma, URL-ovi, nagibi, orijentacije |
| `kolektor/` | preuzimanje sa Open-Meteo (`open_meteo.py`) i provjera odgovora (`validacija.py`) |
| `baza/` | šema (`sema.sql`) i funkcije za upis i čitanje (`baza.py`) |
| `obrada/` | proračuni: proizvodnja, finansije, alarm i simulator |
| `prikupljanje.py`, `preuzmi_istoriju.py`, `osvjezavanje.py` | skripte za preuzimanje |
| `uvezi_sirove.py`, `pregled_baze.py`, `analiza_2025.py` | obnova baze, pregled, provjera rezultata |
| `app.py`, `validacija_unosa.py` | Flask: stranice, API rute, provjera unosa |
| `templates/`, `static/` | interfejs (HTML, CSS, JavaScript) |
| `tests/` | pytest testovi |
| `prototip/`, `stare_skripte/` | originalni prototip i prve skripte (ne mijenjaju se) |

## Izvori podataka

| Izvor | URL | Za šta |
|---|---|---|
| Open-Meteo Forecast API | `https://api.open-meteo.com/v1/forecast` | satna prognoza za 7 dana, osvježava se svakih sat vremena |
| Open-Meteo Historical Weather API, model ERA5 | `https://archive-api.open-meteo.com/v1/archive` | satni podaci za cijelu 2025. (godišnja procjena) |
| Korisnički unos | — | lokacija, snaga, nagib, orijentacija, potrošnja, cijene, izmjerena proizvodnja |
| Simulator (`obrada/alarm.py`) | — | simulirana „izmjerena“ proizvodnja za test alarma (**nije stvarno mjerenje**) |

Satni parametri: `shortwave_radiation` i `global_tilted_irradiance` (W/m²), `temperature_2m` (°C),
`cloud_cover` (%), `wind_speed_10m` (km/h), uz `tilt`, `azimuth` i `timezone=Europe/Podgorica`.
Open-Meteo ne traži API ključ. Zračenje je prosjek **prethodnog** sata (vrijednost za 12:00
važi za 11:00–12:00).

Tri vrste podataka su označene u bazi, API-ju i interfejsu:
`meteoroloski` (stvarni podaci, sa izvorom, periodom i vremenom preuzimanja),
`procjena` (naš proračun), `simulirano` (simulator, nije senzor).
Vrijednost koju korisnik sam unese označena je kao `uneseno`.

## Formule

**Očekivana satna energija** (`obrada/proizvodnja.py`):
```
E = P × (G / 1000) × PR × Δt
```
`P` instalisana snaga (kWp), `G` zračenje na površinu panela (`global_tilted_irradiance`, W/m²),
`PR` = 0,80 (performance ratio), `Δt` = 1 h. Dnevna, mjesečna i godišnja vrijednost su zbirovi satnih.

**Odstupanje proizvodnje** (`obrada/alarm.py`, dnevno):
```
D = (E_ocekivano − E_izmjereno) / E_ocekivano × 100
```
Alarm ako je `D > 20 %` i `E_ocekivano > 0`. Ako je `E_ocekivano = 0`, odstupanje se ne računa.

**Finansije** (`obrada/finansije.py`, godišnje):
```
odnos       = proizvodnja / potrošnja × 100 %
ušteda      = min(proizvodnja × 0,70, potrošnja) × cijena kWh
povrat      = cijena sistema / ušteda
```
0,70 (`UDIO_DIREKTNE_POTROSNJE`) je pretpostavka: dio proizvodnje koji domaćinstvo direktno
potroši; višak predat mreži u ovom modelu ne donosi uštedu.

**Provjera sa prezentacijom** (Podgorica, 2025, 5 kWp, 30°, jug, potrošnja 6.000 kWh,
0,10 €/kWh, sistem 5.000 €) — `python analiza_2025.py`:

| Veličina | Prezentacija | Naš kod |
|---|---|---|
| Satni zapisi | 8.760 | 8.760 |
| Godišnja proizvodnja | 6.818,75 kWh | 6.818,75 kWh |
| Odnos proizvodnje i potrošnje | — | 113,65 % |
| Godišnja ušteda | 477,31 € | 477,31 € |
| Period povrata | — | 10,48 godina |

## Tehnologije i gdje se koriste

| Tehnologija | Gdje se u projektu koristi |
|---|---|
| Python | sav backend: `kolektor/`, `baza/`, `obrada/`, skripte, `app.py` |
| Requests | `kolektor/open_meteo.py` (`requests.get` prema Open-Meteo, timeout, obrada grešaka) |
| JSON | sirovi odgovori u `podaci/sirovi/` (`prikupljanje.py`, `uvezi_sirove.py`); odgovori Flask API-ja (`jsonify`); `fetch` u `static/js/app.js` |
| SQLite (`sqlite3`) | `baza/sema.sql`, `baza/baza.py` (upis, upsert, čitanje) |
| Flask | `app.py` (stranice `/`, `/analiza`, `/pracenje` i rute `/api/...`) |
| HTML | `templates/` (Jinja šabloni nastali iz `prototip/`) |
| CSS | `static/css/stil.css` |
| JavaScript | `static/js/app.js` (pozivi API-ja, prikaz, grafikoni u SVG-u i CSS-u) |
| Open-Meteo | Forecast i Historical (ERA5) API, `config.py` (`URL_PROGNOZA`, `URL_ISTORIJA`) |

Van ove liste:
- **pytest**: samo za testove (`tests/`), ne ulazi u aplikaciju.
- **Standardna biblioteka Pythona** (`datetime`, `os`, `json`, `argparse`, `glob`, `math`, `time`):
  dolazi uz Python, nije posebna tehnologija.
- **Google Fonts** (fontovi Inter i Plus Jakarta Sans, preuzeti iz prototipa): samo izgled slova.
  Bez interneta stranica koristi sistemski font i radi normalno.
- Tailwind CSS iz prototipa je **uklonjen** (prepisan u običan CSS); Chart.js **nije korišćen**.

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

## Testovi

```
python -m pytest
```
100 testova (`tests/`): provjera API odgovora, upis u bazu i preklapanje prognoza, zimsko
vrijeme, formule (uključujući 477,31 € iz prezentacije), alarm i granični slučajevi (npr.
D = 20 %), Flask rute i neispravan unos, stranice (svako polje ima oznaku, nema upisanih
brojeva iz prototipa). Testovi ne koriste internet: baza je privremena, a Open-Meteo je
zamijenjen lažnom funkcijom.

## Nefunkcionalni zahtjevi — kako ih provjeravamo

Mjereno 04.12.2026. na laptopu (Windows 11, `python app.py`, 10 ponavljanja svakog zahtjeva).

| Zahtjev | Stanje | Dokaz |
|---|---|---|
| **Performanse** (lokalni rezultat do 3 s) | ispunjeno | stranice 0,01–0,02 s; `/api/prognoza` 0,05 s; `/api/procjena` (8.760 sati) 0,29 s; `/api/pracenje` 0,03 s. Najgori slučaj: novi položaj panela, prvo preuzimanje cijele godine ERA5 sa interneta 2,4 s, drugi put iz baze 0,26 s |
| **Pouzdanost** (isti ulazi → isti rezultati) | ispunjeno | 10 istih zahtjeva = 10 identičnih odgovora (procjena, praćenje, prognoza); rezultat = prezentacija (6.818,75 kWh, 477,31 €); upsert čuva jedan red po satu |
| **Otpornost** (nema interneta) | ispunjeno | aplikacija pokrenuta bez pristupa internetu: Početna prikazuje „Posljednje preuzimanje nije uspjelo“ i vrijeme posljednjih ispravnih podataka; Analiza i Praćenje rade iz baze uz upozorenje; novi položaj panela → podaci za 30°/jug uz napomenu; kad podataka nema ni u bazi → jasna poruka, bez izmišljenih brojeva. `osvjezavanje.py` bilježi svaki neuspjeh u bazu, pokuša ponovo nakon 10 s i nastavlja sa sljedećim gradom. Ako veza ne uspije za 5 s, odustaje (ne čeka cijeli timeout) |
| **Upotrebljivost** | ispunjeno | tok ekrana iz prototipa; poruke na našem jeziku sa nazivom polja („Polje „Snaga sistema (kWp)“ mora biti između 0,1 i 100.“); prihvata decimalni zarez; podrazumijevane vrijednosti iz prezentacije; radi i na telefonu (390 px) |
| **Pristupačnost** | ispunjeno (osnovno) | svako polje ima `<label>` (test); `lang` atribut; vidljiv fokus za tastaturu; alarm je tekst, ne samo boja; `role="status"`/`role="alert"` za čitače ekrana; grafikoni imaju tekstualni opis; kontrast teksta ≥ 4,5 : 1 (WCAG AA); poštuje sistemsko „smanji animacije“ |
| **Privatnost** | ispunjeno | nema registracije, kolačića ni praćenja; korisnički unos (potrošnja, cijene, izmjerena proizvodnja) se **ne čuva** u bazi, samo se koristi za proračun; nema API ključeva; svaki unos se provjerava na serveru (opseg, tip, dozvoljene vrijednosti), SQL upiti su parametrizovani |
| **Održavanje** | ispunjeno | postavke u `config.py`; kratki moduli sa običnim funkcijama; komentari na našem jeziku; 100 automatskih testova; sirovi JSON omogućava obnovu baze (`uvezi_sirove.py`) |

## Ograničenja

- **Prognoza i ERA5 nisu fizički senzor.** To su modeli: ERA5 je reanaliza sa mrežom od 0,25° (u Crnoj Gori oko
  20 × 28 km), a prognoza ima grešku. Ne vide lokalnu sjenu, prašinu, snijeg na panelima ni
  stvarni kvar. Koordinate gradova su približne (centar grada).
- **PR = 0,80 je pretpostavka** i ista je za svaki sat. U stvarnosti gubici zavise od
  temperature panela, invertora, kablova i starosti sistema.
- **Finansijski model je pojednostavljen:** udio direktne potrošnje 70 % je pretpostavka; višak
  predat mreži ne donosi uštedu; nema više/niže tarife, rasta cijene struje, održavanja,
  zamjene invertora, pada snage panela kroz godine ni kamate. Povrat je jednostavan
  (cijena / godišnja ušteda).
- **Godišnja procjena koristi samo 2025. godinu**, ne višegodišnji prosjek; druga godina
  može biti sunčanija ili oblačnija.
- **„Izmjerena“ proizvodnja** se unosi ručno ili simulira; aplikacija nije povezana sa
  invertorom. Alarm ne potvrđuje kvar (npr. oblačniji dan od prognoze daje isto odstupanje).
- **Samo fiksni položaji panela** (nagib 0–40°, pet orijentacija) i 10 gradova.
- **Vrijeme je UTC+1 cijele godine**; ljeti je prikazani sat za jedan manji od sata na zidu.
- **Flask razvojni server** (`python app.py`) je za lokalni rad, nije za javni internet.
