// SolarCheck ME — tok A "Planiram ugradnju": forma u koracima (A1) i rezultati (A2).
// Koristi zajedničke funkcije iz app.js (api, broj, element, crtajStubice...).
// Svi brojevi na stranici rezultata dolaze iz API-ja; ovdje se samo prikazuju.

// ===================================================================== A1: FORMA U KORACIMA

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

// Provjeri sva brojčana polja jednog koraka; vraća prvo neispravno polje ili null
function prvoNeispravno(korak) {
    let prvo = null;
    korak.querySelectorAll('input[data-min]').forEach(polje => {
        if (!provjeriPolje(polje) && !prvo) prvo = polje;
    });
    return prvo;
}

function pokreniUnos() {
    const forma = document.getElementById('formaUnos');
    const koraci = [...forma.querySelectorAll('fieldset.korak')];
    const traka = [...document.querySelectorAll('#koraci li')];
    const nazad = document.getElementById('dugmeNazad');
    const dalje = document.getElementById('dugmeDalje');
    const izracunaj = document.getElementById('dugmeIzracunaj');
    let trenutni = 0;

    // Sa JS-om: jedan korak u trenutku (bez JS-a forma pokazuje sve korake odjednom)
    forma.classList.add('po-koracima');

    function prikazi(i, fokus = true) {
        trenutni = i;
        koraci.forEach((k, j) => { k.hidden = j !== i; });
        traka.forEach((li, j) => {
            li.classList.toggle('zavrsen', j < i);
            if (j === i) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current');
        });
        nazad.hidden = i === 0;
        dalje.hidden = i === koraci.length - 1;
        izracunaj.hidden = i !== koraci.length - 1;
        if (fokus) koraci[i].querySelector('input, select').focus();
    }

    dalje.addEventListener('click', () => {
        const pogresno = prvoNeispravno(koraci[trenutni]);
        if (pogresno) pogresno.focus(); else prikazi(trenutni + 1);
    });
    nazad.addEventListener('click', () => prikazi(trenutni - 1));

    // Provjera pri napuštanju polja (ne dok korisnik još kuca)
    forma.querySelectorAll('input[data-min]').forEach(polje => {
        polje.addEventListener('blur', () => { if (polje.value.trim()) provjeriPolje(polje); });
    });

    forma.addEventListener('submit', dogadjaj => {
        // Enter u polju prije posljednjeg koraka = "Dalje"
        if (trenutni < koraci.length - 1) {
            dogadjaj.preventDefault();
            dalje.click();
            return;
        }
        // Prije slanja provjeri sve korake; pokaži prvi koji ima grešku
        for (let i = 0; i < koraci.length; i++) {
            const pogresno = prvoNeispravno(koraci[i]);
            if (pogresno) {
                dogadjaj.preventDefault();
                prikazi(i, false);
                pogresno.focus();
                return;
            }
        }
        // Ispravno -> forma se šalje (GET) na /planiram/rezultati?...
    });

    prikazi(0, false);
}

// ===================================================================== A2: REZULTATI

const POLJA_PROCJENE = ['lokacija', 'snaga_kwp', 'tilt', 'orijentacija',
                        'godisnja_potrosnja_kwh', 'cijena_kwh', 'cijena_sistema'];

function opisSistema(u) {
    return `${u.lokacija} · ${broj(u.snaga_kwp, 1)} kWp · nagib ${u.tilt}° · ${u.orijentacija}`;
}

// Kumulativna ušteda po godinama (SVG): stubić za svaku godinu, isprekidana linija = ulaganje,
// tačka = trenutak povrata. U SVG-u su samo brojevi iz API-ja formatirani funkcijom broj().
function crtajUstedu(kontejner, usteda, ulaganje, povrat) {
    // Prikazujemo bar 25 godina (uobičajen vijek panela), ili do malo poslije povrata (najviše 50)
    const godina = povrat ? Math.min(Math.max(25, Math.ceil(povrat) + 3), 50) : 25;
    const S = 720, V = 300, L = 72, D = 16, G = 28, Dn = 36;   // širina, visina, margine
    const korak = (S - L - D) / godina;
    const maksY = lijepiMaksimum(Math.max(usteda * godina, ulaganje * 1.15));
    const y = v => G + (1 - v / maksY) * (V - G - Dn);
    const x = t => L + t * korak;   // t = vrijeme u godinama od ugradnje

    let svg = `<svg class="svg-grafikon" viewBox="0 0 ${S} ${V}" aria-hidden="true">`;
    for (let i = 0; i <= 5; i++) {
        const v = maksY * i / 5;
        svg += `<line class="svg-mreza" x1="${L}" x2="${S - D}" y1="${y(v)}" y2="${y(v)}"/>`;
        svg += `<text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${broj(v, 0)} €</text>`;
    }
    for (let g = 1; g <= godina; g++) {
        const ukupno = usteda * g;
        const klasa = ukupno >= ulaganje ? 'svg-stub-poslije' : 'svg-stub-prije';
        svg += `<rect class="${klasa}" x="${x(g - 1) + korak * 0.15}" y="${y(ukupno)}" width="${korak * 0.7}" height="${y(0) - y(ukupno)}" rx="2"/>`;
        if (g === 1 || g % 5 === 0) {
            svg += `<text x="${x(g - 0.5)}" y="${V - Dn + 18}" text-anchor="middle">${g}.</text>`;
        }
    }
    svg += `<line class="svg-ulaganje" x1="${L}" x2="${S - D}" y1="${y(ulaganje)}" y2="${y(ulaganje)}"/>`;
    svg += `<text class="svg-natpis" x="${L + 6}" y="${y(ulaganje) - 8}">Ulaganje ${broj(ulaganje, 0)} €</text>`;
    if (povrat && povrat <= godina) {
        svg += `<circle class="svg-tacka" cx="${x(povrat)}" cy="${y(ulaganje)}" r="7"/>`;
        const desno = x(povrat) > S * 0.7;
        svg += `<text class="svg-natpis" x="${x(povrat) + (desno ? -12 : 12)}" y="${y(ulaganje) + 22}" text-anchor="${desno ? 'end' : 'start'}">Povrat ≈ ${broj(povrat, 1)} god.</text>`;
    }
    svg += `<text x="${S - D}" y="${V - 4}" text-anchor="end">godina od ugradnje</text></svg>`;

    const legenda = element('ul', 'legenda-grafikona');
    [['prije', 'ušteda još manja od ulaganja'], ['poslije', 'ulaganje vraćeno'], ['ulaganje', 'cijena sistema']]
        .forEach(([klasa, tekst]) => {
            const li = element('li');
            li.append(element('span', 'legenda-boja ' + klasa), element('span', '', tekst));
            legenda.appendChild(li);
        });
    const zaCitac = element('p', 'samo-citac', povrat
        ? `Godišnja ušteda ${broj(usteda)} €. Nakon ${broj(povrat, 1)} godina ukupna ušteda dostiže ulaganje od ${broj(ulaganje, 0)} €. Nakon ${godina} godina ukupna ušteda je ${broj(usteda * godina, 0)} €.`
        : 'Godišnja ušteda je 0 €, pa se ulaganje u ovom modelu ne vraća.');

    kontejner.innerHTML = svg;   // samo naši brojevi, bez korisničkog teksta
    kontejner.append(legenda, zaCitac);
}

function prikaziProcjenu(r) {
    const p = r.procjena;
    const u = r.ulazi;
    document.getElementById('sazetakUlaza').textContent = opisSistema(u);
    document.getElementById('kpiProizvodnja').textContent = `${broj(p.godisnja_proizvodnja_kwh)} kWh`;
    document.getElementById('kpiPokrivenost').textContent = `${broj(p.odnos_proizvodnje_i_potrosnje_posto, 1)} %`;
    document.getElementById('kpiUsteda').textContent = `${broj(p.godisnja_usteda_eur)} €`;
    document.getElementById('kpiPovrat').textContent =
        p.period_povrata_god === null ? 'nema povrata' : `${broj(p.period_povrata_god, 1)} god.`;
    document.getElementById('karticeStat').setAttribute('aria-busy', 'false');

    const preporuka = document.getElementById('preporuka');
    preporuka.textContent = p.preporuka;
    preporuka.hidden = !p.preporuka;

    // Mjeseci
    const izvor = document.getElementById('izvorMjeseci');
    izvor.replaceChildren(oznakaMeteo(r.meteoroloski),
        document.createTextNode(` ${p.pretpostavke.godina_podataka}. godina · ${broj(r.meteoroloski.broj_sati, 0)} satnih zapisa`));
    crtajStubice(document.getElementById('grafikonMjeseci'),
        p.mjesecna_proizvodnja.map(m => ({ oznaka: MJESECI_KRATKO[Number(m.mjesec.slice(5, 7)) - 1], vrijednost: m.kwh })),
        'kWh');

    // Ušteda kroz godine
    document.getElementById('opisUsteda').textContent = p.period_povrata_god === null
        ? 'Procijenjena ušteda je 0 €, pa se ulaganje u ovom modelu ne vraća.'
        : `Uz godišnju uštedu od ${broj(p.godisnja_usteda_eur)} €, ulaganje od ${broj(u.cijena_sistema, 0)} € ` +
          `vraća se za oko ${broj(p.period_povrata_god, 1)} godina.`;
    crtajUstedu(document.getElementById('grafikonUsteda'),
        p.godisnja_usteda_eur, u.cijena_sistema, p.period_povrata_god);

    // Pretpostavke — sve vrijednosti iz odgovora
    const lista = document.getElementById('pretpostavke');
    lista.replaceChildren(...[
        `Faktor performansi (PR): ${broj(p.pretpostavke.pr)}`,
        `Udio proizvodnje koji domaćinstvo direktno potroši: ${broj(p.pretpostavke.udio_direktne_potrosnje * 100, 0)} % (pretpostavka)`,
        `Godišnja potrošnja: ${broj(u.godisnja_potrosnja_kwh, 0)} kWh · cijena struje: ${broj(u.cijena_kwh)} €/kWh · cijena sistema: ${broj(u.cijena_sistema, 0)} €`,
        `Meteorološki podaci: ${r.meteoroloski.izvor}, ${p.pretpostavke.godina_podataka}. godina`,
        r.napomena_vrijeme,
    ].map(t => element('li', '', t)));
}

async function ucitajProcjenu(ulazi) {
    const greska = document.getElementById('greskaProcjene');
    const rezultati = document.getElementById('rezultati');
    const napomena = document.getElementById('napomenaProcjene');
    greska.replaceChildren();
    napomena.replaceChildren(ucitavanje('Računam procjenu… Za novi položaj panela podaci se prvi put preuzimaju, to može potrajati.'));
    try {
        const r = await api('/api/procjena', ulazi);
        prikaziProcjenu(r);
        prikaziPoruke(napomena, [['upozorenje', r.napomena]]);
    } catch (e) {
        // Bez lažnih brojeva: sakrij rezultate, prikaži grešku i ponudi ponovni pokušaj
        rezultati.hidden = true;
        const ponovo = element('button', 'dugme dugme-sporedno', 'Pokušaj ponovo');
        ponovo.type = 'button';
        ponovo.addEventListener('click', () => { rezultati.hidden = false; ucitajProcjenu(ulazi); });
        greska.replaceChildren(poruka('greska', e.message), ponovo);
    }
}

async function ucitajPrognozuRezultata(ulazi) {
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

// Jedan red u poređenju: naziv, traka, kWh, razlika i značke
function redPoredjenja(polozaj, naziv, maks) {
    const li = element('li', 'traka-red' + (polozaj.najbolje ? ' najbolje' : ''));
    li.appendChild(element('span', 'traka-naziv', naziv));
    const polje = element('span', 'traka-polje');
    polje.setAttribute('aria-hidden', 'true');
    const kwh = polozaj.godisnja_proizvodnja_kwh;
    if (kwh !== null) {
        const traka = element('span', 'traka');
        traka.style.width = `${kwh / maks * 100}%`;
        polje.appendChild(traka);
    }
    li.appendChild(polje);

    const detalji = element('span', 'traka-detalji');
    if (kwh === null) {
        detalji.appendChild(element('span', '', 'podaci trenutno nisu dostupni'));
    } else {
        detalji.appendChild(element('span', '', `${broj(kwh, 0)} kWh`));
        const razlika = polozaj.u_odnosu_na_izabrano_posto;
        if (!polozaj.izabrano && razlika !== null) {
            detalji.appendChild(element('span', '', `(${razlika > 0 ? '+' : ''}${broj(razlika, 1)} %)`));
        }
    }
    if (polozaj.izabrano) detalji.appendChild(element('span', 'znacka znacka-izbor', 'vaš izbor'));
    if (polozaj.najbolje) detalji.appendChild(element('span', 'znacka znacka-najbolje', '✓ najviše'));
    li.appendChild(detalji);
    return li;
}

function prikaziPoredjenje(kutija, r) {
    const p = r.procjena;
    const sve = [...p.nagibi, ...p.orijentacije].map(x => x.godisnja_proizvodnja_kwh || 0);
    const maks = Math.max(...sve);
    const b = p.najbolje;

    const zakljucak = b.izabrano
        ? `Vaš izbor (nagib ${b.tilt}°, ${b.orijentacija}) daje najviše od poređenih položaja: ${broj(b.godisnja_proizvodnja_kwh, 0)} kWh godišnje.`
        : `Najviše daje nagib ${b.tilt}° i orijentacija ${b.orijentacija}: ${broj(b.godisnja_proizvodnja_kwh, 0)} kWh godišnje` +
          (b.u_odnosu_na_izabrano_posto !== null ? `, ${broj(b.u_odnosu_na_izabrano_posto, 1)} % više od vašeg izbora.` : '.');

    const grupe = element('div', 'poredjenje-grupe');
    [[`Nagib (orijentacija: ${r.orijentacija})`, p.nagibi, x => `${x.tilt}°`],
     [`Orijentacija (nagib: ${r.tilt}°)`, p.orijentacije, x => x.orijentacija]]
        .forEach(([naslov, polozaji, naziv]) => {
            const grupa = element('div');
            const lista = element('ul', 'trake');
            polozaji.forEach(x => lista.appendChild(redPoredjenja(x, naziv(x), maks)));
            grupa.append(element('h3', '', naslov), lista);
            grupe.appendChild(grupa);
        });

    const izvor = element('p', 'kartica-opis');
    if (r.meteoroloski) izvor.append(oznakaMeteo(r.meteoroloski), document.createTextNode(` ${r.godina_podataka}. godina`));
    kutija.replaceChildren(poruka('ok', zakljucak), grupe, izvor);
    if (r.napomena) kutija.appendChild(poruka('upozorenje', r.napomena));
}

async function ucitajPoredjenje(ulazi, dugme) {
    const kutija = document.getElementById('poredjenje');
    const upit = new URLSearchParams({
        lokacija: ulazi.lokacija, snaga: ulazi.snaga_kwp, tilt: ulazi.tilt, orijentacija: ulazi.orijentacija,
    });
    dugme.disabled = true;
    kutija.replaceChildren(ucitavanje('Upoređujem 9 položaja… Prvi put može potrajati do 30 sekundi.'));
    try {
        prikaziPoredjenje(kutija, await api(`/api/poredjenje?${upit}`));
        dugme.hidden = true;   // rezultat je tu; ponovni klik ne treba
    } catch (e) {
        kutija.replaceChildren(poruka('greska', e.message));
        dugme.disabled = false;
        dugme.textContent = 'Pokušaj ponovo';
    }
}

function pokreniRezultate() {
    const upit = new URLSearchParams(window.location.search);
    if (!POLJA_PROCJENE.every(p => upit.get(p))) {
        // Prazno stanje: nema unosa u adresi
        document.getElementById('rezultati').hidden = true;
        document.querySelector('.sazetak').hidden = true;
        document.getElementById('bezUnosa').hidden = false;
        return;
    }
    const ulazi = Object.fromEntries(POLJA_PROCJENE.map(p => [p, upit.get(p)]));
    const cist = new URLSearchParams(ulazi).toString();

    zapamti(KLJUC_PROCJENA, cist);   // za link "Rezultati" u navigaciji
    const izmijeni = document.getElementById('izmijeniUnos');
    izmijeni.search = cist;           // forma se vraća popunjena
    document.getElementById('sazetakUlaza').textContent =
        `${ulazi.lokacija} · ${ulazi.snaga_kwp} kWp · nagib ${ulazi.tilt}° · ${ulazi.orijentacija}`;

    ucitajProcjenu(ulazi);
    ucitajPrognozuRezultata(ulazi);
    const dugme = document.getElementById('dugmePoredjenje');
    dugme.addEventListener('click', () => ucitajPoredjenje(ulazi, dugme));
}

// ===================================================================== POKRETANJE

document.addEventListener('DOMContentLoaded', () => {
    const stranica = document.body.dataset.stranica;
    if (stranica === 'planiram_unos') pokreniUnos();
    if (stranica === 'planiram_rezultati') pokreniRezultate();
});
