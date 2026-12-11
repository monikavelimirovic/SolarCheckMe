# SolarCheck ME — izvor za dokumentaciju (po obrascu profesora)

Studentski projekat: Jovana Ljepavić i Monika Velimirović, UDG FIST, predmet Savremene tehnologije.

> Svi podaci u ovom fajlu su preuzeti iz projekta 11.12.2026: iz koda, iz baze `podaci/solarcheck.db`,
> iz `.venv` (`pip freeze`) i iz stvarno pokrenutih ruta i testova. Gdje podatak nije poznat, piše **NEPOZNATO**.
> Sva vremena u bazi i interfejsu su u zimskom vremenu (UTC+1).

---

## 1. ARHITEKTURA SISTEMA I TEHNOLOŠKI STEK

### 1.1 Svrha, problem i arhitektonski obrazac

**Svrha:** web aplikacija za domaćinstva u Crnoj Gori koja sama preuzima stvarne meteorološke podatke
(Open-Meteo), čuva ih u svojoj bazi, obrađuje ih i računa rezultate. Ne poziva gotov kalkulator.

**Problem i dva tipa korisnika:**

| Tip korisnika | Pitanje | Šta aplikacija daje |
|---|---|---|
| Korisnik koji **planira ugradnju** (tok A) | Da li se solarni paneli isplate? | godišnja i mjesečna proizvodnja (iz satnih ERA5 podataka za 2025), pokrivenost potrošnje, ušteda, period povrata, poređenje 9 položaja panela, prognoza za 7 dana |
| Korisnik koji **već ima panele** (tok B) | Da li sistem proizvodi koliko bi trebalo? | očekivana dnevna proizvodnja iz prognoze, poređenje sa unesenom (ili simuliranom) proizvodnjom, alarm kad je odstupanje veće od 20 %, statistika za 7 i 30 dana |

**Arhitektonski obrazac:** klijent-server, sa slojevitom arhitekturom na serveru i podjelom sličnom MVC-u u Flasku:

- **Model** = sloj podataka i obrade: `baza/` (SQLite, SQL upiti), `obrada/` (formule), `kolektor/` (preuzimanje i provjera).
- **View** = Jinja2 šabloni u `templates/` + `static/` (CSS, JS).
- **Controller** = rute u `app.py`: primaju zahtjev, provjeravaju unos (`validacija_unosa.py`), pozivaju obradu i vraćaju HTML ili JSON.

Stranice su samo okvir (HTML bez rezultata). Brojeve JavaScript u pregledniku traži od JSON API-ja (`/api/...`) preko `fetch()`.

**Zašto ovaj obrazac:**
- Odvojeni slojevi znače da se formule (`obrada/`) testiraju bez baze i bez interneta (čiste funkcije), a baza bez Flaska.
- Isti JSON API koriste sve stranice. Jednom napisana provjera unosa na serveru štiti svaki zahtjev.
- Klijent-server sa lokalnom bazom omogućava rad i kad Open-Meteo ne radi: prikazuju se posljednji sačuvani podaci uz upozorenje.
- Jednostavno je za studentski projekat: obične funkcije, bez ORM-a i bez frontend frameworka (dogovor u `CLAUDE.md`).

### 1.2 Komponente po slojevima

**a) Klijentski sloj (preglednik)**

| Fajl | Šta radi |
|---|---|
| `templates/osnova.html` | zajednički okvir: bočni meni (desktop) / meni dugme (telefon), podnožje, definicije SVG gradijenata |
| `templates/pocetna.html` | izbor režima („Planiram ugradnju panela" / „Već imam panele"), status meteoroloških podataka |
| `templates/planiram_unos.html` | tok A, forma u 3 koraka (lokacija, paneli, potrošnja i troškovi) + bočna kartica sa savjetima |
| `templates/planiram_rezultati.html` | tok A, kartice (proizvodnja, pokrivenost, ušteda, povrat), preporuka, grafikoni, poređenje položaja, prognoza |
| `templates/imam_sistem.html` | tok B, podaci o sistemu (grad, kWp, nagib, orijentacija) |
| `templates/imam_pracenje.html` | tok B, unos dnevne proizvodnje ili simulacija gubitka, rezultat OK / ALARM |
| `templates/imam_statistika.html` | tok B, statistika za 7/30 dana, demo (simulirani) podaci |
| `templates/o_podacima.html` | izvori, formule, pretpostavke, ograničenja, privatnost (vrijednosti iz `config.py`) |
| `templates/dijelovi/soli.html`, `kuca.html` | maskota „Soli" (SVG) i ilustracija kuće na Početnoj |
| `static/css/stil.css` | dizajn sistem; boje, razmaci, sjenke i fontovi definisani samo u `:root` (test to provjerava) |
| `static/js/app.js` | zajedničko: poziv API-ja (`fetch`), formatiranje brojeva i datuma, stubičasti grafikon, prognoza, pamćenje u `localStorage`, navigacija, Početna, bočna kartica „Vaš unos do sada" |
| `static/js/planiram.js` | tok A: forma po koracima, prikaz procjene, SVG grafikon uštede, poređenje položaja |
| `static/js/imam.js` | tok B: sistem, praćenje, SVG grafikoni statistike, tabela mjerenja, demo dugmad |
| `static/fonts/` | font Inter (woff2, latin + latin-ext), servira se lokalno, licenca `OFL.txt` |

**b) Serverska logika (Python)**

| Fajl | Šta radi |
|---|---|
| `app.py` | Flask aplikacija: 9 HTML ruta (2 su preusmjerenja), 8 API ruta, obrada grešaka (`ValueError` → HTTP 400), osvježavanje prognoze pri otvaranju stranice (`obezbijedi_prognozu`) |
| `config.py` | sve postavke: 10 gradova sa koordinatama, PR = 0,80, udio direktne potrošnje 0,70, prag alarma 20 %, prag upozorenja 50 %, interval osvježavanja 60 min, URL-ovi, parametri, nagibi i orijentacije |
| `validacija_unosa.py` | provjera korisničkog unosa: broj u opsegu, poznata lokacija, dozvoljen nagib i orijentacija, datum `GGGG-MM-DD` |
| `kolektor/open_meteo.py` | `preuzmi_prognozu()`, `preuzmi_istoriju()`: HTTP GET ka Open-Meteo (biblioteka Requests), timeout povezivanja 5 s |
| `kolektor/validacija.py` | `provjeri_odgovor()`: provjera odgovora API-ja prije upisa |
| `prikupljanje.py` | `prikupi()`: preuzimanje → sirovi JSON → provjera → upis u bazu (prognoza) |
| `preuzmi_istoriju.py` | `obezbijedi_istoriju()`: ERA5 za 2025, ne preuzima ponovo ono što već postoji u bazi |
| `osvjezavanje.py` | automatsko osvježavanje prognoze za svih 10 gradova svakih 60 min (ili `--jednom`); pri mrežnoj grešci jedan ponovni pokušaj nakon 10 s |
| `obrada/proizvodnja.py` | satna očekivana energija `E = P × (G/1000) × PR × Δt`, zbir po danu/mjesecu/godini, prosjek po satu |
| `obrada/finansije.py` | pokrivenost potrošnje, godišnja ušteda, period povrata, tekst preporuke |
| `obrada/alarm.py` | odstupanje D, alarm (D > 20 %), upozorenje „provjerite unos" (D < −50 %), simulator gubitka |
| `uvezi_sirove.py`, `pregled_baze.py`, `analiza_2025.py` | pomoćne skripte: obnova baze iz sirovih JSON fajlova, pregled baze, ispis godišnje analize u terminal |

**c) Sloj podataka**

| Komponenta | Opis |
|---|---|
| `podaci/solarcheck.db` | SQLite baza (16,9 MB): tabele `preuzimanja`, `satni_podaci`, `mjerenja` (detalji u 2.1). Pristup preko ugrađenog Python modula `sqlite3` (bez ORM-a), parametrizovani SQL upiti |
| `baza/sema.sql`, `baza/baza.py` | `CREATE TABLE` naredbe; konekcija, upis (upsert), čitanje, pretvaranje vremena u zimsko |
| `podaci/sirovi/*.json` | 38 sirovih odgovora API-ja (svaki sa izvorom, lokacijom, tilt, azimuth, vremenom preuzimanja i cijelim odgovorom); služe za provjeru i obnovu baze |
| `localStorage` preglednika | samo izabrani režim, parametri sistema (tok B) i upit posljednje procjene; nikakvi lični podaci |

**d) Eksterni servisi**

| Servis | URL | Za šta |
|---|---|---|
| Open-Meteo Forecast API | `https://api.open-meteo.com/v1/forecast` | satna prognoza za 7 dana (`forecast_days=7`) |
| Open-Meteo Historical Weather API (ERA5) | `https://archive-api.open-meteo.com/v1/archive` | satni podaci za cijelu 2025. (`models=era5`) |

**Kako komuniciraju:**
- preglednik → Flask: HTTP (GET stranice, `fetch()` GET/POST ka `/api/...`, JSON)
- Flask → SQLite: SQL preko `sqlite3`
- Flask / `osvjezavanje.py` → Open-Meteo: HTTP GET preko biblioteke Requests, odgovor u JSON-u
- `osvjezavanje.py` radi kao poseban proces i piše u istu bazu

### 1.3 Tabela tehnologija

Verzije iz `.venv` (`pip freeze`) i sa računara na kom se razvija, 11.12.2026.

| Naziv | Verzija | Tip | Namjena | Gdje se koristi |
|---|---|---|---|---|
| Python | 3.12.6 | jezik | prikupljanje i obrada podataka, server | svi `.py` fajlovi |
| Flask | 3.1.3 | framework | web server, rute, šabloni | `app.py` |
| Jinja2 | 3.1.6 | biblioteka (dio Flaska) | HTML šabloni | `templates/` |
| Werkzeug | 3.1.9 | biblioteka (dio Flaska) | HTTP sloj, razvojni server | `python app.py` |
| Requests | 2.34.2 | biblioteka | HTTP zahtjevi ka Open-Meteo | `kolektor/open_meteo.py`, `prikupljanje.py` |
| SQLite (modul `sqlite3`) | SQLite 3.45.3 | baza podataka | čuvanje preuzimanja, satnih podataka i mjerenja | `baza/baza.py`, `baza/sema.sql` |
| JSON (modul `json`) | ugrađen u Python | format podataka | API odgovori, sirovi fajlovi, Flask API | `prikupljanje.py`, `app.py`, `static/js/` |
| HTML5 | — | jezik (označavanje) | struktura interfejsa | `templates/` |
| CSS3 | — | jezik (stilovi) | dizajn, responzivnost, grafikoni (stubići) | `static/css/stil.css` |
| JavaScript (bez frameworka) | — | jezik | `fetch`, dinamički prikaz, SVG grafikoni, `localStorage` | `static/js/` |
| Inter (font) | NEPOZNATO (fajlovi woff2 u `static/fonts/`) | resurs | tipografija, servira se lokalno | `static/fonts/`, `stil.css` |
| Open-Meteo Forecast API | v1 | eksterni servis | satna prognoza | `config.URL_PROGNOZA` |
| Open-Meteo Historical Weather API (ERA5) | v1 | eksterni servis | istorijski satni podaci 2025 | `config.URL_ISTORIJA` |
| pytest | 9.2.0 | alat za testiranje | automatski testovi (ne ulazi u aplikaciju) | `tests/` |
| VS Code | 1.149.0 | alat za razvoj | editor | — |
| Git | 2.54.0.windows.1 | alat za verzije | istorija izmjena (28 commitova, od 04.12.2026) | repozitorijum |
| GitHub + GitHub Desktop | NEPOZNATO | servis / alat | udaljeni repozitorijum, push | remote `origin` |
| Claude Code (ekstenzija za VS Code) | NEPOZNATO | AI asistent za programiranje | pomoć pri pisanju koda, testova i dokumentacije | `CLAUDE.md` (uputstvo za asistenta) |
| Hosting za demo | nema | — | aplikacija radi lokalno (`python app.py`, 127.0.0.1:5000) | — |

**Eksterni servisi: kako su povezani i zašto su izabrani**
- **Open-Meteo** se poziva običnim HTTP GET zahtjevom sa parametrima `latitude`, `longitude`, `hourly`, `tilt`, `azimuth`, `timezone=Europe/Podgorica` (i `forecast_days=7`, odnosno `start_date`/`end_date`/`models=era5`).
- **Zašto Open-Meteo:**
  - ne traži API ključ, pa u kodu nema tajni;
  - besplatan je za nekomercijalnu upotrebu;
  - daje `global_tilted_irradiance`, zračenje na nagnutu površinu za zadati nagib i orijentaciju, što je tačno `G` iz formule;
  - isti format ima i za prognozu i za istoriju (ERA5).
- **Zašto ERA5:** reanaliza sa satnim podacima za cijelu godinu. `models=era5` je eksplicitno izabran, jer je podrazumijevani „best match" mješavina više modela, a referentni rezultat iz prezentacije je računat na ERA5.

---

## 2. MODEL I TOK PODATAKA

### 2.1 Model baze

Trenutni broj redova (11.12.2026): `preuzimanja` **39**, `satni_podaci` **99.240**, `mjerenja` **1**.

**Tabela `preuzimanja`**: svako preuzimanje sa API-ja, i uspjelo i neuspjelo (istorija rada kolektora).

| Kolona | Tip | Ograničenja / napomena |
|---|---|---|
| id | INTEGER | **PK** |
| izvor | TEXT | npr. „Open-Meteo Forecast API" |
| lokacija | TEXT | |
| lat, lon | REAL | koordinate iz zahtjeva |
| tilt, azimuth | REAL | položaj panela iz zahtjeva |
| preuzeto_utc | TEXT | ISO vrijeme (UTC) |
| uspjesno | INTEGER | 1 = uspjelo, 0 = greška |
| poruka_greske | TEXT | npr. „Podaci nisu preuzeti: Nema veze sa Open-Meteo serverom…" |
| broj_zapisa | INTEGER | broj satnih zapisa u odgovoru |
| putanja_json | TEXT | gdje je sačuvan sirovi odgovor |

Sadržaj: 27 uspješnih prognoza, 1 neuspješna prognoza (bez interneta), 11 uspješnih ERA5 preuzimanja.

**Tabela `satni_podaci`**: satni meteorološki podaci.

| Kolona | Tip | Ograničenja / napomena |
|---|---|---|
| id | INTEGER | **PK** |
| preuzimanje_id | INTEGER | **FK** → `preuzimanja(id)` |
| lokacija | TEXT | NOT NULL |
| vrijeme | TEXT | NOT NULL, zimsko vrijeme UTC+1, npr. `2026-12-04T12:00` |
| tilt, azimuth | REAL | NOT NULL (položaj za koji važi nagnuto zračenje) |
| zracenje_horizontalno | REAL | `shortwave_radiation`, W/m² |
| zracenje_nagnuto | REAL | `global_tilted_irradiance`, W/m² |
| temperatura | REAL | `temperature_2m`, °C |
| oblacnost | REAL | `cloud_cover`, % |
| vjetar | REAL | `wind_speed_10m`, km/h |
| vrsta_podatka | TEXT | NOT NULL, `'prognoza'` ili `'istorijski'` (provjerava `baza.py`) |

- **UNIQUE** `(lokacija, vrijeme, vrsta_podatka, tilt, azimuth)` (automatski indeks `sqlite_autoindex_satni_podaci_1`)
- **INDEX** `idx_satni_lokacija_vrijeme ON satni_podaci (lokacija, vrijeme)`: ubrzava čitanje perioda za jednu lokaciju
- Sadržaj:
  - `istorijski`: 96.360 redova = 11 položaja × 8.760 sati, Podgorica, 01.01.–31.12.2025;
  - `prognoza`: 2.880 redova, 10 gradova, 04.12.–17.12.2026.

**Tabela `mjerenja`**: dnevni unosi korisnika (tok B).

| Kolona | Tip | Ograničenja / napomena |
|---|---|---|
| id | INTEGER | **PK** |
| lokacija | TEXT | NOT NULL |
| snaga_kwp | REAL | NOT NULL |
| tilt, azimuth | REAL | NOT NULL |
| datum | TEXT | NOT NULL, `GGGG-MM-DD` |
| izmjereno_kwh | REAL | NOT NULL |
| vrsta | TEXT | NOT NULL, **CHECK** `vrsta IN ('uneseno', 'simulirano')` |
| ocekivano_kwh | REAL | NOT NULL, procjena u trenutku unosa |
| uneseno_utc | TEXT | NOT NULL |

- **UNIQUE** `(lokacija, snaga_kwp, tilt, azimuth, datum)` (automatski indeks `sqlite_autoindex_mjerenja_1`)
- D i alarm se **ne čuvaju**: računaju se pri čitanju, pa promjena praga odmah važi i za stara mjerenja.
- Nema naloga ni ličnih podataka: „sistem" je samo lokacija + snaga + položaj.

**Upsert i zašto:** upis ide kao `INSERT … ON CONFLICT (…) DO UPDATE SET …`.
- Prognoza se preuzima svakog sata, a sedmodnevne prognoze se preklapaju: isti sat stiže i do 7 puta. Upsert po UNIQUE ključu čuva **samo najnoviju vrijednost** za svaki sat, bez duplikata.
- Za `mjerenja`: novi unos za isti sistem i dan zamjenjuje stari (ispravka greške).
- `tilt` i `azimuth` su `NOT NULL` jer SQLite dvije `NULL` vrijednosti smatra različitim, pa bi se duplikati provukli kroz UNIQUE.

### 2.2 Tok podataka korak po korak

1. **Preuzimanje**
   - **Prognoza:** `osvjezavanje.py` za svih 10 gradova (Podgorica, Nikšić, Bar, Budva, Herceg Novi, Pljevlja, Bijelo Polje, Cetinje, Ulcinj, Kotor) svakih **60 min**, položaj 30°/jug. Dodatno, pri otvaranju stranice `obezbijedi_prognozu()` u `app.py` preuzme prognozu za izabrani grad i položaj ako je posljednji pokušaj stariji od 60 min.
   - **Istorija (ERA5, 2025):** preuzima se jednom po gradu i položaju, kad je prvi put zatražena (`obezbijedi_istoriju()`).
   - **Parametri:** `shortwave_radiation`, `global_tilted_irradiance`, `temperature_2m`, `cloud_cover`, `wind_speed_10m`, uz `tilt`, `azimuth`, `timezone=Europe/Podgorica`.
   - **Timeout:** povezivanje 5 s; čitanje 20 s za prognozu, 60 s za istoriju.
2. **Sirovi zapis:** cijeli odgovor se sačuva u `podaci/sirovi/<grad>_<vrijeme>.json`, i kad nije ispravan.
3. **Validacija** (`kolektor/validacija.py`), odbija se odgovor:
   - koji sadrži `error` (API je sam prijavio grešku);
   - bez `utc_offset_seconds`, bez `hourly`, bez `time` ili sa praznim satima;
   - kojem nedostaje neki parametar, ili niz parametra nije iste dužine kao niz vremena;
   - u kojem je parametar sav `None`;
   - sa **negativnim zračenjem**.

   Neuspjeh se upisuje u `preuzimanja` (`uspjesno=0`, poruka greške).
4. **Čišćenje**
   - **Pojedinačni `None`:** broji se kao nedostajuća vrijednost; pri proračunu `None` ili negativno zračenje daje 0 kWh, a sat se broji u upozorenja (`sati_bez_zracenja`).
   - **Duplikati:** upsert (vidi 2.1).
   - **Vrijeme:** Open-Meteo daje jedan pomak za cijeli odgovor (zimi +1 h, ljeti +2 h). `u_zimsko_vrijeme()` sva vremena pretvara u **zimsko vrijeme UTC+1** pomoću `utc_offset_seconds`. Provjereno na 2025: svih 8.760 sati je jedinstveno.
5. **Upis:** `sacuvaj_preuzimanje()`, pa `sacuvaj_satne_podatke()` (upsert) u SQLite.
6. **Obrada (formule, vidi 2.4):** `obrada/proizvodnja.py` (satna energija, zbir po danu/mjesecu/godini), `obrada/finansije.py`, `obrada/alarm.py`.
7. **Prikaz:**
   - Flask vraća JSON; JavaScript crta kartice, stubiće i SVG grafikone.
   - Svaki broj nosi oznaku vrste: `meteoroloski` (izvor + period + vrijeme preuzimanja), `procjena` ili `simulirano`.

**Kad API ne radi:**
- Preuzimanje se bilježi kao neuspješno. `osvjezavanje.py` pokuša još jednom nakon 10 s i nastavlja sa sljedećim gradom.
- Stranice koriste **posljednje sačuvane podatke** uz upozorenje: „Posljednje osvježavanje podataka nije uspjelo. Prikazani su posljednji sačuvani podaci, preuzeti …" ili „Podaci su stari N h".
- Za položaj kojeg nema u bazi koriste se podaci za **30°/jug**, uz napomenu korisniku.
- Ako podataka nema ni u bazi: HTTP 503 i poruka. Brojevi se **nikad ne izmišljaju**.
- U bazi je zabilježen jedan stvarni takav slučaj: „Podaci nisu preuzeti: Nema veze sa Open-Meteo serverom (provjerite internet konekciju)."

### 2.3 API dokumentacija

Primjeri odgovora su **stvarno pokrenuti** 11.12.2026. nad pravom bazom (Flask test klijent) i skraćeni (`…`).
Greške uvijek imaju oblik `{"greska": "poruka"}`. Svaki `ValueError` iz provjere unosa postaje **400**.

**Zajednički parametri sistema** (provjera u `validacija_unosa.py`):

| Parametar | Tip | Dozvoljeno |
|---|---|---|
| `lokacija` | tekst | jedan od 10 gradova iz `config.LOKACIJE` |
| `snaga` / `snaga_kwp` | broj (zarez ili tačka) | 0,1 – 100 kWp |
| `tilt` | broj | 0, 10, 20, 30, 40 (podrazumijevano 30) |
| `orijentacija` | tekst | jug, jugoistok, jugozapad, istok, zapad (podrazumijevano jug) |

**HTML stranice**

| Metoda | Adresa | Parametri | Odgovor |
|---|---|---|---|
| GET | `/` | — | 200, HTML (Početna) |
| GET | `/planiram/unos` | opciono svi ulazi toka A (popunjavanje forme) | 200, HTML |
| GET | `/planiram/rezultati` | `lokacija, snaga_kwp, tilt, orijentacija, godisnja_potrosnja_kwh, cijena_kwh, cijena_sistema` (čita ih JS) | 200, HTML; bez parametara prikazuje prazno stanje |
| GET | `/imam/sistem` | opciono `lokacija, snaga_kwp, tilt, orijentacija` | 200, HTML |
| GET | `/imam/pracenje` | `lokacija, snaga_kwp, tilt, orijentacija` (ili iz `localStorage`) | 200, HTML |
| GET | `/imam/statistika` | isto | 200, HTML |
| GET | `/o-podacima` | — | 200, HTML (vrijednosti iz `config.py`) |
| GET | `/analiza` | — | **301** → `/planiram/unos` (stara adresa) |
| GET | `/pracenje` | — | **301** → `/imam/pracenje` (stara adresa) |
| — | nepostojeća adresa | — | 404 (Flask) |

**API rute (JSON)**

**1. `GET /api/lokacije`**: gradovi i dozvoljeni položaji. Bez parametara.
```json
{"lokacije": [{"naziv": "Podgorica", "lat": 42.44, "lon": 19.26}, {"naziv": "Nikšić", "lat": 42.77, "lon": 18.94}, "… još 8"],
 "nagibi": [0, 10, 20, 30, 40], "orijentacije": ["jug", "jugoistok", "jugozapad", "istok", "zapad"],
 "napomena": "Koordinate gradova su približne (centar grada)."}
```

**2. `GET /api/status?lokacija=Podgorica`**: stanje posljednjeg preuzimanja prognoze (Početna). Po potrebi osvježi prognozu (30°/jug).
```json
{"lokacija": "Podgorica", "izvor": "Open-Meteo Forecast API", "status": "OK", "broj_zapisa": 168,
 "preuzeto_utc": "2026-12-11T09:43:22.024048+00:00", "posljednje_uspjesno_utc": "2026-12-11T09:43:22.024048+00:00",
 "poruka_greske": null, "upozorenje": null}
```
- `status` je `OK`, `GRESKA` ili `NEMA_PODATAKA`.
- Greška: 400 „Nepoznata lokacija. Izaberite grad sa liste."

**3. `GET /api/prognoza?lokacija=Podgorica&snaga=5&tilt=30&orijentacija=jug`**: satna i dnevna očekivana proizvodnja za 7 dana.
```json
{"lokacija": "Podgorica", "snaga_kwp": 5.0, "tilt": 30, "orijentacija": "jug", "azimuth": 0,
 "meteoroloski": {"oznaka": "meteoroloski", "izvor": "Open-Meteo Forecast API",
                  "period": "2026-12-11T00:00 – 2026-12-17T23:00", "preuzeto_utc": "2026-12-11T09:43:22.024048+00:00"},
 "napomena": null, "upozorenje": null,
 "sati": [{"vrijeme": "2026-12-11T00:00", "meteoroloski": {"zracenje_nagnuto_wm2": 0.0, "zracenje_horizontalno_wm2": 0.0,
           "temperatura_c": 1.2, "oblacnost_posto": 61.0, "vjetar_kmh": 3.4}, "procjena": {"ocekivano_kwh": 0.0}}, "… još 167"],
 "dnevno": {"oznaka": "procjena", "dani": [{"datum": "2026-12-11", "ocekivano_kwh": 1.22}, {"datum": "2026-12-12", "ocekivano_kwh": 16.88}, "… još 5"]}}
```
Greške:
- 400: „Polje „Snaga sistema (kWp)" mora biti između 0,1 i 100.", „Nagib mora biti jedan od: 0, 10, 20, 30, 40 stepeni.", „Orijentacija mora biti jedna od: jug, jugoistok, jugozapad, istok, zapad."
- 503: „Za ovu lokaciju još nema sačuvane prognoze, a preuzimanje trenutno nije uspjelo. Pokušajte ponovo za nekoliko minuta."

**4. `POST /api/procjena`**: godišnja procjena (tok A).
- Tijelo (JSON): sistem + `godisnja_potrosnja_kwh` (1 – 100.000), `cijena_kwh` (0,01 – 2 €), `cijena_sistema` (100 – 1.000.000 €).

```json
zahtjev: {"lokacija": "Podgorica", "snaga_kwp": 5, "tilt": 30, "orijentacija": "jug",
          "godisnja_potrosnja_kwh": 6000, "cijena_kwh": 0.10, "cijena_sistema": 5000}
odgovor: {"ulazi": {…},
 "meteoroloski": {"oznaka": "meteoroloski", "izvor": "Open-Meteo Historical Weather API (ERA5)", "broj_sati": 8760,
                  "sati_bez_zracenja": 0, "period": "2025-01-01T00:00 – 2025-12-31T23:00", "preuzeto_utc": "2026-12-04T10:20:19.565401+00:00"},
 "napomena": null,
 "procjena": {"oznaka": "procjena", "godisnja_proizvodnja_kwh": 6818.75,
   "mjesecna_proizvodnja": [{"mjesec": "2025-01", "kwh": 270.65}, {"mjesec": "2025-02", "kwh": 396.71}, "… još 10"],
   "prosjek_po_satu_kwh": [0.0, 0.0, "… još 22"],
   "odnos_proizvodnje_i_potrosnje_posto": 113.65, "godisnja_usteda_eur": 477.31, "period_povrata_god": 10.48,
   "preporuka": "Visok energetski potencijal",
   "pretpostavke": {"pr": 0.8, "udio_direktne_potrosnje": 0.7, "godina_podataka": 2025}}}
```
Greške:
- 400: „Zahtjev mora biti JSON objekat.", „Polje „Godišnja potrošnja (kWh)" mora biti broj (npr. 5 ili 5,5)." i ostale provjere opsega
- 503: „Istorijski meteorološki podaci trenutno nisu dostupni. Pokušajte ponovo za nekoliko minuta."

**5. `GET /api/poredjenje?lokacija=Podgorica&snaga=5&tilt=30&orijentacija=jug`**: poređenje 9 položaja (5 nagiba + 5 orijentacija).
```json
{"lokacija": "Podgorica", "godina_podataka": 2025, "napomena": null, "meteoroloski": {…},
 "procjena": {"oznaka": "procjena",
   "nagibi": [{"tilt": 0, "orijentacija": "jug", "godisnja_proizvodnja_kwh": 6039.45, "u_odnosu_na_izabrano_posto": -11.4,
               "izabrano": false, "najbolje": false, "broj_sati": 8760}, "… još 4"],
   "orijentacije": [{"tilt": 30, "orijentacija": "jug", "godisnja_proizvodnja_kwh": 6818.75, "izabrano": true, "najbolje": true}, "… još 4"],
   "najbolje": {"tilt": 30, "orijentacija": "jug", "godisnja_proizvodnja_kwh": 6818.75}}}
```
Greške: 400 (provjera unosa), 503 kad nijedan položaj nema podatke. Ako neki položaji nedostaju: `napomena` „Za N od 9 položaja podaci trenutno nisu dostupni."

**6. `POST /api/pracenje`**: očekivano vs. izmjereno za jedan dan + alarm.
- Tijelo (JSON): sistem + `datum` (`GGGG-MM-DD`) + **ili** `izmjereno_kwh` (0 – snaga × 24) **ili** `simuliraj_gubitak` (0 – 100 %).
- Unos se čuva u `mjerenja`, osim za budući dan i za rezervni položaj 30°/jug.

```json
zahtjev: {"lokacija": "Podgorica", "snaga_kwp": 5, "tilt": 30, "orijentacija": "jug", "datum": "2026-12-12", "simuliraj_gubitak": 30}
odgovor: {"datum": "2026-12-12", "meteoroloski": {"izvor": "Open-Meteo Forecast API", "period": "2026-12-12T00:00 – 2026-12-12T23:00", …},
 "ocekivano": {"oznaka": "procjena", "kwh": 16.88},
 "izmjereno": {"oznaka": "simulirano", "kwh": 11.82, "napomena": "Simulirano - nije stvarno mjerenje."},
 "alarm": {"status": "ALARM", "D": 29.98, "prag": 20, "provjeri_unos": false,
           "poruka": "ALARM: proizvodnja je 30 % manja od očekivane. Provjerite sistem."},
 "statistika": {"sacuvano": false, "razlog": "Simulacije za buduće dane se ne čuvaju u statistiku."},
 "napomena": null, "upozorenje": null}
```
Greške:
- 400:
  - „Unesite ili izmjerenu proizvodnju (izmjereno_kwh) ili procenat simuliranog gubitka (simuliraj_gubitak), ne oba."
  - „Izmjerena proizvodnja se ne može unijeti za budući dan."
  - „Datum mora biti u formatu GGGG-MM-DD, npr. 2026-12-04."
- 404: „Za izabrani datum nema meteoroloških podataka u bazi. Izaberite datum iz perioda za koji postoje podaci (npr. narednih 7 dana)."

**7. `GET /api/mjerenja?lokacija=Podgorica&snaga=5&tilt=30&orijentacija=jug&dana=30`**: sačuvana mjerenja za 7 ili 30 dana. D i status se računaju pri čitanju.
```json
{"period": {"od": "2026-11-12", "do": "2026-12-11", "dana": 30}, "prag": 20,
 "mjerenja": [{"datum": "2026-12-08", "ocekivano": {"oznaka": "procjena", "kwh": 13.84},
               "izmjereno": {"oznaka": "uneseno", "kwh": 12.0}, "D": 13.29, "status": "OK", "provjeri_unos": false}],
 "ukupno": {"dana_sa_unosom": 1, "alarma": 0, "dana_bez_alarma": 1, "simuliranih": 0}}
```
Greške: 400 „Period može biti 7 ili 30 dana." i provjere sistema.

**8. `POST /api/mjerenja/obrisi-simulirana`**: briše **samo** simulirane unose jednog sistema.
- Tijelo: sistem (`lokacija, snaga_kwp, tilt, orijentacija`).
- Odgovor: `{"obrisano": 6, "vrsta": "simulirano"}`. Broj 6 je iz provjere u pregledniku 11.12.2026: šest demo unosa je obrisano, a stvarni unos je ostao.
- Greške: 400 „Zahtjev mora biti JSON objekat.", „Nepoznata lokacija. Izaberite grad sa liste."

### 2.4 Formule sa stvarnim rezultatom (Podgorica, 5 kWp, 30°, jug)

**Očekivana satna energija** (`obrada/proizvodnja.py`): `E = P × (G / 1000) × PR × Δt`
- P = 5 kWp, G = `global_tilted_irradiance` (W/m²), PR = 0,80, Δt = 1 h.
- Primjer sa stranice O podacima: 5 kWp, 800 W/m² → **3,20 kWh** za taj sat.

**Godišnja proizvodnja** = zbir satnih E za 8.760 sati ERA5 (2025) = **6.818,75 kWh** (isti broj kao referenca iz prezentacije; 0 sati bez zračenja).

| Mjesec | jan | feb | mar | apr | maj | jun | jul | avg | sep | okt | nov | dec |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kWh | 270,65 | 396,71 | 517,93 | 665,45 | 692,85 | **893,58** | 822,94 | 760,31 | 674,12 | 467,67 | 280,95 | 375,59 |

**Finansije** (potrošnja 6.000 kWh, 0,10 €/kWh, sistem 5.000 €), `obrada/finansije.py`:
- pokrivenost = 6.818,75 / 6.000 × 100 = **113,65 %** → preporuka „Visok energetski potencijal" (granice: ≥ 100 % visok, ≥ 70 % dobar, ≥ 40 % umjeren, inače nizak)
- ušteda = min(6.818,75 × 0,70; 6.000) × 0,10 = min(4.773,13; 6.000) × 0,10 = **477,31 €** (udio 0,70 je pretpostavka)
- povrat = 5.000 / 477,31 = **10,48 god.** (na ekranu 10,5 god.)

**Odstupanje i alarm** (`obrada/alarm.py`): `D = (E_očekivano − E_izmjereno) / E_očekivano × 100`
- **ALARM** ako je D > 20 % i E_očekivano > 0.
- **Upozorenje „provjerite unos"** (nije alarm) ako je D < −50 %.
- Stvarni primjer (prognoza za 12.12.2026): očekivano 16,88 kWh, simulirani gubitak 30 % → izmjereno 11,82 kWh → D = 29,98 % → **ALARM**.
- Stvarni primjer iz baze (08.12.2026): očekivano 13,84 kWh, uneseno 12,00 kWh → D = 13,29 % → **OK**.

**Poređenje položaja** (2025, 5 kWp):

| Nagib (jug) | 0° | 10° | 20° | **30°** | 40° |
|---|---|---|---|---|---|
| kWh | 6.039,45 | 6.447,06 | 6.709,07 | **6.818,75** | 6.774,26 |
| u odnosu na 30° | −11,4 % | −5,5 % | −1,6 % | 0 | −0,7 % |

| Orijentacija (30°) | **jug** | jugoistok | jugozapad | istok | zapad |
|---|---|---|---|---|---|
| kWh | **6.818,75** | 6.569,29 | 6.407,42 | 5.746,42 | 5.515,28 |
| u odnosu na jug | 0 | −3,7 % | −6,0 % | −15,7 % | −19,1 % |

---

## 3. KORISNIČKI ZAHTJEVI I USE CASES

### 3.1 Zahtjevi

| ID | Zahtjev | Tip | Opis | Status | Dokaz |
|---|---|---|---|---|---|
| FZ-01 | Izbor režima | funkcionalni | Početna nudi „Planiram ugradnju" i „Već imam panele"; izbor se pamti u `localStorage` | ispunjen | `templates/pocetna.html`, `static/js/app.js`, `test_pocetna_vodi_u_oba_toka` |
| FZ-02 | Preuzimanje prognoze | funkcionalni | satna prognoza za 7 dana sa Open-Meteo za 10 gradova | ispunjen | `prikupljanje.py`, `kolektor/open_meteo.py`, `tests/test_open_meteo.py` |
| FZ-03 | Automatsko osvježavanje | funkcionalni | svakih 60 min (`osvjezavanje.py`) i pri otvaranju stranice ako su podaci stariji od 60 min | ispunjen | `osvjezavanje.py`, `tests/test_osvjezavanje.py`, `test_stara_prognoza_se_osvjezava` |
| FZ-04 | Istorijski podaci ERA5 | funkcionalni | satni podaci za 2025, jednom po položaju, bez ponovnog preuzimanja | ispunjen | `preuzmi_istoriju.py`, `tests/test_istorija.py`; baza: 11 × 8.760 sati |
| FZ-05 | Validacija API odgovora | funkcionalni | odbija neispravan odgovor (polja, dužine, None, negativno zračenje) | ispunjen | `kolektor/validacija.py`, `tests/test_validacija.py` |
| FZ-06 | Čuvanje u bazu | funkcionalni | SQLite, upsert, zimsko vrijeme UTC+1 | ispunjen | `baza/`, `tests/test_baza.py` |
| FZ-07 | Unos budućeg sistema | funkcionalni | forma u 3 koraka sa provjerom unosa | ispunjen | `/planiram/unos`, `validacija_unosa.py`, `test_unos_ima_tri_koraka_i_salje_na_rezultate` |
| FZ-08 | Godišnja procjena | funkcionalni | proizvodnja godišnja i po mjesecima, pokrivenost, ušteda, povrat, preporuka | ispunjen | `/api/procjena`, `tests/test_finansije.py`, `tests/test_proizvodnja.py` (6.818,75 kWh; 477,31 €) |
| FZ-09 | Poređenje položaja | funkcionalni | 9 kombinacija nagiba i orijentacije, pokreće se na klik | ispunjen | `/api/poredjenje`, testovi u `tests/test_api.py` |
| FZ-10 | Prognoza proizvodnje 7 dana | funkcionalni | dnevna očekivana proizvodnja (tok A i B) | ispunjen | `/api/prognoza` |
| FZ-11 | Podaci o sistemu (tok B) | funkcionalni | grad, kWp, nagib, orijentacija; prenose se adresom i pamte u pregledniku | ispunjen | `/imam/sistem`, `test_sistem_salje_na_pracenje_i_upozorava_bez_pamcenja` |
| FZ-12 | Praćenje i alarm | funkcionalni | unos dnevne proizvodnje, D, alarm D > 20 %, upozorenje D < −50 % | ispunjen | `/api/pracenje`, `tests/test_alarm.py` |
| FZ-13 | Simulator gubitka | funkcionalni | simulirana „izmjerena" proizvodnja za test alarma, uvijek označena `simulirano` | ispunjen | `obrada/alarm.py`, `test_simulator_nosi_oznaku_simulirano` |
| FZ-14 | Statistika 7/30 dana | funkcionalni | grafikoni očekivano/izmjereno, D po danima, tabela | ispunjen | `/imam/statistika`, `/api/mjerenja` |
| FZ-15 | Demo podaci | funkcionalni | dugme upisuje 7 simuliranih unosa; dugme briše samo simulirane | ispunjen | `static/js/imam.js`, `test_brisanje_simuliranih_ne_dira_stvarne_unose` |
| FZ-16 | Stranica O podacima | funkcionalni | izvori, formule, pretpostavke, ograničenja, privatnost; vrijednosti iz `config.py` | ispunjen | `/o-podacima`, `test_o_podacima_prati_config` |
| FZ-17 | Oznake vrste podatka | funkcionalni | `meteoroloski` / `procjena` / `simulirano` u bazi, API-ju i interfejsu | ispunjen | odgovori u 2.3, CHECK u `mjerenja` |
| FZ-18 | Rad bez interneta | funkcionalni | posljednji sačuvani podaci + upozorenje; rezervni položaj 30°/jug; bez izmišljenih brojeva | ispunjen | `test_ne_cuva_kad_je_ocekivanje_za_drugi_polozaj`, zapis greške u `preuzimanja` |
| NFZ-01 | Performanse | nefunkcionalni | lokalni odgovor do 3 s | djelimično | stranice 4–18 ms, API 0–128 ms; poređenje iz baze 1,1 s. Izuzetak: prvo poređenje za novi grad je trajalo 14 s (README, mjerenje 08.12.2026) |
| NFZ-02 | Pouzdanost | nefunkcionalni | isti ulazi daju iste rezultate | ispunjen | README: 10 istih zahtjeva = 10 identičnih odgovora; rezultat = prezentacija |
| NFZ-03 | Otpornost | nefunkcionalni | greške mreže ne ruše aplikaciju | ispunjen | `osvjezavanje.py` (ponovni pokušaj, nastavak sa sljedećim gradom), testovi sa lažnim API-jem |
| NFZ-04 | Upotrebljivost | nefunkcionalni | dva toka, forma u koracima, poruke na našem jeziku, radi na telefonu | ispunjen | snimci ekrana, `stil.css` (media upiti) |
| NFZ-05 | Pristupačnost | nefunkcionalni | labele, fokus, kontrast ≥ 4,5:1, alarm nije samo boja, „smanji animacije" | ispunjen (osnovno) | `test_svako_polje_ima_labelu`, `test_pracenje_alarm_nije_samo_boja` |
| NFZ-06 | Privatnost i sigurnost | nefunkcionalni | bez naloga i API ključeva; font lokalno; potrošnja i cijene se ne čuvaju; parametrizovan SQL; provjera svakog unosa | ispunjen | `test_fontovi_lokalno_bez_google_servera`, `test_unos_iz_adrese_je_bezbjedan` |
| NFZ-07 | Održavanje | nefunkcionalni | postavke u `config.py`, kratki moduli, komentari na našem jeziku, automatski testovi | ispunjen | 155 testova (poglavlje 5) |
| NFZ-08 | Dizajn sistem | nefunkcionalni | boje, razmaci i sjenke samo u `:root` | ispunjen | `test_css_boje_samo_u_root` |

### 3.2 Akteri

| Akter | Opis |
|---|---|
| **A1 — Korisnik koji planira ugradnju** | domaćinstvo koje razmišlja o panelima; unosi grad, snagu, položaj, potrošnju i cijene |
| **A2 — Korisnik koji ima panele** | domaćinstvo sa postojećim sistemom; unosi parametre sistema i dnevnu proizvodnju |
| **A3 — Sistem za automatsko osvježavanje** | proces `osvjezavanje.py` (i osvježavanje pri otvaranju stranice) |
| **A4 — Open-Meteo API** | eksterni servis koji daje prognozu i ERA5 podatke |

### 3.3 Use case-ovi po akterima

| ID | Naziv | Glavni akter | Sporedni akter |
|---|---|---|---|
| UC-01 | Izbor režima rada | A1, A2 | — |
| UC-02 | Unos podataka o budućem sistemu | A1 | — |
| UC-03 | Pregled godišnje procjene i isplativosti | A1 | A4 (ako podataka za položaj nema u bazi) |
| UC-04 | Poređenje položaja panela | A1 | A4 |
| UC-05 | Pregled prognoze proizvodnje za 7 dana | A1, A2 | A4 |
| UC-06 | Unos podataka o postojećem sistemu | A2 | — |
| UC-07 | Provjera dnevne proizvodnje (alarm) | A2 | A4 |
| UC-08 | Simulacija gubitka i demo podaci | A2 | — |
| UC-09 | Pregled statistike 7/30 dana | A2 | — |
| UC-10 | Automatsko osvježavanje prognoze | A3 | A4 |
| UC-11 | Preuzimanje istorijskih podataka (ERA5) | A3 / sistem na zahtjev korisnika | A4 |
| UC-12 | Pregled izvora, formula i ograničenja | A1, A2 | — |

### 3.4 Scenariji

**UC-01 Izbor režima rada**
- Preduslovi: aplikacija je pokrenuta.
- Glavni tok:
  1. Korisnik otvara `/`.
  2. Bira „Planiram ugradnju panela" ili „Već imam panele".
  3. Izbor se pamti u `localStorage`, korisnik ide na `/planiram/unos` ili `/imam/sistem`.
- Alternativni tokovi:
  - (a) Režim je ranije izabran: Početna nudi „Nastavi".
  - (b) Preglednik ne dozvoljava pamćenje: link i dalje radi, samo se izbor ne pamti.
  - (c) „Promijeni režim" briše izbor.
- Rezultat: korisnik je u svom toku.
- Zahtjevi: FZ-01, NFZ-04, NFZ-06.

**UC-02 Unos podataka o budućem sistemu**
- Preduslovi: UC-01 (režim „planiram").
- Glavni tok:
  1. Korak 1: grad.
  2. Korak 2: snaga (kWp), nagib, orijentacija.
  3. Korak 3: godišnja potrošnja, cijena kWh, cijena sistema.
  4. „Izračunaj procjenu" vodi na `/planiram/rezultati?...`.
- Alternativni tokovi:
  - (a) Broj van opsega ili nije broj: poruka ispod polja, korak se ne mijenja.
  - (b) „Nazad" vraća na prethodni korak.
  - (c) „Izmijeni unos" sa rezultata vraća popunjenu formu.
- Rezultat: ulazi su u adresi.
- Zahtjevi: FZ-07, NFZ-04, NFZ-05.

**UC-03 Pregled godišnje procjene**
- Preduslovi: UC-02.
- Glavni tok:
  1. JS šalje `POST /api/procjena`.
  2. Server provjerava unos i čita ERA5 2025 za položaj (ako ga nema, preuzima ga jednom).
  3. Računa satnu E, zbir po mjesecima i godišnji, pa finansije.
  4. Prikazuju se 4 kartice, preporuka, grafikon po mjesecima i grafikon uštede sa povratom.
- Alternativni tokovi:
  - (a) API ne radi, a položaja nema u bazi: procjena za 30°/jug uz napomenu.
  - (b) Nema podataka ni za 30°/jug: 503, poruka i dugme „Pokušaj ponovo", bez brojeva.
  - (c) Neispravan unos u adresi: 400 i poruka.
- Rezultat: npr. 6.818,75 kWh; 113,7 %; 477,31 €; 10,5 god.
- Zahtjevi: FZ-04, FZ-08, FZ-17, FZ-18.

**UC-04 Poređenje položaja**
- Preduslovi: UC-03.
- Glavni tok:
  1. Korisnik klikne „Uporedi položaje" (poruka: prvi put može trajati do 30 s).
  2. `GET /api/poredjenje` računa 9 položaja.
  3. Prikazuju se trake sa kWh i % u odnosu na izbor, uz oznaku „najviše".
- Alternativni tokovi:
  - (a) Prva mrežna greška: ostali položaji se čitaju samo iz baze, uz napomenu koliko ih nedostaje.
  - (b) Nijedan položaj nema podatke: 503.
- Rezultat: npr. 30°/jug je najbolji za Podgoricu.
- Zahtjevi: FZ-09, NFZ-01.

**UC-05 Prognoza za 7 dana**
- Preduslovi: izabran sistem (tok A ili B).
- Glavni tok:
  1. `GET /api/prognoza`.
  2. Server osvježi prognozu ako je starija od 60 min.
  3. Računa satnu i dnevnu E.
  4. Crta se stubičasti grafikon (najveći dan sa natpisom „najviše").
- Alternativni tokovi:
  - (a) Osvježavanje ne uspije: stari podaci uz upozorenje o starosti.
  - (b) Nema podataka za položaj: 30°/jug uz napomenu.
  - (c) Nema ništa: 503.
- Rezultat: npr. 11.12. 1,22 kWh; 12.12. 16,88 kWh.
- Zahtjevi: FZ-02, FZ-03, FZ-10, FZ-18.

**UC-06 Unos podataka o postojećem sistemu**
- Preduslovi: UC-01 (režim „imam").
- Glavni tok:
  1. Grad, snaga, nagib, orijentacija.
  2. „Sačuvaj i prati sistem" pamti sistem u `localStorage` i vodi na `/imam/pracenje?...`.
- Alternativni tokovi:
  - (a) Neispravna snaga: poruka.
  - (b) Privatni režim: upozorenje da se sistem neće zapamtiti, ali praćenje radi preko adrese.
  - (c) „Zaboravi sistem" briše sačuvani sistem.
- Rezultat: sistem je izabran.
- Zahtjevi: FZ-11, NFZ-06.

**UC-07 Provjera dnevne proizvodnje**
- Preduslovi: UC-06; za dan postoje meteorološki podaci.
- Glavni tok:
  1. Korisnik bira dan (ispod polja piše npr. „petak, 11.12.2026.").
  2. Unosi izmjerenu proizvodnju (kWh) i klikne „Provjeri".
  3. `POST /api/pracenje` računa očekivano i D.
  4. Prikazuje se status OK / ALARM (ikona + tekst + boja) i tri kartice.
  5. Unos se čuva u `mjerenja`.
- Alternativni tokovi:
  - (a) Budući dan sa izmjerenim: 400.
  - (b) Nema podataka za dan: 404.
  - (c) D < −50 %: žuto upozorenje „Provjerite unos".
  - (d) Očekivanje za rezervni položaj: unos se ne čuva, uz objašnjenje.
  - (e) Novi unos za isti dan zamjenjuje stari.
- Rezultat: npr. 08.12.: 13,84 / 12,00 kWh, D = 13,3 %, OK.
- Zahtjevi: FZ-12, FZ-17, FZ-18.

**UC-08 Simulacija gubitka i demo podaci**
- Preduslovi: UC-06.
- Glavni tok (pojedinačno):
  1. Na Praćenju „Simuliraj gubitak" (npr. 30 %).
  2. Izmjereno = očekivano × (1 − 0,30), oznaka `simulirano`.
- Glavni tok (demo):
  1. Na Statistici „Popuni demo podatke (simulirano)" upisuje 7 dana sa gubicima 3, 8, 12, 25, 5, 35, 10 %.
  2. Na grafikonima su ti dani šrafirani i označeni „sim.".
  3. „Obriši simulirane unose" (uz potvrdu) briše samo simulirane.
- Alternativni tokovi:
  - (a) Dan sa stvarnim unosom se preskače.
  - (b) Dan bez meteoroloških podataka se navodi kao neupisan.
- Rezultat: npr. 6 upisanih, 1 preskočen (08.12.), 1 alarm (35 %).
- Zahtjevi: FZ-13, FZ-15, FZ-17.

**UC-09 Statistika 7/30 dana**
- Preduslovi: UC-06.
- Glavni tok:
  1. `GET /api/mjerenja?dana=7`.
  2. Prikazuju se kartice (dana sa alarmom / bez alarma / sa unosom), grafikon očekivano vs. izmjereno, grafikon D sa granicom 20 % i tabela.
  3. Prekidač mijenja period na 30 dana.
- Alternativni tokovi:
  - (a) Nema mjerenja: prazno stanje sa linkom „Unesi prvo mjerenje".
  - (b) Server ne radi: poruka greške.
- Rezultat: pregled rada sistema.
- Zahtjevi: FZ-14, NFZ-05.

**UC-10 Automatsko osvježavanje prognoze**
- Preduslovi: pokrenut `python osvjezavanje.py`, ili korisnik otvori stranicu.
- Glavni tok:
  1. Za svaki od 10 gradova: preuzimanje, sirovi JSON, validacija, upsert u bazu, zapis u `preuzimanja`.
  2. Čeka 60 min, pa ponavlja.
- Alternativni tokovi:
  - (a) Mrežna greška: jedan ponovni pokušaj nakon 10 s, pa zapis neuspjeha i sljedeći grad.
  - (b) Neispravan odgovor: zapis neuspjeha, podaci se ne upisuju.
  - (c) Neočekivana greška (npr. zaključana baza) ne zaustavlja ostale gradove.
- Rezultat: svježa prognoza u bazi.
- Zahtjevi: FZ-02, FZ-03, FZ-05, FZ-06, NFZ-03.

**UC-11 Preuzimanje istorijskih podataka (ERA5)**
- Preduslovi: zatražen položaj kojeg nema u bazi (UC-03, UC-04), ili `python preuzmi_istoriju.py`.
- Glavni tok:
  1. Provjera broja sati u bazi (treba 8.760).
  2. Ako ih nema dovoljno: preuzimanje cijele 2025. (`models=era5`), sirovi JSON, validacija, upis.
- Alternativni tokovi:
  - (a) Podaci već postoje: ništa se ne preuzima.
  - (b) Greška: zapis neuspjeha; poziv prelazi na rezervni položaj.
- Rezultat: 8.760 sati za položaj.
- Zahtjevi: FZ-04, FZ-05, FZ-06.

**UC-12 Pregled izvora i formula**
- Preduslovi: —
- Glavni tok: `/o-podacima` prikazuje izvore, parametre, tri vrste podataka, formule sa primjerima (računatim funkcijama aplikacije), pretpostavke, ograničenja i privatnost.
- Rezultat: korisnik zna odakle su brojevi.
- Zahtjevi: FZ-16, FZ-17.

---

## 4. TRENUTNA OGRANIČENJA

| Ograničenje | Zašto je bitno | Šta bi se unaprijedilo / dodalo |
|---|---|---|
| Prognoza i ERA5 nisu senzor (ERA5 mreža 0,25°, oko 20 × 28 km u Crnoj Gori) | ne vide lokalnu sjenu, prašinu, snijeg ni kvar | povezivanje sa invertorom (stvarna mjerenja) ili lokalnim senzorom zračenja |
| PR = 0,80 je pretpostavka, ista za svaki sat | gubici zavise od temperature panela, invertora, starosti | PR zavisan od temperature (parametar `temperature_2m` već postoji u bazi) |
| Finansijski model je pojednostavljen (udio 70 % je pretpostavka, višak u mreži bez uštede) | nema tarifa, rasta cijene struje, održavanja, slabljenja panela, kamate | unos tarifa, godišnji pad snage, neto mjerenje (višak u mrežu) |
| Godišnja procjena koristi samo 2025. | jedna godina može biti sunčanija ili oblačnija od prosjeka | višegodišnji prosjek ERA5 |
| Samo 10 gradova i fiksni položaji (0–40°, 5 orijentacija) | korisnik van tih gradova i položaja dobija približnu procjenu | izbor tačke na mapi; više položaja (uz ograničenje rasta baze) |
| ERA5 je u bazi samo za Podgoricu (11 položaja) | prvi zahtjev za drugi grad ili položaj čeka preuzimanje (poređenje do 14 s) | unaprijed preuzeti podatke za sve gradove (npr. noćno) |
| „Izmjerena" proizvodnja se unosi ručno ili simulira | nema automatskog praćenja | uvoz iz aplikacije invertora (CSV ili API) |
| Alarm ne potvrđuje kvar | oblačniji dan od prognoze daje isto odstupanje | alarm tek nakon više uzastopnih dana; poređenje sa ERA5 kad postane dostupan (kašnjenje oko 5 dana) |
| Mjerenja su zajednička za isti sistem (bez naloga) | dva korisnika sa istim parametrima vide i mijenjaju ista mjerenja | jednostavan nalog ili tajni ključ sistema |
| Vrijeme je UTC+1 cijele godine | ljeti je prikazani sat za jedan manji od sata na zidu | prikaz u lokalnom vremenu, a čuvanje i dalje u UTC+1 |
| Flask razvojni server, nema javnog hostinga | aplikacija radi samo lokalno | produkcioni server (npr. Waitress) i hosting za demo |
| `osvjezavanje.py` treba pokrenuti ručno | bez njega se prognoza osvježava samo kad neko otvori stranicu | Windows Task Scheduler (`--jednom`) ili servis; da li je to podešeno: NEPOZNATO |
| Polje za datum zavisi od jezika preglednika | prikazuje npr. 12/11/2026 | ispod polja se već ispisuje naš format; potpuno rješenje: sopstveni izbor datuma |

---

## 5. TESTIRANJE I PERFORMANSE

**Pokretanje:** `python -m pytest`. Testovi ne koriste internet: baza je privremena, a Open-Meteo je zamijenjen lažnom funkcijom.

| Fajl | Broj test funkcija | Broj testova (sa parametrizacijom) | Šta pokriva |
|---|---|---|---|
| `tests/test_alarm.py` | 11 | 11 | D, prag 20 %, granični slučajevi, upozorenje D < −50 %, simulator |
| `tests/test_api.py` | 38 | 57 | sve API rute, greške unosa, rezervni položaj, čuvanje mjerenja, brisanje simuliranih, osvježavanje |
| `tests/test_baza.py` | 10 | 10 | upis, upsert, zimsko vrijeme, CHECK, mjerenja |
| `tests/test_finansije.py` | 5 | 8 | ušteda 477,31 €, povrat, preporuka |
| `tests/test_istorija.py` | 4 | 4 | ERA5: 8.760 sati, drugi put iz baze, drugi položaj se preuzima, greška se bilježi |
| `tests/test_open_meteo.py` | 5 | 5 | greške mreže: nema interneta, timeout povezivanja i čitanja, HTTP greška servera, poruke |
| `tests/test_osvjezavanje.py` | 4 | 4 | jedan ponovni pokušaj pri grešci mreže, bez ponovnog pokušaja za loš odgovor, jedan grad padne a ostali nastave |
| `tests/test_proizvodnja.py` | 9 | 9 | formula E, agregacija, None i negativno zračenje |
| `tests/test_stranice.py` | 23 | 38 | stranice, labele, nema upisanih brojeva, font lokalno, boje u `:root`, O podacima |
| `tests/test_validacija.py` | 9 | 9 | provjera API odgovora |
| **Ukupno** | **118** | **155** | |

Sažetak pokretanja (11.12.2026):
```
$ python -m pytest -q
........................................................................ [ 46%]
........................................................................ [ 92%]
...........                                                              [100%]
155 passed in 5.42s
```
(Napomena: README još navodi 149 testova; 6 testova je dodato 11.12.2026.)

**Izmjereno vrijeme odgovora** (11.12.2026, Flask test klijent nad pravom bazom, jedan poziv, bez mreže preglednika):

| Ruta | Vrijeme |
|---|---|
| `GET /` (Početna) | 18 ms |
| ostale HTML stranice | 4–9 ms |
| `GET /api/lokacije` | < 1 ms |
| `GET /api/status` | 5 ms |
| `GET /api/prognoza` (168 sati) | 5 ms |
| `POST /api/procjena` (8.760 sati) | 128 ms |
| `GET /api/poredjenje` (9 položaja iz baze) | 1.084 ms |
| `POST /api/pracenje` | 3 ms |
| `GET /api/mjerenja` (30 dana) | 2 ms |

Ranija mjerenja iz README (04. i 08.12.2026, preko `python app.py`, 10 ponavljanja):
- `/api/procjena` 0,29 s; `/api/prognoza` 0,05 s; `/api/pracenje` 0,03 s.
- Prvo preuzimanje cijele godine ERA5 za novi položaj: 2,4 s (drugi put iz baze 0,26 s).
- Prvo poređenje položaja za grad: 14 s.

---

## 6. ZA POSTER

**Problem:** Domaćinstva u Crnoj Gori ne znaju da li se solarni paneli isplate, a vlasnici panela ne znaju proizvodi li sistem koliko bi trebalo. Gotovi kalkulatori daju broj bez objašnjenja odakle dolazi.

**Cilj:** Aplikacija koja sama preuzima stvarne meteorološke podatke, čuva ih i iz njih računa procjenu proizvodnje i isplativosti, te upozorava kad sistem proizvodi manje od očekivanog.

**Rješenje ukratko:** Flask web aplikacija sa SQLite bazom. Satni podaci Open-Meteo (prognoza i ERA5 2025) za 10 gradova, formula E = P × G/1000 × PR, finansijski model i alarm D > 20 %, u dva toka za dva tipa korisnika.

**Metodologija (4 koraka):**
1. Prikupljanje: Open-Meteo API, svakih 60 min.
2. Validacija i čuvanje: provjera odgovora, zimsko vrijeme UTC+1, upsert u SQLite.
3. Obrada: satna energija, agregacija, ušteda, povrat, odstupanje.
4. Prikaz: Flask API i HTML/CSS/JS sa grafikonima i oznakama vrste podatka.

**Ključni rezultati:**
- Podgorica, 5 kWp, 30°/jug: **6.818,75 kWh** godišnje iz **8.760** satnih ERA5 zapisa (2025).
- Pokrivenost 113,65 %, ušteda **477,31 €**/god., povrat **10,5 god.** (6.000 kWh, 0,10 €/kWh, 5.000 €).
- Najbolji položaj 30°/jug; zapad daje **19,1 %** manje, horizontalno 11,4 % manje.
- U bazi **99.240** satnih zapisa; **155** automatskih testova prolazi.

**Zaključak:** Sistem bez gotovog kalkulatora, iz stvarnih satnih podataka, daje provjerljivu procjenu, identičnu referentnoj. Svaki broj je označen kao meteorološki, procjena ili simuliran. Rezultati su procjene modela, ne garancija.

**Izvori:**
- Open-Meteo, dokumentacija Forecast API: https://open-meteo.com/en/docs
- Open-Meteo, Historical Weather API: https://open-meteo.com/en/docs/historical-weather-api
- ERA5 (ECMWF / Copernicus Climate Change Service): Hersbach, H. et al. (2020), *The ERA5 global reanalysis*, Quarterly Journal of the Royal Meteorological Society, https://doi.org/10.1002/qj.3803 ; skup podataka: https://cds.climate.copernicus.eu
- Flask dokumentacija: https://flask.palletsprojects.com
- SQLite dokumentacija: https://www.sqlite.org/docs.html ; UPSERT: https://www.sqlite.org/lang_upsert.html
- Python `sqlite3`: https://docs.python.org/3/library/sqlite3.html
- Requests: https://requests.readthedocs.io
- pytest: https://docs.pytest.org
- Font Inter (SIL Open Font License 1.1): https://rsms.me/inter/

---

## 7. DIJAGRAMI (Mermaid)

### a) Arhitektura (4 sloja)

```mermaid
flowchart TB
    subgraph K["Klijentski sloj (preglednik)"]
        T["templates/*.html<br/>(Jinja2)"]
        CSS["static/css/stil.css"]
        JS["static/js/app.js · planiram.js · imam.js"]
        LS[("localStorage<br/>režim, sistem")]
    end
    subgraph S["Serverska logika (Python / Flask)"]
        APP["app.py<br/>rute + API"]
        VU["validacija_unosa.py"]
        OB["obrada/<br/>proizvodnja · finansije · alarm"]
        KOL["kolektor/<br/>open_meteo · validacija"]
        PR["prikupljanje.py<br/>preuzmi_istoriju.py"]
        OSV["osvjezavanje.py<br/>(svakih 60 min)"]
        CFG["config.py"]
    end
    subgraph P["Sloj podataka"]
        DB[("SQLite<br/>solarcheck.db")]
        RAW[("podaci/sirovi/*.json")]
    end
    subgraph E["Eksterni servisi"]
        FC["Open-Meteo Forecast API"]
        HI["Open-Meteo Historical API (ERA5)"]
    end
    JS -- "HTTP fetch (JSON)" --> APP
    T --> APP
    JS --- LS
    APP --> VU
    APP --> OB
    APP --> PR
    OSV --> PR
    PR --> KOL
    KOL -- "HTTP GET (Requests)" --> FC
    KOL -- "HTTP GET (Requests)" --> HI
    PR -- "SQL (upsert)" --> DB
    PR --> RAW
    APP -- "SQL (čitanje)" --> DB
    CFG -.-> APP
    CFG -.-> KOL
```

### b) Tok podataka

```mermaid
flowchart LR
    A["Open-Meteo<br/>(prognoza / ERA5)"] -->|HTTP GET, JSON| B["Preuzimanje<br/>kolektor/open_meteo.py"]
    B -->|greška mreže| X["Zapis neuspjeha<br/>u preuzimanja<br/>(+1 pokušaj nakon 10 s)"]
    B --> C["Sirovi JSON<br/>podaci/sirovi/"]
    C --> D{"Validacija<br/>kolektor/validacija.py"}
    D -->|neispravno| X
    D -->|ispravno| E["Čišćenje<br/>zimsko vrijeme UTC+1<br/>None / negativno → 0 kWh + upozorenje"]
    E --> F[("SQLite upsert<br/>satni_podaci")]
    F --> G["Obrada<br/>E = P×G/1000×PR×Δt<br/>finansije · D i alarm"]
    G --> H["Flask JSON API<br/>oznake: meteoroloski / procjena / simulirano"]
    H --> I["Prikaz u pregledniku<br/>kartice, grafikoni, OK/ALARM"]
    X -. "stranica koristi posljednje<br/>sačuvane podatke + upozorenje" .-> H
```

### c) ER dijagram baze

```mermaid
erDiagram
    PREUZIMANJA ||--o{ SATNI_PODACI : "preuzimanje_id"
    PREUZIMANJA {
        INTEGER id PK
        TEXT izvor
        TEXT lokacija
        REAL lat
        REAL lon
        REAL tilt
        REAL azimuth
        TEXT preuzeto_utc
        INTEGER uspjesno
        TEXT poruka_greske
        INTEGER broj_zapisa
        TEXT putanja_json
    }
    SATNI_PODACI {
        INTEGER id PK
        INTEGER preuzimanje_id FK
        TEXT lokacija "UNIQUE (lokacija, vrijeme, vrsta_podatka, tilt, azimuth)"
        TEXT vrijeme "zimsko vrijeme UTC+1"
        REAL tilt
        REAL azimuth
        REAL zracenje_horizontalno
        REAL zracenje_nagnuto
        REAL temperatura
        REAL oblacnost
        REAL vjetar
        TEXT vrsta_podatka "prognoza | istorijski"
    }
    MJERENJA {
        INTEGER id PK
        TEXT lokacija "UNIQUE (lokacija, snaga_kwp, tilt, azimuth, datum)"
        REAL snaga_kwp
        REAL tilt
        REAL azimuth
        TEXT datum
        REAL izmjereno_kwh
        TEXT vrsta "CHECK uneseno | simulirano"
        REAL ocekivano_kwh
        TEXT uneseno_utc
    }
```
(`mjerenja` nema FK: vezu sa satnim podacima čine lokacija, položaj i datum, a očekivano se čuva u trenutku unosa.)

### d) Use case dijagram po akterima

```mermaid
flowchart LR
    A1(["A1: Korisnik koji<br/>planira ugradnju"])
    A2(["A2: Korisnik koji<br/>ima panele"])
    A3(["A3: Sistem za<br/>automatsko osvježavanje"])
    A4(["A4: Open-Meteo API"])
    subgraph SC["SolarCheck ME"]
        UC01(["UC-01 Izbor režima"])
        UC02(["UC-02 Unos budućeg sistema"])
        UC03(["UC-03 Godišnja procjena"])
        UC04(["UC-04 Poređenje položaja"])
        UC05(["UC-05 Prognoza 7 dana"])
        UC06(["UC-06 Unos postojećeg sistema"])
        UC07(["UC-07 Provjera proizvodnje / alarm"])
        UC08(["UC-08 Simulacija i demo podaci"])
        UC09(["UC-09 Statistika 7/30 dana"])
        UC10(["UC-10 Automatsko osvježavanje"])
        UC11(["UC-11 Preuzimanje ERA5"])
        UC12(["UC-12 Izvori i formule"])
    end
    A1 --- UC01 & UC02 & UC03 & UC04 & UC05 & UC12
    A2 --- UC01 & UC05 & UC06 & UC07 & UC08 & UC09 & UC12
    A3 --- UC10 & UC11
    UC10 --- A4
    UC11 --- A4
    UC03 -. "include" .-> UC11
    UC04 -. "include" .-> UC11
```

---

## 8. LINKOVI

| Stavka | Vrijednost |
|---|---|
| GitHub repozitorijum | https://github.com/monikavelimirovic/SolarCheckMe (remote `origin` u lokalnom repozitorijumu) |
| Da li je public? | **Nije javno dostupan**: `git ls-remote` bez prijave traži korisničko ime, što znači da je repozitorijum privatan ili još nije objavljen. U lokalnom repozitorijumu nema grane `origin/main`, pa da li je kod pushovan: **NEPOZNATO** (push se radi preko GitHub Desktop). |
| Demo link | nema; aplikacija radi lokalno na http://127.0.0.1:5000 (`python app.py`) |
| Snimci ekrana | `snimci_ekrana/` (7 stranica, 11.12.2026) |
