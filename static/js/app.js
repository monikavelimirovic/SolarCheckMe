// SolarCheck ME — zajednički JavaScript za sve stranice (običan JS, bez frameworka).
// Svi podaci stižu sa našeg Flask API-ja (/api/...) preko fetch(). Ovdje NEMA upisanih
// meteoroloških vrijednosti ni rezultata.

// ===================================================================== POMOĆNE FUNKCIJE

// Broj u našem formatu: 6818.75 -> "6.818,75"
function broj(vrijednost, decimala = 2) {
    return Number(vrijednost).toLocaleString('de-DE', {
        minimumFractionDigits: decimala,
        maximumFractionDigits: decimala,
    });
}

// "2026-12-04T10:11:53+00:00" (UTC) -> "04.12.2026. 11:11" (zimsko vrijeme UTC+1, kao u bazi)
function formatirajPreuzeto(isoUtc) {
    const z = new Date(new Date(isoUtc).getTime() + 3600 * 1000).toISOString();
    return `${z.slice(8, 10)}.${z.slice(5, 7)}.${z.slice(0, 4)}. ${z.slice(11, 16)}`;
}

// Šalje zahtjev našem API-ju. Vraća podatke ili baca Error sa porukom razumljivom korisniku.
async function api(url, tijelo) {
    const opcije = tijelo === undefined ? {} : {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(tijelo),
    };
    let odgovor;
    try {
        odgovor = await fetch(url, opcije);
    } catch (e) {
        throw new Error('Server trenutno nije dostupan. Provjerite internet vezu i da li je aplikacija pokrenuta.');
    }
    let podaci = null;
    try {
        podaci = await odgovor.json();
    } catch (e) {
        // odgovor nije JSON (npr. greška servera)
    }
    if (!odgovor.ok) {
        throw new Error((podaci && podaci.greska) || `Došlo je do greške na serveru (kod ${odgovor.status}). Pokušajte ponovo.`);
    }
    return podaci;
}

// Pravi element sa tekstom (textContent — bezbjedno, tekst se ne tumači kao HTML)
function element(oznaka, klasa, tekst) {
    const el = document.createElement(oznaka);
    if (klasa) el.className = klasa;
    if (tekst !== undefined) el.textContent = tekst;
    return el;
}

// Ikone za status — stalni SVG tekst iz našeg koda (nema korisničkog unosa u njemu)
const IKONE = {
    ok: '<svg fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7"/></svg>',
    upozorenje: '<svg fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linejoin="round" d="M12 3L2 20h20L12 3z"/><path stroke-linecap="round" d="M12 10v4M12 17.5v.5"/></svg>',
    greska: '<svg fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" d="M6 6l12 12M18 6L6 18"/></svg>',
};

// Znak statusa: ikona + tekst + boja (nikad samo boja). vrsta: 'ok' | 'upozorenje' | 'greska'
function znakStatusa(vrsta, tekst) {
    const znak = element('span', 'status-znak status-' + vrsta);
    znak.innerHTML = IKONE[vrsta];
    znak.appendChild(element('span', '', tekst));
    return znak;
}

// Poruka u okviru (greška / upozorenje / info / ok)
function poruka(vrsta, tekst) {
    return element('p', 'poruka poruka-' + vrsta, tekst);
}

// ===================================================================== PAMĆENJE U PREGLEDNIKU (localStorage)
// U privatnom režimu ili kad je isključen, localStorage baca grešku -> zato uvijek try/catch.
// Čuvamo samo izbor režima i parametre sistema; nikakve lične podatke.

const KLJUC_REZIM = 'solarcheck.rezim';    // 'planiram' ili 'imam'
const KLJUC_SISTEM = 'solarcheck.sistem';  // {lokacija, snaga_kwp, tilt, orijentacija} (tok B)
const REZIMI = ['planiram', 'imam'];

// Vraća true ako je sačuvano, false ako pamćenje nije dostupno
function zapamti(kljuc, vrijednost) {
    try {
        localStorage.setItem(kljuc, JSON.stringify(vrijednost));
        return true;
    } catch (e) {
        return false;
    }
}

// Vraća sačuvanu vrijednost ili null (i kad pamćenje nije dostupno ili je sadržaj oštećen)
function procitajZapamceno(kljuc) {
    try {
        const tekst = localStorage.getItem(kljuc);
        return tekst === null ? null : JSON.parse(tekst);
    } catch (e) {
        return null;
    }
}

function zaboravi(kljuc) {
    try { localStorage.removeItem(kljuc); } catch (e) { /* nema pamćenja — nema ni šta da se briše */ }
}

function sacuvaniRezim() {
    const rezim = procitajZapamceno(KLJUC_REZIM);
    return REZIMI.includes(rezim) ? rezim : null;
}

// ===================================================================== NAVIGACIJA

function postaviNavigaciju() {
    const nav = document.getElementById('glavnaNavigacija');
    const dugme = document.getElementById('meniDugme');

    // Mobilni meni: otvori/zatvori, Escape zatvara
    const postavi = otvoren => {
        nav.classList.toggle('otvoren', otvoren);
        dugme.setAttribute('aria-expanded', otvoren);
    };
    dugme.addEventListener('click', () => postavi(!nav.classList.contains('otvoren')));
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape' && nav.classList.contains('otvoren')) { postavi(false); dugme.focus(); }
    });

    // Stranica toka (npr. /planiram/...) pamti taj režim.
    // Na neutralnim stranicama (Početna, O podacima) prikaži linkove sačuvanog režima.
    const tok = document.body.dataset.tok;
    if (REZIMI.includes(tok)) {
        zapamti(KLJUC_REZIM, tok);
    } else {
        const rezim = sacuvaniRezim();
        if (rezim) nav.querySelector(`.nav-grupa[data-tok="${rezim}"]`).hidden = false;
    }

    // "Promijeni režim": zaboravi izbor i vrati na Početnu (sačuvani sistem ostaje)
    document.getElementById('promijeniRezim').addEventListener('click', () => {
        zaboravi(KLJUC_REZIM);
        window.location.href = document.querySelector('.logo').href;
    });
}

// ===================================================================== POČETNA

async function ucitajStatus(lokacija) {
    const kutija = document.getElementById('statusPodataka');
    let s;
    try {
        s = await api(`/api/status?lokacija=${encodeURIComponent(lokacija)}`);
    } catch (e) {
        kutija.replaceChildren(znakStatusa('greska', 'Status nije moguće učitati'), poruka('greska', e.message));
        kutija.setAttribute('aria-busy', 'false');
        return;
    }

    kutija.replaceChildren();
    if (s.status === 'NEMA_PODATAKA') {
        kutija.append(znakStatusa('upozorenje', 'Još nema podataka'), poruka('info', s.poruka));
    } else {
        const ok = s.status === 'OK';
        const staro = ok && s.upozorenje;  // uspjelo, ali davno
        kutija.appendChild(ok
            ? znakStatusa(staro ? 'upozorenje' : 'ok', staro ? 'Podaci nisu svježi' : 'Podaci su ažurni')
            : znakStatusa('greska', 'Posljednje preuzimanje nije uspjelo'));

        // Detalji: posljednje preuzimanje, izvor, posljednji ispravni podaci
        const lista = element('dl', 'detalji-lista');
        const dodaj = (naziv, vrijednost) => {
            const grupa = element('div');
            grupa.append(element('dt', '', naziv), element('dd', 'brojevi', vrijednost));
            lista.appendChild(grupa);
        };
        dodaj(ok ? 'Posljednje preuzimanje' : 'Posljednji pokušaj', `${formatirajPreuzeto(s.preuzeto_utc)} (UTC+1)`);
        dodaj('Izvor', s.izvor);
        if (ok) {
            dodaj('Satnih zapisa', String(s.broj_zapisa));
        } else {
            dodaj('Posljednji ispravni podaci', s.posljednje_uspjesno_utc
                ? `${formatirajPreuzeto(s.posljednje_uspjesno_utc)} (UTC+1)` : 'još ih nema');
        }
        kutija.appendChild(lista);
        if (s.upozorenje) kutija.appendChild(poruka(ok ? 'upozorenje' : 'greska', s.upozorenje));
    }
    kutija.setAttribute('aria-busy', 'false');
}

function pokreniPocetnu() {
    // Klik na veliki izbor pamti režim (ako pamćenje ne radi, link i dalje vodi u tok)
    document.querySelectorAll('[data-rezim]').forEach(kartica => {
        kartica.addEventListener('click', () => zapamti(KLJUC_REZIM, kartica.dataset.rezim));
    });

    // Ranije izabran režim -> ponudi nastavak
    const rezim = sacuvaniRezim();
    if (rezim) {
        const kartica = document.querySelector(`[data-rezim="${rezim}"]`);
        document.getElementById('nastavakNaziv').textContent = kartica.querySelector('h2').textContent;
        document.getElementById('nastavakLink').href = kartica.href;
        document.getElementById('nastavak').hidden = false;
    }

    // Status za grad iz sačuvanog sistema (tok B), inače Podgorica
    const sistem = procitajZapamceno(KLJUC_SISTEM);
    const lokacija = (sistem && typeof sistem.lokacija === 'string') ? sistem.lokacija : 'Podgorica';
    document.getElementById('statusLokacija').textContent = lokacija;
    ucitajStatus(lokacija);
}

// ===================================================================== POKRETANJE

document.addEventListener('DOMContentLoaded', () => {
    postaviNavigaciju();
    if (document.body.dataset.stranica === 'pocetna') pokreniPocetnu();
});
