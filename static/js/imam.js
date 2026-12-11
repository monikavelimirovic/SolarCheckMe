// SolarCheck ME — tok B "Već imam panele": sistem (B1), praćenje (B2) i statistika (B3).
// Koristi zajedničke funkcije iz app.js. Svi brojevi dolaze iz API-ja.
//
// Gdje je sistem? Prvo u adresi (?lokacija=...&snaga_kwp=...), pa u localStorage.
// Adresa je dovoljna: praćenje radi i kad preglednik ne dozvoljava pamćenje.

const POLJA_SISTEMA = ['lokacija', 'snaga_kwp', 'tilt', 'orijentacija'];

// ===================================================================== SISTEM

function sistemIzAdrese() {
    const upit = new URLSearchParams(window.location.search);
    if (!POLJA_SISTEMA.every(p => upit.get(p))) return null;
    return Object.fromEntries(POLJA_SISTEMA.map(p => [p, upit.get(p)]));
}

function sacuvaniSistem() {
    const s = procitajZapamceno(KLJUC_SISTEM);
    if (!s || typeof s !== 'object') return null;
    return POLJA_SISTEMA.every(p => typeof s[p] === 'string' && s[p]) ? s : null;
}

// Sistem iz adrese ima prednost (i zapamti se); inače sačuvani; inače null
function trenutniSistem() {
    const izAdrese = sistemIzAdrese();
    if (izAdrese) {
        zapamti(KLJUC_SISTEM, izAdrese);
        return izAdrese;
    }
    return sacuvaniSistem();
}

function upitSistema(s) {
    return new URLSearchParams(POLJA_SISTEMA.map(p => [p, s[p]])).toString();
}

function opisSistema(s) {
    return `${s.lokacija} · ${s.snaga_kwp} kWp · nagib ${s.tilt}° · ${s.orijentacija}`;
}

// Da li preglednik dozvoljava pamćenje (privatni režim ga često zabrani)
function pamcenjeRadi() {
    try {
        localStorage.setItem('solarcheck.proba', '1');
        localStorage.removeItem('solarcheck.proba');
        return true;
    } catch (e) {
        return false;
    }
}

// Linkovi toka B (navigacija i na stranici) nose sistem u adresi
function poveziLinkove(s) {
    const upit = upitSistema(s);
    document.querySelectorAll('a[data-ruta^="imam_"], #izmijeniSistem, #linkStatistika, #linkUnos')
        .forEach(link => { link.search = upit; });
}

// Zaglavlje B2/B3: opis sistema + linkovi. Bez sistema -> na B1.
function pripremiSistem() {
    const s = trenutniSistem();
    if (!s) {
        window.location.replace(document.getElementById('izmijeniSistem').pathname);
        return null;
    }
    document.getElementById('opisSistema').textContent = opisSistema(s);
    poveziLinkove(s);
    return s;
}

// ===================================================================== B1: MOJ SISTEM

function pokreniSistem() {
    const forma = document.getElementById('formaSistem');
    if (!pamcenjeRadi()) document.getElementById('bezPamcenja').hidden = false;

    // Ako se ne vraćamo sa "Izmijeni" (sistem u adresi), popuni formu sačuvanim sistemom
    const sacuvan = sacuvaniSistem();
    if (sacuvan && !sistemIzAdrese()) {
        POLJA_SISTEMA.forEach(p => { forma.elements[p].value = sacuvan[p]; });
        document.getElementById('sacuvaniOpis').textContent = opisSistema(sacuvan);
        document.getElementById('sacuvaniPrati').search = upitSistema(sacuvan);
        document.getElementById('sacuvaniSistem').hidden = false;
    }

    document.getElementById('zaboraviSistem').addEventListener('click', () => {
        zaboravi(KLJUC_SISTEM);
        document.getElementById('sacuvaniSistem').hidden = true;
        forma.elements.snaga_kwp.focus();
    });

    forma.addEventListener('submit', dogadjaj => {
        const snaga = forma.elements.snaga_kwp;
        if (!provjeriPolje(snaga)) {
            dogadjaj.preventDefault();
            snaga.focus();
            return;
        }
        // Zapamti (ako može); forma zatim ide na /imam/pracenje?... i bez pamćenja
        zapamti(KLJUC_SISTEM, Object.fromEntries(POLJA_SISTEMA.map(p => [p, forma.elements[p].value.trim()])));
    });
}

// ===================================================================== B2: PRAĆENJE

// Veliki status: ikona + naslov + objašnjenje (nikad samo boja)
function statusAlarma(alarm, simulirano) {
    const vrste = {
        ALARM: ['greska', 'ALARM — proizvodnja je premala'],
        OK: ['ok', 'OK — sistem radi u očekivanim granicama'],
        NEMA_PROIZVODNJE: ['upozorenje', 'Za ovaj dan nije očekivana proizvodnja'],
    };
    let [vrsta, naslov] = vrste[alarm.status];
    // Izmjereno mnogo VIŠE od očekivanog: nije alarm, ali je žuto upozorenje (provjerite unos)
    if (alarm.provjeri_unos) [vrsta, naslov] = ['upozorenje', 'Provjerite unos — proizvodnja je neobično visoka'];
    const kutija = element('div', 'status-veliki status-' + vrsta);
    kutija.tabIndex = -1;   // da fokus može doći ovdje poslije provjere
    const ikona = element('span', 'status-veliki-ikona');
    ikona.innerHTML = IKONE[vrsta];
    const tekst = element('div');
    tekst.append(element('strong', '', naslov + (simulirano ? ' (simulacija)' : '')),
                 element('p', '', alarm.poruka));
    kutija.append(ikona, tekst);
    return kutija;
}

function oznakaIzmjerenog(vrsta) {
    return vrsta === 'simulirano'
        ? element('span', 'oznaka oznaka-sim', 'Simulirano — nije stvarno mjerenje')
        : element('span', 'oznaka oznaka-unos', 'Vaš unos');
}

function prikaziRezultatPracenja(r) {
    const simulirano = r.izmjereno.oznaka === 'simulirano';
    const status = statusAlarma(r.alarm, simulirano);
    document.getElementById('statusAlarma').replaceChildren(status);
    document.getElementById('ocekivanoKwh').textContent = `${broj(r.ocekivano.kwh)} kWh`;
    document.getElementById('izmjerenoKwh').textContent = `${broj(r.izmjereno.kwh)} kWh`;
    document.getElementById('izmjerenoNaslov').textContent = simulirano ? 'Simulirana proizvodnja' : 'Izmjerena proizvodnja';
    document.getElementById('izmjerenoOznaka').replaceChildren(oznakaIzmjerenog(r.izmjereno.oznaka));
    document.getElementById('odstupanje').textContent = r.alarm.D === null ? '—' : `${broj(r.alarm.D, 1)} %`;
    document.getElementById('izvorPracenje').replaceChildren(oznakaMeteo(r.meteoroloski));
    prikaziPoruke(document.getElementById('napomenePracenje'), [
        ['upozorenje', r.napomena],
        ['upozorenje', r.upozorenje],
        r.statistika.sacuvano ? ['ok', 'Sačuvano u statistiku. Novi unos za isti dan zamjenjuje stari.']
                              : ['upozorenje', r.statistika.razlog],
    ]);
    document.getElementById('rezultatPracenje').hidden = false;
    status.focus();
}

function pokreniPracenje() {
    const s = pripremiSistem();
    if (!s) return;
    const forma = document.getElementById('formaPracenje');
    const datum = document.getElementById('datum');
    const poljeIzmjereno = document.getElementById('poljeIzmjereno');
    const poljeGubitak = document.getElementById('poljeGubitak');
    const izmjereno = document.getElementById('izmjereno');
    const gubitak = document.getElementById('gubitak');
    const dugme = document.getElementById('dugmeProvjeri');
    const porukaKutija = document.getElementById('porukaPracenje');

    datum.value = danasZimsko();
    datum.max = danasZimsko();
    // Polje za datum prikazuje format preglednika (npr. 12/11/2026), zato ispod pišemo naš: "petak, 11.12.2026."
    const datumIspis = document.getElementById('datumIspis');
    const ispisiDatum = () => {
        datumIspis.textContent = /^\d{4}-\d{2}-\d{2}$/.test(datum.value) ? `Izabrani dan: ${datumPuno(datum.value)}` : '';
    };
    datum.addEventListener('input', ispisiDatum);
    datum.addEventListener('change', ispisiDatum);
    ispisiDatum();
    // Najviše što sistem može proizvesti za dan (ista granica kao na serveru)
    const snaga = Number(s.snaga_kwp.replace(',', '.'));
    if (Number.isFinite(snaga)) izmjereno.dataset.max = String(snaga * 24);

    const nacin = () => forma.elements.nacin.value;
    forma.querySelectorAll('input[name="nacin"]').forEach(radio => radio.addEventListener('change', () => {
        poljeIzmjereno.hidden = nacin() !== 'izmjereno';
        poljeGubitak.hidden = nacin() !== 'simulacija';
    }));

    forma.addEventListener('submit', async dogadjaj => {
        dogadjaj.preventDefault();
        // Datum: obavezan i ne u budućnosti (statistika pokriva dane do danas)
        const greskaDatuma = document.getElementById('datumGreska');
        const losDatum = !datum.value ? 'Izaberite dan.' : datum.value > danasZimsko() ? 'Dan ne može biti u budućnosti.' : '';
        greskaDatuma.textContent = losDatum;
        greskaDatuma.hidden = !losDatum;
        datum.setAttribute('aria-invalid', losDatum ? 'true' : 'false');
        if (losDatum) { datum.focus(); return; }

        const polje = nacin() === 'izmjereno' ? izmjereno : gubitak;
        if (!provjeriPolje(polje)) { polje.focus(); return; }

        const tijelo = { ...s, datum: datum.value };
        tijelo[polje.name] = polje.value.trim();
        dugme.disabled = true;
        porukaKutija.replaceChildren(ucitavanje('Računam očekivanu proizvodnju…'));
        try {
            const r = await api('/api/pracenje', tijelo);
            porukaKutija.replaceChildren();
            prikaziRezultatPracenja(r);
        } catch (e) {
            document.getElementById('rezultatPracenje').hidden = true;
            porukaKutija.replaceChildren(poruka('greska', e.message));
        } finally {
            dugme.disabled = false;
        }
    });
}

// Trenutni datum u zimskom vremenu (UTC+1), kao u bazi: "2026-12-08"
function danasZimsko() {
    return new Date(Date.now() + 3600 * 1000).toISOString().slice(0, 10);
}

// ===================================================================== B3: STATISTIKA (grafikoni)

// Svi datumi od 'od' do 'do' (uključivo), npr. ['2026-12-02', ..., '2026-12-08']
function datumiPerioda(od, doDatuma) {
    const dani = [];
    for (let d = new Date(od + 'T00:00:00Z'); d.toISOString().slice(0, 10) <= doDatuma; d.setUTCDate(d.getUTCDate() + 1)) {
        dani.push(d.toISOString().slice(0, 10));
    }
    return dani;
}

// Oznaka dana ispod ose. korak = širina jednog dana u pikselima.
// Ima li mjesta (široki ekran, 7 dana): "pon 08.12.". Inače kratko "08.12." i samo svaki n-ti dan
// (računato od posljednjeg), da se oznake ne preklapaju: za 30 dana najmanje svaki 5. dan.
function oznakaDana(datum, i, ukupno, korak) {
    if (ukupno <= 7 && korak >= 70) return formatirajDan(datum);
    const svakiNti = Math.max(ukupno <= 7 ? 1 : 5, Math.ceil(44 / korak));
    return (ukupno - 1 - i) % svakiNti === 0 ? `${datum.slice(8, 10)}.${datum.slice(5, 7)}.` : '';
}

function legenda(stavke) {
    const ul = element('ul', 'legenda-grafikona');
    stavke.forEach(([klasa, tekst]) => {
        const li = element('li');
        li.append(element('span', 'legenda-boja ' + klasa), element('span', '', tekst));
        ul.appendChild(li);
    });
    return ul;
}

// Očekivano vs izmjereno: dva stubića po danu. Simulirani dan je šrafiran i označen "sim.".
function crtajDane(kontejner, dani, mapa) {
    const S = sirinaGrafikona(kontejner), V = 270, L = 56, D = 8, G = 36, Dn = 34;
    const vrijednosti = [...mapa.values()].flatMap(m => [m.ocekivano.kwh, m.izmjereno.kwh]);
    const maksY = lijepiMaksimum(Math.max(...vrijednosti));
    const korak = (S - L - D) / dani.length;
    const sirina = Math.min(korak * 0.36, 26);
    const y = v => G + (1 - v / maksY) * (V - G - Dn);

    let svg = `<svg class="svg-grafikon" viewBox="0 0 ${S} ${V}" aria-hidden="true">` +
        '<defs><pattern id="srafura" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">' +
        '<rect class="svg-sim-pozadina" width="6" height="6"/><line class="svg-sim-linija" x1="0" y1="0" x2="0" y2="6"/></pattern></defs>';
    for (let i = 0; i <= 5; i++) {   // 5 podjela, kao u lijepiMaksimum: okrugle vrijednosti
        const v = maksY * i / 5;
        svg += `<line class="svg-mreza" x1="${L}" x2="${S - D}" y1="${y(v)}" y2="${y(v)}"/>` +
               `<text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${broj(v, 0)}</text>`;
    }
    dani.forEach((datum, i) => {
        const sredina = L + (i + 0.5) * korak;
        const m = mapa.get(datum);
        if (m) {
            const sim = m.izmjereno.oznaka === 'simulirano';
            // <title> = tooltip sa tačnom vrijednošću pri prelazu mišem
            svg += `<rect class="svg-ocekivano" x="${sredina - sirina}" y="${y(m.ocekivano.kwh)}" width="${sirina}" height="${y(0) - y(m.ocekivano.kwh)}" rx="2">` +
                   `<title>${formatirajDan(datum)}: očekivano ${broj(m.ocekivano.kwh)} kWh (procjena)</title></rect>`;
            svg += `<rect class="${sim ? 'svg-simulirano' : 'svg-izmjereno'}" x="${sredina}" y="${y(m.izmjereno.kwh)}" width="${sirina}" height="${y(0) - y(m.izmjereno.kwh)}" rx="2"${sim ? ' fill="url(#srafura)"' : ''}>` +
                   `<title>${formatirajDan(datum)}: ${sim ? 'simulirano' : 'izmjereno'} ${broj(m.izmjereno.kwh)} kWh${sim ? ' (nije stvarno mjerenje)' : ''}</title></rect>`;
            if (sim && dani.length <= 7) {
                svg += `<text class="svg-sim-tekst" x="${sredina + sirina / 2}" y="${y(m.izmjereno.kwh) - 6}" text-anchor="middle">sim.</text>`;
            }
        }
        const oznaka = oznakaDana(datum, i, dani.length, korak);
        if (oznaka) svg += `<text x="${sredina}" y="${V - Dn + 20}" text-anchor="middle">${oznaka}</text>`;
    });
    svg += `<text x="${L - 8}" y="${G - 10}" text-anchor="end">kWh</text></svg>`;

    const zaCitac = element('ul', 'samo-citac');
    dani.filter(d => mapa.has(d)).forEach(d => {
        const m = mapa.get(d);
        zaCitac.appendChild(element('li', '', `${formatirajDan(d)}: očekivano ${broj(m.ocekivano.kwh)} kWh, ` +
            `${m.izmjereno.oznaka === 'simulirano' ? 'simulirano' : 'izmjereno'} ${broj(m.izmjereno.kwh)} kWh`));
    });
    kontejner.innerHTML = svg;   // u SVG-u su samo naši brojevi i datumi iz API-ja (format GGGG-MM-DD)
    kontejner.append(legenda([['ocekivano', 'očekivano (procjena)'], ['izmjereno', 'izmjereno (vaš unos)'],
                              ['simulirano', 'simulirano (nije stvarno mjerenje)']]), zaCitac);
}

// Odstupanje D po danima, sa isprekidanom granicom alarma. Alarm ima i znak "!" (ne samo boju).
function crtajOdstupanje(kontejner, dani, mapa, prag) {
    const S = sirinaGrafikona(kontejner), V = 260, L = 56, D = 8, G = 24, Dn = 34;
    const vrijednosti = [...mapa.values()].map(m => m.D).filter(d => d !== null);
    const maksY = Math.max(prag + 10, ...vrijednosti.map(d => d + 5));
    const minY = Math.min(0, ...vrijednosti.map(d => d - 5));
    const korak = (S - L - D) / dani.length;
    const sirina = Math.min(korak * 0.6, 34);
    const y = v => G + (maksY - v) / (maksY - minY) * (V - G - Dn);

    // Šrafura za simulirane dane: bijele kose linije preko boje stubića (boja i dalje kaže OK/alarm)
    let svg = `<svg class="svg-grafikon" viewBox="0 0 ${S} ${V}" aria-hidden="true">` +
        '<defs><pattern id="srafuraD" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">' +
        '<line class="svg-srafura-bijela" x1="0" y1="0" x2="0" y2="6"/></pattern></defs>';
    const korakOse = maksY - minY > 80 ? 20 : 10;
    for (let v = Math.ceil(minY / korakOse) * korakOse; v <= maksY; v += korakOse) {
        svg += `<line class="${v === 0 ? 'svg-nula' : 'svg-mreza'}" x1="${L}" x2="${S - D}" y1="${y(v)}" y2="${y(v)}"/>` +
               `<text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${v} %</text>`;
    }
    svg += `<line class="svg-ulaganje" x1="${L}" x2="${S - D}" y1="${y(prag)}" y2="${y(prag)}"/>`;   // granica je opisana u legendi i na osi
    dani.forEach((datum, i) => {
        const sredina = L + (i + 0.5) * korak;
        const m = mapa.get(datum);
        if (m && m.D !== null) {
            const alarm = m.status === 'ALARM';
            const vrh = y(Math.max(m.D, 0));
            svg += `<rect class="${alarm ? 'svg-d-alarm' : 'svg-d-ok'}" x="${sredina - sirina / 2}" y="${vrh}" width="${sirina}" height="${Math.abs(y(m.D) - y(0))}" rx="2">` +
                   `<title>${formatirajDan(datum)}: D = ${broj(m.D, 1)} %${alarm ? ' (alarm)' : ' (OK)'}${m.izmjereno.oznaka === 'simulirano' ? ', simulirano' : ''}</title></rect>`;
            const sim = m.izmjereno.oznaka === 'simulirano';
            if (sim) {
                svg += `<rect fill="url(#srafuraD)" x="${sredina - sirina / 2}" y="${vrh}" width="${sirina}" height="${Math.abs(y(m.D) - y(0))}" rx="2"/>`;
                if (dani.length <= 7) svg += `<text class="svg-sim-tekst" x="${sredina}" y="${vrh - (alarm ? 24 : 6)}" text-anchor="middle">sim.</text>`;
            }
            if (alarm) svg += `<text class="svg-alarm-znak" x="${sredina}" y="${vrh - 6}" text-anchor="middle">!</text>`;
        }
        const oznaka = oznakaDana(datum, i, dani.length, korak);
        if (oznaka) svg += `<text x="${sredina}" y="${V - Dn + 20}" text-anchor="middle">${oznaka}</text>`;
    });
    svg += '</svg>';

    const zaCitac = element('ul', 'samo-citac');
    dani.filter(d => mapa.has(d) && mapa.get(d).D !== null).forEach(d => {
        const m = mapa.get(d);
        zaCitac.appendChild(element('li', '', `${formatirajDan(d)}: D = ${broj(m.D, 1)} %${m.status === 'ALARM' ? ', alarm' : ''}` +
            `${m.izmjereno.oznaka === 'simulirano' ? ', simulirano' : ''}`));
    });
    kontejner.innerHTML = svg;
    kontejner.append(legenda([['d-ok', 'odstupanje do granice (OK)'], ['d-alarm', 'iznad granice (alarm, znak !)'],
                              ['d-sim', 'šrafirano = simulirani dan (sim.)'], ['ulaganje', `granica ${prag} %`]]), zaCitac);
}

function tabelaMjerenja(mjerenja) {
    const tabela = element('table', 'tabela');
    const zaglavlje = element('tr');
    ['Dan', 'Očekivano (kWh)', 'Izmjereno (kWh)', 'Vrsta', 'D', 'Status'].forEach(t => {
        const th = element('th', '', t);
        th.scope = 'col';
        zaglavlje.appendChild(th);
    });
    const thead = element('thead');
    thead.appendChild(zaglavlje);
    const tbody = element('tbody');
    [...mjerenja].reverse().forEach(m => {   // najnovije gore
        const red = element('tr');
        const status = m.provjeri_unos ? ['upozorenje', 'Provjeri unos']
            : { ALARM: ['greska', 'Alarm'], OK: ['ok', 'OK'], NEMA_PROIZVODNJE: ['upozorenje', 'Bez proizvodnje'] }[m.status];
        const celije = [
            element('td', '', formatirajDan(m.datum)),
            element('td', 'broj-celija', broj(m.ocekivano.kwh)),
            element('td', 'broj-celija', broj(m.izmjereno.kwh)),
            element('td'),
            element('td', 'broj-celija', m.D === null ? '—' : `${broj(m.D, 1)} %`),
            element('td'),
        ];
        celije[3].appendChild(oznakaIzmjerenog(m.izmjereno.oznaka));
        celije[5].appendChild(znakStatusa(status[0], status[1]));
        red.append(...celije);
        tbody.appendChild(red);
    });
    tabela.append(thead, tbody);
    return tabela;
}

// ===================================================================== B3: STATISTIKA (učitavanje)

async function ucitajMjerenja(s, dana) {
    const sadrzaj = document.getElementById('sadrzajStatistike');
    const prazno = document.getElementById('praznoStatistika');
    const porukaKutija = document.getElementById('porukaStatistika');
    sadrzaj.setAttribute('aria-busy', 'true');
    porukaKutija.replaceChildren();

    const upit = new URLSearchParams({ lokacija: s.lokacija, snaga: s.snaga_kwp, tilt: s.tilt,
                                       orijentacija: s.orijentacija, dana: String(dana) });
    let r;
    try {
        r = await api(`/api/mjerenja?${upit}`);
    } catch (e) {
        sadrzaj.hidden = true;
        prazno.hidden = true;
        porukaKutija.replaceChildren(poruka('greska', e.message));
        return;
    }

    sadrzaj.setAttribute('aria-busy', 'false');
    if (r.mjerenja.length === 0) {
        sadrzaj.hidden = true;
        document.getElementById('praznoPeriod').textContent = ` u posljednjih ${r.period.dana} dana`;
        prazno.hidden = false;
        return;
    }
    prazno.hidden = true;
    sadrzaj.hidden = false;

    const u = r.ukupno;
    document.getElementById('brojAlarma').textContent = String(u.alarma);
    document.getElementById('brojOk').textContent = String(u.dana_bez_alarma);
    document.getElementById('brojUnosa').textContent = `${u.dana_sa_unosom} / ${r.period.dana}`;
    const napomenaSim = document.getElementById('napomenaSimulirano');
    napomenaSim.textContent = `Od toga ${u.simuliranih} simuliranih unosa — nisu stvarna mjerenja, služe za testiranje alarma.`;
    napomenaSim.hidden = u.simuliranih === 0;

    const dani = datumiPerioda(r.period.od, r.period.do);
    const mapa = new Map(r.mjerenja.map(m => [m.datum, m]));
    crtajDane(document.getElementById('grafikonDani'), dani, mapa);
    crtajOdstupanje(document.getElementById('grafikonOdstupanje'), dani, mapa, r.prag);
    document.getElementById('tabelaMjerenja').replaceChildren(tabelaMjerenja(r.mjerenja));
}

// ===================================================================== B3: DEMO PODACI (simulirano)

// Simulirani gubici za posljednjih 7 dana (od najstarijeg do danas). Iznad 20 % je alarm.
const DEMO_GUBICI = [3, 8, 12, 25, 5, 35, 10];

// Upisuje SIMULIRANE unose preko istog API-ja kao "Simuliraj gubitak" na Praćenju (vrsta 'simulirano').
// Dane koji već imaju stvarni unos preskače, da ga ne zamijeni.
async function popuniDemo(s, porukaKutija) {
    const danas = danasZimsko();
    const od = new Date(Date.parse(danas + 'T00:00:00Z') - 6 * 86400 * 1000).toISOString().slice(0, 10);
    const dani = datumiPerioda(od, danas);

    const upit = new URLSearchParams({ lokacija: s.lokacija, snaga: s.snaga_kwp, tilt: s.tilt,
                                       orijentacija: s.orijentacija, dana: '7' });
    const postojeca = (await api(`/api/mjerenja?${upit}`)).mjerenja;
    const stvarni = new Set(postojeca.filter(m => m.izmjereno.oznaka === 'uneseno').map(m => m.datum));

    let upisano = 0;
    const preskoceno = [], neuspjelo = [];
    for (let i = 0; i < dani.length; i++) {
        if (stvarni.has(dani[i])) { preskoceno.push(formatirajDan(dani[i])); continue; }
        porukaKutija.replaceChildren(ucitavanje(`Upisujem simulirani unos ${i + 1} od ${dani.length}…`));
        try {
            const r = await api('/api/pracenje', { ...s, datum: dani[i], simuliraj_gubitak: String(DEMO_GUBICI[i]) });
            if (r.statistika.sacuvano) upisano++; else neuspjelo.push(formatirajDan(dani[i]));
        } catch (e) {
            neuspjelo.push(formatirajDan(dani[i]));   // npr. za taj dan nema meteoroloških podataka u bazi
        }
    }
    prikaziPoruke(porukaKutija, [
        ['ok', `Upisano ${upisano} simuliranih unosa (nisu stvarna mjerenja).`],
        ['info', preskoceno.length ? `Preskočeno jer već imaju vaš stvarni unos: ${preskoceno.join(', ')}` : null],
        ['upozorenje', neuspjelo.length ? `Nije upisano (nema meteoroloških podataka za taj dan): ${neuspjelo.join(', ')}` : null],
    ]);
}

async function obrisiDemo(s, porukaKutija) {
    const r = await api('/api/mjerenja/obrisi-simulirana', s);
    prikaziPoruke(porukaKutija, [['ok', `Obrisano ${r.obrisano} simuliranih unosa. Stvarni unosi su ostali.`]]);
}

function pokreniStatistiku() {
    const s = pripremiSistem();
    if (!s) return;
    let period = 7;
    const dugmad = document.querySelectorAll('.prekidac-dugme');
    dugmad.forEach(dugme => dugme.addEventListener('click', () => {
        dugmad.forEach(d => d.setAttribute('aria-pressed', d === dugme ? 'true' : 'false'));
        period = Number(dugme.dataset.dana);
        ucitajMjerenja(s, period);
    }));

    // Demo dugmad: poslije upisa/brisanja ponovo učitaj statistiku
    document.getElementById('demoGubici').textContent = DEMO_GUBICI.join(', ');
    const porukaDemo = document.getElementById('porukaDemo');
    const demoDugmad = [document.getElementById('dugmeDemo'), document.getElementById('dugmeObrisiDemo')];
    const pokreniDemo = async radnja => {
        demoDugmad.forEach(d => { d.disabled = true; });
        try {
            await radnja(s, porukaDemo);
        } catch (e) {
            porukaDemo.replaceChildren(poruka('greska', e.message));
        } finally {
            demoDugmad.forEach(d => { d.disabled = false; });
            ucitajMjerenja(s, period);
        }
    };
    demoDugmad[0].addEventListener('click', () => pokreniDemo(popuniDemo));
    demoDugmad[1].addEventListener('click', () => {
        if (window.confirm('Obrisati sve simulirane unose za ovaj sistem? Vaši stvarni unosi ostaju.')) pokreniDemo(obrisiDemo);
    });

    ucitajMjerenja(s, period);
    ucitajPrognozu(s);
}

// ===================================================================== POKRETANJE

document.addEventListener('DOMContentLoaded', () => {
    const stranica = document.body.dataset.stranica;
    if (stranica === 'imam_sistem') pokreniSistem();
    if (stranica === 'imam_pracenje') pokreniPracenje();
    if (stranica === 'imam_statistika') pokreniStatistiku();
});
