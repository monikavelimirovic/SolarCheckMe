# SolarCheck ME — promptovi za Claude Code, faza po fazu

**Kako koristiti:**
1. Napravi folder `SolarCheckME` i u njega stavi `CLAUDE.md`. Postojeće Python skripte stavi u `stare_skripte/` (a `prikupljanje.py` u korijen), a postojeći HTML prototip u `prototip/`.
2. Otvori folder u VS Code-u, pokreni Claude Code u terminalu (`claude`).
3. Kopiraj **jedan po jedan** prompt ispod. Ne šalji sljedeći dok prethodna faza ne radi i dok ne razumiješ šta je urađeno.
4. Poslije svake faze napravi git commit (npr. `git commit -m "Faza 1: kolektor podataka"`), da uvijek možeš da se vratiš.

---

## PROMPT 0 — Upoznavanje i postavka projekta

```
Pročitaj CLAUDE.md. To je naš projekat SolarCheck ME.

Zadatak za sada (bez pisanja logike aplikacije):
1. Napravi strukturu foldera iz CLAUDE.md (prazni __init__.py fajlovi gdje treba).
2. Napravi requirements.txt sa: requests, flask, pytest (pytest je samo za testiranje).
3. Napravi .gitignore koji isključuje: .venv/, __pycache__/, podaci/sirovi/, podaci/*.db, .pytest_cache/.
4. Napravi config.py sa:
   - LOKACIJE: rječnik gradova Crne Gore sa koordinatama (Podgorica 42.44, 19.26; dodaj Nikšić, Bar, Budva, Herceg Novi, Pljevlja, Bijelo Polje, Cetinje, Ulcinj, Kotor — koordinate provjeri i navedi da su približne),
   - PR = 0.80, PRAG_ALARMA = 20, INTERVAL_OSVJEZAVANJA_MIN = 60,
   - URL-ove za Forecast i Historical API, TIMEZONE = "Europe/Podgorica".
5. Napravi kratak README.md (šta je projekat, kako se pokreće).
6. Pročitaj postojeći kod i NIŠTA ne mijenjaj:
   - prikupljanje.py i skripte u stare_skripte/: za svaku mi reci šta radi, koje formule
     koristi i u koji modul iz plana (kolektor/, obrada/) bi njen kod prirodno prešao,
   - prototip/: reci mi koje ekrane ima, koje boje i fontove koristi i koji dijelovi
     trenutno prikazuju fiksne (ručno upisane) brojeve koje ćemo kasnije zamijeniti podacima iz Flaska.
   Cilj je da nadograđujemo ono što imamo, a ne da pišemo ispočetka.

Na kraju mi pokaži stablo foldera i objasni čemu služi svaki folder u 1 rečenici.
```

---

## PROMPT 1 — Faza 1: Kolektor podataka (Open-Meteo Forecast)

```
Faza 1 iz CLAUDE.md: preuzimanje podataka iz API-ja.

U kolektor/open_meteo.py napiši funkciju:
  preuzmi_prognozu(lat, lon, tilt=30, azimuth=0, dana=7) -> dict

- Šalje GET na Open-Meteo Forecast API sa satnim parametrima:
  shortwave_radiation, global_tilted_irradiance, temperature_2m, cloud_cover, wind_speed_10m
  i timezone=Europe/Podgorica, tilt, azimuth, forecast_days.
- Koristi timeout (npr. 20 s) i raise_for_status().
- Vraća sirovi JSON odgovor.

U kolektor/validacija.py napiši:
  provjeri_odgovor(podaci, obavezna_polja) -> None

- Baca ValueError sa jasnom porukom na crnogorskom ako:
  API vrati "error", nema "hourly", nedostaje neko polje, nizovi nisu iste dužine,
  zračenje je negativno, ili su sve vrijednosti None.
- Broji koliko ima nedostajućih (None) vrijednosti po polju i to vraća/ispisuje.

Zatim dogradi prikupljanje.py tako da koristi ove dvije funkcije za Podgoricu i,
kao i do sada, sačuva zapis u podaci/sirovi/ sa poljima:
  izvor, lokacija, lat, lon, preuzeto_utc, odgovor.

Napiši tests/test_validacija.py sa testovima za ispravan odgovor i za svaku vrstu greške
(koristi male ručno napravljene rječnike u testu — to su testni podaci, ne meteorološki).

Pokreni: python prikupljanje.py i python -m pytest. Pokaži mi stvarni izlaz.
Objasni mi u par rečenica šta je u JSON fajlu i koliko ima vremenskih tačaka.
```

---

## PROMPT 2 — Faza 2: SQLite baza

```
Faza 2 iz CLAUDE.md: čuvanje podataka u SQLite.

1. U baza/sema.sql napravi tabele:

   preuzimanja
     id INTEGER PRIMARY KEY, izvor TEXT, lokacija TEXT, lat REAL, lon REAL,
     preuzeto_utc TEXT, uspjesno INTEGER (0/1), poruka_greske TEXT,
     broj_zapisa INTEGER, putanja_json TEXT

   satni_podaci
     id INTEGER PRIMARY KEY, preuzimanje_id INTEGER (FOREIGN KEY),
     lokacija TEXT, vrijeme TEXT (lokalno vrijeme podatka),
     zracenje_horizontalno REAL, zracenje_nagnuto REAL,
     temperatura REAL, oblacnost REAL, vjetar REAL,
     vrsta_podatka TEXT  -- 'prognoza' ili 'istorijski'

   Dodaj indeks na (lokacija, vrijeme).

2. U baza/baza.py napiši jednostavne funkcije (bez klasa):
   kreiraj_bazu(), sacuvaj_preuzimanje(...), sacuvaj_satne_podatke(...),
   procitaj_posljednje_preuzimanje(lokacija), procitaj_satne_podatke(lokacija, od, do).
   Koristi parametrizovane upite (?), nikad spajanje stringova u SQL-u.

3. Neuspjelo preuzimanje TAKOĐE upiši u tabelu preuzimanja (uspjesno=0 + poruka greške),
   jer i to je dio istorije.

4. Dogradi prikupljanje.py da nakon uspješnog preuzimanja upiše podatke u bazu.

5. Napravi malu skriptu pregled_baze.py koja ispiše: broj preuzimanja, posljednje preuzimanje,
   broj satnih zapisa po lokaciji.

Pokreni prikupljanje dva puta i pregled_baze.py. Objasni mi kako se rješava to što
dva preuzimanja prognoze imaju preklapajuće sate (koji podatak smatramo važećim) —
predloži najjednostavnije rješenje i pitaj me prije nego ga implementiraš.
```

---

## PROMPT 3 — Faza 3: Automatsko osvježavanje

```
Faza 3 iz CLAUDE.md: automatsko preuzimanje.

Napravi osvjezavanje.py koji:
- u petlji, svakih INTERVAL_OSVJEZAVANJA_MIN minuta, preuzima prognozu za sve lokacije iz config.py,
- svako preuzimanje (uspjelo ili ne) bilježi u bazu,
- ispisuje u terminal jednu liniju po lokaciji: vrijeme, lokacija, OK/GREŠKA, broj zapisa,
- ako jedna lokacija padne, ostale nastavljaju,
- pri grešci mreže pokuša ponovo jednom nakon kratke pauze, pa odustane do sljedećeg ciklusa,
- ima opciju --jednom (preuzme jednom i završi) za testiranje,
- lijepo se zaustavlja sa Ctrl+C.

Bez dodatnih biblioteka — samo time.sleep i argparse.

Pored toga, u README dodaj kratko uputstvo kako da se ovo pokreće automatski
preko Windows Task Scheduler-a (alternativa ostavljenom otvorenom terminalu).

Pokreni: python osvjezavanje.py --jednom i pokaži izlaz.
```

---

## PROMPT 4 — Faza 4a: Istorijski podaci za 2025. (ERA5)

```
Dodaj u kolektor/open_meteo.py funkciju:
  preuzmi_istoriju(lat, lon, pocetak, kraj, tilt=30, azimuth=0) -> dict

- Koristi Open-Meteo Historical Weather API (archive-api.open-meteo.com/v1/archive),
  iste satne parametre kao prognoza (provjeri u dokumentaciji koji su dostupni u arhivi,
  posebno global_tilted_irradiance), timezone=Europe/Podgorica.
- Sačuvaj u bazu sa vrsta_podatka='istorijski'.

Napravi skriptu preuzmi_istoriju.py koja preuzme cijelu 2025. godinu za Podgoricu
(01.01.2025–31.12.2025.). Ako podaci za tu lokaciju i period već postoje u bazi — ne preuzimaj ponovo.

Provjeri i ispiši:
- broj satnih zapisa (očekujemo 8.760),
- broj nedostajućih vrijednosti zračenja (u prezentaciji je bilo 0),
- prvi i posljednji timestamp.
```

---

## PROMPT 5 — Faza 4b: Obrada — proizvodnja, finansije, alarm

```
Faza 4 iz CLAUDE.md: obrada. Sve funkcije su ČISTE (primaju podatke, vraćaju rezultat,
ne čitaju bazu same) da bi bile lako testabilne.

Ako u stare_skripte/ već postoje ove formule, PREBACI postojeći kod u module ispod
(i objasni šta si promijenio) umjesto da pišeš novi.

obrada/proizvodnja.py
- ocekivana_satna_energija(snaga_kwp, zracenje_wm2, pr=0.80, dt_h=1) -> kWh
  Formula: E = P × (G/1000) × PR × Δt. None ili negativno zračenje -> 0 uz brojač upozorenja.
- proizvodnja_po_satima(satni_podaci, snaga_kwp, pr) -> lista {vrijeme, kwh}
- agregiraj(lista, period='dan'|'mjesec'|'godina') -> rječnik

obrada/finansije.py
- finansijska_procjena(godisnja_proizvodnja, godisnja_potrosnja, cijena_kwh, cijena_sistema)
  -> {odnos_proizvodnje_i_potrosnje_%, godisnja_usteda_eur, period_povrata_god}
  Validiraj ulaze (pozitivni brojevi, potrošnja > 0).

obrada/alarm.py
- odstupanje(ocekivano, izmjereno) -> D u % (None ako je očekivano 0)
- provjeri_alarm(ocekivano, izmjereno, prag=20) -> {status: 'OK'|'ALARM'|'NEMA_PROIZVODNJE', D}
- simuliraj_izmjereno(ocekivano, gubitak_procenat) -> kWh
  Ovo je SIMULATOR za testiranje; rezultat mora nositi oznaku vrsta='simulirano'.

Testovi (tests/test_proizvodnja.py, test_finansije.py, test_alarm.py):
- ručno izračunati primjeri (npr. 5 kWp, 800 W/m² -> 3,2 kWh),
- granični slučajevi: G=0, noć, tačno 20 % odstupanja, očekivano 0,
- dnevni primjer iz prezentacije: očekivano 18,69 kWh;
  izmjereno 17,75 -> ~5 % OK; izmjereno 13,08 -> ~30 % ALARM.

Na kraju napravi skriptu analiza_2025.py koja za Podgoricu, 5 kWp, PR 0,80 izračuna
godišnju i mjesečnu proizvodnju iz istorijskih podataka u bazi.
Uporedi rezultat sa referencom iz prezentacije (~6.818,75 kWh). Ako se razlikuje
više od par procenata, objasni mi mogući razlog (npr. horizontalno vs nagnuto zračenje,
drugačiji tilt/azimuth) — nemoj "štimati" kod da bi se pogodio broj.
```

---

## PROMPT 6 — Faza 5a: Flask backend (API)

```
Faza 5 iz CLAUDE.md: Flask. Prvo samo backend, bez dizajna.

app.py sa rutama koje vraćaju JSON:

GET  /api/lokacije
     -> lista gradova iz config.py

GET  /api/status?lokacija=Podgorica
     -> posljednje preuzimanje: izvor, vrijeme preuzimanja, uspješno/greška, broj zapisa

GET  /api/prognoza?lokacija=Podgorica&snaga=5&tilt=30&orijentacija=jug
     -> satna prognoza iz BAZE (ne poziva API direktno) + očekivana satna proizvodnja
        + dnevni zbirovi. Svaka vrijednost ima oznaku: meteoroloski / procjena.

POST /api/procjena
     body: {lokacija, snaga_kwp, tilt, orijentacija, godisnja_potrosnja_kwh,
            cijena_kwh, cijena_sistema}
     -> godišnja i mjesečna proizvodnja (iz istorijskih podataka 2025) + finansijska procjena

POST /api/pracenje
     body: {lokacija, snaga_kwp, datum, izmjereno_kwh}   ili   {..., simuliraj_gubitak: 30}
     -> očekivano, izmjereno, D, status alarma, oznaka simulirano/uneseno

Zahtjevi:
- validacija svih ulaza (opseg: snaga 0,1–100 kWp, tilt 0–90, poznata lokacija...),
  greška -> HTTP 400 i poruka na crnogorskom,
- ako nema podataka u bazi ili je API pao -> vrati posljednje sačuvane podatke
  + polje "upozorenje" sa vremenom kada su preuzeti (otpornost iz nefunkcionalnih zahtjeva),
- svaki odgovor sadrži "izvor" i "preuzeto_utc" gdje ima smisla,
- debug=True samo lokalno.

Napravi tests/test_api.py koristeći Flask test_client za bar po jedan uspješan
i jedan neispravan zahtjev za svaku rutu.
Pokreni server i pokaži mi primjer odgovora za /api/status i /api/procjena.
```

---

## PROMPT 7 — Faza 5b: Povezivanje HTML prototipa sa Flaskom

```
Sada povezujemo POSTOJEĆI HTML prototip iz prototip/ sa Flask backendom.
Ne pravi novi dizajn. Original u prototip/ ostavi netaknut, a kopije prebaci u
templates/ i static/ (css, js) i tamo ih dorađuj.

Postupak:
1. Prebaci stranice u templates/, a CSS i JS u static/, pa prilagodi putanje za Flask (url_for).
2. Svaki fiksni broj iz prototipa zamijeni podatkom iz naših /api ruta preko fetch().
   Prije toga mi daj listu: koji element prototipa dobija podatke iz koje rute.
3. Zadrži postojeći izgled i tok: Početna -> Analiza -> Praćenje rada -> Alarm.
   Ako neki ekran ili polje forme fali, dodaj ga u istom stilu.
4. Grafikoni: ako ih prototip već ima, zadrži ih kako jesu. Ako ih nema, prvo probaj
   običnim JS-om (canvas ili CSS stubići). Chart.js preko CDN-a uvedi samo ako to odobrim.

Šta stranice treba da sadrže:

Stranice:
1. Početna (/) — kratko objašnjenje šta aplikacija radi, dva dugmeta:
   "Planiram ugradnju" i "Već imam panele". Status posljednjeg ažuriranja podataka.
2. Analiza (/analiza) — forma: lokacija (padajuća lista), snaga kWp, nagib,
   orijentacija (jug, jugoistok, jugozapad, istok, zapad), godišnja potrošnja,
   cijena kWh, cijena sistema. Rezultat: kartice (godišnja proizvodnja, odnos sa potrošnjom,
   ušteda, povrat) + stubičasti grafikon po mjesecima + prognoza za narednih 7 dana.
3. Praćenje rada (/pracenje) — unos postojećeg sistema i izmjerenih kWh za dan
   (ili dugme "Simuliraj gubitak"), prikaz očekivano vs izmjereno.
4. Alarm — prikazuje se na stranici praćenja: jasan TEKSTUALNI status (ne samo boja),
   npr. "ALARM: proizvodnja je 30 % manja od očekivane".

Zahtjevi:
- svaka brojka ima oznaku izvora: "Meteorološki podatak (Open-Meteo, preuzeto ...)",
  "Procjena", "Simulirano — nije stvarno mjerenje",
- mobilni prikaz (responsive), dobar kontrast, labele na svim poljima forme,
- poruke o greškama razumljive netehničkom korisniku,
- JS koristi fetch() prema našim /api rutama,
- bez frameworka (samo HTML, CSS, JavaScript).
```

---

## PROMPT 8 — Završna provjera i priprema za profesora

```
Završna provjera projekta:
1. Pokreni sve testove i pokaži rezultat.
2. Prođi kroz nefunkcionalne zahtjeve i za svaki reci da li je ispunjen i kako to dokazujemo:
   upotrebljivost, performanse (cilj: lokalni rezultat do 3 s — izmjeri),
   pouzdanost (isti ulazi -> isti rezultati), otpornost (isključi internet i pokaži ponašanje),
   pristupačnost, privatnost i održavanje.
3. Provjeri da nigdje u kodu nema hardkodovanih/izmišljenih meteoroloških vrijednosti
   (posebno u HTML-u preuzetom iz prototipa).
3a. Napravi tabelu tehnologija (Python, Requests, JSON, SQLite, Flask, HTML, CSS,
   JavaScript, Open-Meteo) sa kolonom "gdje se u projektu koristi" (fajl/modul).
   Ako smo išta dodale van te liste, navedi to posebno i obrazloži.
4. Dopuni README: arhitektura (dijagram u tekstu), izvori podataka, formule,
   kako pokrenuti, ograničenja (prognoza i satelit/model nisu fizički senzor; PR je pretpostavka;
   finansijski model je pojednostavljen).
5. Napiši mi listu od 8–10 pitanja koja bi profesor mogao da postavi o projektu,
   sa kratkim odgovorima koje mogu sama da objasnim.
```

---

## Korisni dodatni promptovi (kad zatreba)

- **Kad nešto ne razumiješ:** `Objasni mi liniju po liniju fajl obrada/proizvodnja.py kao da sam početnik u Pythonu.`
- **Kad dobiješ grešku:** `Dobila sam ovu grešku: <zalijepi grešku>. Objasni mi uzrok prije nego je popraviš.`
- **Prije commita:** `Pregledaj izmjene od posljednjeg commita i reci mi da li ima nešto nejasno ili rizično.`
- **Za kolegicu:** `Napiši kratko uputstvo za Moniku kako da klonira projekat i pokrene ga na svom laptopu.`
