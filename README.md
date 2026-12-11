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

## Postavljanje na Render (javni demo)

Repozitorijum ima `render.yaml` (besplatni Python web servis): Render pokrene `pip install -r requirements.txt`, pa `python app.py`.

- Render postavlja promjenljivu `PORT`. Tada `app.py` napravi bazu, preuzme ERA5 2025 za Podgoricu (30°/jug, 8.760 sati) i sluša na `0.0.0.0` **bez debug režima**. Lokalno (bez `PORT`) sve radi kao ranije.
- Prognoza se osvježava pri otvaranju stranice (`obezbijedi_prognozu`, svakih 60 min); `osvjezavanje.py` se na Render-u ne pokreće.
- Provjereno lokalno na čistoj kopiji bez baze (`PORT=10000 python app.py`): baza napravljena, ERA5 preuzet, procjena 6.818,75 kWh / 477,31 €.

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
   (sirovi odgovori)                (upis, čitanje,      preuzimanja, satni_podaci,
                                                         mjerenja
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
                 Pregledač: static/js/ (app.js, planiram.js, imam.js) + static/css/stil.css
                 Početna -> tok A: Unos -> Rezultati
                         -> tok B: Moj sistem -> Praćenje (OK/ALARM) -> Statistika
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
Ako je `D < −50 %` (izmjereno mnogo više od očekivanog), to **nije alarm**, ali aplikacija prikazuje žuto upozorenje „Provjerite unos": najčešće je unesena ukupna umjesto dnevne proizvodnje, ili se prognoza nije ostvarila (npr. najavljeno 100 % oblačno, a bilo je sunca). Granica je `PRAG_NEOBICNO_VISOKO = 50` u `config.py`.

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
| Flask | `app.py` (stranice `/`, `/planiram/...`, `/imam/...` i rute `/api/...`) |
| HTML | `templates/` (Jinja šabloni; zajednički `osnova.html` + `{% extends %}`) |
| CSS | `static/css/stil.css` (dizajn sistem: sve boje, razmaci i veličine u `:root` varijablama) |
| JavaScript | `static/js/app.js` (zajedničko: API, pamćenje, grafikoni), `planiram.js` (tok A), `imam.js` (tok B) |
| Open-Meteo | Forecast i Historical (ERA5) API, `config.py` (`URL_PROGNOZA`, `URL_ISTORIJA`) |

Van ove liste:
- **pytest**: samo za testove (`tests/`), ne ulazi u aplikaciju.
- **Standardna biblioteka Pythona** (`datetime`, `os`, `json`, `argparse`, `glob`, `math`, `time`):
  dolazi uz Python, nije posebna tehnologija.
- **Font Inter** (SIL Open Font License 1.1, licenca u `static/fonts/OFL.txt`): fajlovi su u
  `static/fonts/` i serviraju se lokalno, bez zahtjeva ka Google-u (privatnost, radi i bez interneta).
  Po debljini (400, 600, 800) dva fajla: `latin` i `latin-ext` (slova č, ć, š, ž, đ su u `latin-ext`).
- Tailwind CSS iz prototipa je **uklonjen** (prepisan u običan CSS); Chart.js **nije korišćen**.

## Baza podataka (SQLite)

Baza je u `podaci/solarcheck.db` (ne ide u git). Ima tri tabele:

- `preuzimanja`: svako preuzimanje sa API-ja, **i uspjelo i neuspjelo** (sa porukom greške).
- `satni_podaci`: satne meteorološke vrijednosti (zračenje, temperatura, oblačnost, vjetar).
- `mjerenja`: dnevni unosi iz toka „Već imam panele“ — izmjereni ili **simulirani** kWh
  (`vrsta` = `uneseno` / `simulirano`, `CHECK` ne dozvoljava drugo) i očekivani kWh (procjena
  u trenutku unosa). Jedan red po danu za isti sistem (`UNIQUE` + upsert: novi unos zamjenjuje
  stari). Odstupanje D i alarm se **ne čuvaju**, nego se računaju pri čitanju, pa promjena
  praga odmah važi i za stara mjerenja.

**Mjerenja nemaju korisnika.** Nema naloga ni ličnih podataka: „sistem“ je samo kombinacija
lokacija + snaga + nagib + orijentacija. Posljedica: **dva korisnika sa istim parametrima
sistema vide i mijenjaju ista mjerenja.** Za studentsku aplikaciju koja radi lokalno to je
prihvatljivo; za javnu upotrebu trebao bi nalog ili tajni ključ sistema.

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

**Pri otvaranju stranice:** Flask sam osvježi prognozu za izabrani grad i položaj panela ako je
posljednji pokušaj preuzimanja stariji od 60 minuta (`INTERVAL_OSVJEZAVANJA_MIN`). Unutar tih
60 minuta svako osvježavanje stranice čita podatke iz baze, pa Open-Meteo ne dobija zahtjev pri
svakom kliku. Ako preuzimanje ne uspije, prikazuju se posljednji sačuvani podaci uz upozorenje.

**U pozadini, za sve gradove** (i kad niko ne otvara stranicu):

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
| `GET /api/poredjenje?lokacija=Podgorica&snaga=5&tilt=30&orijentacija=jug` | godišnja proizvodnja za 9 položaja (5 nagiba za izabranu orijentaciju + 5 orijentacija za izabrani nagib); položaji kojih nema u bazi preuzimaju se jednom |
| `POST /api/pracenje` | očekivano vs izmjereno (`izmjereno_kwh`) ili simulirano (`simuliraj_gubitak`) + alarm; unos se čuva u tabelu `mjerenja` (ne čuva se ako je očekivanje za rezervni položaj 30°/jug ili za budući dan) |
| `GET /api/mjerenja?lokacija=Podgorica&snaga=5&tilt=30&orijentacija=jug&dana=7` | sačuvana mjerenja za posljednjih 7 ili 30 dana, sa D, statusom i brojem alarma |
| `POST /api/mjerenja/obrisi-simulirana` | briše **samo** simulirane unose jednog sistema (dugme „Obriši simulirane unose" na statistici); stvarni unosi ostaju |

Svaki odgovor označava podatke: `meteoroloski` (Open-Meteo, sa izvorom i vremenom
preuzimanja), `procjena` (naš proračun), `simulirano` (nije stvarno mjerenje).
Neispravan unos vraća HTTP 400 sa porukom. Za položaj panela kojeg nema u bazi podaci se
preuzimaju jednom; ako API tada ne radi, prikazuju se podaci za 30°/jug uz napomenu.

## Web interfejs

Dva toka za dva tipa korisnika. Izbor režima se pamti u `localStorage` preglednika; dugme
„Promijeni režim“ je uvijek u navigaciji. Grafikoni su običan HTML/CSS i SVG, bez biblioteka.

| Stranica | Adresa | Podaci iz rute |
|---|---|---|
| Početna (maskota Soli, izbor režima) | `/` | `/api/status` (status preuzimanja) |
| A1 Unos (3 koraka) | `/planiram/unos` | — (forma šalje ulaze u adresi na rezultate) |
| A2 Rezultati | `/planiram/rezultati?...` | `/api/procjena` (kartice, mjeseci, ušteda kroz godine), `/api/prognoza` (7 dana), `/api/poredjenje` (tek na klik) |
| B1 Moj sistem | `/imam/sistem` | — (sistem se pamti u pregledniku i prenosi u adresi) |
| B2 Praćenje | `/imam/pracenje?...` | `/api/pracenje` (OK/ALARM, čuvanje mjerenja) |
| B3 Statistika | `/imam/statistika?...` | `/api/mjerenja` (7/30 dana), `/api/prognoza` (7 dana); demo dugmad: `/api/pracenje` sa `simuliraj_gubitak`, `/api/mjerenja/obrisi-simulirana` |
| O podacima | `/o-podacima` | — (izvori, formule, pretpostavke, ograničenja, privatnost; vrijednosti iz `config.py`, primjeri izračunati našim funkcijama) |

Stare adrese `/analiza` i `/pracenje` trajno (301) preusmjeravaju na `/planiram/unos` i
`/imam/pracenje`. Sistem toka B je i u adresi, pa praćenje radi i kad preglednik ne dozvoljava
pamćenje (privatni režim) — tada B1 to kaže korisniku.

Sva vremena su prikazana u zimskom vremenu (UTC+1).

## Testovi

```
python -m pytest
```
149 testova (`tests/`): provjera API odgovora, upis u bazu i preklapanje prognoza, zimsko
vrijeme, formule (uključujući 477,31 € iz prezentacije), alarm i granični slučajevi (npr.
D = 20 %), Flask rute i neispravan unos, tabela `mjerenja` (zamjena unosa za isti dan, `CHECK`
za vrstu, sistemi se ne miješaju), poređenje položaja, stranice (svako polje ima oznaku, nema
upisanih brojeva, preusmjerenja starih adresa, zaštita od HTML-a u adresi, font lokalno,
boje samo u `:root`, stranica „O podacima“ prati `config.py`). Testovi ne koriste internet: baza je privremena, a Open-Meteo je
zamijenjen lažnom funkcijom.

## Nefunkcionalni zahtjevi — kako ih provjeravamo

Mjereno 04.12.2026. na laptopu (Windows 11, `python app.py`, 10 ponavljanja svakog zahtjeva).

| Zahtjev | Stanje | Dokaz |
|---|---|---|
| **Performanse** (lokalni rezultat do 3 s) | ispunjeno | stranice 0,01–0,02 s; `/api/prognoza` 0,05 s; `/api/procjena` (8.760 sati) 0,29 s; `/api/pracenje` 0,03 s. Najgori slučaj: novi položaj panela, prvo preuzimanje cijele godine ERA5 sa interneta 2,4 s, drugi put iz baze 0,26 s. Mjereno 08.12.2026: nove stranice 0,002–0,003 s; `/api/mjerenja` (30 dana) 0,02 s; `/api/poredjenje` (9 položaja iz baze) 0,8 s. **Izuzetak:** prvo poređenje položaja za grad preuzima do 8 godina ERA5 podataka (14 s za Podgoricu); korisnik ga pokreće sam dugmetom, uz poruku da može potrajati do 30 s |
| **Pouzdanost** (isti ulazi → isti rezultati) | ispunjeno | 10 istih zahtjeva = 10 identičnih odgovora (procjena, praćenje, prognoza); rezultat = prezentacija (6.818,75 kWh, 477,31 €); upsert čuva jedan red po satu |
| **Otpornost** (nema interneta) | ispunjeno | aplikacija pokrenuta bez pristupa internetu: Početna prikazuje „Posljednje preuzimanje nije uspjelo“ i vrijeme posljednjih ispravnih podataka; Analiza i Praćenje rade iz baze uz upozorenje; novi položaj panela → podaci za 30°/jug uz napomenu; kad podataka nema ni u bazi → jasna poruka, bez izmišljenih brojeva. `osvjezavanje.py` bilježi svaki neuspjeh u bazu, pokuša ponovo nakon 10 s i nastavlja sa sljedećim gradom. Ako veza ne uspije za 5 s, odustaje (ne čeka cijeli timeout) |
| **Upotrebljivost** | ispunjeno | dva odvojena toka (planiram / imam panele), forma u koracima sa trakom napretka; poruke na našem jeziku sa nazivom polja („Polje „Snaga sistema (kWp)“ mora biti između 0,1 i 100.“); prihvata decimalni zarez; podrazumijevane vrijednosti iz prezentacije; radi i na telefonu (390 px) |
| **Pristupačnost** | ispunjeno (osnovno) | svako polje ima `<label>` (test); `lang` atribut; „Preskoči na sadržaj“; vidljiv fokus za tastaturu; alarm je tekst, ne samo boja; `role="status"`/`role="alert"` za čitače ekrana; grafikoni imaju tekstualni opis; kontrast teksta ≥ 4,5 : 1 (WCAG AA); poštuje sistemsko „smanji animacije“ |
| **Privatnost** | ispunjeno | nema registracije, kolačića ni praćenja; font se servira lokalno (nema zahtjeva ka Google-u); potrošnja i cijene se **ne čuvaju** u bazi; dnevna mjerenja (kWh) se čuvaju **bez ličnih podataka**, vezana samo za parametre sistema; izbor režima i sistem su u `localStorage` preglednika („Zaboravi sistem“ ih briše); nema API ključeva; svaki unos se provjerava na serveru (opseg, tip, dozvoljene vrijednosti), SQL upiti su parametrizovani |
| **Održavanje** | ispunjeno | postavke u `config.py`; kratki moduli sa običnim funkcijama; komentari na našem jeziku; 149 automatskih testova; sirovi JSON omogućava obnovu baze (`uvezi_sirove.py`) |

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
- **Mjerenja su zajednička za isti sistem:** bez naloga, dva korisnika sa istom lokacijom,
  snagom, nagibom i orijentacijom vide i mijenjaju ista mjerenja (vidi „Baza podataka“).
- **Poređenje položaja prvi put traje duže** (na stvarnim podacima 14 s za Podgoricu), jer
  preuzima cijelu 2025. za položaje kojih nema u bazi; sljedeći put ispod 1 s, iz baze.
- **Vrijeme je UTC+1 cijele godine**; ljeti je prikazani sat za jedan manji od sata na zidu.
- **Flask razvojni server** (`python app.py`) radi i na Render-u (demo), ali nije namijenjen za veći broj korisnika; za to bi trebao produkcioni server (npr. gunicorn ili waitress — nova biblioteka, nije uvedena).
- **Render, besplatni plan:** disk nije trajan i servis se gasi poslije oko 15 min bez posjeta. Pri sljedećem otvaranju pokretanje traje duže (oko 1 min), baza se pravi iznova i ERA5 za Podgoricu se ponovo preuzima, a **unesena mjerenja (tok B) se gube**.
