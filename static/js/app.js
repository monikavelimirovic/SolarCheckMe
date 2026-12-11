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

// Više poruka u kontejner; prazne (null) se preskaču. poruke: [[vrsta, tekst], ...]
function prikaziPoruke(kontejner, poruke) {
    kontejner.replaceChildren(...poruke.filter(([, tekst]) => tekst).map(([vrsta, tekst]) => poruka(vrsta, tekst)));
}

// Spinner sa tekstom (za čekanje duže od par sekundi)
function ucitavanje(tekst) {
    const kutija = element('div', 'ucitavanje');
    kutija.setAttribute('role', 'status');
    kutija.append(element('span', 'spinner'), element('span', '', tekst));
    return kutija;
}

// Oznaka meteorološkog podatka: izvor + vrijeme preuzimanja (iz odgovora API-ja)
function oznakaMeteo(meteo) {
    return element('span', 'oznaka oznaka-meteo',
        `Meteorološki podatak · ${meteo.izvor}, preuzeto ${formatirajPreuzeto(meteo.preuzeto_utc)}`);
}

const MJESECI_KRATKO = ['jan', 'feb', 'mar', 'apr', 'maj', 'jun', 'jul', 'avg', 'sep', 'okt', 'nov', 'dec'];
const DANI_KRATKO = ['ned', 'pon', 'uto', 'sri', 'čet', 'pet', 'sub'];

// "2026-12-04" -> "pet 04.12."
function formatirajDan(datum) {
    const [g, m, d] = datum.split('-').map(Number);
    return `${DANI_KRATKO[new Date(g, m - 1, d).getDay()]} ${datum.slice(8, 10)}.${datum.slice(5, 7)}.`;
}

// ===================================================================== GRAFIKONI (zajednički)

// Širina SVG grafikona = stvarna širina kontejnera, pa je 1 jedinica = 1 piksel
// i tekst na osama ostaje iste veličine kao ostali tekst (ne raste na širokom ekranu).
function sirinaGrafikona(kontejner) {
    return Math.max(320, Math.round(kontejner.clientWidth || 720));
}

// "Lijepa" gornja granica ose: 893 -> 1000, 17,4 -> 20
function lijepiMaksimum(maks) {
    if (maks <= 0) return 1;
    const korak = maks / 5;
    const red = Math.pow(10, Math.floor(Math.log10(korak)));
    return [1, 2, 2.5, 5, 10].find(k => k * red >= korak) * red * 5;
}

// Stubičasti grafikon od običnih HTML elemenata. stavke: [{oznaka, vrijednost}]
// Najveći stubić je istaknut. Za čitače ekrana ispod je lista sa svim vrijednostima.
function crtajStubice(kontejner, stavke, jedinica, decimale = 0) {
    const najveca = Math.max(0, ...stavke.map(s => s.vrijednost));
    const stubici = element('div', 'stubici');
    const oznake = element('div', 'x-oznake');
    const zaCitac = element('ul', 'samo-citac');
    stubici.setAttribute('aria-hidden', 'true');
    oznake.setAttribute('aria-hidden', 'true');

    stavke.forEach(s => {
        const jeVrh = najveca > 0 && s.vrijednost === najveca;
        const tekst = `${broj(s.vrijednost, decimale)} ${jedinica}`;
        const kolona = element('div', 'stub-kolona');
        // Tooltip (prelaz mišem): tačna vrijednost na dvije decimale
        kolona.title = `${s.oznaka}: ${broj(s.vrijednost, 2)} ${jedinica}${jeVrh ? ' (najviše)' : ''}`;
        // Najveći stubić: natpis "najviše" (ne samo druga boja)
        if (jeVrh) kolona.appendChild(element('span', 'stub-najvise', 'najviše'));
        // Na telefonu se vidi samo vrijednost najvećeg stubića (ostale na dodir/prelaz mišem)
        kolona.appendChild(element('span', 'stub-vrijednost' + (jeVrh ? '' : ' skrivena'), broj(s.vrijednost, decimale)));
        const stub = element('div', 'stub' + (jeVrh ? ' stub-vrh' : ''));
        const udio = najveca > 0 ? s.vrijednost / najveca : 0;
        stub.style.height = `calc((100% - 2.75rem) * ${udio})`;  // 2.75rem ostaje za broj i natpis "najviše" iznad
        kolona.appendChild(stub);
        stubici.appendChild(kolona);
        oznake.appendChild(element('span', '', s.oznaka));
        zaCitac.appendChild(element('li', '', `${s.oznaka}: ${tekst}${jeVrh ? ' (najviše)' : ''}`));
    });
    kontejner.replaceChildren(element('p', 'napomena-mala', `Jedinica: ${jedinica}`), stubici, oznake, zaCitac);
}

// ===================================================================== ZAJEDNIČKO ZA FORME I PROGNOZU

// Provjera broja u polju (granice su u data-min / data-max, iste kao na serveru).
// Vraća true ako je ispravno; inače prikaže poruku ispod polja.
function provjeriPolje(polje) {
    const greska = document.getElementById(polje.id + 'Greska');
    const tekst = polje.value.trim();
    const vrijednost = Number(tekst.replace(',', '.'));
    const min = Number(polje.dataset.min);
    const max = Number(polje.dataset.max);
    let poruka = '';
    if (tekst === '') {
        poruka = 'Ovo polje je obavezno.';
    } else if (!Number.isFinite(vrijednost)) {
        poruka = 'Unesite broj (decimale sa zarezom ili tačkom, npr. 5,5).';
    } else if (vrijednost < min || vrijednost > max) {
        poruka = `Unesite broj od ${String(min).replace('.', ',')} do ${broj(max, 0)}.`;
    }
    greska.textContent = poruka;
    greska.hidden = !poruka;
    polje.setAttribute('aria-invalid', poruka ? 'true' : 'false');
    return !poruka;
}

// "2026-12-11" -> "petak, 11.12.2026." (naš format; polje za datum prikazuje format preglednika)
const DANI_PUNO = ['nedjelja', 'ponedjeljak', 'utorak', 'srijeda', 'četvrtak', 'petak', 'subota'];
function datumPuno(datum) {
    const [g, m, d] = datum.split('-').map(Number);
    return `${DANI_PUNO[new Date(g, m - 1, d).getDay()]}, ${datum.slice(8, 10)}.${datum.slice(5, 7)}.${g}.`;
}

// Da li polje ulazi u sažetak: u formi po koracima samo koraci koje je korisnik već vidio,
// inače samo polja koja se trenutno vide (npr. "kWh" ili "gubitak", zavisno od izbora)
function poljeUSazetku(polje) {
    const korak = polje.closest('fieldset.korak');
    if (korak) return korak.dataset.posjecen === 'da';
    return !polje.closest('[hidden]');
}

// Bočna kartica "Vaš unos do sada": naziv polja (iz labele) i vrijednost, osvježava se dok korisnik kuca.
// Tekst ide preko textContent, pa korisnički unos ne može postati HTML.
function osvjeziSazetakUnosa() {
    const lista = document.getElementById('sazetakUnosa');
    if (!lista) return;
    const forma = document.getElementById(lista.dataset.forma);
    const redovi = [];
    forma.querySelectorAll('input, select').forEach(polje => {
        if (!poljeUSazetku(polje)) return;
        if (polje.type === 'radio') {
            if (!polje.checked) return;
            const legenda = polje.closest('fieldset').querySelector('legend');
            redovi.push([legenda.textContent, polje.nextElementSibling.firstChild.textContent.trim()]);
            return;
        }
        const labela = forma.querySelector(`label[for="${polje.id}"]`);
        if (!labela) return;
        let vrijednost = polje.value.trim();
        if (polje.tagName === 'SELECT') vrijednost = polje.options[polje.selectedIndex].text;
        if (polje.type === 'date' && vrijednost) vrijednost = datumPuno(vrijednost);
        redovi.push([labela.textContent, vrijednost || '—']);
    });
    lista.replaceChildren(...redovi.map(([naziv, vrijednost]) => {
        const grupa = element('div');
        grupa.append(element('dt', '', naziv), element('dd', 'brojevi', vrijednost));
        return grupa;
    }));
}

function pratiSazetakUnosa() {
    const lista = document.getElementById('sazetakUnosa');
    if (!lista) return;
    const forma = document.getElementById(lista.dataset.forma);
    forma.addEventListener('input', osvjeziSazetakUnosa);
    forma.addEventListener('change', osvjeziSazetakUnosa);
    osvjeziSazetakUnosa();
}

// Očekivana proizvodnja narednih 7 dana (tok A i tok B). ulazi: {lokacija, snaga_kwp, tilt, orijentacija}
// Stranica mora imati elemente #izvorPrognoze, #porukaPrognoze i #grafikonPrognoze.
async function ucitajPrognozu(ulazi) {
    const izvor = document.getElementById('izvorPrognoze');
    const poruke = document.getElementById('porukaPrognoze');
    const grafikon = document.getElementById('grafikonPrognoze');
    const upit = new URLSearchParams({
        lokacija: ulazi.lokacija, snaga: ulazi.snaga_kwp, tilt: ulazi.tilt, orijentacija: ulazi.orijentacija,
    });
    try {
        const p = await api(`/api/prognoza?${upit}`);
        izvor.replaceChildren(oznakaMeteo(p.meteoroloski));
        prikaziPoruke(poruke, [['upozorenje', p.napomena], ['upozorenje', p.upozorenje]]);
        crtajStubice(grafikon, p.dnevno.dani.map(d => ({ oznaka: formatirajDan(d.datum), vrijednost: d.ocekivano_kwh })),
            'kWh', 1);
    } catch (e) {
        izvor.replaceChildren();
        grafikon.replaceChildren();
        prikaziPoruke(poruke, [['greska', e.message]]);
    }
}

// ===================================================================== PAMĆENJE U PREGLEDNIKU (localStorage)
// U privatnom režimu ili kad je isključen, localStorage baca grešku -> zato uvijek try/catch.
// Čuvamo samo izbor režima i parametre sistema; nikakve lične podatke.

const KLJUC_REZIM = 'solarcheck.rezim';    // 'planiram' ili 'imam'
const KLJUC_SISTEM = 'solarcheck.sistem';  // {lokacija, snaga_kwp, tilt, orijentacija} (tok B)
const KLJUC_PROCJENA = 'solarcheck.procjena';  // upit posljednje procjene, npr. "lokacija=Bar&snaga_kwp=5..." (tok A)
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

    // Link "Rezultati" vodi na posljednju procjenu (ako je ima), da se ne izgube ulazi
    const posljednja = procitajZapamceno(KLJUC_PROCJENA);
    const linkRezultati = nav.querySelector('a[data-ruta="planiram_rezultati"]');
    if (typeof posljednja === 'string' && linkRezultati && !linkRezultati.search) {
        linkRezultati.search = posljednja;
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
    // Bočna kartica forme (A1, B1, B2). Pokreće se poslije skripte stranice,
    // jer ona prvo popuni polja (datum, sačuvani sistem) i označi korak.
    setTimeout(pratiSazetakUnosa, 0);
});
