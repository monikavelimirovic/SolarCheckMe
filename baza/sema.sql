-- Šema SQLite baze za SolarCheck ME.
-- IF NOT EXISTS: skripta se može pokrenuti više puta bez greške.

-- Svako preuzimanje sa API-ja (i uspjelo i neuspjelo) - istorija rada kolektora.
CREATE TABLE IF NOT EXISTS preuzimanja (
    id            INTEGER PRIMARY KEY,
    izvor         TEXT,     -- npr. 'Open-Meteo Forecast API'
    lokacija      TEXT,
    lat           REAL,
    lon           REAL,
    tilt          REAL,     -- nagib panela iz zahtjeva (0 = horizontalno)
    azimuth       REAL,     -- orijentacija iz zahtjeva (0 = jug, -90 = istok, 90 = zapad)
    preuzeto_utc  TEXT,
    uspjesno      INTEGER,  -- 1 = uspjelo, 0 = greška
    poruka_greske TEXT,
    broj_zapisa   INTEGER,
    putanja_json  TEXT      -- gdje je sačuvan sirovi odgovor
);

-- Satni meteorološki podaci iz API odgovora.
-- Za svaki sat čuvamo SAMO NAJNOVIJU vrijednost (vidi UNIQUE ispod i upsert u baza.py).
CREATE TABLE IF NOT EXISTS satni_podaci (
    id                    INTEGER PRIMARY KEY,
    preuzimanje_id        INTEGER REFERENCES preuzimanja(id),  -- iz kog preuzimanja je vrijednost
    lokacija              TEXT NOT NULL,
    vrijeme               TEXT NOT NULL,  -- zimsko vrijeme UTC+1 cijele godine (vidi u_zimsko_vrijeme), npr. '2026-12-04T12:00'
    tilt                  REAL NOT NULL,  -- nagib za koji važi zracenje_nagnuto
    azimuth               REAL NOT NULL,  -- orijentacija za koju važi zracenje_nagnuto
    zracenje_horizontalno REAL,  -- shortwave_radiation, W/m²
    zracenje_nagnuto      REAL,  -- global_tilted_irradiance, W/m²
    temperatura           REAL,  -- temperature_2m, °C
    oblacnost             REAL,  -- cloud_cover, %
    vjetar                REAL,  -- wind_speed_10m, km/h
    vrsta_podatka         TEXT NOT NULL,  -- 'prognoza' ili 'istorijski'

    -- Jedan red po satu za istu lokaciju, vrstu i položaj panela.
    -- NOT NULL je bitan: SQLite NULL vrijednosti smatra različitim, pa bi se duplikati provukli.
    UNIQUE (lokacija, vrijeme, vrsta_podatka, tilt, azimuth)
);

-- Indeks ubrzava čitanje podataka za jednu lokaciju u nekom periodu.
CREATE INDEX IF NOT EXISTS idx_satni_lokacija_vrijeme
    ON satni_podaci (lokacija, vrijeme);

-- Dnevna mjerenja korisnika (tok "Već imam panele").
-- Bez naloga i ličnih podataka: "sistem" je samo lokacija + snaga + položaj panela.
-- POSLJEDICA: dva korisnika sa istim parametrima vide ista mjerenja (vidi README).
-- D i alarm se NE čuvaju: računaju se pri čitanju (obrada/alarm.py), pa promjena praga
-- odmah važi i za stara mjerenja.
CREATE TABLE IF NOT EXISTS mjerenja (
    id             INTEGER PRIMARY KEY,
    lokacija       TEXT NOT NULL,
    snaga_kwp      REAL NOT NULL,
    tilt           REAL NOT NULL,
    azimuth        REAL NOT NULL,
    datum          TEXT NOT NULL,              -- 'GGGG-MM-DD', zimsko vrijeme (UTC+1)
    izmjereno_kwh  REAL NOT NULL,
    vrsta          TEXT NOT NULL CHECK (vrsta IN ('uneseno', 'simulirano')),
    ocekivano_kwh  REAL NOT NULL,              -- procjena u trenutku unosa
    uneseno_utc    TEXT NOT NULL,

    -- Jedan unos po danu za isti sistem; novi unos zamjenjuje stari (upsert u baza.py)
    UNIQUE (lokacija, snaga_kwp, tilt, azimuth, datum)
);
