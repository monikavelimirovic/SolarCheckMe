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
CREATE TABLE IF NOT EXISTS satni_podaci (
    id                    INTEGER PRIMARY KEY,
    preuzimanje_id        INTEGER REFERENCES preuzimanja(id),
    lokacija              TEXT,
    vrijeme               TEXT,  -- lokalno vrijeme podatka (Europe/Podgorica), npr. '2026-12-04T12:00'
    zracenje_horizontalno REAL,  -- shortwave_radiation, W/m²
    zracenje_nagnuto      REAL,  -- global_tilted_irradiance, W/m²
    temperatura           REAL,  -- temperature_2m, °C
    oblacnost             REAL,  -- cloud_cover, %
    vjetar                REAL,  -- wind_speed_10m, km/h
    vrsta_podatka         TEXT   -- 'prognoza' ili 'istorijski'
);

-- Indeks ubrzava čitanje podataka za jednu lokaciju u nekom periodu.
CREATE INDEX IF NOT EXISTS idx_satni_lokacija_vrijeme
    ON satni_podaci (lokacija, vrijeme);
