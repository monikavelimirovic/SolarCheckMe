// SolarCheck ME - interaktivnost stranica (običan JavaScript, bez frameworka).
// Svi podaci stižu sa našeg Flask API-ja (/api/...) preko fetch(). Ovdje NEMA upisanih
// meteoroloških vrijednosti - samo podrazumijevane vrijednosti forme (testni sistem iz prezentacije).

// ===================================================================== POMOĆNE FUNKCIJE

const MJESECI_KRATKO = ['Jan', 'Feb', 'Mar', 'Apr', 'Maj', 'Jun', 'Jul', 'Avg', 'Sep', 'Okt', 'Nov', 'Dec'];
const DANI_KRATKO = ['ned', 'pon', 'uto', 'sri', 'čet', 'pet', 'sub'];

// Broj u našem formatu: 6818.75 -> "6.818,75" (isti format kao u prototipu)
function broj(vrijednost, decimala = 2) {
    return Number(vrijednost).toLocaleString('de-DE', {
        minimumFractionDigits: decimala,
        maximumFractionDigits: decimala,
    });
}

// Trenutni datum/sat u zimskom vremenu (UTC+1), jer su tako sačuvani podaci u bazi.
function zimskoSada() {
    return new Date(Date.now() + 3600 * 1000).toISOString();  // "2026-12-04T12:34:56.000Z" (+1 h)
}
function danasZimsko() { return zimskoSada().slice(0, 10); }            // "2026-12-04"
function satZimsko() { return zimskoSada().slice(0, 13) + ':00'; }       // "2026-12-04T12:00"

// "2026-12-04T10:11:53+00:00" (UTC) -> "04.12.2026. 11:11" (zimsko vrijeme UTC+1)
function formatirajPreuzeto(isoUtc) {
    const z = new Date(new Date(isoUtc).getTime() + 3600 * 1000).toISOString();
    return `${z.slice(8, 10)}.${z.slice(5, 7)}.${z.slice(0, 4)}. ${z.slice(11, 16)}`;
}

// "2026-12-04" -> "pet 04.12."
function formatirajDan(datum) {
    const [g, m, d] = datum.split('-').map(Number);
    return `${DANI_KRATKO[new Date(g, m - 1, d).getDay()]} ${datum.slice(8, 10)}.${datum.slice(5, 7)}.`;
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

// Pravi element sa tekstom (textContent - bezbjedno, tekst se ne tumači kao HTML)
function element(oznaka, klasa, tekst) {
    const el = document.createElement(oznaka);
    if (klasa) el.className = klasa;
    if (tekst !== undefined) el.textContent = tekst;
    return el;
}

// Oznake vrste podatka
function oznakaMeteo(meteo) {
    return element('span', 'oznaka oznaka-meteo',
        `Meteorološki podatak (${meteo.izvor}, preuzeto ${formatirajPreuzeto(meteo.preuzeto_utc)})`);
}

// Poruka (greška / upozorenje / info) u zadatom kontejneru; više poruka odjednom
function prikaziPoruke(kontejner, poruke) {
    kontejner.replaceChildren();
    poruke.filter(p => p && p.tekst).forEach(p => {
        const el = element('p', 'poruka poruka-' + p.vrsta, p.tekst);
        el.style.marginTop = '12px';
        kontejner.appendChild(el);
    });
}

// Vrijednosti forme -> objekat za API (brojevi ostaju tekst; server ih provjerava)
function podaciForme(forma) {
    const podaci = {};
    new FormData(forma).forEach((v, k) => { podaci[k] = v; });
    return podaci;
}

// ===================================================================== GRAFIKONI

// "Lijepa" gornja granica ose: 893 -> 1000, 17,4 -> 25
function lijepiMaksimum(maks) {
    if (maks <= 0) return 1;
    const korak = maks / 5;
    const red = Math.pow(10, Math.floor(Math.log10(korak)));
    const lijepi = [1, 2, 2.5, 5, 10].find(k => k * red >= korak) * red;
    return lijepi * 5;
}

// Stubičasti grafikon (isti izgled kao u prototipu). stavke: [{oznaka, vrijednost}]
function crtajStubice(kontejner, stavke, jedinica) {
    const maksimum = lijepiMaksimum(Math.max(...stavke.map(s => s.vrijednost)));
    const najveca = Math.max(...stavke.map(s => s.vrijednost));
    const kolone = `repeat(${stavke.length}, 1fr)`;
    const decimale = maksimum >= 100 ? 0 : 1;

    kontejner.replaceChildren();
    kontejner.appendChild(element('div', 'grafikon-jedinica', jedinica));

    const tijelo = element('div', 'grafikon-tijelo');
    const yOsa = element('div', 'y-osa brojevi');
    for (let i = 5; i >= 0; i--) yOsa.appendChild(element('span', '', broj(maksimum * i / 5, decimale)));

    const polje = element('div', 'grafikon-polje');
    const mreza = element('div', 'grafikon-mreza');
    const linije = element('div', 'mreza-linije');
    for (let i = 0; i < 6; i++) linije.appendChild(element('div'));
    const stubici = element('div', 'stubici');
    stubici.style.gridTemplateColumns = kolone;
    const xOsa = element('div', 'x-osa');
    xOsa.style.gridTemplateColumns = kolone;
    const zaCitac = element('ul', 'samo-citac');

    stavke.forEach(s => {
        const jeVrh = s.vrijednost === najveca && najveca > 0;
        const kolona = element('div', 'stub-kolona');
        const tekst = `${broj(s.vrijednost)} ${jedinica}`;
        kolona.appendChild(element('div', 'stub-oblacic brojevi' + (jeVrh ? ' uvijek' : ''), tekst));
        const stub = element('div', 'stub' + (jeVrh ? ' vrh' : ''));
        stub.style.height = `${(s.vrijednost / maksimum) * 100}%`;
        stub.title = `${s.oznaka}: ${tekst}`;
        kolona.appendChild(stub);
        stubici.appendChild(kolona);
        xOsa.appendChild(element('div', jeVrh ? 'vrh' : '', s.oznaka));
        zaCitac.appendChild(element('li', '', `${s.oznaka}: ${tekst}`));
    });

    mreza.append(linije, stubici);
    polje.append(mreza, xOsa);
    tijelo.append(yOsa, polje);
    kontejner.append(tijelo, zaCitac);
}

// Linijski grafikon prosjeka po satima (SVG, ista geometrija kao u prototipu)
function crtajSatniGrafikon(kontejner, vrijednosti) {
    const maks = Math.max(...vrijednosti);
    let korak = maks <= 5 ? 1 : Math.ceil(maks / 4);
    const vrhOse = Math.max(korak, Math.ceil(maks / korak) * korak);
    const x = h => 45 + h * 28;
    const y = v => 165 - (v / vrhOse) * 144;

    let svg = `<svg viewBox="0 0 720 205" class="svg-grafikon" role="img" aria-label="Prosječna satna proizvodnja, maksimum ${broj(maks)} kWh">`;
    for (let v = 0; v <= vrhOse; v += korak) {
        svg += `<path d="M45 ${y(v)}H690" stroke="#e7ebe3" fill="none"/><text x="20" y="${y(v) + 4}">${v}</text>`;
    }
    const tacke = vrijednosti.map((v, h) => `${x(h)},${y(v)}`).join(' ');
    svg += `<polygon points="${x(0)},165 ${tacke} ${x(23)},165" fill="#edf2df"/>`;
    svg += `<polyline points="${tacke}" fill="none" stroke="#638437" stroke-width="3" stroke-linejoin="round"/>`;
    const hMaks = vrijednosti.indexOf(maks);
    svg += `<circle cx="${x(hMaks)}" cy="${y(maks)}" r="5" fill="#e5a91a"/>`;
    for (let h = 0; h < 24; h += 3) {
        svg += `<text x="${x(h)}" y="190" text-anchor="middle">${String(h).padStart(2, '0')}h</text>`;
    }
    kontejner.innerHTML = svg + '</svg>';  // u SVG-u su samo naši brojevi
    return { maks, sat: hMaks };
}

// ===================================================================== MOBILNI MENI

function postaviMeni() {
    const dugme = document.getElementById('meniDugme');
    const sidebar = document.getElementById('sidebar');
    const prekrivac = document.getElementById('prekrivac');
    const postavi = otvoren => {
        sidebar.classList.toggle('otvoren', otvoren);
        prekrivac.classList.toggle('otvoren', otvoren);
        dugme.setAttribute('aria-expanded', otvoren);
    };
    dugme.addEventListener('click', () => postavi(true));
    prekrivac.addEventListener('click', () => postavi(false));
    document.addEventListener('keydown', e => { if (e.key === 'Escape') postavi(false); });
}

// ===================================================================== POČETNA

async function ucitajStatus(lokacija) {
    const kutija = document.getElementById('statusPodataka');
    try {
        const s = await api(`/api/status?lokacija=${encodeURIComponent(lokacija)}`);
        kutija.replaceChildren();
        if (s.status === 'NEMA_PODATAKA') {
            kutija.appendChild(element('span', '', s.poruka));
            return;
        }
        const ok = s.status === 'OK';
        const staro = ok && s.upozorenje;  // uspjelo, ali prije više od 3 h
        const stanje = element('span');
        stanje.append(element('span', 'status-tacka' + (ok ? (staro ? ' staro' : '') : ' greska')),
            element('strong', '', ok ? (staro ? 'Podaci nisu svježi' : 'Podaci su ažurni')
                                     : 'Posljednje preuzimanje nije uspjelo'));
        kutija.appendChild(stanje);
        if (ok) {
            kutija.append(
                element('span', '', `Posljednje ažuriranje: ${formatirajPreuzeto(s.preuzeto_utc)}`),
                element('span', '', `Izvor: ${s.izvor}`),
                element('span', '', `Satnih zapisa: ${s.broj_zapisa}`),
            );
            if (staro) kutija.appendChild(element('p', 'poruka poruka-upozorenje', s.upozorenje));
        } else {
            kutija.append(
                element('span', '', `Posljednji pokušaj: ${formatirajPreuzeto(s.preuzeto_utc)}`),
                element('span', '', s.posljednje_uspjesno_utc
                    ? `Posljednji ispravni podaci: ${formatirajPreuzeto(s.posljednje_uspjesno_utc)}`
                    : 'Ispravnih podataka još nema'),
                element('span', '', `Izvor: ${s.izvor}`),
            );
            kutija.appendChild(element('p', 'poruka poruka-upozorenje',
                'Meteorološki servis trenutno nije dostupan. Aplikacija prikazuje posljednje sačuvane podatke.'));
        }
    } catch (e) {
        kutija.replaceChildren(element('p', 'poruka poruka-greska', e.message));
    }
}

async function ucitajTemperaturu(lokacija) {
    const temp = document.getElementById('temperatura');
    const opis = document.getElementById('temperaturaVrijeme');
    try {
        // snaga=1 jer ruta računa i proizvodnju; ovdje nam treba samo temperatura
        const p = await api(`/api/prognoza?lokacija=${encodeURIComponent(lokacija)}&snaga=1`);
        const sada = p.sati.find(s => s.vrijeme === satZimsko());
        if (!sada || sada.meteoroloski.temperatura_c === null) throw new Error('nema podatka za ovaj sat');
        temp.textContent = `${broj(sada.meteoroloski.temperatura_c, 1)}°C`;
        const v = sada.vrijeme;
        opis.textContent = `${v.slice(8, 10)}.${v.slice(5, 7)}.${v.slice(0, 4)}. · ${v.slice(11, 13)}h · prognoza`;
        document.getElementById('trenutnoVrijeme').title =
            `Meteorološki podatak (${p.meteoroloski.izvor}, preuzeto ${formatirajPreuzeto(p.meteoroloski.preuzeto_utc)})`;
    } catch (e) {
        temp.textContent = '–';
        opis.textContent = 'temperatura nije dostupna';
    }
}

function pokreniPocetnu() {
    const izbor = document.getElementById('lokacijaPocetna');
    const ucitaj = () => { ucitajStatus(izbor.value); ucitajTemperaturu(izbor.value); };
    izbor.addEventListener('change', ucitaj);
    ucitaj();
}

// ===================================================================== ANALIZA

function tekstPreporuke(odnos) {
    if (odnos >= 100) {
        return 'Procijenjena godišnja proizvodnja premašuje godišnju potrošnju. Stvarna ušteda zavisi od vremena potrošnje i uslova sistema.';
    }
    return `Procijenjena proizvodnja pokriva oko ${broj(odnos, 0)} % godišnje potrošnje. ` +
        'Veći sistem ili povoljniji položaj panela povećali bi udio sopstvene energije.';
}

function prikaziProcjenu(r) {
    const p = r.procjena;
    const u = r.ulazi;
    document.getElementById('kpiProizvodnja').textContent = broj(p.godisnja_proizvodnja_kwh);
    document.getElementById('kpiOdnos').textContent = broj(p.odnos_proizvodnje_i_potrosnje_posto);
    document.getElementById('kpiPovrat').textContent = p.period_povrata_god === null ? '–' : broj(p.period_povrata_god);
    document.getElementById('kpiUsteda').textContent = broj(p.godisnja_usteda_eur);
    document.getElementById('ukupnoMjesecno').textContent = `${broj(p.godisnja_proizvodnja_kwh)} kWh`;

    document.getElementById('opisSistema').textContent =
        `${u.lokacija} · ${broj(u.snaga_kwp, 1)} kWp · nagib ${u.tilt}° · ${u.orijentacija}`;
    document.getElementById('izvorIstorija').replaceChildren(oznakaMeteo(r.meteoroloski));

    crtajStubice(document.getElementById('grafikonMjeseci'),
        p.mjesecna_proizvodnja.map(m => ({ oznaka: MJESECI_KRATKO[Number(m.mjesec.slice(5, 7)) - 1], vrijednost: m.kwh })),
        'kWh');

    document.getElementById('preporukaNaslov').textContent = p.preporuka;
    document.getElementById('preporukaTekst').textContent = tekstPreporuke(p.odnos_proizvodnje_i_potrosnje_posto);

    const vrh = crtajSatniGrafikon(document.getElementById('grafikonSati'), p.prosjek_po_satu_kwh);
    document.getElementById('satiPodnaslov').textContent =
        `${broj(r.meteoroloski.broj_sati, 0)} zapisa · ${p.pretpostavke.godina_podataka}. godina`;
    document.getElementById('satiMaksimum').textContent =
        `Najveća prosječna vrijednost: ${broj(vrh.maks)} kWh · ${vrh.sat}h`;

    document.getElementById('pretpostavke').textContent =
        `Investicija: ${broj(u.cijena_sistema, 0)} € · Cijena energije: ${broj(u.cijena_kwh)} €/kWh · ` +
        `Direktno iskorišćenje: ${broj(p.pretpostavke.udio_direktne_potrosnje * 100, 0)} % · ` +
        `Godišnja potrošnja: ${broj(u.godisnja_potrosnja_kwh, 0)} kWh · ` +
        `Faktor performansi (PR): ${broj(p.pretpostavke.pr)} · Meteorološka godina: ${p.pretpostavke.godina_podataka}.`;
}

async function ucitajPrognozuAnalize(podaci) {
    const poruka = document.getElementById('porukaPrognoza');
    const grafikon = document.getElementById('grafikonPrognoza');
    const izvor = document.getElementById('izvorPrognoza');
    const parametri = new URLSearchParams({
        lokacija: podaci.lokacija, snaga: podaci.snaga_kwp, tilt: podaci.tilt, orijentacija: podaci.orijentacija,
    });
    try {
        const p = await api(`/api/prognoza?${parametri}`);
        izvor.replaceChildren(oznakaMeteo(p.meteoroloski));
        prikaziPoruke(poruka, [{ vrsta: 'upozorenje', tekst: p.napomena }, { vrsta: 'upozorenje', tekst: p.upozorenje }]);
        crtajStubice(grafikon, p.dnevno.dani.map(d => ({ oznaka: formatirajDan(d.datum), vrijednost: d.ocekivano_kwh })), 'kWh');
    } catch (e) {
        izvor.replaceChildren();
        grafikon.replaceChildren();
        prikaziPoruke(poruka, [{ vrsta: 'greska', tekst: e.message }]);
    }
}

function pokreniAnalizu() {
    const forma = document.getElementById('formaAnaliza');
    const dugme = forma.querySelector('button[type=submit]');
    const poruka = document.getElementById('porukaAnaliza');
    const ucitavanje = document.getElementById('ucitavanjeAnaliza');
    const rezultati = document.getElementById('rezultatiAnaliza');

    forma.addEventListener('submit', async (dogadjaj) => {
        dogadjaj.preventDefault();
        const podaci = podaciForme(forma);
        dugme.disabled = true;
        ucitavanje.classList.remove('skriveno');
        prikaziPoruke(poruka, []);
        try {
            const r = await api('/api/procjena', podaci);
            prikaziProcjenu(r);
            prikaziPoruke(poruka, [{ vrsta: 'upozorenje', tekst: r.napomena }]);
            rezultati.classList.remove('skriveno');
            ucitajPrognozuAnalize(podaci);
        } catch (e) {
            rezultati.classList.add('skriveno');
            prikaziPoruke(poruka, [{ vrsta: 'greska', tekst: e.message }]);
        } finally {
            dugme.disabled = false;
            ucitavanje.classList.add('skriveno');
        }
    });

    // Odmah prikaži procjenu za podrazumijevani (testni) sistem iz forme
    forma.requestSubmit();
}

// ===================================================================== PRAĆENJE RADA I ALARM

function prikaziPracenje(r) {
    document.getElementById('opisPracenje').textContent =
        `${r.lokacija} · ${r.datum.slice(8, 10)}.${r.datum.slice(5, 7)}.${r.datum.slice(0, 4)}. · ` +
        `${broj(r.snaga_kwp, 1)} kWp · nagib ${r.tilt}° · ${r.orijentacija}`;
    document.getElementById('izvorPracenje').replaceChildren(oznakaMeteo(r.meteoroloski));
    document.getElementById('ocekivanoKwh').textContent = `${broj(r.ocekivano.kwh)} kWh`;
    document.getElementById('izmjerenoKwh').textContent = `${broj(r.izmjereno.kwh)} kWh`;

    const simulirano = r.izmjereno.oznaka === 'simulirano';
    document.getElementById('izmjerenoNaslov').textContent = simulirano ? 'Simulirana proizvodnja' : 'Izmjerena proizvodnja';
    const oznaka = document.getElementById('izmjerenoOznaka');
    oznaka.className = 'oznaka ' + (simulirano ? 'oznaka-sim' : 'oznaka-uneseno');
    oznaka.textContent = simulirano ? 'Simulirano — nije stvarno mjerenje' : 'Uneseno (vaše mjerenje)';

    const a = r.alarm;
    document.getElementById('odstupanje').textContent = a.D === null ? '—' : `${broj(a.D, 1)} %`;
    const status = document.getElementById('alarmStatus');
    status.className = 'alarm-status' + (a.status === 'ALARM' ? ' alarm' : a.status === 'NEMA_PROIZVODNJE' ? ' neutralno' : '');
    const znak = a.status === 'ALARM' ? '⚠ ' : a.status === 'OK' ? '✓ ' : 'ℹ ';
    status.textContent = znak + a.poruka + (simulirano ? ' (simulacija)' : '');

    prikaziPoruke(document.getElementById('upozorenjePracenje'),
        [{ vrsta: 'upozorenje', tekst: r.napomena }, { vrsta: 'upozorenje', tekst: r.upozorenje }]);
}

function pokreniPracenje() {
    const forma = document.getElementById('formaPracenje');
    const poruka = document.getElementById('porukaPracenje');
    const rezultati = document.getElementById('rezultatiPracenje');
    document.getElementById('datum').value = danasZimsko();

    forma.addEventListener('submit', async (dogadjaj) => {
        dogadjaj.preventDefault();
        const nacin = dogadjaj.submitter ? dogadjaj.submitter.dataset.nacin : 'izmjereno';
        const podaci = podaciForme(forma);
        // Šaljemo ILI izmjereno ILI simulaciju (server odbija oba)
        if (nacin === 'simulacija') {
            delete podaci.izmjereno_kwh;
        } else {
            delete podaci.simuliraj_gubitak;
            if (!podaci.izmjereno_kwh) {
                rezultati.classList.add('skriveno');
                prikaziPoruke(poruka, [{ vrsta: 'greska',
                    tekst: 'Unesite izmjerenu proizvodnju za taj dan ili koristite dugme „Simuliraj gubitak“.' }]);
                document.getElementById('izmjereno').focus();
                return;
            }
        }
        forma.querySelectorAll('button').forEach(b => { b.disabled = true; });
        prikaziPoruke(poruka, []);
        try {
            prikaziPracenje(await api('/api/pracenje', podaci));
            rezultati.classList.remove('skriveno');
        } catch (e) {
            rezultati.classList.add('skriveno');
            prikaziPoruke(poruka, [{ vrsta: 'greska', tekst: e.message }]);
        } finally {
            forma.querySelectorAll('button').forEach(b => { b.disabled = false; });
        }
    });
}

// ===================================================================== START

document.addEventListener('DOMContentLoaded', () => {
    postaviMeni();
    const stranica = document.body.dataset.stranica;
    if (stranica === 'pocetna') pokreniPocetnu();
    if (stranica === 'analiza') pokreniAnalizu();
    if (stranica === 'pracenje') pokreniPracenje();
});
