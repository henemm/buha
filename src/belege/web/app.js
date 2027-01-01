// Die Web-App: Sie zeigt nur Texte aus dem Textkatalog (/api/texte/de); hier steht kein sichtbarer Wortlaut.

import { eingabePruefenMit, installierenPruefen, texteMit, vorrangMit } from '/app/installieren.js';
import { hoeheBeobachten } from '/app/viewport.js';
import { tastaturBeobachten } from '/app/tastatur.js';
import { spurAnfrage, spurSenden, spurStarten } from '/app/spur.js';

spurStarten({ fassung: helferFassung() }); // #286: als Erstes, damit auch ein Hänger beim Laden der Texte mitgeschrieben wird
hoeheBeobachten();
tastaturBeobachten();

const $ = s => document.querySelector(s);

class NichtAngemeldet extends Error {}

/** Zeitgrenze je Anfrage (#239, Kotoba #72), auch für den Antworttext; Abbruch zählt als Netzfehler. Kurz (10 s): Listen, Entscheidungen,
 * Suche. Lang (120 s): Belegdatei senden (bis 20 MB über Mobilfunk) und Übergabe erzeugen (der Dienst packt erst das Quartal). */
const GRENZE_MS = 10000, GRENZE_LANG_MS = 120000;
async function anfrage(pfad, optionen = {}, lesen = jsonOderLeer, grenze = GRENZE_MS, mitschreiben = true) {
  const abbruch = new AbortController();
  const uhr = setTimeout(() => abbruch.abort(), grenze);
  const ende = mitschreiben && spurAnfrage(pfad); // #286: Beginn und Ende an die Spur (Pfad ohne Kennungen)
  let ergebnis = 'netz';
  try {
    const antwort = await fetch(pfad, { ...optionen, signal: abbruch.signal });
    ergebnis = antwort.status;
    const daten = await lesen(antwort);
    if (abbruch.signal.aborted) throw new Error('Zeitgrenze ' + pfad); // ein `lesen`, das Fehler schluckt, darf den Abbruch nicht verbergen
    return [antwort, daten];
  } finally {
    clearTimeout(uhr);
    if (ende) ende(abbruch.signal.aborted ? 'zeitgrenze' : ergebnis);
    if (ende && !abbruch.signal.aborted && ergebnis >= 200 && ergebnis < 300) spurHinauf();
  }
}

/** #286: Zeilen der Spur an den Dienst, nach einem gelungenen Abruf und beim Zurückkehren in die App, höchstens einmal
 * je Minute. Die Sendeanfrage selbst steht nicht in der Spur. */
let spurZuletzt = -Infinity;
function spurHinauf() {
  if (Date.now() - spurZuletzt < 60e3) return;
  spurZuletzt = Date.now();
  spurSenden(koerper => anfrage('/api/geraetelog', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(koerper) }, jsonOderLeer, GRENZE_MS, false).then(([a]) => a.status));
}
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') spurHinauf(); });

/** Stand des Helfers, der die Seite betreut (sw.js antwortet auf „kennung“); ohne Helfer null, ohne Antwort nach 1 s auch. */
function helferFassung() {
  try {
    const h = navigator.serviceWorker?.controller;
    if (!h) return null;
    return new Promise(fertig => {
      const kanal = new MessageChannel();
      kanal.port1.onmessage = e => fertig(e.data);
      setTimeout(() => fertig(null), 1000);
      h.postMessage({ typ: 'kennung' }, [kanal.port2]);
    });
  } catch { return null; }
}
const jsonOderLeer = a => a.json().catch(() => ({}));

/** GET: 401 wirft NichtAngemeldet, jeder andere Status außer 2xx und 304 (#280: unverändert, gibt null) und ein Netzfehler
 * einen gewöhnlichen Fehler. `holt` zählt die laufenden Abrufe. */
let holt = 0;
async function holen(pfad) {
  ++holt;
  const [antwort, daten] = await anfrage(pfad, {}, a => a.ok ? a.json() : jsonOderLeer(a)).finally(() => --holt);
  if (antwort.status === 304) return null;
  if (antwort.status === 401) throw new NichtAngemeldet(pfad);
  if (!antwort.ok) throw Object.assign(new Error(pfad + ' ' + antwort.status), { status: antwort.status, fehler: daten.fehler });
  return daten;
}

/** POST mit JSON an die Anmeldung; gibt den Status zurück, wirft nur bei einem Netzfehler. */
async function senden(pfad, koerper) {
  const [antwort] = await anfrage(pfad, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(koerper) });
  return antwort.status;
}

let T = {};
function texteSetzen(texte) {
  T = texte;
  for (const el of document.querySelectorAll('[data-t]')) el.textContent = texte[el.dataset.t];
  for (const el of document.querySelectorAll('[data-tp]')) el.placeholder = texte[el.dataset.tp];
  for (const el of document.querySelectorAll('[data-tk]')) tastenSetzen(el, texte[el.dataset.tk]);
  for (const el of document.querySelectorAll('[data-ta]')) el.setAttribute('aria-label', texte[el.dataset.ta]);
  tooltipsSetzen();
  document.title = texte['app.name'];
}
/** ADR-0017: Jeder Knopf mit Kürzel zeigt es im Tooltip, mit dem Kürzel in Klammern. */
function tooltipsSetzen() {
  for (const k of document.querySelectorAll('button, a')) {
    const kz = k.dataset.kz ?? [...k.querySelectorAll('kbd')].map(x => x.textContent).join('');
    if (!kz) continue;
    const text = k.getAttribute('aria-label') ?? [...k.childNodes].filter(n => n.nodeName !== 'kbd' && n.nodeName !== 'KBD' && n.nodeName !== 'svg').map(n => n.textContent).join('').trim();
    k.title = `${text} (${kz})`;
  }
}

// ---- Zwischenspeicher: nur {adresse, bis} unter einem Schlüssel, höchstens 10 Minuten -----------------------------
const SPEICHER = 'buha-anmeldung';
const eintragLoeschen = () => { try { localStorage.removeItem(SPEICHER); } catch {} };
/** Schreibt den Eintrag neu; gibt eine Funktion zurück, die den vorigen Stand wiederherstellt. */
function eintragSchreiben(adresse) {
  let vorher = null;
  try {
    vorher = localStorage.getItem(SPEICHER);
    localStorage.setItem(SPEICHER, JSON.stringify({ adresse, bis: Date.now() + 10 * 60e3 }));
  } catch {}
  return () => { try { if (vorher === null) eintragLoeschen(); else localStorage.setItem(SPEICHER, vorher); } catch {} };
}
function eintragLesen() {
  let e = null;
  try { e = JSON.parse(localStorage.getItem(SPEICHER)); } catch {}
  const jetzt = Date.now();
  if (e && typeof e === 'object' && typeof e.adresse === 'string' && e.adresse.trim() && typeof e.bis === 'number'
      && e.bis > jetzt && e.bis <= jetzt + 10 * 60e3) return e;
  eintragLoeschen();
  return null;
}

// ---- Ansichten: Liste oder Anmeldung (Schritt 1 Adresse, Schritt 2 Code) ---------------------------------
let adresse = '', beschaeftigt = false;
function meldung(schluessel) {
  $('#meldung').hidden = !schluessel;
  $('#meldung').textContent = schluessel ? T[schluessel] : '';
}
function knoepfe() {
  $('#adresseLos').disabled = beschaeftigt || !$('#adresse').value.trim();
  $('#codeLos').disabled = beschaeftigt || !$('#code').value.trim();
  $('#neuerCode').disabled = $('#andere').disabled = $('#abmelden').disabled = beschaeftigt;
}
function ansicht(liste, titel, schritt) {
  $('#titel').textContent = T[titel];
  $('#anmeldung').hidden = liste;
  $('#konto').hidden = $('#gebenKnopf').hidden = !liste;
  menueZu();
  $('#leer').hidden = $('#fehler').hidden = $('#belege').hidden = $('#belegeLeer').hidden = true;
  $('#anhaenge').hidden = $('#leiste').hidden = $('#pruefen').hidden = $('#uebergabe').hidden = true;
  document.body.classList.remove('zeige-anhaenge', 'zeige-pruefen');
  $('#nav').hidden = !liste;
  installierenPruefen(); // #336: die gerufene Installieren-Karte schließt mit der Anmeldung
  $('#fehlerText').textContent = T['fehler.verbindung'];
  document.body.classList.toggle('mit-leiste', liste);
  document.body.classList.toggle('zeige-belege', liste && aufBelegen());
  document.body.classList.remove('beleg-offen');
  for (const [id, an] of [['#navAufgaben', !aufBelegen() && !aufUebergabe()], ['#navBelege', aufBelegen()],
    ['#navUebergabe', aufUebergabe()]]) {
    if (an) $(id).setAttribute('aria-current', 'page'); else $(id).removeAttribute('aria-current');
  }
  $('#schritt1').hidden = schritt !== 1;
  $('#schritt2').hidden = schritt !== 2;
  meldung();
  knoepfe();
  anmeldungGesehen(liste);
  // erst wenn der Aufrufer seinen Bereich wieder zeigt: ausgeblendete Eingaben zählen nicht als offen
  queueMicrotask(() => { if (helferFertig || ohneHelferBeimLaden) hinweiseZeigen(); });
}
const schritt1 = () => ansicht(false, 'anmeldung.adresse.titel', 1);
function schritt2(a) {
  adresse = a;
  $('#hinweis').textContent = T['anmeldung.code.hinweis'].split('{adresse}').join(a); // als Text, nie als HTML
  ansicht(false, 'anmeldung.code.titel', 2);
}
function anmeldungZeigen() {
  const e = eintragLesen();
  if (e) schritt2(e.adresse); else schritt1();
}

/** Liste laden: leere Liste zeigt den leeren Zustand, 401 die Anmeldung, scheiternder Abruf die Fehlerzeile. */
let ladung = 0; // nur die Antwort des letzten Ladens zählt; ein früherer Wechsel der Ansicht wird verworfen
// #294: während eines Ladens entschiedene Anhänge; dessen Antwort kann älter sein als die Entscheidung
let nachgezogen = [];
async function aufgabenLaden(waehle = null) {
  const nr = ++ladung;
  nachgezogen = [];
  $('#leer').hidden = true; // #281: die Fehlerzeile bleibt, bis der Dienst antwortet
  try {
    const antwort = await holen('/api/aufgaben');
    if (nr !== ladung) return;
    eintragLoeschen();
    if (weiter()) return;
    ansicht(true, 'aufgaben.titel');
    [offen, gebuchtAlle] = [waehle, false];
    aufgabenSetzen(antwort);
    stapel = stapel.filter(x => !nachgezogen.includes(x.sha256));
    anhaengeZeigen();
  } catch (fehler) {
    if (nr !== ladung) return;
    if (fehler instanceof NichtAngemeldet) return anmeldungZeigen();
    ladeFehler(fehler, 'aufgaben.titel');
  }
}

/** Übernimmt die Antwort von /api/aufgaben (ohne Auswahl); `stand` gilt für das stille Nachfragen (#280). */
function aufgabenSetzen(antwort) {
  [stapel, zahlungen, stapelDa, datev, ansichtStand] = [antwort.stapel, antwort.zahlungen ?? [], true, antwort.datev ?? 0, antwort.stand];
  [regeln, automatik] = [antwort.regeln ?? [], antwort.automatik ?? []];
  weggelassen = antwort.weggelassen ?? [];
  [buchungen, auswahl, gebucht] = [antwort.buchungen ?? [], antwort.auswahl ?? auswahl, antwort.gebucht ?? []];
}

/** Ein Anmelde-Aufruf; Knöpfe gesperrt, solange er läuft. -> Status, 0 bei Netzfehler. */
async function aufruf(pfad, koerper) {
  beschaeftigt = true;
  meldung();
  knoepfe();
  try { return await senden(pfad, koerper); } catch { return 0; } finally { beschaeftigt = false; knoepfe(); }
}
const fehlerMelden = status => meldung(status === 401 ? 'anmeldung.fehler.code'
  : status === 429 ? 'anmeldung.fehler.zuviele' : 'fehler.verbindung');

async function codeAnfordern(a) {
  // Der Eintrag steht schon, bevor die Mail ankommt; ohne 200 gilt wieder der vorige Stand (nichts verlängert).
  const zurueck = eintragSchreiben(a);
  const status = await aufruf('/api/anmeldung/code', { adresse: a });
  if (status !== 200) { zurueck(); return fehlerMelden(status); }
  $('#code').value = '';
  schritt2(a);
}
async function codePruefen() {
  const status = await aufruf('/api/anmeldung/pruefen', { adresse, code: $('#code').value });
  if (status === 200) { eintragLoeschen(); return seiteLaden(); }
  if (status === 401) { $('#code').value = ''; knoepfe(); }
  fehlerMelden(status);
}
async function abmelden() {
  const status = await aufruf('/api/anmeldung/abmelden', {});
  if (status !== 200) return seiteLaden();
  eintragLoeschen();
  $('#adresse').value = '';
  schritt1();
}

for (const feld of ['#adresse', '#code']) $(feld).addEventListener('input', () => { meldung(); knoepfe(); });
$('#schritt1').addEventListener('submit', e => { e.preventDefault(); if (!$('#adresseLos').disabled) codeAnfordern($('#adresse').value.trim()); });
$('#schritt2').addEventListener('submit', e => { e.preventDefault(); if (!$('#codeLos').disabled) codePruefen(); });
$('#neuerCode').addEventListener('click', () => codeAnfordern(adresse));
$('#andere').addEventListener('click', () => { eintragLoeschen(); $('#adresse').value = ''; schritt1(); });
$('#abmelden').addEventListener('click', abmelden);

// ---- Belege (#12): Liste nach Monat, Suche auf dem Gerät, Beleg; nichts davon wird auf dem Gerät gespeichert --------
const BERLIN = { timeZone: 'Europe/Berlin' };
const fMonat = new Intl.DateTimeFormat('de-DE', { month: 'long', year: 'numeric', ...BERLIN });
const fTag = new Intl.DateTimeFormat('de-DE', { day: '2-digit', month: '2-digit', ...BERLIN });
const fZeit = new Intl.DateTimeFormat('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit', ...BERLIN });
let belege = [], gewaehlt = null;
const datum = b => new Date(b.eingegangen || b.archiviert);
const absender = b => (b.von ? b.von.replace(/\s*<[^<>]*>\s*$/, '').replaceAll('"', '').trim() || b.von : b.dateiname);
const art = b => T['art.' + b.format] ?? T['art.sonstig'];
const zeit = s => (s ? T['beleg.uhr'].replace('{zeit}', fZeit.format(new Date(s))) : '–');
const anzahl = n => (n === 1 ? T['belege.anzahl.eins'] : T['belege.anzahl.viele'].replace('{n}', n));
function groesse(n) {
  const kb = Math.ceil(n / 1024);
  return kb < 1024 ? kb + ' KB' : (n / 1048576).toLocaleString('de-DE', { maximumFractionDigits: 1 }) + ' MB';
}
function el(tag, klasse, text) {
  const e = document.createElement(tag);
  if (klasse) e.className = klasse;
  if (text != null) e.textContent = text; // immer als Text, nie als HTML
  return e;
}
/** Jedes Wort der Suche muss in Absender, Betreff oder Dateiname vorkommen. */
function treffer() {
  const worte = $('#suche').value.toLowerCase().split(/\s+/).filter(Boolean);
  return belege.filter(b => { const t = [b.von, b.betreff, b.dateiname].join(' ').toLowerCase(); return worte.every(w => t.includes(w)); });
}
function zeileBauen(b) {
  const z = el('button', 'zeile' + (b.sha256 === gewaehlt ? ' gewaehlt' : ''));
  z.type = 'button';
  const sym = el('span', 'sym'), txt = el('span', 'txt'), rechts = el('span', 'rechts');
  sym.append($(b.quelle === 'gmail' || b.quelle === 'imap' ? '#symMail' : '#symOrdner').content.cloneNode(true));
  txt.append(el('b', null, absender(b)), el('span', null, b.betreff || art(b)));
  rechts.append(el('time', null, fTag.format(datum(b))));
  if (b.format === 'zugferd' || b.format === 'e-rechnung-xml') rechts.append(el('i', 'marke', T['belege.marke.erechnung']));
  if (b.teilzahlung) rechts.append(el('i', 'marke m-warn', T['belege.marke.teilweise']));
  z.append(sym, txt, rechts);
  z.addEventListener('click', () => {
    gewaehlt = b.sha256;
    for (const x of document.querySelectorAll('#belegZeilen .zeile')) x.classList.toggle('gewaehlt', x === z);
    document.body.classList.add('beleg-offen');
    belegZeigen(b);
  });
  return z;
}
function listeZeigen() {
  const liste = treffer(), ziel = $('#belegZeilen');
  if (!liste.some(b => b.sha256 === gewaehlt)) gewaehlt = liste[0]?.sha256 ?? null;
  ziel.replaceChildren();
  let monat = null, kopf, gruppe, n = 0;
  for (const b of liste) {
    const m = fMonat.format(datum(b));
    if (m !== monat) {
      [monat, n, kopf, gruppe] = [m, 0, el('div', 'monat'), el('div', 'gruppe')];
      kopf.append(el('b', null, m), el('span'));
      ziel.append(kopf, gruppe);
    }
    kopf.lastChild.textContent = anzahl(++n);
    gruppe.append(zeileBauen(b));
  }
  $('#keineTreffer').hidden = liste.length > 0;
  belegZeigen(liste.find(b => b.sha256 === gewaehlt));
}
function angabenSetzen(ziel, zeilen) {
  $(ziel).replaceChildren(...zeilen.filter(([, wert]) => wert).map(([schluessel, wert]) => {
    const d = el('div');
    d.append(el('dt', null, T[schluessel]), el('dd', null, wert));
    return d;
  }));
}
/** #5: Rechnungsbetrag, jede Zahlung, zuletzt rot der offene Rest; ohne `teilzahlung` verborgen und leer. */
function zahlungSetzen(tz) {
  $('#belegZahlung').hidden = !tz;
  const zeilen = !tz ? [] : [[T['beleg.rechnungsbetrag'], tz.rechnungsbetrag],
    ...tz.zahlungen.map(z => [T['beleg.zahlung.vom'].replace('{datum}', vollDatum(z.datum)), z.betrag]),
    [T['beleg.offen'], tz.offen, 'rest']];
  $('#belegZahlungen').replaceChildren(...zeilen.map(([name, cent, klasse]) => {
    const d = el('div', klasse);
    d.append(el('dt', null, name), el('dd', null, euro(cent)));
    return d;
  }));
}
function belegZeigen(b) {
  $('#beleg').hidden = !b;
  if (!b) return;
  $('#belegTitel').textContent = absender(b);
  $('#belegBetreff').textContent = b.betreff || '';
  $('#oeffnen').href = '/api/belege/' + b.sha256 + '/datei';
  zahlungSetzen(b.teilzahlung);
  angabenSetzen('#belegZeiten', [['beleg.eingegangen', zeit(b.eingegangen)], ['beleg.archiviert', zeit(b.archiviert)],
    ['beleg.pruefung', b.ersetzt ? T['beleg.ersetzt'].replace(/\{(datei|zeit)\}/g, (_, n) => n === 'zeit' ? zeit(b.ersetzt.zeit) : b.ersetzt.datei)
      : b.kein_beleg && T['beleg.kein'].replace('{zeit}', () => zeit(b.kein_beleg))]]); // #383: ersetzter Eigenbeleg
  angabenSetzen('#belegHerkunft', [['beleg.quelle', T['quelle.' + b.quelle] ?? b.quelle], ['beleg.von', b.von],
    ['beleg.betreff', b.betreff], ['beleg.datei', b.dateiname + ' · ' + groesse(b.groesse)], ['beleg.art', art(b)]]);
}
function belegeZeigen() {
  $('#belegeLeer').hidden = belege.length > 0;
  $('#belege').hidden = !belege.length;
  listeZeigen();
}
/** Wie die Aufgaben; 503 `archiv` heißt: das Archiv ist nicht erreichbar, andere Störungen siehe ladeFehler. Beim Öffnen ist der neueste Beleg gewählt. */
async function belegeLaden() {
  const nr = ++ladung;
  try {
    const antwort = await holen('/api/belege');
    if (nr !== ladung) return;
    [belege, ansichtStand] = [antwort.belege, antwort.stand];
    if (!stapelDa) holen('/api/aufgaben').then(a => { stapelDa = true; zahlSetzen(a.stapel.length + (a.zahlungen?.length ?? 0) + (a.buchungen?.length ?? 0)); }).catch(() => {});
    eintragLoeschen();
    ansicht(true, 'belege.titel');
    gewaehlt = null;
    belegeZeigen();
  } catch (fehler) {
    if (nr !== ladung) return;
    if (fehler instanceof NichtAngemeldet) return anmeldungZeigen();
    ladeFehler(fehler, 'belege.titel');
  }
}

// ---- Anhänge der Merkliste (#13): Liste, Anhang, archivieren oder weglassen; nichts davon wird auf dem Gerät gespeichert ----
let stapel = [], weggelassen = [], zahlungen = [], regeln = [], automatik = [], datev = 0, stapelDa = false, offen = null, zuletzt = null, nochmal = null, leisteUhr = 0;
const tag = d => d.slice(8, 10) + '.' + d.slice(5, 7) + '.';
const anhAnzahl = n => (n === 1 ? T['anhaenge.anzahl.eins'] : T['anhaenge.anzahl.viele'].replace('{n}', n));
const zahlAnzahl = n => (n === 1 ? T['zahlungen.anzahl.eins'] : T['zahlungen.anzahl.viele'].replace('{n}', n));
const datevZeile = n => (n === 1 ? T['zahlungen.datev.eins'] : T['zahlungen.datev.viele'].replace('{n}', n)); // #156
const fGeld = new Intl.NumberFormat('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const geld = cent => (cent < 0 ? '−' : '+') + fGeld.format(Math.abs(cent) / 100) + ' €';
const zahlungName = z => z.gegenpartei || T['zahlung.ohne.namen'];
function zahlSetzen(n) {
  let z = $('#navAufgaben .zahl');
  if (!z) $('#navAufgaben').append(z = el('i', 'zahl'));
  z.textContent = n || '';
  z.hidden = !n;
}
/** #251: Suche in den Aufgaben, nur im Browser; jedes Wort steht im Text oder ist genau der Betrag (Vorzeichen egal). */
const sucheWorte = () => $('#aufSuche').value.toLowerCase().split(/\s+/).filter(Boolean);
const istBetrag = (w, cent) => cent != null && /^\d+([.,]\d{1,2})?$/.test(w) && Math.round(parseFloat(w.replace(',', '.')) * 100) === Math.abs(cent);
function suchFilter(liste, texte, cent = () => null) {
  const worte = sucheWorte();
  if (!worte.length) return liste;
  return liste.filter(x => { const t = texte(x).filter(Boolean).join(' ').toLowerCase(); return worte.every(w => t.includes(w) || istBetrag(w, cent(x))); });
}
const anhangTexte = a => [a.von, a.betreff, a.dateiname, a.kurz?.an, a.kurz?.wofuer, a.kurz?.nummer];
/** #359: Zeile 2 der Liste aus der Kurzfassung „an · Betrag · wofür“, ohne sie der Betreff; „an“ entfällt, wenn es
 * der Absender in Zeile 1 ist. */
const gleich = (x, y) => (x || '').trim().toLowerCase() === (y || '').trim().toLowerCase();
const kurzZeile = (k, von) => [gleich(k?.an, von) ? '' : k?.an, k?.betrag, k?.wofuer].filter(Boolean).join(' · ');
const sichtStapel = () => suchFilter(stapel, anhangTexte);
const sichtZahlungen = () => suchFilter(zahlungen, p => [zahlungName(p), p.zweck], p => p.betrag);
const sichtBuchungen = l => suchFilter(l, b => [lieferantName(b)], b => b.betrag);
/** „Nichts Offenes zu …“, wenn der gewählte Reiter beim Suchbegriff keine offene Zeile hat. */
function aufLeerZeigen() {
  const offene = reiterWahl === 'zahlungen' ? sichtZahlungen().length + sichtBuchungen(buchungen).length : sichtStapel().length;
  const begriff = $('#aufSuche').value.trim();
  $('#aufLeer').hidden = !begriff || offene > 0;
  $('#aufLeer').textContent = $('#aufLeer').hidden ? '' : T['aufgaben.suche.leer'].replace('{begriff}', () => begriff);
}
function anhaengeZeigen(ausSuche = false) {
  const n = offenGesamt(), vorher = offen, sucht = sucheWorte().length > 0, aStapel = sichtStapel(), aZahlungen = sichtZahlungen();
  zahlSetzen(n);
  buchungenListe();
  const da = n > 0 || gebucht.length > 0 || datev > 0 || regeln.length + automatik.length > 0;
  $('#leer').hidden = da;
  $('#anhaenge').hidden = !da;
  document.body.classList.toggle('zeige-anhaenge', da);
  const aIds = reiterKennungen('anhaenge'), zIds = reiterKennungen('zahlungen'); // #202: der Reiter folgt der Auswahl
  if (sucht && reiterWahl) { // #251: die Suche wechselt den Reiter nicht; ausgeblendete Wahl: erste sichtbare Zeile
    const ids = reiterWahl === 'zahlungen' ? zIds : aIds;
    if (!ids.includes(offen)) offen = ids[0] ?? null;
  } else if (![...aIds, ...zIds].includes(offen)) offen = (reiterWahl === 'zahlungen' ? zIds[0] : aIds[0] ?? zIds[0]) ?? null;
  reiterSetzen(sucht && reiterWahl ? reiterWahl : aIds.includes(offen) ? 'anhaenge' : 'zahlungen');
  $('#reiterAnhangZahl').textContent = aStapel.length;
  $('#reiterZahlungZahl').textContent = aZahlungen.length;
  $('#anhangGruppe').hidden = !aStapel.length;
  $('#zahlungGruppe').hidden = !aZahlungen.length && !datev;
  $('#anhangAnzahl').textContent = anhAnzahl(aStapel.length);
  $('#zahlungAnzahl').textContent = zahlAnzahl(aZahlungen.length);
  const zTitel = $('#zahlungKopf b'); // #492: mit nicht gebuchten Belegen darunter
  zTitel.dataset.t = 'zahlungen.titel' + (aZahlungen.some(p => p.beleg) ? '.gebucht' : '');
  zTitel.textContent = T[zTitel.dataset.t];
  $('#anhangZeilen').replaceChildren(...aStapel.map(anhangZeile));
  $('#zahlungZeilen').replaceChildren(...aZahlungen.map(zahlungZeile));
  let d = $('#datevZeile'); // #156: gedeckte Zahlungen nur als Zahl, ohne Auswahl
  if (!d) $('#zahlungZeilen').after(d = el('p', 'hinweis'));
  d.id = 'datevZeile';
  d.textContent = datev ? datevZeile(datev) : '';
  d.hidden = !datev;
  weggelassenListe();
  regelListe();
  if (!ausSuche || offen !== vorher) auswahlZeigen(); // beim Tippen bleibt das Detail samt Eingaben stehen
}
/** #155: Regeln je Gegenpartei (ohne Beleg); keine Aufgabe, keine Pfeiltasten-Zeile, jede mit „Aufheben“. */
const regelDatum = d => d.slice(8, 10) + '.' + d.slice(5, 7) + '.' + d.slice(0, 4);
function regelListe() {
  const n = regeln.length + automatik.length; // #203: die Zeile der Erkennung zählt mit
  $('#regelGruppe').hidden = !n;
  $('#regelKopf span').textContent = n === 1 ? T['regeln.anzahl.eins'] : T['regeln.anzahl.viele'].replace('{n}', n);
  $('#regelMeldung').hidden = true;
  $('#regelZeilen').replaceChildren(...automatik.map(automatikZeile), ...regeln.map(regelZeile));
}
/** #203: feste Erkennung (Finanzbehörden) mit „Ausschalten“ bzw. „Einschalten“; danach wird die Aufgabenliste neu geladen. */
function automatikZeile(a) {
  const z = el('div', 'zeile'), txt = el('span', 'txt'), stand = a.an ? 'an' : 'aus';
  const sub = T['automatik.' + stand + (a.anzahl === 0 ? '.keine' : a.anzahl === 1 ? '.eins' : '.viele')].replace('{n}', a.anzahl);
  const knopf = el('button', 'btn quiet', T[a.an ? 'automatik.ausschalten' : 'automatik.einschalten']);
  txt.append(el('b', 'name', T['automatik.' + a.art]), el('span', 'sub', sub));
  knopf.type = 'button';
  knopf.addEventListener('click', () => regelSenden('/api/automatik/' + a.art + (a.an ? '/aus' : '/an'), knopf, [200]));
  z.append(txt, knopf);
  return z;
}
function regelZeile(r) {
  const z = el('div', 'zeile'), txt = el('span', 'txt'), knopf = el('button', 'btn quiet', T['regeln.aufheben']);
  txt.append(el('b', 'name', r.name), el('span', 'sub', T['regeln.seit'].replace('{grund}', () => r.grund).replace('{datum}', regelDatum(r.zeitpunkt))));
  knopf.type = 'button';
  knopf.addEventListener('click', () => regelSenden('/api/regeln/' + encodeURIComponent(r.schluessel) + '/aufheben', knopf, [200, 404]));
  z.append(txt, knopf);
  return z;
}
async function regelSenden(pfad, knopf, gut) {
  knopf.disabled = true;
  $('#regelMeldung').hidden = true;
  const [status, fehler] = await postSenden(pfad);
  if (status === 401) return anmeldungZeigen();
  if (!gut.includes(status)) {
    knopf.disabled = false;
    $('#regelMeldung').textContent = T[zahlungFehler(status, fehler)];
    $('#regelMeldung').hidden = false;
    return;
  }
  aufgabenLaden();
}
/** #163: Weggelassene, die automatisch weggelassenen mit der Begründung von Claude; „Zurückholen“ macht sie wieder offen. */
function weggelassenListe() {
  const liste = suchFilter(weggelassen, anhangTexte);
  $('#weggelassenGruppe').hidden = !liste.length;
  $('#weggelassenKopf b').textContent = T['weggelassen.titel'];
  $('#weggelassenZeilen').replaceChildren(...liste.map(weggelassenZeile));
}
function weggelassenZeile(a) {
  const z = el('div', 'zeile'), txt = el('span', 'txt'), knopf = el('button', 'btn quiet', T['weggelassen.zurueckholen']);
  const grund = a.modell_grund ? T['weggelassen.automatisch'].replace('{grund}', () => a.modell_grund) : a.dateiname || '';
  txt.append(el('b', null, absender(a)), el('span', null, a.betreff || ''), el('i', 'grund', grund));
  knopf.type = 'button';
  knopf.addEventListener('click', () => zurueckholen(a, knopf));
  z.append(txt, knopf);
  return z;
}
async function zurueckholen(a, knopf) {
  knopf.disabled = true;
  const [status] = await anhangSenden(a.sha256, 'zurueck');
  if (status === 401) return anmeldungZeigen();
  if (status !== 200 && status !== 404) {
    knopf.disabled = false;
    return rueckgaengigMeldung(status === 409 ? 'anhang.fehler.lauf' : 'fehler.verbindung', status === 0);
  }
  aufgabenLaden(a.sha256);
}
/** #202: Reiter „Anhänge“ und „Zahlungen“ über der Liste; jeder merkt sich seine gewählte Zeile. */
let reiterWahl = null;
const reiterMerk = {}, REITER = { anhaenge: ['#reiterAnhaenge', '#tabAnhaenge'], zahlungen: ['#reiterZahlungen', '#tabZahlungen'] };
const reiterKennungen = r => (r === 'anhaenge' ? sichtStapel().map(a => a.sha256) : sichtZahlungen().map(z => z.finom_id));
function reiterSetzen(r) {
  reiterWahl = r;
  for (const [name, [knopf, flaeche]] of Object.entries(REITER)) {
    $(knopf).setAttribute('aria-selected', String(name === r));
    $(knopf).tabIndex = name === r ? 0 : -1;
    $(flaeche).hidden = name !== r;
  }
  aufLeerZeigen();
}
/** Wechsel per Klick, Tab oder ← →: die gemerkte, sonst erste Zeile des Reiters ist gewählt; fokus: 'zeile' oder 'reiter'. */
function reiterWaehlen(r, fokus = null) {
  if (anfrageLaeuft()) return true;
  if (r !== reiterWahl) {
    reiterMerk[reiterWahl] = offen;
    const ids = reiterKennungen(r);
    offen = ids.includes(reiterMerk[r]) ? reiterMerk[r] : ids[0] ?? null;
    reiterSetzen(r);
    for (const x of document.querySelectorAll('#anhangZeilen .zeile, #zahlungZeilen .zeile')) x.classList.toggle('gewaehlt', x.dataset.kennung === offen);
    auswahlZeigen();
  }
  if (fokus === 'reiter' || (fokus === 'zeile' && !zeileFokus())) $(REITER[r][0]).focus();
  return true;
}
const reiterUmschalten = fokus => reiterWaehlen(reiterWahl === 'anhaenge' ? 'zahlungen' : 'anhaenge', fokus);
$('#reiterAnhaenge').addEventListener('click', () => reiterWaehlen('anhaenge'));
$('#reiterZahlungen').addEventListener('click', () => reiterWaehlen('zahlungen'));
/** Rechts steht der gewählte Anhang oder die gewählte Zahlung. */
let detailKennung; // #223: die zuletzt im Detail gezeigte Kennung; ein Wechsel setzt die Rollposition zurück
function auswahlZeigen() {
  const a = stapel.find(x => x.sha256 === offen), p = zahlungen.find(z => z.finom_id === offen);
  anhangZeigen(a);
  zahlungZeigen(p);
  hinweisWaehlen(a ?? p);
  if (offen !== detailKennung) {
    detailKennung = offen;
    for (const d of document.querySelectorAll('#anhaenge > .detail')) d.scrollTop = 0; // Desktop: das Detail rollt für sich
    window.scrollTo(0, 0); // schmal rollt die Seite
    vorschlagSichtbar(); // nur beim Wechsel, damit ein Nachladen die Rollposition nicht überschreibt
  }
}
/** #477: Ein offener Vorschlag im Hinweis-Kasten liegt über der klebenden Knopfreihe und der Leiste (scroll-margin in der CSS). */
const vorschlagSichtbar = () => $('#hinweisKasten li.karte')?.scrollIntoView({ block: 'nearest' });
/** Solange kein-beleg oder Archivieren/Weglassen gesendet wird, bleibt die Auswahl stehen (#99). */
const anfrageLaeuft = () => zahlungLaeuft || ablegenLaeuft || $('#archivieren').disabled;
function zeileWaehlen(z, kennung) {
  if (anfrageLaeuft()) return;
  offen = kennung;
  for (const x of document.querySelectorAll('#anhangZeilen .zeile, #zahlungZeilen .zeile')) x.classList.toggle('gewaehlt', x === z);
  document.body.classList.add('beleg-offen');
  auswahlZeigen();
}
function anhangZeile(a) {
  const z = el('button', 'zeile' + (a.sha256 === offen ? ' gewaehlt' : ''));
  z.type = 'button';
  z.dataset.kennung = a.sha256;
  const sym = el('span', 'sym'), txt = el('span', 'txt'), rechts = el('span', 'rechts');
  sym.append($('#symMail').content.cloneNode(true));
  txt.append(el('b', null, absender(a)), el('span', null, kurzZeile(a.kurz, absender(a)) || a.betreff || ''),
    el('i', 'grund', a.kurz?.vorschlag || (a.grund_kurz || '').split(',')[0])); // #359: Kurzfassung und Satz, wenn vorhanden
  const datum = el('span', 'datum'), marke = hinweisMarke(a.hinweis_stand); // #215: Stand des Hinweises wie bei der Zahlung
  datum.append(...(marke ? [marke] : []), el('time', null, a.datum ? tag(a.datum) : ''));
  rechts.append(datum);
  z.append(sym, txt, rechts);
  z.addEventListener('click', () => zeileWaehlen(z, a.sha256));
  return z;
}
function zahlungZeile(p) {
  const z = el('button', 'zeile' + (p.finom_id === offen ? ' gewaehlt' : ''));
  z.type = 'button';
  z.dataset.kennung = p.finom_id;
  const sym = el('span', 'sym geld'), txt = el('span', 'txt'), rechts = el('span', 'rechts');
  sym.append($('#symGeld').content.cloneNode(true));
  txt.append(el('b', null, zahlungName(p)), el('span', null, p.zweck || ''));
  const datum = el('span', 'datum'), marke = hinweisMarke(p.hinweis_stand); // #208: Stand des Hinweises neben dem Datum
  datum.append(...(marke ? [marke] : p.beleg ? [el('i', 'marke warnung', T['ohnebuchung.marke'])] : []), el('time', null, tag(p.datum))); // #492
  rechts.append(datum, el('span', 'betrag', geld(p.betrag)));
  z.append(sym, txt, rechts);
  z.addEventListener('click', () => zeileWaehlen(z, p.finom_id));
  return z;
}
function zahlungMeldung(schluessel, mitNochmal = false) {
  $('#zahlungMeldung').hidden = !schluessel;
  $('#zahlungMeldungText').textContent = schluessel ? T[schluessel] : '';
  $('#zahlungNochmal').hidden = !mitNochmal;
}
let zahlungLaeuft = false;
/** Status → Satz bei kein-beleg und zurueck einer Zahlung (#99); 0 heißt Netzfehler. */
const zahlungFehler = (status, fehler) => status === 0 ? 'fehler.verbindung' : status === 409 ? 'anhang.fehler.lauf'
  : status === 503 && fehler === 'datenbank' ? 'zahlung.fehler.datenbank'
  : status === 403 && fehler === 'nur-lesen' ? 'fehler.nur_lesen' : 'fehler.unerwartet';
const gewaehlterGrund = () => document.querySelector('#zahlungWahl input:checked')?.dataset.grund;
/** Der Knopf ist frei, sobald ein Grund gewählt ist (beim freien Grund auch Text); das Textfeld gibt es nur dort. */
function grundPruefen() {
  const g = gewaehlterGrund();
  $('#zahlungText').hidden = g !== 'anderer';
  $('#keinBeleg').disabled = zahlungLaeuft || !g || (g === 'anderer' && !$('#zahlungText').value.trim());
}
/** #155: Kästchen „Für alle Zahlungen an {Name} merken“, nie vorgewählt, nur bei Zahlungen mit Namen. */
function immerZeigen(p) {
  const name = p?.gegenpartei && /[\p{L}\p{N}]/u.test(p.gegenpartei) ? p.gegenpartei : null;
  $('#immer').checked = false;
  $('#immerZeile').hidden = !name;
  $('#immerText').textContent = name ? T['zahlung.immer'].replace('{name}', () => name) : '';
  $('#immerHinweis').hidden = true;
}
function zahlungZeigen(p) {
  $('#zahlung').hidden = !p;
  zahlungMeldung();
  for (const r of document.querySelectorAll('#zahlungWahl input')) r.checked = false; // kein Grund ist vorgewählt
  $('#zahlungText').value = '';
  immerZeigen(p);
  grundPruefen();
  if (p?.finom_id !== dateiFuer) dateiSetzen(null, p?.finom_id); // Wechsel der Zahlung leert die Wahl (#85)
  vorschlaegeZeigen(p);
  quelleZeigen(p);
  ohneBuchungZeigen(p);
  $('#eigenbelegKasten').hidden = !(p && p.betrag < 0); // #365: nur Ausgaben (ADR-0040)
  if (!p) return;
  const name = zahlungName(p), voll = tag(p.datum) + p.datum.slice(0, 4);
  $('#zahlungTitel').textContent = geld(p.betrag);
  $('#zahlungSub').textContent = name + ' · ' + voll;
  angabenSetzen('#zahlungAngaben', [['zahlung.zweck', p.zweck]]); // #202: Name und Datum stehen schon in der Unterzeile
  $('#zahlungAngaben').hidden = !p.zweck;
}
/** #492: Beleg und Zahlung nebeneinander, je mit Tag und Betrag. */
function vergleich(b, p) {
  const paar = el('dl', 'vergleich'), voll = d => (d ? tag(d) + d.slice(0, 4) : '–');
  for (const [name, d, betrag] of [['vergleich.beleg', b.datum, b.betrag == null ? '–' : fGeld.format(b.betrag / 100) + ' ' + (b.waehrung === 'EUR' ? '€' : b.waehrung)],
    ['vergleich.zahlung', p.datum, euro(Math.abs(p.betrag))]]) {
    const spalte = el('div');
    spalte.append(el('dt', null, T[name]), el('dd', null, betrag), el('dd', 'leise', voll(d)));
    paar.append(spalte);
  }
  return paar;
}
const abweichungWeg = () => { for (const k of document.querySelectorAll('.abweichung')) k.remove(); };
/** #492 (ADR-0052): Der Beleg weicht klar von der Zahlung ab, zugeordnet ist noch nichts: beide Werte nebeneinander nach `stelle`
 *  und der Knopf, der dieselbe Anfrage mit der Bestätigung wiederholt (`nochmal`). */
function abweichungZeigen(stelle, a, nochmal) {
  abweichungWeg();
  const kasten = el('div', 'abweichung'), reihe = el('div', 'knoepfe'), knopf = el('button', 'btn', T['abweichung.knopf']);
  [kasten.role, knopf.type] = ['alert', 'button'];
  knopf.addEventListener('click', () => nochmal(a.bestaetigung));
  reihe.append(knopf);
  kasten.append(el('b', null, T['abweichung.' + a.was]), vergleich(a.beleg, a.zahlung), reihe, el('p', 'hinweis', T['abweichung.folge']));
  stelle.after(kasten);
  kasten.scrollIntoView({ block: 'nearest' });
}
/** #492: Die Zahlung hat einen Beleg, den kein Lauf bucht: Grund, beide Werte und der Handgriff zum Lösen (ADR-0049, ADR-0051).
 *  Die Kästen für offene Zahlungen blendet die Klasse aus; Vorschläge und Suche bleiben, sie ersetzen den Beleg. */
function ohneBuchungZeigen(p) {
  const b = p?.beleg, kopf = $('#zahlung .dkopf');
  document.querySelector('#zahlung .ohne-buchung')?.remove();
  $('#zahlung').classList.toggle('mit-beleg', !!b);
  kopf.dataset.t = b ? 'ohnebuchung.kopf' : 'zahlung.titel';
  kopf.textContent = T[kopf.dataset.t];
  if (!b) return;
  const kasten = el('div', 'kasten ohne-buchung'), datei = el('p', 'hinweis-datei'), ansehen = el('a', 'verweis', T['zuordnen.ansehen']);
  const reihe = el('div', 'knoepfe'), knopf = el('button', 'btn primaer', T[b.ersetzt ? 'ohnebuchung.zurueck' : 'ohnebuchung.loesen']), m = el('div', 'meldung');
  [ansehen.href, ansehen.target, ansehen.rel] = ['/api/belege/' + b.sha256 + '/datei', '_blank', 'noopener'];
  [knopf.type, m.role, m.hidden] = ['button', 'alert', true];
  datei.append(el('span', null, b.dateiname), ' ', ansehen);
  knopf.addEventListener('click', () => belegLoesen(p, knopf, m));
  reihe.append(knopf);
  kasten.append(el('h3', null, T['ohnebuchung.titel']), el('p', 'unter', T['ohnebuchung.grund.' + b.grund].replace('{ab}', () => regelDatum(b.ab))),
    vergleich(b, p), datei, m, reihe, el('p', 'hinweis', T['ohnebuchung.folge.' + (b.ersetzt ? 'zurueck' : b.sammel ? 'sammel' : 'loesen')].replace('{datei}', () => b.ersetzt)));
  $('#zahlungAngaben').after(kasten);
}
async function belegLoesen(p, knopf, m) {
  if (zuordnenLaeuft) return;
  zuordnenLaeuft = knopf.disabled = true;
  m.hidden = true;
  const nr = ladung, b = p.beleg, [status, fehler, daten] = await (b.ersetzt ? postSenden('/api/buchungen/' + b.sha256 + '/ersetzen-zurueck', { zahlung: p.finom_id })
    : postSenden('/api/buchungen/' + b.sha256 + '/stimmt-nicht', { grund: 'falsche-zahlung' }));
  zuordnenLaeuft = knopf.disabled = false;
  if (status === 401) return anmeldungZeigen();
  if (nr !== ladung) return;
  if (status === 404 || fehler === 'nichts') return aufgabenLaden(p.finom_id);
  if (status !== 200) {
    [m.textContent, m.hidden] = [T[zahlungFehler(status, fehler)], false];
    return;
  }
  await aufgabenLaden(p.finom_id);
  leisteStimmtNicht({ ...b, finom_id: p.finom_id, wieder: b.ersetzt && daten.zahlungen[0] }, 'falsche-zahlung', true);
  if (b.ersetzt) $('#leisteText').textContent = T['ohnebuchung.wieder'].replace('{datei}', () => b.ersetzt);
}
function anhangMeldung(schluessel, mitNochmal = false) {
  $('#anhangMeldung').hidden = !schluessel;
  $('#anhangMeldungText').textContent = schluessel ? T[schluessel] : '';
  $('#anhangNochmal').hidden = !mitNochmal;
  if (schluessel) $('#anhangMeldung').scrollIntoView({ block: 'nearest' }); // #432: nicht unter Knopfreihe und Leiste
}
function anhangZeigen(a) {
  $('#anhang').hidden = !a;
  anhangMeldung();
  frageZeigen(false);
  zahlungenZeigen(a);
  if (!a) return;
  $('#anhangTitel').textContent = absender(a);
  $('#anhangBetreff').textContent = a.betreff || '';
  $('#ansehen').href = '/api/aufgaben/' + a.sha256 + '/datei';
  $('#ansehenText').textContent = T[a.mail ? 'anhang.mail_ansehen' : 'anhang.ansehen'];
  const k = a.kurz ?? {}, kurz = [['anhang.kurz.an', k.an], ['anhang.kurz.wofuer', k.wofuer], ['anhang.kurz.betrag', k.betrag],
    ['anhang.kurz.datum', vollDatum(k.datum)], ['anhang.kurz.nummer', k.nummer]]
    .filter(([, w]) => w); // #359: die Kurzfassung oben
  angabenSetzen('#anhangAngaben', [...kurz, ['anhang.grund', a.grund],
    ['beleg.eingegangen', a.datum && tag(a.datum) + a.datum.slice(0, 4)],
    ['beleg.von', a.von], a.mail ? ['anhang.keine_datei', T['anhang.keine_datei.wert']] : ['beleg.datei', a.dateiname]]); // #202: der Betreff steht in der Unterzeile
  const konto = kontoAngabe(a), zeilen = $('#anhangAngaben').children; // #219: Konto direkt nach dem Grund
  const davor = zeilen[kurz.length - (a.grund ? 0 : 1)];
  if (konto) davor ? davor.after(konto) : $('#anhangAngaben').prepend(konto);
}
/** #219: Zeile zum Konto (anhang.konto): Fall 1 aus den noch offenen Zahlungen des Eintrags (wie der Kasten), sonst `konto`. */
function kontoAngabe(a) {
  const v = (a.zahlungen ?? []).find(x => zahlungen.some(z => z.finom_id === x.finom_id)), k = a.konto;
  if (!v && !k) return null;
  const dd = el('dd', 'konto'), d = el('div');
  if (v) {
    const werte = { name: zahlungName(v), betrag: euro(Math.abs(v.betrag)), tag: tag(v.datum) };
    dd.classList.add('ok');
    dd.append(el('b', null, T['anhang.konto.offen'].replace(/\{(name|betrag|tag)\}/g, (_, n) => werte[n])),
      el('small', null, T['anhang.konto.offen.folge']));
  } else if (k.bis) {
    dd.append(el('span', null, T['anhang.konto.spaeter']),
      el('small', null, T['anhang.konto.spaeter.folge'].replace('{tag}', () => tag(k.bis))));
  } else if (k.belegt) {
    dd.classList.add('warn');
    dd.append(el('b', null, T['anhang.konto.belegt'].replace('{datei}', () => k.belegt)),
      el('small', null, T['anhang.konto.belegt.folge']));
  } else if (k.eigenbeleg) { // #383: die Rechnung ersetzt den Eigenbeleg
    dd.classList.add('ok');
    dd.append(el('b', null, T['anhang.konto.eigenbeleg'].replace('{datei}', () => k.eigenbeleg)),
      el('small', null, T['anhang.konto.eigenbeleg.folge']));
  } else dd.append(el('span', null, T['anhang.konto.keine']));
  d.append(el('dt', null, T['anhang.konto']), dd);
  return d;
}
function leisteZeigen(schluessel, a) {
  clearTimeout(leisteUhr);
  zuletzt = a;
  $('#leisteText').textContent = T[schluessel].replace('{datei}', () => a.dateiname);
  $('#leisteMeldung').hidden = true;
  $('#rueckgaengig').hidden = schluessel !== 'anhang.weggelassen';
  $('#leiste').hidden = false;
  leisteAusblenden(schluessel === 'anhang.weggelassen' ? LEISTE_MIT_RUECKGAENGIG_MS : 4000);
}
/** #356 (BED-04): Jede Bestätigung blendet von selbst aus; mit „Rückgängig“ etwas später, damit man es erreicht. */
const LEISTE_MIT_RUECKGAENGIG_MS = 6000;
function leisteAusblenden(ms) { leisteUhr = setTimeout(() => { $('#leiste').hidden = true; }, ms); }
const trotzdem = kennung => (kennung ? { 'X-Abweichung': kennung } : {}); // #492: die bestätigte Abweichung
/** POST an den Dienst (mit JSON-Körper, wenn angegeben) -> [Status, Fehlerwort]; [0, null] bei Netzfehler. */
async function postSenden(pfad, koerper, bestaetigt) {
  try {
    const [antwort, daten] = await anfrage(pfad, { method: 'POST', headers: { ...(koerper && { 'Content-Type': 'application/json' }), ...trotzdem(bestaetigt) },
      body: koerper && JSON.stringify(koerper) }, jsonOderLeer);
    return [antwort.status, daten.fehler, daten];
  } catch { return [0, null, {}]; }
}
const anhangSenden = (sha, weg) => postSenden('/api/aufgaben/' + sha + '/' + weg);
const zahlungPfad = (z, weg) => '/api/zahlungen/' + encodeURIComponent(z.finom_id) + '/' + weg;
const FEHLER = { 409: 'anhang.fehler.lauf', 410: 'anhang.fehler.weg' };
/** #249: Fehlerwort `link`: der Satz samt Grund aus der Antwort, unter eigenem Schlüssel für die Meldungen. */
function linkFehler(daten) {
  T['link.fehler.grund'] = T['link.fehler'].replace('{grund}', () => daten?.grund ?? '');
  return 'link.fehler.grund';
}
const FEHLER_503 = { archiv: 'belege.fehler.archiv', merkliste: 'aufgaben.fehler.merkliste' };
let zuordnenZiel = null; // #457: die Zahlung, der der Hauptknopf den offenen Anhang zuordnet
/** Hauptknopf: mit gefundener Zahlung zuordnen, sonst nur archivieren. */
const hauptHandgriff = () => zuordnenZiel ? zuordnen(zuordnenZiel, stapel.find(x => x.sha256 === offen), true) : entscheiden('archivieren');
async function entscheiden(weg) {
  const a = stapel.find(x => x.sha256 === offen);
  if (!a || $('#archivieren').disabled) return; // eine Anfrage läuft schon (#80: schnelles Mehrfach-Enter)
  nochmal = () => entscheiden(weg);
  $('#archivieren').disabled = $('#weglassen').disabled = true;
  anhangMeldung();
  const nr = ladung; // wechselt die Ansicht während der Anfrage, ändert sich nur der Stand, nicht das Bild
  const [status, fehler, daten] = await anhangSenden(a.sha256, weg);
  $('#archivieren').disabled = $('#weglassen').disabled = false;
  if (status === 401) return anmeldungZeigen();
  const i = stapel.findIndex(x => x.sha256 === a.sha256);
  if (nr !== ladung) {
    if (status === 200) nachgezogen.push(a.sha256);
    if (status === 200 && i >= 0) stapel.splice(i, 1);
    if (!aufBelegen() && !$('#anhaenge').hidden) return anhaengeZeigen(); // Liste steht schon wieder da: Stand nachziehen
    return zahlSetzen(offenGesamt());
  }
  if (status === 404) return aufgabenLaden();
  if (status !== 200) {
    if (fehler === 'link') return anhangMeldung(linkFehler(daten));
    return anhangMeldung(FEHLER[status] ?? (status === 503 ? (FEHLER_503[fehler] ?? 'anhang.fehler.postfach')
      : 'fehler.verbindung'), status === 0);
  }
  stapel.splice(i, 1);
  offen = (stapel[i] ?? stapel[i - 1])?.sha256 ?? null;
  anhaengeZeigen();
  leisteZeigen(weg === 'weglassen' ? 'anhang.weggelassen' : 'anhang.archiviert', a);
}
function leisteZahlung(p, immer = false) {
  clearTimeout(leisteUhr);
  zuletzt = { zahlung: p, immer };
  $('#leisteText').textContent = T['zahlung.erledigt'].replace('{name}', () => zahlungName(p));
  $('#leisteMeldung').hidden = true;
  $('#rueckgaengig').hidden = false;
  $('#leiste').hidden = false;
  leisteAusblenden(LEISTE_MIT_RUECKGAENGIG_MS);
}
/** Grund senden: bei Erfolg verschwindet die Zahlung, die nächste ist gewählt; sonst bleibt sie mit der Meldung gewählt. */
async function keinBeleg() {
  const p = zahlungen.find(x => x.finom_id === offen), grund = gewaehlterGrund();
  if (!p || !grund) return;
  nochmal = keinBeleg;
  zahlungLaeuft = true;
  grundPruefen();
  zahlungMeldung();
  const nr = ladung;
  const immer = !$('#immerZeile').hidden && $('#immer').checked;
  const [status, fehler] = await postSenden(zahlungPfad(p, 'kein-beleg'), { grund, text: $('#zahlungText').value, ...(immer ? { immer } : {}) });
  zahlungLaeuft = false;
  grundPruefen();
  if (status === 401) return anmeldungZeigen();
  const i = zahlungen.findIndex(x => x.finom_id === p.finom_id);
  if (nr !== ladung) {
    if (status === 200 && i >= 0) zahlungen.splice(i, 1);
    if (!aufBelegen() && !$('#anhaenge').hidden) return anhaengeZeigen();
    return zahlSetzen(offenGesamt());
  }
  if (status === 404) return aufgabenLaden();
  if (status !== 200) return zahlungMeldung(zahlungFehler(status, fehler), status === 0);
  zahlungen.splice(i, 1);
  offen = (zahlungen[i] ?? zahlungen[i - 1])?.finom_id ?? null;
  anhaengeZeigen();
  if (immer) await aufgabenLaden(offen); // #155: andere Zahlungen der Gegenpartei fallen weg, die neue Regel steht in der Gruppe
  leisteZahlung(p, immer);
}
// ---- Zuordnen (#167, Entwurf A): bis zu drei Vorschläge über dem Nachreichen --------------------------------------
let zuordnenLaeuft = false;
const tageText = n => T[n === 0 ? 'zuordnen.tage.gleich' : 'zuordnen.tage.' + (n > 0 ? 'spaeter' : 'frueher')
  + (Math.abs(n) === 1 ? '.eins' : '.viele')].replace('{n}', Math.abs(n));
/** Der Kasten steht bei jeder Zahlung (#170): Vorschläge (falls es welche gibt), darunter das Suchfeld mit den Treffern.
 *  #363: eine Meldung zu einer Zeile (bei = ihr sha256) steht direkt unter dieser Zeile und im Blick (BED-05). */
function vorschlaegeZeigen(p, meldung, bei) {
  document.querySelector('#zahlung .vorschlaege')?.remove();
  if (!p || p.beleg?.sammel) return; // #492: eine Sammelzahlung wird erst gelöst
  const kasten = el('div', 'kasten vorschlaege'), zeilen = el('div', 'vorschlagzeilen');
  kasten.append(el('h3', null, T['zuordnen.titel']));
  if (p.vorschlaege?.length) kasten.append(el('p', 'dsub', T['zuordnen.untertitel']));
  kasten.append(zeilen);
  for (const v of p.vorschlaege ?? []) zeilen.append(vorschlagZeile(p, v));
  if (p.vorschlaege?.some(v => v.quelle === 'datev')) kasten.append(el('p', 'recherche-hinweis', T['recherche.datev.hinweis']));
  if (p.hinweis) kasten.append(...rechercheHinweis(p.hinweis));
  kasten.append(...sucheFeld(p));
  const m = el('div', 'meldung', meldung ? T[meldung] : null);
  [m.role, m.hidden] = ['alert', !meldung];
  kasten.append(m, el('p', 'hinweis', T['zuordnen.hinweis']));
  if (p.beleg) kasten.append(el('p', 'hinweis', T['zuordnen.ersetzt'].replace('{datei}', () => p.beleg.dateiname))); // #492
  $('#zahlung .nachreichen').before(kasten);
  trefferZeigen(p);
  if (!meldung) return;
  const zeile = bei && [...kasten.querySelectorAll('.vorschlag')].find(z => z.dataset.sha === bei);
  if (zeile) zeile.after(m);
  m.scrollIntoView({ block: 'nearest' });
}
/** #177: Hinweis der Recherche unter den Zeilen (schwacher Fund oder nicht gefunden), ohne „Zuordnen“. */
function rechercheHinweis(h) {
  const satz = h.stufe === 'nicht_gefunden' ? T['recherche.keiner']
    : T['recherche.schwach'].replace('{begruendung}', () => h.begruendung ?? '');
  return [el('p', 'recherche-hinweis', satz), ...(h.naechster_schritt
    ? [el('p', 'recherche-hinweis', T['recherche.schritt'].replace('{schritt}', () => h.naechster_schritt))] : [])];
}
/** Je Zeile Titel, Herkunft, Marken, Betrag, Datum, Ansehen, Zuordnen (Vorschlag oder Suchtreffer); #177: Fund der Recherche
 *  mit Marke, Sicherheit und Begründung; ein reiner Postfach-Fund trägt als Titel den Fundort. */
const dateiWeg = (p, v) => (v.quelle === 'postfach' || v.quelle === 'datev' ? zahlungPfad(p, 'fund/' + v.sha256 + '/datei')
  : (v.quelle === 'beleg' ? '/api/belege/' : '/api/aufgaben/') + v.sha256 + '/datei');
function vorschlagZeile(p, v) {
  const z = el('div', 'vorschlag'), txt = el('div', 'txt'), marken = el('div', 'marken'), rechts = el('div', 'rechts');
  z.dataset.sha = v.sha256;
  const datev = v.quelle === 'datev', postfach = v.quelle === 'postfach' || datev, r = v.recherche;
  txt.append(el('b', null, v.titel || v.dateiname || T[datev ? 'recherche.datev' : 'recherche.postfach']));
  if (r?.begruendung) txt.append(el('span', 'begruendung', r.begruendung));
  if (!postfach) txt.append(el('span', 'herkunft', T['zuordnen.quelle.' + v.quelle]));
  txt.append(el('span', null, [v.betreff, v.dateiname].filter(Boolean).join(' · ')), marken);
  if (r?.stufe === 'sicher') marken.append(el('i', 'marke sicher', T['recherche.sicher']));
  if (r) marken.append(el('i', 'marke', T['recherche.sicherheit'].replace('{n}', () => r.sicherheit)));
  for (const g of v.gruende) marken.append(el('i', 'marke', T['zuordnen.grund.' + g]));
  if (v.tage != null) marken.append(el('i', 'marke leise', tageText(v.tage)));
  const ansehen = el('a', 'verweis', T['zuordnen.ansehen']), knopf = el('button', 'btn', T['zuordnen.knopf']);
  ansehen.href = dateiWeg(p, v);
  [ansehen.target, ansehen.rel, knopf.type, knopf.disabled] = ['_blank', 'noopener', 'button', zuordnenLaeuft];
  knopf.addEventListener('click', () => zuordnen(p, v));
  rechts.append(el('span', 'betrag', v.betrag != null ? fGeld.format(v.betrag / 100) + ' €' : ''),
    el('time', null, v.datum ? tag(v.datum) + v.datum.slice(0, 4) : ''), ansehen);
  if (r) {  // #179: ein Fund der Recherche lässt sich ablehnen, der Knopf steht neben „Zuordnen“
    const nein = el('button', 'btn', T['recherche.ablehnen']), reihe = el('div', 'aktionen');
    [nein.type, nein.disabled] = ['button', zuordnenLaeuft];
    nein.addEventListener('click', () => ablehnen(p, v));
    reihe.append(nein, knopf);
    rechts.append(reihe);
  } else rechts.append(knopf);
  z.append(txt, rechts);
  return z;
}
// ---- Suche (#170): andere Anhänge, Mails und Belege; Stand je Zahlung, Antworten alter Fragen werden verworfen -------
let suche = { fuer: null, frage: '', treffer: null, fehler: false, nr: 0 }, sucheUhr = null;
function sucheFeld(p) {
  if (suche.fuer !== p.finom_id) {
    clearTimeout(sucheUhr);
    suche = { fuer: p.finom_id, frage: '', treffer: null, fehler: false, nr: suche.nr + 1 };
  }
  const feld = el('input', 'feld suchfeld');
  [feld.type, feld.placeholder, feld.value, feld.maxLength] = ['search', T['suche.platzhalter'], suche.frage, 100];
  feld.setAttribute('aria-label', T['suche.platzhalter']);
  feld.addEventListener('input', () => {
    suche.frage = feld.value;
    const nr = ++suche.nr;
    clearTimeout(sucheUhr);
    sucheUhr = setTimeout(() => suchen(p, nr), 300);
  });
  return [feld, el('div', 'suche-treffer')];
}
async function suchen(p, nr) {
  const frage = suche.frage.trim();
  let treffer = null, fehler = false;
  if (frage.length >= 2) {
    try {
      const [antwort, daten] = await anfrage(zahlungPfad(p, 'suche') + '?q=' + encodeURIComponent(frage), {}, a => a.ok ? a.json() : null);
      if (antwort.status === 401) return nr === suche.nr && anmeldungZeigen();
      if (antwort.ok) treffer = daten.treffer;
      else fehler = true;
    } catch { fehler = true; }
  }
  if (nr !== suche.nr || suche.fuer !== p.finom_id) return; // die Frage oder die Zahlung hat sich inzwischen geändert
  Object.assign(suche, { treffer, fehler });
  trefferZeigen(p);
}
function trefferZeigen(p) {
  const liste = document.querySelector('#zahlung .suche-treffer');
  if (!liste) return;
  liste.replaceChildren(...(suche.treffer ?? []).map(v => vorschlagZeile(p, v)));
  if (suche.treffer?.length === 0) liste.append(el('p', 'suche-leer', T['suche.leer']));
  if (suche.fehler) liste.append(Object.assign(el('p', 'meldung', T['suche.fehler']), { role: 'alert' }));
}
/** #171: Kasten mit passenden offenen Zahlungen über den Knöpfen; mit ihm heißt der Knopf anders, ohne ihn wie bisher. */
function zahlungenZeigen(a, meldung) {
  document.querySelector('#anhang .vorschlaege')?.remove();
  const liste = (a?.zahlungen ?? []).filter(v => v.eigenbeleg || zahlungen.some(z => z.finom_id === v.finom_id)), name = $('#archivieren span');
  const mail = !!a?.mail; // #457: eine Mail ohne Datei: Hauptknopf ist das Hochladen, die Mail selbst zu archivieren ist leise
  zuordnenZiel = mail ? null : liste[0] ?? null; // der Hauptknopf ordnet der besten gefundenen Zahlung zu
  name.dataset.t = mail ? 'anhang.mail_archivieren' : zuordnenZiel ? 'anhang.zuordnen' : 'anhang.archivieren';
  name.textContent = T[name.dataset.t];
  $('#hochladenK').hidden = !mail;
  $('#archivieren').classList.toggle('quiet', mail);
  $('#ohneZahlungZeile').hidden = !zuordnenZiel;
  const folge = $('#archivierenFolge');
  folge.textContent = mail ? T['anhang.mail_archivieren.folge'] : zuordnenZiel ? T['anhang.zuordnen.folge' + (zuordnenZiel.eigenbeleg ? '.eigenbeleg' : '')]
    .replace('{tag}', () => tag(zuordnenZiel.datum)).replace('{betrag}', () => euro(Math.abs(zuordnenZiel.betrag))) : T['anhang.archivieren.folge'];
  for (const k of ['#archivieren', '#weglassen', '#ohneZahlung']) $(k).disabled = false;
  if (liste.length < (mail ? 1 : 2)) return; // eine einzige Zahlung braucht keine Auswahl: der Hauptknopf nennt sie (die Mail behält den Kasten)
  const kasten = el('div', 'kasten vorschlaege'), zeilen = el('div', 'vorschlagzeilen');
  kasten.append(el('h3', null, T['zuordnen.zahlung.titel']), el('p', 'dsub', T['zuordnen.zahlung.untertitel']), zeilen);
  for (const v of liste) {
    const z = el('div', 'vorschlag'), txt = el('div', 'txt'), marken = el('div', 'marken'), rechts = el('div', 'rechts');
    txt.append(el('b', null, zahlungName(v)), el('span', 'herkunft', T[v.eigenbeleg ? 'zuordnen.zahlung.eigenbeleg' : 'zuordnen.zahlung.marke']),
      el('span', null, v.zweck || ''), marken); // #383: Zahlung mit Eigenbeleg
    for (const g of v.gruende) marken.append(el('i', 'marke', T['zuordnen.grund.' + g]));
    if (v.tage != null) marken.append(el('i', 'marke leise', tageText(v.tage)));
    const ansehen = el('button', 'verweis', T['zuordnen.ansehen']), knopf = el('button', 'btn', T['zuordnen.knopf']);
    [ansehen.type, knopf.type, ansehen.disabled, knopf.disabled] = ['button', 'button', zuordnenLaeuft, zuordnenLaeuft];
    ansehen.addEventListener('click', () => zahlungAnsehen(v.finom_id));
    knopf.addEventListener('click', () => zuordnen(v, a, true));
    rechts.append(el('span', 'betrag', geld(v.betrag)), el('time', null, tag(v.datum) + v.datum.slice(0, 4)), ...(v.eigenbeleg ? [] : [ansehen]), knopf);
    z.append(txt, rechts);
    zeilen.append(z);
  }
  const m = el('div', 'meldung', meldung ? T[meldung] : null);
  [m.role, m.hidden] = ['alert', !meldung];
  kasten.append(m, el('p', 'hinweis', T['zuordnen.zahlung.hinweis']));
  $('#entscheiden').before(kasten);
}
/** #171: „Ansehen“ wählt die Zahlung in der Liste. */
function zahlungAnsehen(finomId) {
  const z = $('#zahlungZeilen').children[zahlungen.findIndex(x => x.finom_id === finomId)];
  if (z) zeileWaehlen(z, finomId);
}
// ---- Belegquelle (#158, Entwurf A): Kasten zwischen Nachreichen und dem Grund ohne Beleg ---------------------------
let quelleLaeuft = false;
const QUELLE_FEHLER = { adresse: 'belegquelle.fehler.adresse', 'zu-viele': 'belegquelle.fehler.zu_viele' };
/** Der Kasten steht nur, wenn die Zahlung `quellen` trägt; je Adresse eine Zeile mit Marke und Knopf zum Entfernen. */
function quelleZeigen(p) {
  document.querySelector('#zahlung .belegquelle')?.remove();
  if (!Array.isArray(p?.quellen)) return;
  const mitName = s => T[s].replace('{name}', () => p.gegenpartei), kasten = el('div', 'kasten belegquelle');
  kasten.append(el('h3', null, T['belegquelle.titel']),
    el('p', 'unter', mitName(p.quellen.length ? 'belegquelle.satz' : 'belegquelle.leer')));
  for (const q of p.quellen) {
    const z = el('div', 'kz quellzeile'), txt = el('span'), weg = el('button', 'verweis', T['belegquelle.entfernen']);
    txt.append(el('span', null, q.adresse), ' ', el('i', 'marke', T['belegquelle.' + q.art]));
    weg.type = 'button';
    weg.addEventListener('click', () => quelleAendern(p, q.adresse, 'entfernen'));
    z.append(txt, weg);
    kasten.append(z);
  }
  const feld = el('input', 'feld'), knopf = el('button', 'btn quiet', T['belegquelle.hinzufuegen']), m = el('div', 'meldung');
  const senden = () => quelleAendern(p, feld.value, 'hinzu');
  [feld.type, feld.placeholder, feld.autocomplete, knopf.type, m.role, m.hidden] =
    ['email', T['belegquelle.platzhalter'], 'off', 'button', 'alert', true];
  feld.addEventListener('keydown', e => { if (NATIV[e.key] && !e.isComposing) { e.preventDefault(); senden(); } }); // Eingabetaste
  knopf.addEventListener('click', senden);
  kasten.append(feld, m, knopf, el('p', 'hinweis', mitName('belegquelle.hinweis')));
  $('#zahlung .nachreichen').after(kasten);
}
/** Hinzufügen oder Entfernen: der Kasten zeigt den neuen Stand aus der Antwort, die Liste wird nicht neu geladen. */
async function quelleAendern(p, adresse, aktion) {
  if (quelleLaeuft) return;
  quelleLaeuft = true;
  const [status, fehler, daten] = await postSenden(zahlungPfad(p, 'quelle'), { adresse, aktion });
  quelleLaeuft = false;
  if (status === 401) return anmeldungZeigen();
  if (status === 404) return aufgabenLaden();
  const jetzt = zahlungen.find(x => x.finom_id === offen);
  if (status === 200) {
    for (const z of [p, ...zahlungen]) if (z.gegenpartei === p.gegenpartei && z.quellen) z.quellen = daten.quellen;
    return jetzt && quelleZeigen(jetzt);
  }
  const m = document.querySelector('#zahlung .belegquelle .meldung');
  if (jetzt?.finom_id !== p.finom_id || !m) return;
  m.textContent = T[QUELLE_FEHLER[fehler] ?? zahlungFehler(status, fehler)];
  m.hidden = false;
}
const ZUORDNEN_FEHLER = { vergeben: 'zuordnen.fehler.vergeben', teilbezahlt: 'zuordnen.fehler.teilbezahlt', weg: 'zuordnen.fehler.weg', archiv: 'belege.fehler.archiv',
  postfach: 'anhang.fehler.postfach', bestand: 'recherche.datev.fehler' };
/** Zuordnen: bei Erfolg verschwinden Zahlung und offener Anhang, die nächste Zahlung (#171: vom Anhang aus der nächste
 * Anhang) ist gewählt; sonst steht der Satz im Kasten. */
async function zuordnen(p, v, vomAnhang = false, bestaetigt = null) {
  if (zuordnenLaeuft) return;
  zuordnenLaeuft = true;
  abweichungWeg();
  for (const k of document.querySelectorAll('.vorschlaege .vorschlag button, #archivieren, #weglassen, #ohneZahlung')) k.disabled = true;
  const nr = ladung;
  const [status, fehler, daten] = await postSenden(zahlungPfad(p, 'zuordnen'), { sha256: v.sha256, ersetzt: p.beleg?.sha256 }, bestaetigt);
  zuordnenLaeuft = false;
  if (status === 401) return anmeldungZeigen();
  const i = zahlungen.findIndex(x => x.finom_id === p.finom_id), j = stapel.findIndex(a => a.sha256 === v.sha256);
  if (status === 200) {
    stapel = stapel.filter(a => a.sha256 !== v.sha256);
    for (const z of zahlungen) z.vorschlaege = (z.vorschlaege ?? []).filter(x => x.sha256 !== v.sha256);
    if (i >= 0 && !p.beleg) zahlungen.splice(i, 1);
  }
  if (nr !== ladung) return !aufBelegen() && !$('#anhaenge').hidden ? anhaengeZeigen() : zahlSetzen(offenGesamt());
  if (status === 404) return aufgabenLaden();
  if (fehler === 'abweichung') { // #492: der Kasten steht wieder frei, die Abweichung unter der Zeile bzw. über dem Hauptknopf
    if (offen !== (vomAnhang ? v.sha256 : p.finom_id)) return anhaengeZeigen();
    vomAnhang ? zahlungenZeigen(v) : vorschlaegeZeigen(p);
    const stelle = vomAnhang ? $('#entscheiden').previousElementSibling
      : [...document.querySelectorAll('#zahlung .vorschlag')].find(z => z.dataset.sha === v.sha256) ?? $('#zahlung .suchfeld');
    return abweichungZeigen(stelle, daten.abweichung, sha => zuordnen(p, v, vomAnhang, sha));
  }
  const meldung = fehler === 'link' ? linkFehler(daten) : ZUORDNEN_FEHLER[fehler] ?? zahlungFehler(status, fehler);
  if (status !== 200) return vomAnhang ? offen === v.sha256 && zahlungenZeigen(v, meldung) : vorschlaegeZeigen(p, meldung, v.sha256);
  if (p.beleg) await aufgabenLaden(p.finom_id); // #492: auch der neue Beleg kann ohne Buchung bleiben, das weiß der Dienst
  else {
    offen = vomAnhang ? (stapel[j] ?? stapel[j - 1])?.sha256 ?? null : (zahlungen[i] ?? zahlungen[i - 1])?.finom_id ?? null;
    anhaengeZeigen();
  }
  leisteNachgereicht(v.dateiname || daten.dateiname, daten.datev ? 'recherche.datev.erledigt' : 'zuordnen.erledigt');
}
/** #179: Fund ablehnen; bei Erfolg verschwindet die Kennzeichnung (Postfach-Fund: die Zeile), sonst steht der Satz im Kasten. */
async function ablehnen(p, v) {
  if (zuordnenLaeuft) return;
  zuordnenLaeuft = true;
  for (const k of document.querySelectorAll('.vorschlaege .vorschlag button')) k.disabled = true;
  const [status, fehler] = await postSenden(zahlungPfad(p, 'fund/' + v.sha256 + '/ablehnen'));
  zuordnenLaeuft = false;
  if (status === 401) return anmeldungZeigen();
  if (status === 404) return aufgabenLaden();
  if (status !== 200) return vorschlaegeZeigen(p, ZUORDNEN_FEHLER[fehler] ?? zahlungFehler(status, fehler), v.sha256);
  if (offen === p.finom_id) {
    if (v.quelle === 'postfach') p.vorschlaege = p.vorschlaege.filter(x => x.sha256 !== v.sha256);
    else delete v.recherche;
    vorschlaegeZeigen(p);
  }
}
// ---- Hinweis zur Zahlung (#208, Entwurf A): Verlauf, Feld, Vorschlag übernehmen oder verwerfen ---------
let hinweisLaeuft = false, hinweisFuer = null, hinweisSchreibNr = 0; // jeder Schreibweg zählt hoch (Nachsehen verwirft dann)
const HINWEIS_MARKEN = ['vorschlag', 'rueckfrage', 'wartet', 'ungedeutet'];
const HINWEIS_PLATZ = { rueckfrage: 'zhinweis.platzhalter.rueckfrage', wartet: 'zhinweis.platzhalter.wartet', vorschlag: 'zhinweis.platzhalter.vorschlag' };
const fUhr = new Intl.DateTimeFormat('de-DE', { hour: '2-digit', minute: '2-digit', ...BERLIN });
const hinweisZeit = s => fTag.format(new Date(s)) + ' ' + fUhr.format(new Date(s));
const mitZeit = (schluessel, e) => T[schluessel].replace('{zeit}', () => hinweisZeit(e.zeitpunkt));
// #215: derselbe Kasten für eine Zahlung (finom_id) und einen offenen Anhang (sha256)
const hinweisAnhang = g => !g.finom_id;
const hinweisKennung = g => g.finom_id ?? g.sha256;
const hinweisPfad = (g, weg) => (hinweisAnhang(g) ? '/api/aufgaben/' + g.sha256 + '/' + weg : zahlungPfad(g, weg));
const hinweisGegenstand = () => zahlungen.find(x => x.finom_id === offen) ?? stapel.find(x => x.sha256 === offen);
/** Der Kasten steht nach den Angaben des gewählten Gegenstands; beim Wechsel sind Feld und Meldung leer. */
function hinweisWaehlen(g) {
  if (g) $(hinweisAnhang(g) ? '#anhangAngaben' : '#zahlungAngaben').after($('#hinweisKasten'));
  if ((g && hinweisKennung(g)) !== hinweisFuer) { hinweisFuer = g && hinweisKennung(g); $('#zhinweisText').value = ''; }
  hinweisMeldung();
  abweichungWeg(); // #492: gehört zum vorigen Stand der Ansicht
  hinweisZeigen(g);
}
/** Marke des Stands (Listenzeile und Kopf des Kastens); `erledigt`, `verworfen` und ohne Stand: keine. */
function hinweisMarke(stand) {
  return HINWEIS_MARKEN.includes(stand) ? el('i', 'marke hinweis-marke stand-' + stand, T['zhinweis.marke.' + stand]) : null;
}
function hinweisMeldung(schluessel) {
  $('#zhinweisMeldung').hidden = !schluessel;
  $('#zhinweisMeldung').textContent = schluessel ? T[schluessel] : '';
}
function hinweisKnopf() {
  $('#zhinweisSenden').disabled = hinweisLaeuft || !$('#zhinweisText').value.trim();
  for (const k of document.querySelectorAll('#hinweisKasten .hinweis-verlauf button')) k.disabled = hinweisLaeuft;
}
/** Ein Vorschlag: Kopf, Begründung, bei `zuordnen` Datei und „Ansehen“; als jüngster offener Eintrag mit den Knöpfen. */
function hinweisVorschlag(p, e, li, offenerVorschlag) {
  const a = e.aktion ?? {};
  li.append(el('span', 'wer', mitZeit(a.von === 'claude' ? 'zhinweis.vorschlag.claude' : 'zhinweis.vorschlag', e)), el('p', null, e.text));
  if (a.aktion === 'zuordnen' && hinweisAnhang(p)) { // #215: die vorgeschlagene Zahlung; die Datei ist der Anhang selbst
    li.append(el('p', 'hinweis-datei', [zahlungName(a), a.betrag != null && geld(a.betrag), a.datum && tag(a.datum) + a.datum.slice(0, 4)]
      .filter(Boolean).join(' · ')));
    if (a.ersetzt_datei) li.append(el('p', 'hinweis-datei', T['zhinweis.ersetzt'].replace('{datei}', () => a.ersetzt_datei))); // #472
  } else if (a.aktion === 'zuordnen') {
    const datei = el('p', 'hinweis-datei'), ansehen = el('a', 'verweis', T['zuordnen.ansehen']);
    [ansehen.href, ansehen.target, ansehen.rel] = [dateiWeg(p, a), '_blank', 'noopener'];
    datei.append(el('span', null, a.dateiname || ''), ' ', ansehen);
    li.append(datei);
  }
  if (!offenerVorschlag) return;
  li.classList.add('karte');
  const reihe = el('div', 'knoepfe'), ja = el('button', 'btn primaer', T['zhinweis.uebernehmen']);
  const nein = el('button', 'btn quiet', T['zhinweis.verwerfen']);
  [ja.type, nein.type] = ['button', 'button'];
  ja.addEventListener('click', () => hinweisEntscheiden(p, e, 'uebernehmen'));
  nein.addEventListener('click', () => hinweisEntscheiden(p, e, 'verwerfen'));
  reihe.append(ja, nein);
  li.append(reihe);
}
/** Eine Gesprächszeile; Texte aus Hinweis, Antwort, Rückfrage und Begründung nur als Text (el setzt textContent). */
function hinweisEintrag(p, e, offenerVorschlag) {
  const li = el('li', e.art === 'vorschlag' && e.aktion?.von === 'claude' ? 'claude' : e.art === 'rueckfrage' ? 'claude rueckfrage' : ['ticket', 'ausweg'].includes(e.art) ? 'claude' : null);
  if (e.art === 'entscheidung') {
    li.className = 'leise';
    li.textContent = mitZeit(e.text === 'uebernommen' ? 'zhinweis.uebernommen' : 'zhinweis.verworfen', e);
  } else if (e.art === 'vorschlag') hinweisVorschlag(p, e, li, offenerVorschlag);
  else {
    const kopf = e.art === 'antwort' ? 'zhinweis.antwort' : e.art === 'rueckfrage' ? 'zhinweis.rueckfrage' : ['ticket', 'ausweg'].includes(e.art) ? 'zhinweis.claude' : 'zhinweis.du';
    li.append(el('span', 'wer', mitZeit(kopf, e)), el('p', null, e.text));
  }
  return li;
}
/** Kasten zeichnen: Marke, Verlauf, Platzhalter und Knopf je Stand; der Text im Feld bleibt unberührt. */
function hinweisZeigen(p) {
  if (!p) return;
  const stand = p.hinweis_stand, verlauf = p.hinweise ?? [], marke = $('#zhinweisMarke');
  marke.className = 'marke hinweis-marke' + (stand ? ' stand-' + stand : '');
  marke.hidden = !HINWEIS_MARKEN.includes(stand);
  marke.textContent = marke.hidden ? '' : T['zhinweis.marke.' + stand];
  const zeilen = verlauf.map((e, i) => hinweisEintrag(p, e, stand === 'vorschlag' && i === verlauf.length - 1));
  if (stand === 'wartet' || stand === 'ungedeutet') zeilen.push(el('li', stand, T['zhinweis.' + stand]));
  $('#hinweisKasten .hinweis-verlauf').replaceChildren(...zeilen);
  $('#zhinweisText').placeholder = T[HINWEIS_PLATZ[stand] ?? 'zhinweis.platzhalter'];
  $('#zhinweisSenden').textContent = T[stand === 'rueckfrage' ? 'zhinweis.antworten' : 'zhinweis.senden'];
  hinweisKnopf();
}
/** Neuer Stand einer Zahlung (Antwort eines Schreibwegs oder Nachsehen): Listenzeile und, falls gewählt, Kasten neu. */
function hinweisStand(p, stand, verlauf) {
  [p.hinweis_stand, p.hinweise] = [stand, verlauf];
  const liste = hinweisAnhang(p) ? '#anhangZeilen' : '#zahlungZeilen';
  const alt = document.querySelector(`${liste} .zeile[data-kennung="${CSS.escape(hinweisKennung(p))}"]`);
  alt?.replaceWith(hinweisAnhang(p) ? anhangZeile(p) : zahlungZeile(p));
  if (offen === hinweisKennung(p)) { hinweisZeigen(p); vorschlagSichtbar(); }
}
async function hinweisPost(p, weg, koerper, bestaetigt) {
  hinweisLaeuft = true;
  abweichungWeg();
  hinweisSchreibNr++;
  hinweisMeldung();
  hinweisKnopf();
  const antwort = await postSenden(hinweisPfad(p, weg), koerper, bestaetigt);
  hinweisLaeuft = false;
  hinweisKnopf();
  return antwort;
}
/** Fehler wie bei den vorhandenen Knöpfen; 404 und ein überholter Vorschlag laden die Liste neu. */
function hinweisFehler(p, status, fehler, daten) {
  if (status === 401) return anmeldungZeigen();
  if (status === 404 || (status === 409 && (fehler === 'nicht-offen' || fehler === 'zahlung'))) return aufgabenLaden(offen);
  if (offen !== hinweisKennung(p)) return;
  if (fehler === 'link') return hinweisMeldung(linkFehler(daten));
  hinweisMeldung(ZUORDNEN_FEHLER[fehler] ?? QUELLE_FEHLER[fehler] ?? (status === 409 ? 'anhang.fehler.lauf'
    : status === 410 ? 'zuordnen.fehler.weg' : status === 403 ? 'fehler.nur_lesen' : status === 400 ? 'fehler.unerwartet'
    : zahlungFehler(status, fehler)));
}
async function hinweisSenden() {
  const p = hinweisGegenstand(), text = $('#zhinweisText').value.trim();
  if (!p || !text || hinweisLaeuft) return;
  const nr = ladung;
  const [status, fehler, daten] = await hinweisPost(p, 'hinweis', { text });
  if (status !== 200) return hinweisFehler(p, status, fehler);
  if (offen === hinweisKennung(p)) $('#zhinweisText').value = '';
  if (daten.eigenbeleg) return zahlungHinweisErledigt(p, { aktion: 'eigenbeleg' }, nr); // #361: verlangt und sofort abgelegt
  hinweisStand(p, daten.stand, daten.verlauf);
  hinweiseZeigen(); // #317: Das Feld ist leer, die Karten kommen gleich und nicht erst beim nächsten Tipp
}
/** Übernehmen oder Verwerfen; ist die Zahlung danach erledigt, wie nach den Knöpfen kein-beleg bzw. zuordnen. */
async function hinweisEntscheiden(p, e, weg, bestaetigt) {
  if (hinweisLaeuft) return;
  const nr = ladung, a = e.aktion ?? {};
  const [status, fehler, daten] = await hinweisPost(p, 'hinweis/' + e.nr + '/' + weg, undefined, bestaetigt);
  const karte = fehler === 'abweichung' && document.querySelector('#hinweisKasten li.karte');
  if (karte) return offen === hinweisKennung(p) && abweichungZeigen(karte.lastElementChild, daten.abweichung, sha => hinweisEntscheiden(p, e, weg, sha)); // #492
  if (status !== 200) return hinweisFehler(p, status, fehler, daten);
  if (weg === 'verwerfen' || a.aktion === 'quelle') {
    hinweisStand(p, daten.stand, daten.verlauf);
    return a.aktion === 'quelle' && weg === 'uebernehmen' && aufgabenLaden(hinweisKennung(p)); // die neue Belegquelle im Kasten
  }
  return hinweisAnhang(p) ? anhangHinweisErledigt(p, a, nr) : zahlungHinweisErledigt(p, a, nr);
}
/** Zahlung durch den Hinweis erledigt: Zeile weg, nächste wählen (#361: nur wenn sie noch gewählt ist), Leiste je Aktion. */
async function zahlungHinweisErledigt(p, a, nr) {
  const i = zahlungen.findIndex(x => x.finom_id === p.finom_id);
  if (i >= 0) zahlungen.splice(i, 1);
  if (a.aktion === 'zuordnen') {
    stapel = stapel.filter(x => x.sha256 !== a.sha256);
    for (const z of zahlungen) z.vorschlaege = (z.vorschlaege ?? []).filter(x => x.sha256 !== a.sha256);
  }
  if (nr !== ladung) return !aufBelegen() && !$('#anhaenge').hidden ? anhaengeZeigen() : zahlSetzen(offenGesamt());
  if (offen === p.finom_id) offen = (zahlungen[i] ?? zahlungen[i - 1])?.finom_id ?? null;
  anhaengeZeigen();
  if (a.aktion === 'zuordnen') return leisteNachgereicht(a.dateiname, 'zuordnen.erledigt');
  if (a.aktion === 'eigenbeleg') return leisteNachgereicht(zahlungName(p), 'eigenbeleg.erledigt');
  if (a.immer) await aufgabenLaden(offen);
  leisteZahlung(p, a.immer);
}
/** #215: Anhang nach „Übernehmen“ erledigt: wie nach „Archivieren“, „Weglassen“ bzw. „Zuordnen“ vom Anhang aus. */
function anhangHinweisErledigt(p, a, nr) {
  const j = stapel.findIndex(x => x.sha256 === p.sha256), i = zahlungen.findIndex(z => z.finom_id === a.finom_id);
  stapel = stapel.filter(x => x.sha256 !== p.sha256);
  if (a.aktion === 'zuordnen' && i >= 0) zahlungen.splice(i, 1);
  for (const z of zahlungen) z.vorschlaege = (z.vorschlaege ?? []).filter(x => x.sha256 !== p.sha256);
  if (nr !== ladung) return !aufBelegen() && !$('#anhaenge').hidden ? anhaengeZeigen() : zahlSetzen(offenGesamt());
  offen = (stapel[j] ?? stapel[j - 1])?.sha256 ?? null;
  anhaengeZeigen();
  if (a.aktion === 'zuordnen') return leisteNachgereicht(p.dateiname, 'zuordnen.erledigt');
  leisteZeigen(a.aktion === 'weglassen' ? 'anhang.weggelassen' : 'anhang.archiviert', p);
}
/** Nachsehen alle 10 s, solange eine Zahlung (#215: oder ein Anhang) auf „wartet“ steht und die Seite sichtbar ist;
 * nur Stand und Verlauf. */
async function hinweiseNachsehen() {
  if (document.visibilityState !== 'visible' || hinweisLaeuft || $('#anhaenge').hidden
    || ![...zahlungen, ...stapel].some(z => z.hinweis_stand === 'wartet')) return;
  const nr = ladung, schreibNr = hinweisSchreibNr;
  let antwort;
  try { antwort = await holen('/api/aufgaben'); } catch { return; }
  if (nr !== ladung || hinweisLaeuft || schreibNr !== hinweisSchreibNr) return; // inzwischen geschrieben: Antwort veraltet
  const neu = new Map([...(antwort.zahlungen ?? []), ...(antwort.stapel ?? [])].map(z => [hinweisKennung(z), z]));
  for (const p of [...zahlungen, ...stapel]) {
    const z = neu.get(hinweisKennung(p));
    if (z && (z.hinweis_stand !== p.hinweis_stand || JSON.stringify(z.hinweise) !== JSON.stringify(p.hinweise))) {
      hinweisStand(p, z.hinweis_stand, z.hinweise);
    }
  }
}
setInterval(hinweiseNachsehen, 10e3);
$('#zhinweisText').addEventListener('input', hinweisKnopf);
$('#zhinweisText').addEventListener('keydown', e => {
  if (NATIV[e.key] && (e.metaKey || e.ctrlKey) && !e.isComposing) { e.preventDefault(); hinweisSenden(); } // mit Befehlstaste
});
$('#zhinweisSenden').addEventListener('click', hinweisSenden);
// ---- Eigenbeleg per Knopf (#365): Fenster mit Anlass, Bestätigung, derselbe Ablauf wie der Hinweis aus #361 ---------
let eigenbelegFuer = null, eigenbelegLaeuft = false;
const EIGENBELEG_FEHLER = { empfaenger: 'eigenbeleg.fehler.empfaenger', schrift: 'eigenbeleg.fehler.schrift' };
function eigenbelegMeldung(schluessel) {
  $('#eigenbelegMeldung').hidden = !schluessel;
  $('#eigenbelegMeldung').textContent = schluessel ? T[schluessel] : '';
}
function eigenbelegKnopf() {
  const braucht = !$('#eigenbelegEmpfaengerZeile').hidden;
  $('#eigenbelegAblegen').disabled = eigenbelegLaeuft || !$('#eigenbelegAnlass').value.trim() || (braucht && !$('#eigenbelegEmpfaenger').value.trim());
}
function eigenbelegOeffnen() {
  const p = zahlungen.find(x => x.finom_id === offen);
  if (!p || p.betrag >= 0 || eigenbelegLaeuft) return;
  eigenbelegFuer = p.finom_id;
  $('#eigenbelegZahlung').textContent = zahlungName(p) + ' · ' + geld(p.betrag) + ' · ' + tag(p.datum) + p.datum.slice(0, 4);
  $('#eigenbelegAnlass').value = $('#eigenbelegEmpfaenger').value = '';
  $('#eigenbelegEmpfaengerZeile').hidden = !!p.gegenpartei; // fehlt der Name, nennt ihn der Betreiber
  eigenbelegMeldung();
  eigenbelegKnopf();
  $('#eigenbelegFenster').showModal();
  $('#eigenbelegAnlass').focus();
}
async function eigenbelegAblegen() {
  const p = zahlungen.find(x => x.finom_id === eigenbelegFuer), anlass = $('#eigenbelegAnlass').value.trim();
  if (!p || !anlass || eigenbelegLaeuft) return;
  eigenbelegLaeuft = true;
  eigenbelegKnopf();
  eigenbelegMeldung();
  const nr = ladung, empfaenger = $('#eigenbelegEmpfaengerZeile').hidden ? undefined : $('#eigenbelegEmpfaenger').value.trim();
  const [status, fehler] = await postSenden(zahlungPfad(p, 'eigenbeleg'), { anlass, empfaenger });
  eigenbelegLaeuft = false;
  if (status !== 200) {
    eigenbelegKnopf();
    if (status === 401) { $('#eigenbelegFenster').close(); return anmeldungZeigen(); }
    if (status === 404 || (status === 409 && fehler === 'zahlung')) { $('#eigenbelegFenster').close(); return aufgabenLaden(offen); }
    if (status === 400 && fehler !== 'text' && fehler !== 'ausgabe') { // Name fehlt oder nicht abbildbar: Feld zeigen
      $('#eigenbelegEmpfaengerZeile').hidden = false;
      eigenbelegKnopf();
    }
    return eigenbelegMeldung(EIGENBELEG_FEHLER[fehler] ?? (status === 403 ? 'fehler.nur_lesen' : zahlungFehler(status, fehler)));
  }
  $('#eigenbelegFenster').close();
  return zahlungHinweisErledigt(p, { aktion: 'eigenbeleg' }, nr);
}
$('#eigenbelegOeffnen').addEventListener('click', eigenbelegOeffnen);
$('#eigenbelegAbbrechen').addEventListener('click', () => $('#eigenbelegFenster').close());
$('#eigenbelegAblegen').addEventListener('click', eigenbelegAblegen);
for (const f of ['#eigenbelegAnlass', '#eigenbelegEmpfaenger']) $(f).addEventListener('input', () => { eigenbelegKnopf(); eigenbelegMeldung(); });
$('#eigenbelegFenster').addEventListener('cancel', e => { if (eigenbelegLaeuft) e.preventDefault(); });

// ---- Nachreichen (#85, Entwurf A): Datei wählen, prüfen, ablegen ------ -------------------------------------------
const NACHREICHEN_MAX = 20 * 1024 * 1024;
let datei = null, dateiFuer = null, ablegenLaeuft = false;
const NACHREICHEN_FEHLER = { format: 'nachreichen.fehler.format', gross: 'nachreichen.fehler.gross',
  vergeben: 'nachreichen.fehler.vergeben', teilbezahlt: 'zuordnen.fehler.teilbezahlt', archiv: 'belege.fehler.archiv' };
function nachreichenMeldung(schluessel) {
  $('#nachreichenMeldung').hidden = !schluessel;
  $('#nachreichenMeldung').textContent = schluessel ? T[schluessel] : '';
}
/** Ohne Wahl: Ablagefeld; mit Wahl: Name, Art und Größe, Wechselknopf, Ablegeknopf und Warnhinweis. */
function dateiSetzen(d, fuer = dateiFuer) {
  [datei, dateiFuer] = [d, fuer];
  abweichungWeg(); // #492: galt der vorigen Datei
  nachreichenMeldung(d && d.size > NACHREICHEN_MAX ? 'nachreichen.fehler.gross' : null);
  $('#ablage').hidden = $('#nachreichenHinweis').hidden = !!d;
  $('#gewaehlteDatei').hidden = $('#ablegenKnoepfe').hidden = $('#nachreichenWarnung').hidden = !d;
  $('#nachreichenDatei').value = '';
  if (!d) return;
  $('#dateiName').textContent = d.name;
  $('#dateiArt').textContent = dateiArt(d);
}
const dateiArt = d => ((d.name.match(/\.([^.]+)$/)?.[1] ?? '').toUpperCase() || '?') + ' · ' + groesse(d.size);
function leisteNachgereicht(name, schluessel = 'nachreichen.erledigt') {
  clearTimeout(leisteUhr);
  zuletzt = null;
  $('#leisteText').textContent = T[schluessel].replace('{name}', () => name);
  $('#leisteMeldung').hidden = $('#rueckgaengig').hidden = true;
  $('#leiste').hidden = false;
  leisteUhr = setTimeout(() => { $('#leiste').hidden = true; }, 4000);
  frisch(); // #492: Bleibt der neue Beleg ohne Buchung, steht die Zahlung gleich wieder in der Liste; das weiß nur der Dienst
}
/** Datei senden: bei Erfolg verschwindet die Zahlung, die nächste ist gewählt; sonst bleiben Zahlung und Datei gewählt. */
async function belegAblegen(bestaetigt) {
  const p = zahlungen.find(x => x.finom_id === offen), d = datei;
  if (!p || !d || ablegenLaeuft) return;
  if (d.size > NACHREICHEN_MAX) return nachreichenMeldung('nachreichen.fehler.gross');
  ablegenLaeuft = $('#belegAblegen').disabled = true;
  nachreichenMeldung();
  abweichungWeg();
  const nr = ladung;
  let status = 0, fehler = null, ab = null;
  try {
    const [antwort, daten] = await anfrage(zahlungPfad(p, 'beleg'), { method: 'POST', headers: { 'X-Dateiname': encodeURIComponent(d.name), ...trotzdem(bestaetigt) }, body: d },
      jsonOderLeer, GRENZE_LANG_MS);
    [status, fehler, ab] = [antwort.status, daten.fehler, daten.abweichung];
  } catch {}
  ablegenLaeuft = $('#belegAblegen').disabled = false;
  if (status === 401) return anmeldungZeigen();
  const i = zahlungen.findIndex(x => x.finom_id === p.finom_id);
  if (nr !== ladung) {
    if (status === 200 && i >= 0) zahlungen.splice(i, 1);
    if (!aufBelegen() && !$('#anhaenge').hidden) return anhaengeZeigen();
    return zahlSetzen(offenGesamt());
  }
  if (status === 404) return aufgabenLaden();
  if (ab) return offen === p.finom_id && datei === d && abweichungZeigen($('#gewaehlteDatei'), ab, belegAblegen); // #492
  if (status !== 200) return nachreichenMeldung(NACHREICHEN_FEHLER[fehler] ?? zahlungFehler(status, fehler));
  zahlungen.splice(i, 1);
  offen = (zahlungen[i] ?? zahlungen[i - 1])?.finom_id ?? null;
  anhaengeZeigen();
  leisteNachgereicht(d.name);
}
for (const knopf of ['#dateiWaehlen', '#andereDatei']) $(knopf).addEventListener('click', () => $('#nachreichenDatei').click());
$('#nachreichenDatei').addEventListener('change', e => { if (e.target.files[0]) dateiSetzen(e.target.files[0]); });
$('#ablage').addEventListener('dragover', e => { e.preventDefault(); $('#ablage').classList.add('ueber'); });
$('#ablage').addEventListener('dragleave', () => $('#ablage').classList.remove('ueber'));
$('#ablage').addEventListener('drop', e => {
  e.preventDefault();
  $('#ablage').classList.remove('ueber');
  if (e.dataTransfer.files[0]) dateiSetzen(e.dataTransfer.files[0]);
});
$('#belegAblegen').addEventListener('click', () => belegAblegen());
// ---- Beleg an BuHa geben (#254, Entwurf A aus #252): Knopf und Ziehen über der Seite, Ergebnis als Fenster in der Mitte ----
let geben = null, gebenNr = 0, gebenLaeuft = false, ziehTiefe = 0;
const TITEL = { zahlung: 'geben.zahlung.titel', ohne_zahlung: 'geben.ohne.titel', schon_da: 'geben.schon.titel',
  kein_beleg: 'geben.kein.titel' };
const gebenZu = () => $('#gebenFenster').close();
function gebenKnopf(schluessel, klasse, tun) {
  const b = el('button', 'btn ' + klasse, T[schluessel]);
  b.type = 'button';
  b.addEventListener('click', tun);
  return b;
}
const abbrechenKnopf = () => gebenKnopf('geben.abbrechen', 'quiet', gebenZu);
const fertigKnopf = () => gebenKnopf('geben.fertig', 'primaer', gebenZu);
function ansehenKnopf(sha) {
  const a = el('a', 'btn quiet', T['geben.schon.ansehen']);
  [a.href, a.target, a.rel] = ['/api/belege/' + sha + '/datei', '_blank', 'noopener'];
  return a;
}
const gebenSatz = (text) => el('p', 'geben-satz', text);
/** Karte wie `.angaben`; Zeilen ohne Wert fallen weg, ohne jede Zeile keine Karte. */
function gebenAngaben(zeilen) {
  const dl = el('dl', 'angaben');
  for (const [s, w] of zeilen) if (w) { const d = el('div'); d.append(el('dt', null, T[s]), el('dd', null, w)); dl.append(d); }
  return dl.childElementCount ? dl : null;
}
const gelesen = a => [['geben.aussteller', a?.aussteller], ['geben.betrag', a?.betrag != null ? euro(a.betrag) : ''],
  ['geben.datum', a?.datum ? vollDatum(a.datum) : '']];
const ERGEBNIS = {
  zahlung: u => [[gebenAngaben([['geben.gegenpartei', u.zahlung.gegenpartei], ['geben.zweck', u.zahlung.zweck],
    ['geben.datum', vollDatum(u.zahlung.datum)], ['geben.betrag', geld(u.zahlung.betrag)]]), gebenSatz(T['nachreichen.hinweis'])],
  [abbrechenKnopf(), gebenKnopf('geben.zahlung.ablegen', 'primaer', gebenAblegen)]],
  ohne_zahlung: u => [[gebenAngaben(gelesen(u.angaben)), gebenSatz(T['geben.ohne.satz'])],
    [abbrechenKnopf(), gebenKnopf('geben.ohne.merken', 'primaer', gebenAblegen)]],
  schon_da: u => [[gebenSatz(u.text), gebenAngaben(gelesen(u.beleg?.angaben)), gebenSatz(T['geben.schon.satz'])],
    [...(u.beleg ? [ansehenKnopf(u.beleg.sha256)] : []), fertigKnopf()]],
  kein_beleg: u => [[gebenSatz(T['geben.kein.satz'].replace('{grund}', () => u.grund))], [fertigKnopf()]],
};
function gebenKopf(titel, punkt = null) {
  $('#gebenTitelText').textContent = T[titel];
  $('#gebenPunkt').className = 'geben-punkt ' + (punkt ?? '');
  $('#gebenPunkt').hidden = !punkt;
}
function gebenMeldung(schluessel) {
  $('#gebenMeldung').hidden = !schluessel;
  $('#gebenMeldung').textContent = schluessel ? T[schluessel] : '';
}
/** Inhalt und Knöpfe des Fensters; der letzte Knopf ist der Hauptknopf (rechts) und bekommt den Fokus. */
function gebenFuellen(inhalt, knoepfe) {
  $('#gebenInhalt').replaceChildren(...inhalt.filter(Boolean));
  $('#gebenKnoepfe').replaceChildren(...knoepfe);
  knoepfe.at(-1)?.focus();
}
function gebenZeigen(u, geaendert = false) {
  geben.urteil = u;
  gebenKopf(TITEL[u.urteil], u.urteil);
  $('#gebenGeaendert').hidden = !geaendert;
  $('#gebenWarnung').hidden = u.urteil !== 'zahlung';
  gebenMeldung();
  gebenFuellen(...ERGEBNIS[u.urteil](u));
}
function gebenFehler(schluessel) {
  gebenKopf('geben.knopf');
  gebenMeldung(schluessel);
  gebenFuellen([], [fertigKnopf()]);
}
/** -> [Status, Antwort]; [0, {}] bei Netzfehler. */
async function gebenSenden(weg, d, kopf = {}) {
  try {
    const [antwort, daten] = await anfrage('/api/beleg/' + weg, { method: 'POST', body: d,
      headers: { 'X-Dateiname': encodeURIComponent(d.name), ...kopf } }, jsonOderLeer, GRENZE_LANG_MS);
    return [antwort.status, daten];
  } catch { return [0, {}]; }
}
const gebenFehlerwort = (status, fehler) => NACHREICHEN_FEHLER[fehler] ?? zahlungFehler(status, fehler);
/** Fenster öffnen (Name, Art, Größe, „BuHa prüft …“), dann das Urteil von `pruefen`; nichts wird geschrieben. */
async function gebenPruefen(d) {
  const nr = ++gebenNr;
  [geben, gebenLaeuft] = [{ datei: d, urteil: null }, false]; // ein noch laufendes Ablegen der vorigen Datei zählt nicht mehr
  $('#gebenName').textContent = d.name;
  $('#gebenArt').textContent = dateiArt(d);
  $('#gebenGeaendert').hidden = $('#gebenWarnung').hidden = true;
  gebenKopf('geben.prueft');
  gebenMeldung();
  gebenFuellen([], []);
  if (!$('#gebenFenster').open) $('#gebenFenster').showModal();
  if (d.size > NACHREICHEN_MAX) return gebenFehler('nachreichen.fehler.gross');
  const [status, daten] = await gebenSenden('pruefen', d);
  if (nr !== gebenNr || !$('#gebenFenster').open) return; // inzwischen geschlossen oder eine neue Datei
  if (status === 401) { gebenZu(); return anmeldungZeigen(); }
  if (status !== 200) return gebenFehler(gebenFehlerwort(status, daten.fehler));
  gebenZeigen(daten);
}
/** Ablegen bzw. Merken mit der Bestätigung; 409 „geaendert“ zeigt das neue Urteil, andere Fehler bleiben im Fenster. */
async function gebenAblegen(e) {
  const { datei: d, urteil: u } = geben ?? {}, knopf = e.currentTarget, nr = gebenNr;
  if (!u || gebenLaeuft) return;
  gebenLaeuft = knopf.disabled = true;
  gebenMeldung();
  const [status, daten] = await gebenSenden('ablegen', d, { 'X-Urteil': u.urteil,
    ...(u.urteil === 'zahlung' ? { 'X-Zahlung': u.finom_id } : {}) });
  if (nr !== gebenNr) return; // F001: abgebrochen, inzwischen eine andere Datei: die Antwort verwerfen
  gebenLaeuft = knopf.disabled = false;
  if (status === 401) { gebenZu(); return anmeldungZeigen(); }
  if (status === 409 && daten.fehler === 'geaendert') return gebenZeigen(daten.urteil, true);
  if (status !== 200) return gebenMeldung(gebenFehlerwort(status, daten.fehler));
  const mail = gebenMail;
  gebenZu();
  if (mail) await anhangSenden(mail, 'weglassen'); // die Rechnung liegt im Archiv: die Mail ohne Datei ist erledigt
  await seiteLaden();
  leisteNachgereicht(d.name, u.urteil === 'zahlung' ? 'nachreichen.erledigt' : 'geben.ohne.erledigt');
}
let gebenMail = null; // #457: die offene Mail, die nach dem Ablegen der hochgeladenen Rechnung weggelassen wird
$('#gebenKnopf').addEventListener('click', () => { gebenMail = null; $('#gebenDatei').click(); });
$('#hochladen').addEventListener('click', () => { gebenMail = offen; $('#gebenDatei').click(); });
$('#gebenDatei').addEventListener('change', e => {
  const d = e.target.files[0];
  e.target.value = '';
  if (d) gebenPruefen(d);
});
$('#gebenFenster').addEventListener('cancel', e => { if (gebenLaeuft) e.preventDefault(); });
$('#gebenFenster').addEventListener('close', () => { // das Ereignis kann spät kommen: hier kein Zustand
  gebenMail = null;
  if ($('#gebenFenster').contains(document.activeElement)) document.activeElement.blur(); // wie #hilfe (#88)
});
// Ziehen: nur angemeldet, nur Dateien, nicht bei offenem Fenster; über dem Ablagefeld einer Zahlung gilt das Nachreichen.
const dateienAngemeldet = e => !$('#nav').hidden && [...(e.dataTransfer?.types ?? [])].includes('Files');
const mitDateien = e => dateienAngemeldet(e) && !$('#gebenFenster').open && !$('#eigenbelegFenster').open;
/** F002: bei offenem Fenster fängt die Seite die Datei ab (kein Öffnen durch den Browser), ohne Schleier, ohne neue Prüfung. */
const fensterFaengt = e => dateienAngemeldet(e) && ($('#gebenFenster').open || $('#eigenbelegFenster').open) && !e.preventDefault();
const aufAblage = e => !!e.target.closest?.('#ablage');
function schleier(an) {
  $('#schleier').hidden = !an;
  if (!an) ziehTiefe = 0;
}
document.addEventListener('dragenter', e => { if (mitDateien(e)) { ++ziehTiefe; schleier(!aufAblage(e)); } });
document.addEventListener('dragover', e => {
  if (fensterFaengt(e) || !mitDateien(e)) return;
  if (!aufAblage(e)) e.preventDefault();
  schleier(!aufAblage(e));
});
document.addEventListener('dragleave', e => { if (mitDateien(e) && --ziehTiefe <= 0) schleier(false); });
document.addEventListener('drop', e => {
  if (fensterFaengt(e) || !mitDateien(e) || aufAblage(e)) return;
  e.preventDefault();
  schleier(false);
  const dateien = e.dataTransfer.files;
  if (dateien.length > 1) return leisteNachgereicht('', 'geben.eine');
  if (dateien.length === 1) gebenPruefen(dateien[0]);
});
document.addEventListener('keydown', e => { if (e.key === 'Escape' && !$('#schleier').hidden) schleier(false); });
/** Ohne offenen Anhang oder offene Zahlung ist der Detailbereich ausgeblendet: dann steht die Meldung in der Leiste. */
function rueckgaengigMeldung(schluessel, mitNochmal) {
  if (!$('#anhang').hidden) return anhangMeldung(schluessel, mitNochmal);
  if (!$('#zahlung').hidden) return zahlungMeldung(schluessel, mitNochmal);
  $('#leisteMeldung').textContent = T[schluessel];
  $('#leisteMeldung').hidden = false;
}
async function rueckgaengig() {
  const a = zuletzt, nr = ladung;
  nochmal = rueckgaengig;
  anhangMeldung();
  zahlungMeldung();
  $('#leisteMeldung').hidden = true;
  if (a.buchung) return buchungZurueck(a.buchung, nr);
  const [status, fehler] = a.zahlung ? await postSenden(zahlungPfad(a.zahlung, 'zurueck'), a.immer ? { immer: true } : undefined) : await anhangSenden(a.sha256, 'zurueck');
  if (status === 401) return anmeldungZeigen();
  if (nr !== ladung) return; // beim nächsten Öffnen der Aufgaben kommt der Stand frisch vom Dienst
  if (status !== 200 && status !== 404) {
    return rueckgaengigMeldung(a.zahlung ? zahlungFehler(status, fehler) : status === 409 ? 'anhang.fehler.lauf' : 'fehler.verbindung',
      status === 0);
  }
  $('#leiste').hidden = true;
  aufgabenLaden(a.zahlung?.finom_id ?? a.sha256);
}
$('#archivieren').addEventListener('click', hauptHandgriff);
$('#ohneZahlung').addEventListener('click', () => entscheiden('archivieren'));
$('#weglassen').addEventListener('click', () => entscheiden('weglassen'));
$('#rueckgaengig').addEventListener('click', rueckgaengig);
$('#anhangNochmal').addEventListener('click', () => nochmal?.());
$('#zahlungNochmal').addEventListener('click', () => nochmal?.());
$('#zahlungZurueck').addEventListener('click', () => document.body.classList.remove('beleg-offen'));
for (const feld of ['#zahlungWahl', '#zahlungText']) $(feld).addEventListener('input', grundPruefen);
$('#keinBeleg').addEventListener('click', keinBeleg);
$('#immer').addEventListener('change', () => { $('#immerHinweis').hidden = !$('#immer').checked; });
$('#anhangZurueck').addEventListener('click', () => document.body.classList.remove('beleg-offen'));

// ---- Buchungen prüfen (#22, ADR-0012): Gruppe in der Liste, Prüfansicht mit Beleg links, Vorschlag rechts -----------
let buchungen = [], gebucht = [], gebuchtAlle = false, pruefListe = buchungen, auswahl = { lieferanten: [], konten: [], steuer: [] }, pruefI = 0, pruefNr = 0, pruefLaeuft = false, zoomI = 2;
const ZOOM = [50, 75, 100, 125, 150, 200, 300], XML = ['e-rechnung-xml', 'xml'];
const offenGesamt = () => stapel.length + zahlungen.length + buchungen.length;
const buchAnzahl = n => (n === 1 ? T['buchungen.anzahl.eins'] : T['buchungen.anzahl.viele'].replace('{n}', n));
const euro = cent => (cent == null ? '' : fGeld.format(cent / 100) + ' €');
/** #469: Betrag in der Währung des Belegs (12,00 $), Euro wie bisher. */
const belegGeld = b => (!b.waehrung || b.waehrung === 'EUR' || b.betrag == null ? euro(b.betrag)
  : new Intl.NumberFormat('de-DE', { style: 'currency', currency: b.waehrung }).format(b.betrag / 100));
/** #469: bei fremder Währung die zugeordneten Zahlungen in Euro oder die Tatsache, dass keine zugeordnet ist. */
function belastetZeigen(b) {
  const fremd = !!b.waehrung && b.waehrung !== 'EUR';
  $('#pruefZahlung').hidden = !fremd;
  $('#pruefZahlung').textContent = !fremd ? '' : !b.zahlungen?.length ? T['pruefen.keine.zahlung']
    : b.zahlungen.map(z => T['pruefen.belastet'].replace('{datum}', () => vollDatum(z.datum)).replace('{betrag}', () => euro(z.betrag))).join(' · ');
}
const vollDatum = d => (d ? tag(d) + d.slice(0, 4) : '');
const lieferantName = b => b.lieferant?.name || b.dateiname;
const mehrere = b => b.steuer?.schluessel === 'mehrere';
const privatKz = () => el('span', 'privat-kz', T['privat.kennzeichen']); // #7: Kennzeichen in Liste und Prüfansicht
const kreditor = b => b.lieferant?.nummer >= 70000; // #7: nur Belege von Lieferanten lassen sich markieren
/** Stufe aus #96: drei Punkte (gefüllt je Stufe, für Vorleseprogramme als Text) und das Wort daneben. */
function stufeBauen(b) {
  const n = { sicher: 3, wahrscheinlich: 2 }[b.stufe] ?? 1, s = el('em', 'stufe s' + n), punkte = el('i', 'punkte');
  punkte.setAttribute('role', 'img');
  punkte.setAttribute('aria-label', T['stufe.' + b.stufe] ?? b.stufe);
  for (let i = 0; i < 3; i++) punkte.append(el('u', 'pt' + (i < n ? ' an' : '')));
  s.append(punkte, T['stufe.' + b.stufe] ?? b.stufe);
  return s;
}
function buchungZeile(b, i, liste) {
  const z = el('button', 'zeile');
  z.type = 'button';
  const sym = el('span', 'sym'), txt = el('span', 'txt'), rechts = el('span', 'rechts'), sicher = el('i', 'sicher');
  sym.append($('#symBuch').content.cloneNode(true));
  sicher.append(stufeBauen(b), el('small', 'stufegrund', b.stufe_grund));
  if (b.privat) sicher.append(privatKz());
  txt.append(el('b', null, lieferantName(b)), el('span', 'vorschlag', T['buchung.vorschlag'].replace('{konto}', () => b.konto?.name ?? '')), sicher);
  rechts.append(el('time', null, b.datum ? tag(b.datum) : ''), el('span', 'betrag', belegGeld(b)));
  z.append(sym, txt, rechts);
  z.addEventListener('click', () => pruefenOeffnen(i, liste));
  return z;
}
function buchungenListe() {
  const liste = sichtBuchungen(buchungen);
  $('#buchungGruppe').hidden = !liste.length;
  $('#buchungAnzahl').textContent = buchAnzahl(liste.length);
  $('#buchungZeilen').replaceChildren(...liste.map(buchungZeile));
  gebuchtListe();
}
/** #101: sichere und wahrscheinliche Buchungen, zuerst die neuesten 5, der Knopf darunter zeigt die ganze Gruppe. */
function gebuchtListe() {
  const liste = sichtBuchungen(gebucht), zeigen = gebuchtAlle || sucheWorte().length ? liste : liste.slice(0, 5); // #251: Suche zeigt alle Treffer
  $('#gebuchtGruppe').hidden = !liste.length;
  $('#gebuchtAnzahl').textContent = buchAnzahl(liste.length);
  $('#gebuchtZeilen').replaceChildren(...zeigen.map((b, i) => buchungZeile(b, i, liste)));
  $('#gebuchtAlle').textContent = T['gebucht.alle'].replace('{n}', liste.length);
  $('#gebuchtAlle').hidden = zeigen.length === liste.length;
}
$('#gebuchtAlle').addEventListener('click', () => { gebuchtAlle = true; gebuchtListe(); });
function pruefenOeffnen(i, liste) {
  ++ladung; // eine noch laufende Ladung der Liste überschreibt die Prüfansicht nicht
  ansicht(true, 'aufgaben.titel');
  $('#pruefen').hidden = false;
  document.body.classList.add('zeige-pruefen');
  [pruefI, pruefListe] = [i, liste];
  buchungZeigen();
  $('#stimmt').focus();
}
function wahlFuellen(id, liste, wert, text, gewaehlt) {
  const leer = el('option', null, T['pruefen.waehlen']); // #435: ein leeres Feld zeigt, dass hier gewählt wird
  leer.value = '';
  $(id).replaceChildren(leer, ...liste.map(x => { const o = el('option', null, text(x)); o.value = wert(x); return o; }));
  $(id).value = gewaehlt ?? '';
  if ($(id).selectedIndex < 0) $(id).value = '';
}
function standZeigen() {
  $('#pruefStand').textContent = T['pruefen.stand'].replace('{n}', pruefI + 1).replace('{m}', pruefListe.length);
  $('#pruefVor').disabled = pruefI === 0;
  $('#pruefNach').disabled = pruefI >= pruefListe.length - 1;
}
function buchungZeigen() {
  const b = pruefListe[pruefI];
  $('#pruefMeldung').hidden = true;
  nichtWahlZeigen(false);
  standZeigen();
  $('#pruefBetrag').textContent = belegGeld(b);
  belastetZeigen(b);
  $('#pruefSub').textContent = [lieferantName(b), vollDatum(b.datum)].filter(Boolean).join(' · ');
  privatZeigen(b);
  $('#pruefStufe').replaceChildren(stufeBauen(b));
  $('#pruefGrund').textContent = b.stufe_grund;
  $('#pruefGruende').replaceChildren(...b.gruende.filter(g => g !== b.stufe_grund).map(g => el('li', null, g)));
  const name = x => x.name || String(x.nummer);
  lieferantenFuellen(b.lieferant?.nummer);
  $('#lieferantName').value = b.aussteller ?? '';
  $('#lieferantMeldung').hidden = true;
  wahlFuellen('#wahlKonto', auswahl.konten, x => String(x.nummer), name, b.konto && String(b.konto.nummer));
  wahlFuellen('#wahlSteuer', auswahl.steuer, x => 'k' + x.schluessel, x => x.text, b.steuer && 'k' + b.steuer.schluessel);
  eingabenSetzen(b);
  $('#steuerZeile').hidden = mehrere(b);
  $('#mehrere').hidden = !mehrere(b) || b.betrag > 0;
  $('#mehrereSaetze').textContent = mehrere(b) ? b.steuer.text : '';
  teileAufbauen(b);
  kontenAufbauen(b, false);
  hwLeeren();
  hinweisSetzen();
  vorschauZeigen(b, ++pruefNr);
  felderSperren();
  gespraechLaden(b);
}
/** #483: In der geöffneten Steuer-Aufteilung (#480) bleiben Lieferant, Konto und Teile beim Blättern stehen; ohne sie setzt
 *  Blättern wie bisher auf den Vorschlag zurück (#3b AC-7). */
function eingabenMerken() {
  const b = pruefListe[pruefI];
  if (!teile || b.steuerVorher === undefined) return;
  b.teile = teile.map(z => ({ schluessel: z.satz.value, betrag: z.cent, vonHand: z.ueb ? z.steuerCent : null }));
  b.eingaben = { lieferant: $('#wahlLieferant').value, name: $('#lieferantName').value, konto: $('#wahlKonto').value };
}
function eingabenSetzen(b) {
  if (!b.eingaben || !mehrere(b)) return;
  $('#wahlLieferant').value = b.eingaben.lieferant;
  $('#lieferantName').value = b.eingaben.name;
  $('#lieferantNeuZeile').hidden = !neuGewaehlt();
  $('#wahlKonto').value = b.eingaben.konto;
}
// ---- Lieferant anlegen (#374, ADR-0043): Der Name geht mit der Entscheidung an den Dienst, erst dort entsteht die Nummer. ----
const NEU = 'neu', neuGewaehlt = () => $('#wahlLieferant').value === NEU, neuName = () => $('#lieferantName').value.trim().replace(/\s+/g, ' ');
const lieferantFehlt = () => !$('#wahlLieferant').value || (neuGewaehlt() && !/[\p{L}\p{N}]/u.test(neuName()));
function lieferantenFuellen(nummer) {
  wahlFuellen('#wahlLieferant', auswahl.lieferanten, x => String(x.nummer), x => x.name || String(x.nummer), nummer == null ? '' : String(nummer));
  const neu = el('option', null, T['pruefen.neu.wahl']);
  neu.value = NEU;
  $('#wahlLieferant').options[0].after(neu);
  $('#lieferantNeuZeile').hidden = true;
}
/** Angelegt oder schon da: steht ab jetzt in der Auswahl, an seiner Stelle im Alphabet (#372). */
function lieferantAufnehmen(l) {
  if (auswahl.lieferanten.some(x => x.nummer === l.nummer)) return;
  auswahl.lieferanten.push(l);
  auswahl.lieferanten.sort((a, b) => (a.name || String(a.nummer)).localeCompare(b.name || String(b.nummer), 'de'));
}
function lieferantVorhanden(l) {
  lieferantAufnehmen(l);
  lieferantenFuellen(l.nummer);
  $('#lieferantMeldung').textContent = T['pruefen.neu.vorhanden'].replace('{lieferant}', () => l.name);
  $('#lieferantMeldung').hidden = false;
  hinweisSetzen();
}
$('#wahlLieferant').addEventListener('change', () => { $('#lieferantNeuZeile').hidden = !neuGewaehlt(); $('#lieferantMeldung').hidden = true; });
$('#lieferantName').addEventListener('input', () => hinweisSetzen());
$('#lieferantNeuKnopf').addEventListener('click', () => { // nur auf Klick, nichts vorausgewählt (ADR-0043)
  $('#wahlLieferant').value = NEU;
  $('#lieferantNeuZeile').hidden = false;
  $('#lieferantMeldung').hidden = true;
  hinweisSetzen();
  $('#lieferantName').focus();
});
/** #7: Schalter und Kennzeichen der Prüfansicht nach dem Stand des Belegs. */
function privatZeigen(b) {
  $('#privatZeile').hidden = !kreditor(b);
  $('#privatSchalter').setAttribute('aria-checked', String(!!b.privat));
  $('#pruefSub').querySelector('.privat-kz')?.remove();
  if (b.privat) $('#pruefSub').append(' ', privatKz());
}
/** #7: Der Schalter schickt die Markierung sofort (unabhängig von der Entscheidung); bei einem Fehler springt er zurück. */
async function privatUmlegen() {
  const b = pruefListe[pruefI];
  if (!b || $('#privatSchalter').disabled) return;
  const neu = !b.privat;
  $('#privatSchalter').disabled = true;
  $('#pruefMeldung').hidden = true;
  const [status] = await postSenden('/api/buchungen/' + b.sha256 + '/privat', { privat: neu });
  $('#privatSchalter').disabled = false;
  if (status === 401) return anmeldungZeigen();
  if (pruefListe[pruefI] !== b) return;
  if (status !== 200) { $('#pruefMeldung').textContent = T['privat.fehler']; $('#pruefMeldung').hidden = false; return; }
  b.privat = neu ? 1 : 0;
  privatZeigen(b);
  buchungenListe();
}
$('#privatSchalter').addEventListener('click', privatUmlegen);
// ---- Steuer von Hand aufteilen (#3): Zustand gehört zum angezeigten Beleg, buchungZeigen baut ihn neu aus dem Vorschlag ----
const SATZ_PROZENT = { 401: 19, 402: 7, '': 0 }, SATZ_SCHLUESSEL = { 19: '401', 7: '402', 0: '' };
const SATZ_OFFEN = 'offen'; // #482: noch kein Satz gewählt ('' heißt „ohne Steuer“)
let teile = null; // null: kein Aufteilen; sonst Zeilen { satz, betrag, steuer, hinweis, wirkt, cent, steuerCent, ueb, fehler }
/** Text wie „17,85“ oder „1.017,85 €“ in ganze Cent; nie Gleitkomma, null bei allem anderen. */
function centLesen(text) {
  const m = /^(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?$/.exec(text.replace(/€/g, '').trim());
  return m ? Number(m[1].replace(/\./g, '')) * 100 + Number((m[2] ?? '').padEnd(2, '0')) : null;
}
const cent = c => fGeld.format(c / 100);
/** Kaufmännisch gerundet wie berechnete_steuer im Dienst: Steuer im Bruttobetrag. */
const steuerBerechnet = (c, p) => Math.floor((c * p * 2 + (100 + p)) / (2 * (100 + p)));
function teilFeld(zeile, art) {
  const f = el('div', 'fl'), i = el('input', 'feld teil-' + art);
  i.type = 'text';
  i.inputMode = 'decimal';
  i.autocomplete = 'off';
  i.setAttribute('aria-label', T['pruefen.aufteilen.' + art]);
  f.append(el('small', null, T['pruefen.aufteilen.' + art]), i);
  zeile.append(f);
  return i;
}
function teilZeile(satz, betragCent, steuerCent = null) {
  const z = { ueb: false }, row = el('div', 'teil-zeile r'), fs = el('div', 'fl'), sel = el('select', 'feld teil-satz');
  sel.setAttribute('aria-label', T['pruefen.aufteilen.satz']);
  if (satz === SATZ_OFFEN) {
    const leer = el('option', null, T['pruefen.waehlen']);
    leer.value = SATZ_OFFEN;
    sel.append(leer);
  }
  for (const k of ['401', '402', '']) {
    const o = el('option', null, (auswahl.steuer.find(x => x.schluessel === k)?.text ?? k).replace(' Vorsteuer', ''));
    o.value = k;
    sel.append(o);
  }
  sel.value = satz;
  fs.append(el('small', null, T['pruefen.aufteilen.satz']), sel);
  row.append(fs);
  z.satz = sel;
  z.betrag = teilFeld(row, 'betrag');
  z.steuer = teilFeld(row, 'steuer');
  z.hinweis = el('p', 'teil-hinweis unter');
  const weg = el('button', 'weg teil-weg', '×');
  weg.type = 'button';
  weg.setAttribute('aria-label', T['pruefen.aufteilen.weg']);
  row.append(weg, z.hinweis);
  if (betragCent != null) z.betrag.value = cent(betragCent);
  if (steuerCent != null) { z.steuer.value = cent(steuerCent); z.ueb = true; } // #483: von Hand geänderte Steuer
  const neu = () => { z.ueb = false; teileRechnen(); };
  sel.addEventListener('change', neu);
  z.betrag.addEventListener('input', neu);
  z.steuer.addEventListener('input', () => { z.ueb = true; teileRechnen(); });
  weg.addEventListener('click', () => { z.row.remove(); teile.splice(teile.indexOf(z), 1); teileRechnen(); });
  z.row = row;
  return z;
}
function teileAufbauen(b) {
  const an = mehrere(b) && b.betrag > 0;
  $('#aufteilen').hidden = !an;
  $('#teilZeilen').replaceChildren();
  teile = an ? [] : null;
  if (!an) return;
  $('#gesamtbetrag').textContent = T['pruefen.aufteilen.gesamt'].replace('{betrag}', euro(b.betrag));
  $('#aufteilenMeldung').textContent = '';
  const start = b.teile?.length ? b.teile.map(t => [t.schluessel, t.betrag, t.vonHand]) : (b.saetze ?? []).map(x => [SATZ_SCHLUESSEL[Number(x)], null]);
  for (const [k, c, s] of start) if (k != null) teile.push(teilZeile(k, c, s));
  $('#teilZeilen').append(...teile.map(z => z.row));
  teileRechnen(b.betrag);
}
/** Rechnet alle Zeilen neu, setzt Summen, Meldung, Sperren der Sätze und den Knopf. */
function teileRechnen(gesamt = pruefListe[pruefI].betrag) {
  let summe = 0, meldung = '', ok = true;
  const frei = ['401', '402', ''].filter(k => !teile.some(z => z.satz.value === k));
  for (const z of teile) {
    const p = SATZ_PROZENT[z.satz.value], text = z.betrag.value.trim();
    z.cent = text ? centLesen(text) : null;
    z.steuerCent = null;
    for (const o of z.satz.options) o.disabled = o.value !== z.satz.value && teile.some(x => x !== z && x.satz.value === o.value);
    z.steuer.readOnly = !p; // „ohne Steuer“ und offener Satz
    if (z.satz.value === SATZ_OFFEN) { z.ueb = false; ok = false; }
    const berechnet = z.cent > 0 && p != null ? steuerBerechnet(z.cent, p) : null;
    if (p === 0) z.ueb = false;
    if (!z.ueb) z.steuer.value = berechnet == null ? '' : cent(berechnet);
    const abweichend = z.ueb && centLesen(z.steuer.value) !== berechnet; // gleicher Wert gilt nicht als Änderung
    z.steuer.classList.toggle('ueberschrieben', abweichend);
    z.hinweis.hidden = !abweichend;
    z.hinweis.textContent = abweichend && berechnet != null ? T['pruefen.aufteilen.berechnet'].replace('{betrag}', cent(berechnet) + ' €') : '';
    if (text && !(z.cent > 0)) { meldung ||= T['pruefen.aufteilen.zahl']; ok = false; }
    if (!(z.cent > 0)) { ok = false; continue; }
    summe += z.cent;
    z.steuerCent = centLesen(z.steuer.value);
    if (p == null) continue;
    if (z.steuerCent == null) { meldung ||= T['pruefen.aufteilen.zahl']; ok = false; }
    else if (Math.abs(z.steuerCent - berechnet) > 10) { meldung ||= T['pruefen.aufteilen.abweichung']; ok = false; }
  }
  const rest = gesamt - summe;
  $('#zusammen').textContent = cent(summe) + ' €';
  $('#restbetrag').textContent = cent(rest) + ' €';
  $('#restbetrag').classList.toggle('ok', rest === 0);
  $('#aufteilenMeldung').textContent = meldung;
  $('#teilNeu').hidden = !frei.length || teile.length >= 3;
  teile.gueltig = ok && rest === 0 && teile.length > 0;
  hinweisSetzen();
}
const teileGueltig = () => teile.gueltig;
/** #485: Einmal angefasst, sind Claudes Teile eine Aufteilung von Hand; ein Vorschlag mit einem Satz hebt sie nicht auf (#483). */
for (const art of ['input', 'change', 'click']) $('#aufteilen').addEventListener(art, e => {
  if (art !== 'click' || e.target.closest('button')) pruefListe[pruefI].teileVonClaude = false;
});
$('#teilNeu').addEventListener('click', () => {
  const z = teilZeile(SATZ_OFFEN, null); // #482: kein Satz wird geraten
  teile.push(z);
  $('#teilZeilen').append(z.row);
  teileRechnen();
});
// ---- Auf mehrere Gegenkonten aufteilen (#8, Entwurf A): nur bei einem Steuersatz mit Betrag; der Zustand gehört zum
// angezeigten Beleg, buchungZeigen schließt den Kasten. Steuer aller Teile ist die des Belegs, es entsteht keine Regel. ----
let konten = null; // null: Kasten zu; sonst Zeilen { wahl, betrag, weg, row, cent }
const kontenMoeglich = b => !!b.steuer && !!b.konto && !mehrere(b) && b.betrag > 0; // F001: ohne Vorschlagskonto kein Link
function kontoZeile() {
  const row = el('div', 'konto-zeile r'), fs = el('div', 'fl'), fb = el('div', 'fl'), wahl = el('select', 'feld konto-wahl');
  wahl.setAttribute('aria-label', T['pruefen.konten.konto']);
  const leer = el('option', null, T['pruefen.konten.waehlen']);
  leer.value = '';
  wahl.append(leer, ...auswahl.konten.map(x => { const o = el('option', null, x.name || String(x.nummer)); o.value = String(x.nummer); return o; }));
  wahl.value = '';
  const betrag = el('input', 'feld konto-betrag');
  betrag.type = 'text';
  betrag.inputMode = 'decimal';
  betrag.autocomplete = 'off';
  betrag.setAttribute('aria-label', T['pruefen.aufteilen.betrag']);
  const weg = el('button', 'weg konto-weg', '×');
  weg.type = 'button';
  weg.setAttribute('aria-label', T['pruefen.aufteilen.weg']);
  fs.append(wahl);
  fb.append(betrag);
  row.append(fs, fb, weg);
  const z = { wahl, betrag, weg, row, cent: null };
  wahl.addEventListener('change', kontenRechnen);
  betrag.addEventListener('input', kontenRechnen);
  weg.addEventListener('click', () => { row.remove(); konten.splice(konten.indexOf(z), 1); kontenRechnen(); });
  return z;
}
/** Öffnet (an) oder schließt den Kasten; geschlossen ist die Ansicht wie ohne Aufteilen, offen neu mit zwei leeren Zeilen. */
function kontenAufbauen(b, an) {
  an = an && kontenMoeglich(b);
  konten = an ? [kontoZeile(), kontoZeile()] : null;
  $('#konten').hidden = $('#kontenAufheben').hidden = !an;
  $('#kontoZeile').hidden = an;
  $('#steuerZeile').hidden = an || mehrere(b);
  $('#hinweisZeile').hidden = an || mehrere(b); // #15: Hinweis nur bei einem Konto und einem Steuersatz
  $('#kontenLink').hidden = an || !kontenMoeglich(b);
  $('#steuerTeilenLink').hidden = an || mehrere(b) || !(b.betrag > 0); // #480: Handgriff an der Steuer-Zeile
  $('#kontoZeilen').replaceChildren(...(konten ?? []).map(z => z.row));
  if (!an) return;
  $('#kontenGesamt').textContent = T['pruefen.aufteilen.gesamt'].replace('{betrag}', euro(b.betrag));
  $('#kontenSteuer').textContent = T['pruefen.konten.steuer'].replace('{steuer}', () => b.steuer.text);
  kontenRechnen();
}
/** Zusammen und Restbetrag live; der Knopf nur mit Konto und Betrag > 0 je Zeile, ohne doppeltes Konto, Rest genau 0. */
function kontenRechnen() {
  let summe = 0, ohneKonto = false, keineZahl = false, ohneBetrag = false;
  for (const z of konten) {
    const text = z.betrag.value.trim();
    z.cent = text ? centLesen(text) : null;
    if (!z.wahl.value) ohneKonto = true;
    if (text && z.cent == null) keineZahl = true;
    else if (!(z.cent > 0)) ohneBetrag = true;
    else summe += z.cent;
    z.weg.disabled = konten.length <= 2; // der Dienst braucht mindestens zwei Teile
  }
  const gewaehlt = konten.map(z => z.wahl.value).filter(Boolean), rest = pruefListe[pruefI].betrag - summe;
  const meldung = ohneKonto ? T['pruefen.konten.meldung.konto'] : new Set(gewaehlt).size !== gewaehlt.length ? T['pruefen.konten.meldung.doppelt']
    : keineZahl ? T['pruefen.aufteilen.zahl'] : ohneBetrag ? T['pruefen.konten.meldung.betrag'] : rest !== 0 ? T['pruefen.konten.meldung.rest'] : '';
  $('#kontenZusammen').textContent = cent(summe) + ' €';
  $('#kontenRest').textContent = cent(rest) + ' €';
  $('#kontenRest').classList.toggle('ok', rest === 0);
  $('#kontenMeldung').textContent = meldung;
  $('#kontenSteuerTeilen').hidden = !steuerTeilenMoeglich();
  konten.gueltig = !meldung;
  hinweisSetzen();
}
/** #480: Alle Zeilen führen dasselbe Konto (zwei oder drei) mit je einem Betrag: gewollt sind Teile mit eigenem Steuersatz. */
function steuerTeilenMoeglich() {
  return konten.length >= 2 && konten.length <= 3 && konten[0].wahl.value && konten.every(z => z.wahl.value === konten[0].wahl.value && z.cent > 0);
}
/** #480: Der Beleg gilt ab jetzt als „mehrere Steuersätze“; der eine Satz bleibt gemerkt (#479: Rückweg im Gespräch). */
function steuerMehrere(b) {
  b.steuerVorher = b.steuer;
  b.steuer = { schluessel: 'mehrere', text: b.steuer?.text ?? '' };
}
/** #480: Wechselt in die Steuer-Aufteilung (#3) mit dem Konto und den Beträgen. #482: Lieferant und übrige Eingaben bleiben
 *  stehen (kein buchungZeigen); nur die gewählte Steuer steht im ersten Teil, die anderen Sätze sind offen. */
function steuerTeilen(betraege = null) {
  const b = pruefListe[pruefI], wahl = $('#wahlSteuer').value, erster = ['k401', 'k402', 'k'].includes(wahl) ? wahl.slice(1) : SATZ_OFFEN;
  const nummer = betraege ? konten[0].wahl.value : $('#wahlKonto').value;
  b.konto = auswahl.konten.find(x => String(x.nummer) === nummer) ?? b.konto;
  b.teile = (betraege ?? [null, null]).map((c, i) => ({ schluessel: i ? SATZ_OFFEN : erster, betrag: c }));
  steuerMehrere(b);
  $('#wahlKonto').value = nummer;
  hwLeeren(); // eine noch laufende Deutung ändert nach dem Wechsel nichts mehr
  kontenAufbauen(b, false);
  teileAufbauen(b);
  gespraechVorschlag = null; // #483: ein Vorschlag mit einem Satz gilt in der Aufteilung nicht mehr
  gespraechMarken();
  gespraechZeigen();
  teile?.[0]?.betrag.focus();
}
$('#kontenSteuerTeilen').addEventListener('click', () => steuerTeilen(konten.map(z => z.cent)));
$('#steuerTeilenLink').addEventListener('click', () => steuerTeilen());
$('#kontenLink').addEventListener('click', () => { kontenAufbauen(pruefListe[pruefI], true); hinweisSetzen(); konten?.[0].wahl.focus(); });
$('#kontenAufheben').addEventListener('click', () => { kontenAufbauen(pruefListe[pruefI], false); hinweisSetzen(); $('#kontenLink').focus(); });
$('#kontoNeu').addEventListener('click', () => {
  const z = kontoZeile();
  konten.push(z);
  $('#kontoZeilen').append(z.row);
  kontenRechnen();
  z.wahl.focus();
});
// ---- Hinweisfeld (#15, Entwurf A): Eintippen deutet nach kurzer Pause; ein Treffer trägt Konto (und Steuer) oben ein,
// sonst ändert sich nichts. Veraltete Antworten (anderer Beleg, anderer Text) werden verworfen. ----
let hwUhr = null, hwNr = 0;
const hwText = () => $('#hinweisText').value.trim();
/** Feld und Ergebnis leeren, laufende Deutung verwerfen (beim Blättern und nach der Entscheidung). */
function hwLeeren() {
  $('#hinweisText').value = '';
  hwErgebnis(null);
}
/** Ergebnis zeigen (Text, mit Haken bei Treffer) oder mit null ausblenden; verwirft jede noch laufende Deutung. */
function hwErgebnis(text, treffer = false) {
  clearTimeout(hwUhr);
  ++hwNr;
  const e = $('#hinweisErgebnis');
  e.classList.toggle('offen', !treffer);
  e.replaceChildren(...(text == null ? [] : treffer ? [el('b', 'haken', '✓'), ' ' + text] : [text]));
  e.hidden = text == null;
}
async function hwDeuten(b, text, nr) {
  const [status, , d] = await postSenden('/api/buchungen/' + b.sha256 + '/hinweis', { text });
  if (nr !== hwNr || pruefListe[pruefI] !== b || hwText() !== text || $('#pruefen').hidden) return;
  if (status === 401) return anmeldungZeigen();
  if (status !== 200) return hwErgebnis(null);
  const nummer = d.konto && String(d.konto.nummer), schluessel = d.steuer && 'k' + d.steuer.schluessel;
  const hat = (id, wert) => [...$(id).options].some(o => o.value === wert);
  if (d.mehrdeutig) return hwErgebnis(T['pruefen.hw.mehrere']);
  if (!nummer || !hat('#wahlKonto', nummer)) return hwErgebnis(T['pruefen.hw.keins']);
  $('#wahlKonto').value = nummer;
  const mitSteuer = !!schluessel && hat('#wahlSteuer', schluessel);
  if (mitSteuer) $('#wahlSteuer').value = schluessel;
  hinweisSetzen();
  hwErgebnis((mitSteuer ? T['pruefen.hw.konto.steuer'] : T['pruefen.hw.konto'])
    .replace('{konto}', () => d.konto.name || nummer).replace('{steuer}', () => d.steuer.text), true);
}
$('#hinweisText').addEventListener('input', () => {
  const text = hwText();
  hinweisSetzen(); // #485: ein eigener Hinweis geht nur mit dem Knopf #stimmt mit
  if (!text) return hwErgebnis(null); // leeres Feld: Zeile weg, die Auswahllisten bleiben, wie sie sind
  clearTimeout(hwUhr);
  const b = pruefListe[pruefI], nr = ++hwNr;
  hwUhr = setTimeout(() => hwDeuten(b, text, nr), 400);
});
/** Hinweis für die Entscheidung: nur bei sichtbarem Feld und nicht leer, ohne Randleerzeichen. */
const hwMitschicken = () => (!$('#hinweisZeile').hidden && hwText() ? { hinweis: hwText() } : {});
/** #374: Der Knopf legt den eingetragenen Lieferanten an; ohne Namen steht, was fehlt. */
const neuHinweis = () => (lieferantFehlt() ? T['pruefen.neu.hinweis.ohne'] : T['pruefen.neu.hinweis'].replace('{lieferant}', neuName));
/** Hinweis mit dem gewählten Lieferanten; Der Knopf erst, wenn alles gewählt ist und keine Anfrage läuft. */
function hinweisSetzen() {
  const b = pruefListe[pruefI], name = $('#wahlLieferant').value && $('#wahlLieferant').selectedOptions[0].textContent;
  $('#pruefHinweis').textContent = konten ? T['pruefen.konten.hinweis'] : teile ? T['pruefen.aufteilen.hinweis'] : mehrere(b) ? T['pruefen.mehrere.hinweis'] :
    neuGewaehlt() ? neuHinweis() : name ? T['pruefen.hinweis'].replace('{lieferant}', () => name) : T['pruefen.hinweis.ohne']; // #371: nie der Dateiname
  $('#stimmt').disabled = pruefLaeuft || lieferantFehlt() || !$('#wahlKonto').value ||
    (konten ? !konten.gueltig : teile ? !teileGueltig() : !mehrere(b) && !$('#wahlSteuer').value);
  fehltZeigen(b);
  gespraechPruefen(b);
}
/** #435 (BED-05): direkt am Knopf, welche Angabe zum Bestätigen noch fehlt; die leeren Felder sind markiert. */
function fehltZeigen(b) {
  const felder = [['#wahlLieferant', 'lieferant', lieferantFehlt() && !neuGewaehlt()], ['#lieferantName', 'name', lieferantFehlt() && neuGewaehlt()],
    ['#wahlKonto', 'konto', !$('#wahlKonto').value], ['#wahlSteuer', 'steuer', !konten && !teile && !mehrere(b) && !$('#wahlSteuer').value]];
  for (const [id, , leer] of felder) if (leer) $(id).setAttribute('aria-invalid', 'true'); else $(id).removeAttribute('aria-invalid');
  for (const z of teile ?? []) // #482: offene Sätze der Teile
    if (z.satz.value === SATZ_OFFEN) z.satz.setAttribute('aria-invalid', 'true'); else z.satz.removeAttribute('aria-invalid');
  const was = felder.filter(f => f[2] || (f[1] === 'steuer' && teile?.some(z => z.satz.value === SATZ_OFFEN))).map(f => T['pruefen.fehlt.' + f[1]]);
  const liste = was.length > 1 ? T['pruefen.fehlt.liste'].replace('{vorne}', () => was.slice(0, -1).join(', ')).replace('{letztes}', () => was.at(-1)) : was[0];
  const satz = was.length ? T['pruefen.fehlt'].replace('{was}', () => liste) : '';
  $('#stimmtFehlt').textContent = satz;
  $('#lieferantNeuKnopf').hidden = !(b.aussteller && !$('#wahlLieferant').value); // #435/#457: Handgriff statt Anleitung
  $('#lieferantNeuKnopf').textContent = T['pruefen.neu.knopf'].replace('{name}', () => b.aussteller ?? '');
  $('#stimmtFehlt').hidden = !was.length;
  if (was.length) $('#stimmt').setAttribute('aria-describedby', 'stimmtFehlt'); else $('#stimmt').removeAttribute('aria-describedby');
}
/** Links der Beleg: PDF eingebettet, Bild als Bild, XML als Tabelle; liefert das Archiv nicht, ein Satz statt der Vorschau. */
async function vorschauZeigen(b, nr) {
  const flaeche = $('#pruefFlaeche'), pfad = '/api/belege/' + b.sha256 + '/datei';
  $('#pruefDatei').textContent = b.dateiname;
  $('#pruefOeffnen').href = pfad;
  $('#zoom').hidden = true;
  flaeche.replaceChildren();
  if (XML.includes(b.format)) return xmlZeigen(b);
  const ok = await anfrage(pfad, { method: 'HEAD' }).then(([a]) => a.ok, () => false);
  if (nr !== pruefNr) return;
  if (!ok) return flaeche.replaceChildren(el('p', 'nichtladen', T['pruefen.laden.fehler']));
  const v = el(b.format === 'bild' ? 'img' : 'iframe', 'vorschau');
  if (b.format === 'bild') v.alt = b.dateiname; else v.title = b.dateiname;
  v.src = b.format === 'bild' ? pfad : pfad + '#view=FitH';
  flaeche.append(v);
  $('#zoom').hidden = false;
  zoomSetzen(2);
}
function xmlZeigen(b) {
  const dl = el('dl', 'angaben');
  for (const [k, w] of [['pruefen.xml.aussteller', b.lieferant?.name], ['pruefen.xml.rechnungsnummer', b.rechnungsnummer],
    ['pruefen.xml.datum', vollDatum(b.datum)], ['pruefen.steuer', b.steuer?.text], ['pruefen.xml.brutto', euro(b.betrag)]]) {
    if (!w) continue;
    const d = el('div');
    d.append(el('dt', null, T[k]), el('dd', null, w));
    dl.append(d);
  }
  $('#pruefFlaeche').replaceChildren(el('h3', 'xmltitel', T['pruefen.xml.titel']), dl);
}
/** Zoom: die Vorschau bekommt p % der Spaltenbreite (PDF auch der Höhe); die Spalte rollt, der Rest bleibt stehen.
 *  Ein PDF wird dafür neu geladen (neues Element, #view=FitH), sonst behält der Betrachter seine alte Darstellung. */
function zoomSetzen(i) {
  zoomI = Math.max(0, Math.min(ZOOM.length - 1, i));
  const p = ZOOM[zoomI];
  let v = $('#pruefFlaeche .vorschau');
  if (v?.tagName === 'IFRAME' && v.style.width && v.style.width !== p + '%') {
    const neu = v.cloneNode(false);
    v.replaceWith(neu);
    v = neu;
  }
  if (v) { v.style.width = p + '%'; if (v.tagName === 'IFRAME') v.style.height = p + '%'; }
  $('#zoomWert').textContent = T['zoom.wert'].replace('{p}', p);
  $('#zoomAus').disabled = zoomI === 0;
  $('#zoomEin').disabled = zoomI === ZOOM.length - 1;
}
function kurzMelden(a, b = null) {
  clearTimeout(leisteUhr);
  $('#leisteText').textContent = a ?? b;
  $('#leisteMeldung').textContent = a && b ? b : '';
  $('#leisteMeldung').hidden = !(a && b);
  $('#rueckgaengig').hidden = true;
  $('#leiste').hidden = false;
  leisteUhr = setTimeout(() => { $('#leiste').hidden = true; }, 4000);
}
/** Was der Knopf #stimmt bucht; #485: Das Gespräch schickt dasselbe als Stand der Ansicht mit. */
function stimmtWerte(b) {
  const wer = neuGewaehlt() ? { neuer_lieferant: neuName() } : { lieferant: Number($('#wahlLieferant').value) }, hw = hwMitschicken();
  return konten
    ? { ...wer, konto: Number(b.konto?.nummer), steuer: b.steuer?.schluessel ?? null, // #8: Vorschlag des Belegs
      teile: konten.map(z => ({ gegenkonto: Number(z.wahl.value), betrag: z.cent })), ...hw }
    : { ...wer, konto: Number($('#wahlKonto').value), steuer: mehrere(b) ? 'mehrere' : $('#wahlSteuer').value ? $('#wahlSteuer').value.slice(1) : null,
      ...(teile ? { teile: teile.map(z => ({ schluessel: z.satz.value, betrag: z.cent, steuer: z.steuerCent })) } : {}), ...hw };
}
/** Der Knopf schickt die Werte der Auswahllisten; danach die nächste Buchung, nach der letzten die Liste (#80: nur eine Anfrage). */
async function stimmtSo() {
  const b = pruefListe[pruefI];
  if (!b || pruefLaeuft || $('#stimmt').disabled) return;
  pruefLaeuft = true;
  hinweisSetzen();
  $('#pruefMeldung').hidden = true;
  const name = $('#wahlLieferant').selectedOptions[0].textContent;
  const [status, fehler, antwort] = await postSenden('/api/buchungen/' + b.sha256 + '/entscheiden', stimmtWerte(b));
  pruefLaeuft = false;
  if (status === 401) return anmeldungZeigen();
  if (fehler === 'lieferant' && pruefListe[pruefI] === b) return lieferantVorhanden(antwort.lieferant);
  if (status === 409 && fehler === 'kein-beleg') { await aufgabenLaden(); return kurzMelden(T['pruefen.nicht.schon']); }
  if (status !== 200) { hinweisSetzen(); $('#pruefMeldung').textContent = T['pruefen.fehler']; $('#pruefMeldung').hidden = false; return; }
  pruefListe.splice(pruefListe.indexOf(b), 1);
  if (antwort.lieferant) lieferantAufnehmen(antwort.lieferant);
  const gemerkt = antwort.lieferant ? T['pruefen.neu.angelegt'].replace('{lieferant}', () => antwort.lieferant.name).replace('{nummer}', antwort.lieferant.nummer) : antwort.regel ? T['pruefen.gemerkt'].replace('{lieferant}', () => name) : null;
  if ($('#pruefen').hidden) return zahlSetzen(offenGesamt());
  if (!pruefListe.length) { await aufgabenLaden(); return kurzMelden(gemerkt, T['pruefen.fertig']); }
  pruefI = Math.min(pruefI, pruefListe.length - 1);
  buchungZeigen();
  if (gemerkt) kurzMelden(gemerkt);
}
/** #377: die Auswahl der Gründe ein- oder ausblenden; der Fokus geht auf die erste Wahl bzw. zurück auf den Knopf. */
function nichtWahlZeigen(zeigen) {
  const b = pruefListe[pruefI];
  $('#nichtFalsch').hidden = $('#nichtFalschHinweis').hidden = !!b?.eigenbeleg; // Eigenbeleg: nur der erste Grund (ADR-0041)
  $('#nichtWahl').hidden = !zeigen;
  $('#stimmtNicht').setAttribute('aria-expanded', String(zeigen));
}
/** Bestätigungszeile mit Rückgängig; verschwindet nach 8 Sekunden, Rückgängig wirkt bis dahin. */
function leisteStimmtNicht(b, grund, mitZahlung) {
  clearTimeout(leisteUhr);
  zuletzt = { buchung: b };
  const schluessel = 'pruefen.nicht.' + (grund === 'kein-beleg' ? 'kein' : 'falsch') + (mitZahlung ? '.zahlung' : '.fertig');
  $('#leisteText').textContent = T[schluessel].replace('{datei}', () => b.dateiname);
  $('#leisteMeldung').hidden = true;
  $('#rueckgaengig').hidden = false;
  $('#leiste').hidden = false;
  leisteUhr = setTimeout(() => { $('#leiste').hidden = true; }, 8000);
}
async function stimmtNicht(grund) {
  const b = pruefListe[pruefI];
  if (!b || pruefLaeuft) return;
  pruefLaeuft = true;
  $('#stimmt').disabled = true;
  $('#pruefMeldung').hidden = true;
  const [status, fehler, antwort] = await postSenden('/api/buchungen/' + b.sha256 + '/stimmt-nicht', { grund });
  pruefLaeuft = false;
  if (status === 401) return anmeldungZeigen();
  hinweisSetzen();
  const meldung = schluessel => { $('#pruefMeldung').textContent = T[schluessel]; $('#pruefMeldung').hidden = false; };
  if (status === 409 && fehler === 'nichts') {
    if (grund === 'falsche-zahlung') return meldung('pruefen.nicht.nichts.falsch');
    await aufgabenLaden(); // schon markiert: die Liste ist veraltet
    return kurzMelden(T['pruefen.nicht.schon']);
  }
  if (status !== 200) return meldung(status === 409 ? 'anhang.fehler.lauf' : 'pruefen.fehler');
  nichtWahlZeigen(false);
  if (grund === 'falsche-zahlung') return leisteStimmtNicht(b, grund, antwort.zahlungen.length > 0); // der Beleg bleibt prüfbar
  pruefListe.splice(pruefListe.indexOf(b), 1);
  if ($('#pruefen').hidden) zahlSetzen(offenGesamt());
  else if (!pruefListe.length) await aufgabenLaden();
  else { pruefI = Math.min(pruefI, pruefListe.length - 1); buchungZeigen(); }
  leisteStimmtNicht(b, grund, antwort.zahlungen.length > 0);
}
async function buchungZurueck(b, nr) {
  const [status] = await (b.wieder ? postSenden('/api/buchungen/' + b.wieder + '/ersetzen-zurueck', { zahlung: b.finom_id, wieder: true }) // #492
    : postSenden('/api/buchungen/' + b.sha256 + '/stimmt-nicht/zurueck'));
  if (status === 401) return anmeldungZeigen();
  if (nr !== ladung) return;
  if (status !== 200) return rueckgaengigMeldung(status === 409 ? 'pruefen.nicht.zurueck.fehler' : 'fehler.verbindung', status === 0);
  $('#leiste').hidden = true;
  if (aufUebergabe()) uebergabeLaden(gezeigt?.quartal);
  else aufgabenLaden(b.finom_id ?? b.sha256);
}
$('#stimmtNicht').addEventListener('click', () => { nichtWahlZeigen($('#nichtWahl').hidden); if (!$('#nichtWahl').hidden) $('#nichtKein').focus(); });
$('#nichtAbbrechen').addEventListener('click', () => { nichtWahlZeigen(false); $('#stimmtNicht').focus(); });
$('#nichtKein').addEventListener('click', () => stimmtNicht('kein-beleg'));
$('#nichtFalsch').addEventListener('click', () => stimmtNicht('falsche-zahlung'));
$('#stimmt').addEventListener('click', stimmtSo);
for (const id of ['#wahlLieferant', '#wahlKonto', '#wahlSteuer']) $(id).addEventListener('change', () => { gespraechMarken(); hinweisSetzen(); });

// ---- Gespräch mit Claude (#460, Dienst #459, ADR-0048): Fragen zur Buchung, Claudes Vorschlag in den Feldern, Buchen auf ein Ja. ----
let gespraechVerlauf = [], gespraechFuer = null, gespraechVorschlag = null;
// #486: je Beleg (sha256) die laufende Anfrage (Verlauf mit der Frage) und ein Fehler, der beim Wegblättern eintraf.
const gespraechOffen = new Map(), gespraechGescheitert = new Map();
const gespraechLaeuft = () => gespraechOffen.has(pruefListe[pruefI]?.sha256);
const GESPRAECH_FEHLER = ['zeitgrenze', 'nicht-erreichbar', 'kein-vorschlag', 'einwand', 'mehrere', 'geaendert'];
let gespraechSperreGezeigt = null; // #485: Grund an der gezeigten Karte
const GESPRAECH_FELDER = [['#wahlLieferant', v => String(v.lieferant.nummer)], ['#wahlKonto', v => String(v.konto.nummer)],
  ['#wahlSteuer', v => 'k' + v.steuer.schluessel]];
/** Der Vorschlag, den der Knopf an der Karte bucht: die letzte Antwort von Claude (Fehler zählen nicht), wenn sie einen trägt. */
function gespraechAktiv(verlauf) {
  const e = verlauf.filter(x => x.rolle !== 'fehler').at(-1);
  return e?.rolle === 'claude' ? e.vorschlag : null;
}
/** #479: ohne Steuer-Auswahl (Teile) gelten nur Lieferant und Konto als Felder. */
const gespraechFelder = v => (v?.teile ? GESPRAECH_FELDER.slice(0, 2) : GESPRAECH_FELDER);
/** Felder, deren Wert noch Claudes Vorschlag ist, bleiben markiert; eine eigene Wahl nimmt die Markierung. */
function gespraechMarken() {
  for (const [id, wert] of GESPRAECH_FELDER) {
    const im = !!gespraechVorschlag && gespraechFelder(gespraechVorschlag).some(([x]) => x === id);
    $(id).classList.toggle('von-claude', im && $(id).value === wert(gespraechVorschlag));
  }
}
/** #479: Ansicht zur Form des Vorschlags: Teile öffnen die Steuer-Aufteilung (#480) auch bei einem erkannten Satz. Zurück
 * auf einen Satz nur, wenn die Teile von Claude stammen; eine Aufteilung von Hand hebt kein Vorschlag auf (#483). */
function gespraechAnsicht(b, v) {
  if (v.teile && b.betrag > 0) {
    if (!mehrere(b)) { steuerMehrere(b); b.teileVonClaude = true; }
    b.teile = v.teile;
  } else if (!v.teile && mehrere(b) && b.steuerVorher !== undefined && b.teileVonClaude) {
    b.steuer = b.steuerVorher;
    b.teile = null;
    b.teileVonClaude = false;
  } else return;
  hwLeeren(); // wie beim Wechsel von Hand (#482)
  kontenAufbauen(b, false);
  teileAufbauen(b);
}
/** Den aktiven Vorschlag oben in die Felder setzen; #479 bei mehreren Steuersätzen die Teile in die Aufteilung. #483: Stand er
 *  vor dem Blättern schon in den Feldern, bleiben die Eingaben von danach. */
function gespraechUebernehmen(b, angefasst = false) {
  const v = gespraechAktiv(gespraechVerlauf), stelle = gespraechVerlauf.findIndex(e => v && e.vorschlag === v); // der Verlauf wächst nur
  // #485: Eine ausgefüllte Konto-Aufteilung bleibt; ebenso ein eigener Hinweis, den die Steuer-Aufteilung verwerfen würde.
  const vonHand = !!konten?.some(z => z.wahl.value || z.betrag.value.trim()) || (!!v?.teile && !mehrere(b) && !!hwText());
  const behalten = angefasst || vonHand || (!!b.eingaben && mehrere(b) && b.uebernommen === stelle);
  b.uebernommen = stelle;
  if (v && !behalten) gespraechAnsicht(b, v);
  gespraechVorschlag = v && !vonHand && !!v.teile === mehrere(b) ? v : null;
  if (gespraechVorschlag && !behalten) for (const [id, wert] of gespraechFelder(gespraechVorschlag)) $(id).value = wert(gespraechVorschlag);
  if (gespraechVorschlag) $('#lieferantNeuZeile').hidden = !neuGewaehlt();
  gespraechMarken();
  hinweisSetzen();
}
/** #483: In der Steuer-Aufteilung bucht das Gespräch nur Vorschläge mit mindestens zwei Teilen; der Dienst prüft dasselbe. */
const gespraechGesperrt = v => mehrere(pruefListe[pruefI]) && !(v.teile?.length > 1);
/** #485: Die Karte bucht nur, wenn sie genau das bucht, was der Knopf #stimmt bucht; sonst der Grund. Der Dienst prüft dasselbe. */
function gespraechSperre(b, v) {
  if (gespraechGesperrt(v)) return 'mehrere';
  const w = stimmtWerte(b), soll = v.teile ?? [], ist = w.teile ?? [];
  const gleich = !w.hinweis && w.lieferant === v.lieferant.nummer && w.konto === v.konto.nummer && w.steuer === (v.teile ? 'mehrere' : v.steuer.schluessel)
    && ist.length === soll.length && soll.every(t => ist.some(z => z.schluessel === t.schluessel && z.betrag === t.betrag && z.steuer === t.steuer));
  return gleich ? null : 'geaendert';
}
/** #485: Nach jeder Eingabe; zeichnet nur, wenn die Karte ihren Knopf verliert oder zurückbekommt. */
function gespraechPruefen(b) {
  const v = gespraechFuer === b.sha256 && gespraechAktiv(gespraechVerlauf);
  if (v && gespraechSperre(b, v) !== gespraechSperreGezeigt) gespraechZeigen();
}
function gespraechKarte(v, aktiv) {
  const li = el('li', 'karte');
  const steuer = v.teile ? v.teile.map(t => T['gespraech.teil'].replace('{steuer}', () => t.text)
    .replace('{betrag}', () => belegGeld({ betrag: t.betrag, waehrung: v.waehrung }))) : [v.steuer.text];
  li.append(el('span', 'wer', T['gespraech.vorschlag']),
    ...[['lieferant', v.lieferant.name], ['konto', v.konto.name], ...steuer.map(w => ['steuer', w])]
      .map(([k, w]) => el('p', null, T['gespraech.' + k].replace('{wert}', () => w))));
  if (aktiv) gespraechSperreGezeigt = gespraechSperre(pruefListe[pruefI], v);
  if (aktiv && gespraechSperreGezeigt) li.append(el('p', 'leise', T['gespraech.fehler.' + gespraechSperreGezeigt]));
  else if (aktiv) {
    const reihe = el('div', 'knoepfe'), knopf = el('button', 'btn primaer', T['gespraech.buchen']);
    knopf.type = 'button';
    knopf.disabled = gespraechLaeuft();
    knopf.addEventListener('click', () => gespraechSchicken({ buchen: true }));
    reihe.append(knopf);
    li.append(reihe);
  }
  return li;
}
/** Verlauf zeichnen: Texte nur als Text; Fehler als ein Satz, der sagt, was jetzt geht. */
function gespraechZeigen() {
  const aktiv = gespraechAktiv(gespraechVerlauf), zeilen = [];
  for (const e of gespraechVerlauf) {
    if (e.rolle === 'fehler') zeilen.push(el('li', 'leise', T['gespraech.fehler.' + (GESPRAECH_FEHLER.includes(e.text) ? e.text : 'sonst')]));
    else if (e.rolle === 'gebucht') zeilen.push(el('li', 'leise', e.text));
    else {
      const li = el('li', e.rolle === 'claude' ? 'claude' : null);
      li.append(el('span', 'wer', T[e.rolle === 'claude' ? 'gespraech.claude' : 'gespraech.du']), el('p', null, e.text));
      zeilen.push(li);
      if (e.rolle === 'claude' && e.vorschlag) zeilen.push(gespraechKarte(e.vorschlag, e.vorschlag === aktiv));
    }
  }
  if (gespraechLaeuft()) zeilen.push(el('li', 'wartet', T['gespraech.wartet']));
  $('#gespraech .hinweis-verlauf').replaceChildren(...zeilen);
  // #483: Solange eine Antwort aussteht, die noch buchen kann, öffnet sich keine Steuer-Aufteilung.
  $('#steuerTeilenLink').disabled = $('#kontenSteuerTeilen').disabled = gespraechLaeuft();
  felderSperren();
  gespraechKnopf();
}
function gespraechKnopf() { $('#gespraechFragen').disabled = gespraechLaeuft() || !$('#gespraechText').value.trim(); }
/** Beim Zeigen einer Buchung: eigenes Gespräch, der gespeicherte Verlauf kommt vom Dienst. */
async function gespraechLaden(b) {
  if (gespraechFuer !== b.sha256) $('#gespraechText').value = '';
  gespraechFuer = b.sha256;
  kastenAngefasst = false;
  gespraechVerlauf = gespraechOffen.get(b.sha256) ?? [];
  gespraechVorschlag = null;
  $('#gespraechMeldung').hidden = true;
  const fehler = gespraechGescheitert.get(b.sha256);
  if (fehler) {
    gespraechGescheitert.delete(b.sha256);
    if (fehler.text) $('#gespraechText').value = fehler.text;
    gespraechMelden(fehler.meldung);
  }
  gespraechMarken();
  gespraechZeigen();
  if (gespraechOffen.has(b.sha256)) return; // der Stand mit der Frage steht schon da
  let daten;
  try { daten = await holen('/api/buchungen/' + b.sha256 + '/claude?teile=1'); } catch (ex) {
    if (ex instanceof NichtAngemeldet) anmeldungZeigen();
    return;
  }
  if (pruefListe[pruefI] !== b || !daten || gespraechOffen.has(b.sha256)) return; // inzwischen weitergeblättert oder schon eine Frage unterwegs (#477: sonst überschreibt der späte Verlauf sie)
  gespraechVerlauf = daten.verlauf;
  if (gespraechAktiv(gespraechVerlauf)) gespraechUebernehmen(b, kastenAngefasst); // #485: Eingaben von vor dem Eintreffen bleiben
  gespraechZeigen(); // nach dem Übernehmen: die Karte richtet sich nach der Ansicht
}
/** #485: Hat der Betreiber seit dem Zeigen dieser Buchung etwas eingegeben? */
let kastenAngefasst = false;
for (const art of ['input', 'change', 'click']) $('#pruefKasten').addEventListener(art, e => {
  if (art !== 'click' || e.target.closest('.konten-link, .auf button, .auf-aufheben')) kastenAngefasst = true;
});
/** #485: Solange Claude antwortet, ändern sich die Felder dieses Belegs nicht: Der Dienst kennt nur den Stand beim Absenden. */
function felderSperren() {
  const an = gespraechLaeuft();
  for (const e of $('#pruefKasten').querySelectorAll(':scope > :is(.feldzeile, .konten-link, .auf, .auf-aufheben)')) e.inert = an;
}
function gespraechMelden(schluessel) { $('#gespraechMeldung').textContent = T[schluessel]; $('#gespraechMeldung').hidden = false; }
/** Eine Frage oder der Knopf an der Karte an den Dienst; gebucht geht es weiter wie nach der Entscheidung (stimmtSo).
 *  #486: Die Antwort gehört zum gefragten Beleg; wurde inzwischen weitergeblättert, bleibt die Ansicht unberührt. */
async function gespraechSchicken(koerper) {
  const b = pruefListe[pruefI];
  if (!b || gespraechLaeuft()) return;
  $('#gespraechMeldung').hidden = true;
  if (koerper.text) gespraechVerlauf = [...gespraechVerlauf, { rolle: 'betreiber', text: koerper.text, vorschlag: null }];
  if (koerper.text && $('#gespraechText').value.trim() === koerper.text) $('#gespraechText').value = ''; // #470: steht im Verlauf, also raus aus dem Feld
  gespraechOffen.set(b.sha256, gespraechVerlauf);
  gespraechZeigen();
  let status = 0, daten = {};
  try {
    const [a, d] = await anfrage('/api/buchungen/' + b.sha256 + '/claude', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...koerper, aufteilung: mehrere(b), ansicht: stimmtWerte(b) }) }, jsonOderLeer, GRENZE_LANG_MS + 30000);
    [status, daten] = [a.status, d];
  } catch { /* Netz oder Zeitgrenze: status 0 */ }
  gespraechOffen.delete(b.sha256);
  if (status === 401) return anmeldungZeigen();
  const hier = pruefListe[pruefI]?.sha256 === b.sha256;
  if (status === 409 && ['entschieden', 'kein-beleg'].includes(daten.fehler)) {
    if (!hier) return gespraechErledigt(b.sha256);
    await aufgabenLaden();
    return kurzMelden(T[daten.fehler === 'kein-beleg' ? 'pruefen.nicht.schon' : 'pruefen.fehler']);
  }
  if (status !== 200) return gespraechGescheitertZeigen(b.sha256, koerper.text, status, daten.fehler, hier);
  if (daten.gebucht) return gespraechErledigt(b.sha256, daten.verlauf.filter(e => e.rolle === 'gebucht').at(-1)?.text ?? null);
  if (!hier) return;
  gespraechVerlauf = daten.verlauf;
  gespraechUebernehmen(pruefListe[pruefI]);
  gespraechZeigen();
}
function gespraechGescheitertZeigen(sha, text, status, fehler, hier) {
  const meldung = status === 503 && fehler === 'aus' ? 'gespraech.aus' : status === 403 ? 'fehler.nur_lesen'
    : status === 409 && fehler === 'laeuft' ? 'gespraech.laeuft' : ['mehrere', 'geaendert'].includes(fehler) ? 'gespraech.fehler.' + fehler : status === 0 ? 'fehler.verbindung' : 'pruefen.fehler';
  if (!hier) return gespraechGescheitert.set(sha, { text, meldung });
  if (text) gespraechVerlauf = gespraechVerlauf.slice(0, -1);
  if (text && !$('#gespraechText').value) $('#gespraechText').value = text; // #470: gescheitert, Text zurück
  gespraechZeigen();
  gespraechMelden(meldung);
}
/** Gebucht (oder anderswo entschieden): der Beleg verlässt die Liste; an einem anderen Beleg bleiben Felder und Eingabe. */
async function gespraechErledigt(sha, gebucht = null) {
  const i = pruefListe.findIndex(x => x.sha256 === sha), hier = i === pruefI;
  if (i >= 0) pruefListe.splice(i, 1);
  if ($('#pruefen').hidden) return zahlSetzen(offenGesamt());
  if (!pruefListe.length) { await aufgabenLaden(); return kurzMelden(gebucht, T['pruefen.fertig']); }
  if (i >= 0 && i < pruefI) pruefI--;
  pruefI = Math.min(pruefI, pruefListe.length - 1);
  if (hier) buchungZeigen(); else standZeigen();
  if (gebucht) kurzMelden(gebucht);
}
function gespraechFragen() {
  const text = $('#gespraechText').value.trim();
  if (text && !gespraechLaeuft()) gespraechSchicken({ text });
}
$('#gespraechText').addEventListener('input', gespraechKnopf);
$('#gespraechText').addEventListener('keydown', e => {
  if (NATIV[e.key] && (e.metaKey || e.ctrlKey) && !e.isComposing) { e.preventDefault(); gespraechFragen(); } // mit Befehlstaste
});
$('#gespraechFragen').addEventListener('click', gespraechFragen);
$('#pruefVor').addEventListener('click', () => { if (pruefI > 0) { eingabenMerken(); pruefI--; buchungZeigen(); } });
$('#pruefNach').addEventListener('click', () => { if (pruefI < pruefListe.length - 1) { eingabenMerken(); pruefI++; buchungZeigen(); } });
$('#pruefZurueck').addEventListener('click', () => aufgabenLaden());
$('#zoomAus').addEventListener('click', () => zoomSetzen(zoomI - 1));
$('#zoomEin').addEventListener('click', () => zoomSetzen(zoomI + 1));
$('#zoomBreit').addEventListener('click', () => zoomSetzen(2));

// ---- Seite Übergabe (#109): je Quartal, was ins Paket käme und was noch offen ist; die Seite liest nur ----------
let uebergabe = null;
/** Eine Zeile eines Kastens: Beschriftung und Wert; mit `link` und Wert über 0 ein Verweis auf die Aufgabenliste. */
function kastenZeile(ziel, schluessel, wert, link = null) {
  const z = el('div', 'kz'), b = el('b', null, link && wert > 0 ? null : String(wert));
  if (link && wert > 0) {
    const a = el('a', null, T[link].replace('{n}', wert));
    a.href = '/';
    a.addEventListener('click', e => { e.preventDefault(); gehe('/'); });
    b.append(a);
  }
  z.append(el('span', null, T[schluessel]), b);
  $(ziel).append(z);
}
/** #491: Zeile mit Zahl, die die gemeinten Belege darunter auf- und zuklappt. */
let offeneArt = null; // 'mehrere' | 'andere' | null; bleibt beim Neuzeichnen stehen
function belegeKasten(q, art) {
  const wert = q.offen[art], schluessel = 'uebergabe.offen.' + art;
  if (!wert) return art === 'andere' ? null : kastenZeile('#offenZeilen', schluessel, wert);
  const z = el('div', 'kz'), b = el('b'), knopf = el('button', 'verweis', T['uebergabe.offen.zahlungen.link'].replace('{n}', wert));
  knopf.type = 'button';
  knopf.setAttribute('aria-expanded', String(offeneArt === art));
  knopf.addEventListener('click', () => {
    offeneArt = offeneArt === art ? null : art;
    quartalZeigen(q);
    $('#offenZeilen [aria-expanded="true"]')?.focus();
  });
  b.append(knopf);
  z.append(el('span', null, T[schluessel]), b);
  $('#offenZeilen').append(z);
  if (offeneArt !== art) return;
  const liste = el('ul', 'offen-belege');
  liste.append(...q.belege.filter(x => (x.grund === 'mehrere') === (art === 'mehrere')).map(x => offenerBeleg(x, q)));
  $('#offenZeilen').append(liste);
}
function offenerBeleg(b, q) {
  const li = el('li'), tun = el('div', 'knoepfe'), ansehen = el('a', 'verweis', T['uebergabe.beleg.ansehen']);
  const knopf = (klasse, schluessel, los) => {
    const k = el('button', klasse, T[schluessel]);
    k.type = 'button';
    k.addEventListener('click', () => los(k));
    tun.append(k);
  };
  Object.assign(ansehen, { href: '/api/belege/' + b.sha256 + '/datei', target: '_blank', rel: 'noopener' });
  if (b.finom_id) knopf('btn', 'uebergabe.beleg.zahlung', () => zurZahlung(b.finom_id)); // #492: dort lösen oder ersetzen
  if (b.pruefbar) knopf('btn', 'uebergabe.beleg.pruefen', () => belegPruefen(b.sha256));
  if (b.grund === 'ohne-euro' && q.offen.zahlungen) knopf('btn', 'uebergabe.beleg.zahlungen', () => gehe('/'));
  const grund = T['uebergabe.grund.' + b.grund]; // ohne Satz im Katalog kommt er wörtlich
  if (!b.finom_id && grund && b.grund !== 'folgt') knopf('verweis', 'pruefen.nicht.kein', k => ausUebergabeWeg(b, k));
  tun.append(ansehen);
  li.append(el('b', null, b.name), el('span', 'angabe', [vollDatum(b.datum), belegGeld(b)].filter(Boolean).join(' · ')),
    el('span', null, grund ?? b.grund), tun);
  return li;
}
function zurZahlung(finomId) {
  history.pushState(null, '', '/');
  aufgabenLaden(finomId);
}
/** #491: öffnet die Prüfansicht zu diesem Beleg; ist er inzwischen nicht mehr offen, bleibt die Aufgabenliste stehen. */
async function belegPruefen(sha) {
  history.pushState(null, '', '/');
  await aufgabenLaden();
  for (const liste of [buchungen, gebucht]) {
    const i = liste.findIndex(x => x.sha256 === sha);
    if (i >= 0) return pruefenOeffnen(i, liste);
  }
}
/** #491: als kein Beleg markieren (wie in der Prüfansicht, ADR-0041), mit Rückgängig. */
async function ausUebergabeWeg(b, knopf) {
  knopf.disabled = true;
  const [status, fehler, antwort] = await postSenden('/api/buchungen/' + b.sha256 + '/stimmt-nicht', { grund: 'kein-beleg' });
  if (status === 401) return anmeldungZeigen();
  if (status !== 200 && fehler !== 'nichts') {
    knopf.disabled = false;
    return kurzMelden(T[status === 409 ? 'anhang.fehler.lauf' : 'pruefen.fehler']);
  }
  await uebergabeLaden(gezeigt.quartal); // vor der Leiste: das Laden räumt sie weg
  if (status === 200) leisteStimmtNicht(b, 'kein-beleg', antwort.zahlungen.length > 0);
}
/** Zeigt die Zahlen des Quartals q aus der schon geladenen Antwort (Reiterwechsel ohne neue Anfrage). */
function quartalZeigen(q) {
  gezeigt = q;
  knopfSetzen();
  for (const r of $('#reiter').children) r.setAttribute('aria-selected', String(r.dataset.q === q.quartal));
  $('#kommtZeilen').replaceChildren();
  $('#offenZeilen').replaceChildren();
  const { kommt: k, offen: o } = q;
  kastenZeile('#kommtZeilen', 'uebergabe.kommt.buchungen', k.buchungen);
  kastenZeile('#kommtZeilen', 'uebergabe.kommt.geprueft', k.geprueft);
  kastenZeile('#kommtZeilen', 'uebergabe.kommt.zahlungen', k.zahlungen);
  kastenZeile('#kommtZeilen', 'uebergabe.kommt.summen', euro(k.ausgaben) + ' · ' + euro(k.einnahmen));
  kastenZeile('#offenZeilen', 'uebergabe.offen.pruefen', o.pruefen, 'uebergabe.offen.pruefen.link');
  kastenZeile('#offenZeilen', 'uebergabe.offen.zahlungen', o.zahlungen, 'uebergabe.offen.zahlungen.link');
  belegeKasten(q, 'mehrere');
  belegeKasten(q, 'andere');
  const d = q.datev;
  $('#kommtDatev').hidden = !d.anzahl;
  $('#kommtDatev').textContent = !d.anzahl ? '' : T['uebergabe.datev.' + (d.anzahl === 1 ? 'eins' : 'viele')]
    .replace('{n}', d.anzahl).replace('{ausgaben}', () => euro(d.ausgaben)).replace('{einnahmen}', () => euro(d.einnahmen));
}
function reiter(q) {
  const r = el('button', null, T['uebergabe.quartal'].replace('{n}', q.nr).replace('{jahr}', q.jahr));
  Object.assign(r, { type: 'button' });
  r.setAttribute('role', 'tab');
  r.dataset.q = q.quartal;
  r.addEventListener('click', () => quartalZeigen(q));
  return r;
}
function uebergabeZeigen(bleib) {
  $('#reiter').replaceChildren(...uebergabe.quartale.map(reiter));
  const finde = name => uebergabe.quartale.find(q => q.quartal === name);
  quartalZeigen(finde(bleib) ?? finde(uebergabe.gewaehlt) ?? uebergabe.quartale.at(-1));
  verlaufZeigen();
  $('#uebergabe').hidden = false;
}
async function uebergabeLaden(bleib = null) {
  const nr = ++ladung;
  try {
    const antwort = await holen('/api/uebergabe');
    if (nr !== ladung) return;
    [uebergabe, ansichtStand] = [antwort, antwort.stand];
    if (!stapelDa) holen('/api/aufgaben').then(a => { stapelDa = true; zahlSetzen(a.stapel.length + (a.zahlungen?.length ?? 0) + (a.buchungen?.length ?? 0)); }).catch(() => {});
    eintragLoeschen();
    ansicht(true, 'uebergabe.titel');
    uebergabeZeigen(bleib);
  } catch (fehler) {
    if (nr !== ladung) return;
    if (fehler instanceof NichtAngemeldet) return anmeldungZeigen();
    ladeFehler(fehler, 'uebergabe.titel');
  }
}

// ---- #110: Knopf fürs Paket und Download, bisherige Übergaben (der Download geht nie über den Vorrat) ---------
let gezeigt = null, erzeugen = false;
/** Knopf und Satz daneben für den gezeigten Reiter; `fehler` ersetzt den Satz. */
function knopfSetzen(fehler = null) {
  const leer = gezeigt.kommt.buchungen === 0 && gezeigt.kommt.zahlungen === 0;
  const grund = uebergabe.gesperrt ? 'uebergabe.gesperrt' : leer ? 'uebergabe.nichts' : null;
  $('#paketLos').disabled = erzeugen || !!grund;
  $('#paketText').textContent = T[erzeugen ? 'uebergabe.erzeugt' : 'uebergabe.knopf'];
  $('#paketHinweis').textContent = T[fehler ?? grund ?? 'uebergabe.hinweis'];
}
function downloadLink(nr) {
  const a = el('a');
  Object.assign(a, { href: `/api/uebergaben/${nr}/paket`, download: '' });
  return a;
}
async function paketErzeugen() {
  if (erzeugen || $('#paketLos').disabled) return;
  const q = gezeigt;
  erzeugen = true;
  knopfSetzen();
  let status = 0, antwort = {};
  try {
    const [r, daten] = await anfrage('/api/uebergaben', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ quartal: q.quartal }) },
      jsonOderLeer, GRENZE_LANG_MS);
    status = r.status;
    antwort = daten;
  } catch {}
  erzeugen = false;
  if (status === 401) return anmeldungZeigen();
  if (status === 201) {
    const a = downloadLink(antwort.nr);
    document.body.append(a);
    a.click();
    a.remove();
  }
  if (status === 201 || (status === 409 && ['nichts-neu', 'nummern'].includes(antwort.fehler))) return uebergabeLaden(q.quartal);
  knopfSetzen('uebergabe.fehler');
}
$('#paketLos').addEventListener('click', paketErzeugen);
/** Alle Übergaben, neueste zuerst, unabhängig vom Reiter; der Abschnitt nur, wenn es mindestens eine gibt. */
function verlaufZeigen() {
  const zeit = new Intl.DateTimeFormat('de-DE', { timeZone: 'Europe/Berlin', day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  $('#verlauf').hidden = !uebergabe.uebergaben.length;
  const kopf = el('tr'); // nur mit Übergaben: der Kopf der letzten Zahlenspalte gleicht sonst einer Zeile im Kasten
  for (const [s, k] of [['erzeugt'], ['quartal'], ['art'], ['buchungen', 'r'], ['zahlungen', 'r'], []]) kopf.append(el('th', k, s ? T['uebergabe.spalte.' + s] : null));
  $('#verlaufKopf').replaceChildren(...(uebergabe.uebergaben.length ? [kopf] : []));
  $('#verlaufZeilen').replaceChildren(...uebergabe.uebergaben.map(u => {
    const z = el('tr'), a = downloadLink(u.nr), link = el('td');
    a.append($('#paketLos svg').cloneNode(true), T['uebergabe.herunterladen']);
    link.append(a);
    const quartal = T['uebergabe.quartal'].replace('{n}', u.quartal_nr).replace('{jahr}', u.jahr);
    z.append(el('td', null, zeit.format(new Date(u.zeitpunkt))), el('td', null, quartal),
      el('td', null, T['uebergabe.art.' + u.art]), el('td', 'r', String(u.buchungen)), el('td', 'r', String(u.zahlungen)), link);
    return z;
  }));
}

// ---- Wahl der Ansicht: steht in der Adresse (#belege, #uebergabe, ohne Zusatz die Aufgaben) -------------------------
const aufBelegen = () => location.hash === '#belege';
const aufUebergabe = () => location.hash === '#uebergabe';
function seiteLaden() {
  if (aufBelegen() || aufUebergabe()) $('#aufSuche').value = ''; // #251: beim Verlassen der Aufgaben geleert
  return aufBelegen() ? belegeLaden() : aufUebergabe() ? uebergabeLaden() : aufgabenLaden();
}
function gehe(ziel) {
  if (location.pathname + location.hash !== ziel) history.pushState(null, '', ziel);
  seiteLaden();
}
for (const [id, ziel] of [['#navAufgaben', '/'], ['#navBelege', '/#belege'], ['#navUebergabe', '/#uebergabe']]) {
  $(id).addEventListener('click', e => { e.preventDefault(); gehe(ziel); });
}
addEventListener('popstate', seiteLaden);

// ---- #280 (PWA-05): frische Daten bei Rückkehr in die App -----------------------------------------------------------
// Bei `visibilitychange` (sichtbar), `focus` und `online` fragt die Seite still mit `?seit=<stand>`; nur bei neuem Stand
// zeichnet sie neu, Auswahl, Detail, Quartal und Suchtext bleiben. Wer gerade arbeitet, wird nicht gestört (dann bei der
// nächsten Rückkehr). Steht die Fehlerzeile, lädt #240 neu; deshalb hängt `frisch` vor dessen Ereignissen.
let ansichtStand = null;
const ungesendet = () => !$('#anhaenge').hidden && !!($('#zhinweisText').value.trim() || gewaehlterGrund()
  || $('#zahlungText').value.trim() || datei);
const stoeren = () => !$('#anmeldung').hidden || !$('#fehler').hidden || !$('#pruefen').hidden || holt > 0
  || document.activeElement?.matches('input, select, textarea') || anfrageLaeuft() || zuordnenLaeuft || quelleLaeuft
  || hinweisLaeuft || pruefLaeuft || erzeugen || ungesendet();
async function frisch() {
  if (document.visibilityState !== 'visible' || ansichtStand == null || stoeren()) return;
  const pfad = aufBelegen() ? '/api/belege' : aufUebergabe() ? '/api/uebergabe' : '/api/aufgaben', nr = ladung;
  let antwort;
  try { antwort = await holen(pfad + '?seit=' + encodeURIComponent(ansichtStand)); } catch { return; } // still: kein Fehlerbild
  if (!antwort || nr !== ladung || stoeren()) return; // 304, inzwischen neu geladen oder gewechselt, oder jetzt in Arbeit
  if (aufBelegen()) {
    const vorher = gewaehlt;
    [belege, ansichtStand] = [antwort.belege, antwort.stand];
    belegeZeigen();
    if (gewaehlt !== vorher) document.body.classList.remove('beleg-offen');
  } else if (aufUebergabe()) {
    [uebergabe, ansichtStand] = [antwort, antwort.stand];
    uebergabeZeigen(gezeigt?.quartal);
  } else {
    const vorher = offen;
    aufgabenSetzen(antwort);
    anhaengeZeigen();
    if (offen !== vorher) document.body.classList.remove('beleg-offen');
  }
}
addEventListener('online', frisch);
addEventListener('focus', frisch);
document.addEventListener('visibilitychange', frisch);

// ---- #240: Verbindung kommt von selbst zurück (Vorbild Kotoba outbox.js) -------------------------------------------
// Scheitert das Laden am Netz (kein Status: Abbruch, Zeitgrenze) oder ist BuHa gestört (#281), fragt die Seite nach 30 s
// noch einmal, solange sie sichtbar ist, und sofort bei `online` oder beim Zurückkehren in die App (unter iOS oft das
// einzige Zeichen). Ein bekanntes Fehlerwort (archiv, merkliste) wird nicht wiederholt; dafür bleibt der Knopf.
const WIEDER_MS = 30e3;
let netzFehlt = false, wiederUhr = 0;
/** #281: Satz der Fehlerzeile: kein Status heißt kein Netz, ein bekanntes Fehlerwort seinen Satz, sonst BuHa gestört. */
const bekannt = fehler => fehler.status === 503 ? FEHLER_503[fehler.fehler] : undefined;
const ladeSatz = fehler => fehler.status === undefined ? 'fehler.netz' : bekannt(fehler) ?? 'fehler.dienst';
/** Fehlerzeile der drei Loader (Aufgaben, Belege, Übergabe); sie verschwindet erst mit einer Antwort des Dienstes. */
function ladeFehler(fehler, titel) {
  ansicht(true, titel);
  $('#fehlerText').textContent = T[ladeSatz(fehler)];
  $('#fehler').hidden = false;
  wiederPlanen(fehler);
}
function wiederPlanen(fehler) {
  clearTimeout(wiederUhr);
  netzFehlt = bekannt(fehler) === undefined;
  if (netzFehlt) wiederUhr = setTimeout(wiederLaden, WIEDER_MS);
}
function wiederLaden() {
  if (!netzFehlt || document.visibilityState !== 'visible') return;
  netzFehlt = false;
  clearTimeout(wiederUhr);
  if (!$('#fehler').hidden) seiteLaden(); // die Fehlerzeile steht noch: sonst ist schon wieder etwas geladen
}
addEventListener('online', wiederLaden);
document.addEventListener('visibilitychange', wiederLaden);
$('#suche').addEventListener('input', listeZeigen);
$('#aufSuche').addEventListener('input', () => anhaengeZeigen(true));
$('#zurueck').addEventListener('click', () => document.body.classList.remove('beleg-offen'));

// ---- Neue Version ------------------------------------------------------------------------------
// Eine neue Fassung wartet im Helfer (sw.js), bis man auf #neuLaden tippt; ohne Tipp lädt die Seite nie neu.
let helfer = null, gewollt = false;
// WebKit nennt nach der ersten Installation kurz den schon aktiven Helfer als wartenden (#61); der zählt nicht.
// #241 (PWA-04): Solange ein sichtbares Eingabefeld ungespeicherten Text hält, kommt kein Hinweis und kein Neuladen;
// Suchfelder zählen nicht (ein Filter, kein Text zum Sichern).
const eingabeOffen = () => [...document.querySelectorAll('input, textarea')].some(f =>
  !['search', 'checkbox', 'radio', 'file', 'hidden', 'button', 'submit'].includes(f.type) && f.value.trim() && f.offsetParent);
eingabePruefenMit(eingabeOffen);
texteMit(k => T[k]);
// #316 (BED-02): Die aus dem Menü gerufene Installieren-Karte steht allein; die Versionskarte behält ihren Zustand.
vorrangMit(zurueck => { $('#neu').style.display = zurueck ? 'none' : ''; });
// #326: bereit() kennt die wartende Fassung auch bei offenem Text (Konto-Menü); wartet() hält sie dann zurück (Karte, Neuladen).
const bereit = () => {
  const w = helfer?.waiting, betreut = navigator.serviceWorker?.controller;
  return w && betreut && w !== betreut && w.state === 'installed' ? w : null;
};
const wartet = () => (eingabeOffen() ? null : bereit());
// #236: Versionswort. Der wartende Helfer kennt das Wort der neuen Fassung, der steuernde das der laufenden.
/** Antwort eines Helfers auf {typ} ('wort' oder 'kennung'); null, wenn er fehlt oder nicht binnen 1,5 s antwortet. */
function helferFrage(w, typ) {
  if (!w) return Promise.resolve(null);
  return new Promise(fertig => {
    const k = new MessageChannel();
    k.port1.onmessage = m => fertig(typeof m.data === 'string' && m.data ? m.data : null);
    setTimeout(() => fertig(null), 1500);
    try { w.postMessage({ typ }, [k.port2]); } catch { fertig(null); }
  });
}
/** Wort der laufenden Fassung: vom steuernden Helfer, sonst über /api/version; ohne Wort null. */
async function laufendesWort() {
  const wort = await helferFrage(navigator.serviceWorker?.controller, 'wort');
  if (wort) return wort;
  try {
    return (await holen('/api/version')).wort || null;
  } catch { return null; }
}
/** Kopf des Konto-Menüs (#266); ohne Wort entfällt er. */
async function versionZeigen() {
  const wort = await laufendesWort();
  $('#versionWort').textContent = wort ?? '';
  $('#kontoKopf').hidden = !wort;
}
// #238: Änderungsnotizen. Der Katalog hält je Auslieferung notiz.<n>.satz und notiz.<n>.punkt.<k>; der Merker je Gerät
// die höchste Notiz, die dieses Gerät gezeigt bekam. Die Karte #neu zeigt entweder die wartende Fassung oder, nach dem
// Start, was die eigene Fassung seit dem Merker bringt.
const GESEHEN = 'buha-notiz-gesehen', NEU_SPAETER = $('#neuSpaeter'), NEU_LADEN = $('#neuLaden');
let merkerHier = null, karteArt = null, karteFuer = null, wartendeHoechste = null; // karteArt: 'neu' oder 'aktualisiert'
// Merker und „Aktualisiert“ erst, wenn die App angemeldet erscheint; neues Gerät nach dem Zustand beim Laden.
const ohneHelferBeimLaden = !navigator.serviceWorker?.controller;
let angemeldet = false, helferFertig = false; // helferFertig: register() aufgelöst oder gescheitert
/** Notizen mit Nummer > von und ≤ bis als [{nummer, satz, punkte}], neueste zuerst (mit von = 0 alle, #266). */
function notizenSeit(texte, von, bis) {
  const liste = [];
  for (let n = 1; texte[`notiz.${n}.satz`]; n++) {
    const punkte = [];
    for (let k = 1; texte[`notiz.${n}.punkt.${k}`]; k++) punkte.push(texte[`notiz.${n}.punkt.${k}`]);
    if (n > von && n <= bis) liste.unshift({ nummer: n, satz: texte[`notiz.${n}.satz`], punkte });
  }
  return liste;
}
globalThis.notizenSeit = notizenSeit;
const hoechsteNotiz = texte => notizenSeit(texte, 0, Infinity)[0]?.nummer ?? 0;
function merkerRoh() {
  try { return localStorage.getItem(GESEHEN) ?? merkerHier; } catch { return merkerHier; }
}
/** Der Merker; fehlt er (oder ist keine Zahl), gilt die eigene höchste Notiz − 1, ist er größer, die eigene. */
function merker() {
  const eigene = hoechsteNotiz(T), roh = merkerRoh();
  return Math.min(/^\d+$/.test(roh ?? '') ? Number(roh) : eigene - 1, eigene);
}
function merkerSetzen(n) {
  merkerHier = String(n);
  try { localStorage.setItem(GESEHEN, merkerHier); } catch {}
}
/** Neues Gerät (kein Merker und noch kein steuernder Helfer): ab der eigenen höchsten Notiz, ohne Karte. */
function merkerStarten() {
  if (angemeldet && !/^\d+$/.test(merkerRoh() ?? '') && ohneHelferBeimLaden) merkerSetzen(hoechsteNotiz(T));
}
/** Aus ansicht(): beim Wechsel zur angemeldeten App Merker setzen und nachholen, was beim Start wartete. */
function anmeldungGesehen(liste) {
  if (!liste) {
    angemeldet = false;
    if (karteArt === 'aktualisiert') { $('#neu').hidden = true; karteArt = null; } // der Merker bleibt
    return;
  }
  if (angemeldet) return;
  angemeldet = true;
  merkerStarten();
  if (helferFertig || ohneHelferBeimLaden) neueVersionZeigen();
}
function liste(zeilen, klasse) {
  const ul = el('ul', klasse);
  ul.append(...zeilen.map(z => (typeof z === 'string' ? el('li', null, z) : z)));
  return ul;
}
/** Neuerungen in die Karte: eine → ihr Satz, mehrere → Anzahl und bis zu vier Sätze, keine → Standardsatz. Den Knopf
 *  für die Einzelheiten gibt es nur, wenn es welche gibt (Punkte oder mehr als vier Notizen). */
function neuerungenSetzen(notizen, knoepfe) {
  const [erste] = notizen, viele = notizen.length > 1;
  const kopf = el('p', 'notiz', viele ? T['notiz.mehrere'].replace('{n}', notizen.length) : erste ? erste.satz : T['notiz.standard']);
  const kurz = el('div'), einzeln = el('div');
  if (viele) {
    kurz.append(liste(notizen.slice(0, 4).map(n => n.satz)));
    if (notizen.length > 4) kurz.append(el('p', 'notiz', T['notiz.weitere'].replace('{n}', notizen.length - 4)));
    einzeln.append(liste(notizen.map(n => {
      const li = el('li', null, n.satz);
      if (n.punkte.length) li.append(liste(n.punkte, 'punkte'));
      return li;
    })));
  } else if (erste?.punkte.length) einzeln.append(liste(erste.punkte, 'punkte'));
  einzeln.hidden = true;
  $('#neuNotizen').replaceChildren(kopf, kurz, einzeln);
  const mehr = notizen.length > 4 || notizen.some(n => n.punkte.length);
  $('#neuZeile').replaceChildren(...(mehr ? [mehrKnopf(kurz, einzeln)] : []), ...knoepfe);
}
function mehrKnopf(kurz, einzeln) {
  const k = el('button', 'mehr', T['notiz.mehr']);
  Object.assign(k, { type: 'button', id: 'neuMehr' });
  k.setAttribute('aria-expanded', 'false');
  k.onclick = () => {
    const offen = einzeln.hidden;
    einzeln.hidden = !offen;
    kurz.hidden = offen;
    k.textContent = T[offen ? 'notiz.weniger' : 'notiz.mehr'];
    k.setAttribute('aria-expanded', String(offen));
  };
  return k;
}
/** Textkatalog der wartenden Fassung aus ihrem Vorrat; nie über fetch, den beantwortet noch der laufende Helfer. */
async function wartendeTexte(w) {
  const kennung = await helferFrage(w, 'kennung');
  try {
    if (!kennung || !(await caches.has('buha-' + kennung))) return null;
    const antwort = await (await caches.open('buha-' + kennung)).match('/api/texte/de');
    return antwort ? await antwort.json() : null;
  } catch { return null; }
}
/** Karte nach dem Start: Die eigene Fassung bringt Notizen über dem Merker; sie erscheinen einmal. */
async function aktualisiertZeigen() {
  if (!angemeldet) return;
  const eigene = hoechsteNotiz(T), von = merker();
  if (karteArt || eigene <= von) return;
  merkerSetzen(eigene); // erneutes Laden wiederholt sie nicht
  karteArt = 'aktualisiert';
  const ok = el('button', 'btn', T['notiz.ok']);
  ok.type = 'button';
  ok.onclick = () => { $('#neu').hidden = true; karteArt = null; neueVersionZeigen(); }; // #318: eine wartende Fassung rückt nach
  $('#neuTitel').textContent = T['notiz.aktualisiert'];
  $('#neuSatz').hidden = true;
  neuerungenSetzen(notizenSeit(T, von, eigene), [ok]);
  $('#neu').hidden = false;
  const wort = await laufendesWort();
  if (karteArt !== 'aktualisiert' || !wort) return;
  $('#neuSatz').textContent = T['notiz.jetzt'].replace('{wort}', wort);
  $('#neuSatz').hidden = false;
}
const versionskarteZeigen = () => {
  const w = wartet();
  if (!w) {
    if (karteArt === 'neu') { $('#neu').hidden = true; karteArt = null; }
    return aktualisiertZeigen();
  }
  if (karteArt === 'aktualisiert' && !$('#neu').hidden) return; // #318: „Aktualisiert“ bleibt bis „OK“, erst dann rückt die Versionskarte nach
  if (karteArt === 'neu' && karteFuer === w) { $('#neu').hidden = false; return; } // schon gebaut: Klicks bauen nichts neu
  if (karteArt !== 'neu') {
    karteArt = 'neu';
    $('#neuTitel').textContent = T['neu.titel'];
    $('#neuSatz').hidden = false;
    $('#neuNotizen').replaceChildren();
    $('#neuZeile').replaceChildren(NEU_SPAETER, NEU_LADEN);
  }
  karteFuer = w;
  $('#neu').hidden = false;
  Promise.all([helferFrage(w, 'wort'), wartendeTexte(w)]).then(([wort, texte]) => {
    if (!T['neu.satz'] || karteArt !== 'neu') return;
    $('#neuSatz').textContent = wort ? T['version.satz'].replace('{wort}', wort) : T['neu.satz'];
    wartendeHoechste = texte ? hoechsteNotiz(texte) : null;
    neuerungenSetzen(texte ? notizenSeit(texte, merker(), wartendeHoechste) : [], [NEU_SPAETER, NEU_LADEN]);
  });
};
const neueVersionZeigen = () => {
  versionskarteZeigen();
  installierenPruefen(); // #285: Die Versionskarte hat Vorrang, auch als „Aktualisiert“
};
function uebernehmen() {
  gewollt = true;
  if (wartendeHoechste !== null) merkerSetzen(wartendeHoechste); // was gerade zu lesen war, erscheint nicht noch einmal
  const w = wartet();
  if (!w) return location.reload();
  w.postMessage({ typ: 'uebernehmen' });
  setTimeout(() => location.reload(), 4000); // falls der Wechsel ausbleibt, lädt die Seite trotzdem neu
}
// #237: Nachsehen (version.pruefen) und Übernehmen (neu.laden) in #kontoMenue (Kopie von Paula #25). Eine wartende Fassung
// bleibt dort erreichbar, auch nach #neuSpaeter. Ohne angemeldeten Helfer bleibt der Block verborgen.
let pruefung = '', versionMeldung = ''; // pruefung: solange eine Prüfung läuft, der Schlüssel ihrer Meldung
const worteWartend = new WeakMap(); // wartender Helfer -> sein Wort (null ohne)
/** F3: Statuszeile und Menüpunkt aus dem Zustand; `meldung` gilt bis zum Schließen des Menüs. Nur Texte, Klasse und
 *  aria-disabled wechseln, damit Fokus und Menüpunkt stehen bleiben. */
async function versionBlock(meldung) {
  if (meldung !== undefined) versionMeldung = meldung;
  $('#versionBlock').hidden = !helfer;
  if (!helfer) return;
  const w = pruefung ? null : bereit();
  if (w && !worteWartend.has(w)) worteWartend.set(w, await helferFrage(w, 'wort'));
  const s = $('#versionStatus'), k = $('#versionKnopf'), da = pruefung ? null : bereit(), wort = da && worteWartend.get(da);
  const offen = !!da && eingabeOffen(); // #326: Text offen: Fassung nennen, Menüpunkt sperren (PWA-04)
  s.textContent = pruefung ? T[pruefung] : !da ? versionMeldung : offen ? T['version.erst_speichern']
    : wort ? T['version.da'].replace('{wort}', wort) : T['neu.titel'];
  $('#versionAnsage').textContent = s.textContent; // K3: die Ansage steht außerhalb des Menüs (axe aria-required-children)
  k.textContent = T[da ? 'neu.laden' : 'version.pruefen'];
  k.classList.toggle('wartet', !!da);
  // gesperrt während der Prüfung und nach dem Tipp auf neu.laden bis zum Neuladen, auch nach erneutem Öffnen
  if (pruefung || gewollt || offen) k.setAttribute('aria-disabled', 'true'); else k.removeAttribute('aria-disabled');
}
async function versionPruefen() {
  const zeigen = schluessel => { pruefung = schluessel; versionBlock(); };
  zeigen('version.pruefe');
  const ergebnis = await helferPruefen(() => zeigen('version.laedt'));
  pruefung = '';
  versionBlock(ergebnis && T[ergebnis]);
}
/** F2: Sieht nach einer neuen Fassung (Kopie von Paulas `helferPruefen`); liefert den Schlüssel der Meldung oder '', wenn eine wartet. */
async function helferPruefen(laedt) {
  if (!navigator.onLine) return 'version.offline';
  let gestoert = false;
  const nachsehen = () => helfer.update().then(() => { gestoert = false; }, () => { gestoert = true; });
  await nachsehen();
  // Läuft schon eine Prüfung des Browsers, legt er den Tipp mit ihr zusammen; sie kann sw.js vor dem neuen Stand
  // gelesen haben. Darum genau eine zweite Prüfung, die sw.js nach dem Tipp liest (Frieda #705).
  if (!helfer.installing && !helfer.waiting) await nachsehen();
  const w = helfer.installing;
  if (w) {
    laedt();
    await new Promise(fertig => {
      const zeit = setTimeout(fertig, 90e3);
      w.addEventListener('statechange', () => { if (w.state !== 'installing') { clearTimeout(zeit); fertig(); } });
    });
  }
  if (bereit()) return '';
  // Lädt der Helfer nach der Wartezeit noch oder ist sein Laden gescheitert, gibt es Neueres, nur nicht jetzt.
  return gestoert || w?.state === 'installing' || w?.state === 'redundant' ? 'version.fehler' : 'version.aktuell';
}
$('#versionKnopf').addEventListener('click', () => {
  if ($('#versionKnopf').getAttribute('aria-disabled') === 'true') return; // gesperrt: tut nichts
  if (wartet()) { uebernehmen(); versionBlock(); } else versionPruefen();
});
function helferStarten() {
  merkerStarten();
  if (ohneHelferBeimLaden) aktualisiertZeigen(); // ohne steuernden Helfer wartet keine Fassung
  if (!navigator.serviceWorker) return;
  let neuGeladen = false;
  // Neu laden nur nach dem Tipp, nicht beim ersten Besuch (da übernimmt der Helfer nur die Seite).
  navigator.serviceWorker.addEventListener('controllerchange', () => { if (gewollt && !neuGeladen) { neuGeladen = true; location.reload(); } });
  navigator.serviceWorker.register('/sw.js').then(reg => {
    helfer = reg;
    helferFertig = true;
    neueVersionZeigen();
    versionBlock(); // das Konto-Menü kann schon offen sein
    reg.addEventListener('updatefound', () => {
      const w = reg.installing;
      w?.addEventListener('statechange', () => { neueVersionZeigen(); if (w.state === 'installed') versionBlock(); });
    });
    // Als App vom Startbildschirm sieht iOS selten von selbst nach: beim Zurückkehren und jede halbe Stunde,
    // höchstens einmal je Minute.
    let zuletzt = Date.now();
    const nachsehen = () => {
      if (document.visibilityState !== 'visible' || !navigator.onLine || reg.waiting || Date.now() - zuletzt < 60e3) return;
      zuletzt = Date.now();
      reg.update().catch(() => {});
    };
    document.addEventListener('visibilitychange', nachsehen);
    addEventListener('pageshow', nachsehen);
    setInterval(nachsehen, 30 * 60e3);
  }).catch(() => { helferFertig = true; neueVersionZeigen(); });
}
$('#neuLaden').onclick = uebernehmen;
// Nach dem Speichern oder Leeren erscheint die Karte; beim Tippen geht sie wieder weg.
let spaeter = false; // das Ausblenden per Knopf gilt, bis man in die App zurückkehrt
/** BED-02: #neu geht vor; ist es per #neuSpaeter ausgeblendet, rückt der Hinweis zum Installieren nach (#285). */
const hinweiseZeigen = () => (spaeter ? installierenPruefen() : neueVersionZeigen());
for (const art of ['input', 'focusout', 'click']) document.addEventListener(art, () => hinweiseZeigen());
$('#neuSpaeter').onclick = () => { spaeter = true; karteFuer = null; $('#neu').hidden = true; hinweiseZeigen(); }; // die alte Fassung läuft weiter
// #neuSpaeter gilt bis zum nächsten Öffnen: Beim Zurückkehren in die App kommt die Karte wieder.
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') { spaeter = false; neueVersionZeigen(); } });

// ---- Tastatur (#57): Liste, Öffnen, Suche, Entscheiden, Übersicht; Buchstaben-Kürzel abschaltbar ---------------------
/** {x} im Wortlaut wird zum Tastenzeichen x, der Rest bleibt Text. */
function tastenSetzen(ziel, text) {
  ziel.replaceChildren(...text.split(/\{([^}]*)\}/).map((t, i) => (i % 2 ? el('kbd', null, t) : t)));
}
const KUERZEL = 'buha-kuerzel', BUCHSTABEN = 'jkowaz/';
let buchstabenAus = false;
try { buchstabenAus = localStorage.getItem(KUERZEL) === 'aus'; } catch {}
function buchstabenSetzen(aus) {
  buchstabenAus = aus;
  document.body.classList.toggle('ohne-buchstaben', aus);
  $('#ohneBuchstaben').checked = aus;
}
$('#ohneBuchstaben').addEventListener('change', e => {
  buchstabenSetzen(e.target.checked);
  try { if (buchstabenAus) localStorage.setItem(KUERZEL, 'aus'); else localStorage.removeItem(KUERZEL); } catch {}
});
let vorFokus = null;
function hilfeZeigen(von) {
  vorFokus = von instanceof Element ? von : document.activeElement; // WebKit fokussiert beim Klick keinen Knopf
  $('#hilfe').showModal();
  return true;
}
$('#hilfe').addEventListener('close', () => {
  vorFokus?.focus();
  if ($('#hilfe').contains(document.activeElement)) document.activeElement.blur(); // WebKit lässt den Fokus im geschlossenen Dialog; dann ginge Enter verloren (#88)
});
$('#tasten').addEventListener('click', () => hilfeZeigen($('#kontoKnopf'))); // #510: aus dem Menü: zurück auf „Konto“
$('#hilfeZu').addEventListener('click', () => $('#hilfe').close());

// ---- #284: Fenster „Claude“: Verbindungen sehen und trennen, Adresse zum Verbinden kopieren --------------------------
const fDatum = new Intl.DateTimeFormat('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric', ...BERLIN });
const claudeDatum = s => fDatum.format(new Date(s * 1000));
const knopf = (text, klasse, tun) => {
  const k = document.createElement('button');
  k.type = 'button'; k.className = klasse; k.textContent = text; k.addEventListener('click', tun);
  return k;
};
const satz = (tag, klasse, text) => Object.assign(document.createElement(tag), { className: klasse, textContent: text });
let claudeVon = null;
function claudeZeile(karte, v, fehler = false) {
  const zeile = document.createElement('div'), daten = document.createElement('div');
  zeile.className = 'czeile';
  daten.append(satz('b', '', T['claude.seit'].replace('{datum}', claudeDatum(v.seit))),
    satz('span', '', T['claude.zuletzt'].replace('{datum}', claudeDatum(v.zuletzt))));
  const trennen = knopf(T['claude.trennen'], 'btn quiet', () => claudeFrage(karte, v));
  zeile.append(daten, trennen);
  karte.replaceChildren(zeile);
  if (fehler) karte.append(satz('p', 'meldung', T['claude.fehler']));
  return trennen;
}
/** Rückfrage an Stelle der Zeile; Fokus auf „Abbrechen“, das die Karte wiederherstellt. */
function claudeFrage(karte, v) {
  const knoepfe = document.createElement('div');
  knoepfe.className = 'knoepfe';
  const abbrechen = knopf(T['claude.abbrechen'], 'btn quiet', () => claudeZeile(karte, v).focus());
  knoepfe.append(knopf(T['claude.trennen'], 'btn warn', () => claudeTrennen(karte, v)), abbrechen);
  karte.replaceChildren(satz('p', '', T['claude.frage'].replace('{datum}', claudeDatum(v.seit))), knoepfe);
  abbrechen.focus();
}
async function claudeTrennen(karte, v) {
  let ok = false;
  try { ok = (await anfrage(`/api/claude/${v.kennung}/trennen`, { method: 'POST' }))[0].ok; } catch {}
  if (!ok) return claudeZeile(karte, v, true).focus();
  await claudeLaden();
  if (!$('#claude').contains(document.activeElement)) $('#claudeZu').focus();
}
async function claudeLaden() {
  const liste = $('#claudeListe');
  try {
    const daten = await holen('/api/claude');
    $('#claudeAdresse').textContent = daten.adresse;
    liste.replaceChildren(...daten.verbindungen.map(v => {
      const karte = satz('div', 'ckarte', '');
      claudeZeile(karte, v);
      return karte;
    }));
    if (!daten.verbindungen.length) liste.replaceChildren(satz('p', '', T['claude.keine']));
  } catch {
    liste.replaceChildren(satz('p', 'meldung', T['claude.fehler']));
  }
}
function claudeZeigen(von) {
  claudeVon = von.closest('#konto') ? $('#kontoKnopf') : von; // aus dem Menü: zurück auf „Konto“ (#266)
  $('#claudeKopiert').textContent = '';
  $('#claudeListe').replaceChildren();
  $('#claude').showModal();
  claudeLaden();
}
document.addEventListener('click', e => {
  const von = e.target.closest?.('[data-oeffnet="claude"]');
  if (von) claudeZeigen(von);
});
$('#claude').addEventListener('close', () => {
  claudeVon?.focus();
  if ($('#claude').contains(document.activeElement)) document.activeElement.blur(); // wie #hilfe (#88)
});
$('#claudeZu').addEventListener('click', () => $('#claude').close());
$('#claudeKopieren').addEventListener('click', async () => {
  const status = $('#claudeKopiert');
  try {
    await navigator.clipboard.writeText($('#claudeAdresse').textContent);
    status.textContent = T['claude.kopiert'];
  } catch {
    status.textContent = T['claude.kopieren.fehler'];
  }
});

/** Rückfrage an Stelle der beiden Knöpfe: Archivieren per Taste nie ohne zweiten Schritt (ADR-0008). */
const frageOffen = () => !$('#frage').hidden;
function frageZeigen(an) {
  $('#frage').hidden = !an;
  $('#entscheiden').hidden = an;
  if (an) $('#frageJa').focus();
  return true;
}
function zeileFokus() {
  const z = document.querySelector('#belege:not([hidden]) .gewaehlt, #anhaenge:not([hidden]) .gewaehlt');
  z?.focus();
  return z;
}
$('#frageJa').addEventListener('click', () => { frageZeigen(false); hauptHandgriff(); });
$('#frageNein').addEventListener('click', () => { frageZeigen(false); zeileFokus(); });

function aktiveListe() {
  const anhang = !$('#anhaenge').hidden;
  if (!anhang && $('#belege').hidden) return null;
  return { anhang, zeilen: [...document.querySelectorAll(anhang ? '#tabAnhaenge:not([hidden]) #anhangZeilen .zeile, #tabZahlungen:not([hidden]) #zahlungZeilen .zeile' : '#belegZeilen .zeile')],
    detail: $(anhang ? '#anhang' : '#beleg'), oeffnen: $(anhang ? '#ansehen' : '#oeffnen') };
}
/** Wählt die Zeile schritt weiter (am Rand bleibt sie stehen), zeigt sie wie ein Klick und gibt ihr den Fokus. */
function waehlen(l, schritt) {
  if (!l?.zeilen.length) return false;
  if (anfrageLaeuft()) return true;
  const i = l.zeilen.findIndex(z => z.classList.contains('gewaehlt'));
  const z = l.zeilen[Math.max(0, Math.min(l.zeilen.length - 1, i + schritt))];
  if (!z.classList.contains('gewaehlt')) z.click();
  z.focus();
  z.scrollIntoView({ block: 'nearest' });
  return true;
}
/** Prüfansicht: eine Buchung weiter oder zurück (die Knöpfe sind am Rand gesperrt, ein Klick tut dann nichts). */
function blaettern(schritt) {
  if ($('#pruefen').hidden) return false;
  $(schritt > 0 ? '#pruefNach' : '#pruefVor').click();
  return true;
}
const oeffnen = l => !!l && !l.detail.hidden && (l.oeffnen.click(), true);
const anhangDa = l => !!l?.anhang && !$('#anhang').hidden;
const AKTIONEN = {
  ArrowDown: l => waehlen(l, 1), j: l => waehlen(l, 1) || blaettern(1), ArrowUp: l => waehlen(l, -1), k: l => waehlen(l, -1) || blaettern(-1),
  ArrowRight: () => blaettern(1), ArrowLeft: () => blaettern(-1),
  Home: l => waehlen(l, -1e6), End: l => waehlen(l, 1e6), Enter: oeffnen, o: oeffnen,
  '/': l => !!l && ($(l.anhang ? '#aufSuche' : '#suche').focus(), true),
  w: l => anhangDa(l) && ($('#weglassen').click(), true),
  a: l => anhangDa(l) && !$('#archivieren').disabled && frageZeigen(true),
  z: () => !$('#leiste').hidden && !$('#rueckgaengig').hidden && ($('#rueckgaengig').click(), true),
  '?': () => hilfeZeigen(),
};
const FRAGE = { Enter: () => $('#frageJa').click() || true, Escape: () => $('#frageNein').click() || true };
const NATIV = { Enter: true }; // Enter auf einem Knopf oder Verweis (außer der gewählten Zeile) bleibt dessen Klick

// ---- #266: Konto-Menü (WAI-ARIA Menu Button) und Fenster der Neuerungen (#neuListe) ---------------------------------
const KONTO = $('#kontoKnopf'), MENUE = $('#kontoMenue');
/** Bedienbare Menüpunkte, bei jedem Aufruf frisch: ohne verborgene (auch in verborgenem Vorfahren oder per CSS, #510) und gesperrte. */
const menuePunkte = () => [...MENUE.querySelectorAll('[role="menuitem"]')].filter(p => p.getClientRects().length && !p.disabled);
function menueAuf(letzter = false) {
  MENUE.hidden = false;
  KONTO.setAttribute('aria-expanded', 'true');
  versionZeigen();
  versionBlock(''); // eine Meldung gilt bis zum Schließen; beim Öffnen beginnt der Block in Ruhe
  const punkte = menuePunkte();
  punkte.at(letzter ? -1 : 0)?.focus();
}
function menueZu(zumKnopf = false) {
  const m = $('#kontoMenue');
  if (m.hidden) return;
  m.hidden = true;
  $('#kontoKnopf').setAttribute('aria-expanded', 'false');
  if (zumKnopf) $('#kontoKnopf').focus();
}
KONTO.addEventListener('click', () => (MENUE.hidden ? menueAuf() : menueZu()));
KONTO.addEventListener('keydown', e => {
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
  e.preventDefault();
  menueAuf(e.key === 'ArrowUp');
});
MENUE.addEventListener('keydown', e => {
  if (e.key === 'Tab') { e.stopPropagation(); return menueZu(true); } // vom Knopf aus weiter wie gewohnt, kein Reiterwechsel
  if (e.key === 'Escape') { e.preventDefault(); return menueZu(true); }
  const punkte = menuePunkte(), i = punkte.indexOf(document.activeElement), n = punkte.length;
  const ziel = { ArrowDown: (i + 1) % n, ArrowUp: (i - 1 + n) % n, Home: 0, End: n - 1 }[e.key];
  if (ziel === undefined || !n) return;
  e.preventDefault();
  punkte[ziel].focus();
});
MENUE.addEventListener('click', e => { if (e.target.closest('[role="menuitem"]:not(#versionKnopf)')) menueZu(); }); // #237: #versionKnopf lässt offen
document.addEventListener('click', e => { if (!e.target.closest('#konto')) menueZu(); });
/** Alle Notizen des eigenen Katalogs, neueste zuerst; die höchste trägt die Marke neu.liste.diese. */
function neuZeigen() {
  const notizen = notizenSeit(T, 0, Infinity);
  $('#neuListeNotizen').replaceChildren(...notizen.map((n, i) => {
    const teil = satz('section', 'notiz', ''), kopf = satz('p', 'notiz-satz', '');
    kopf.append(satz('b', '', n.satz));
    if (i === 0) kopf.append(' ', satz('span', 'marke', T['neu.liste.diese']));
    teil.append(kopf);
    if (n.punkte.length) {
      const liste = document.createElement('ul');
      liste.append(...n.punkte.map(p => satz('li', '', p)));
      teil.append(liste);
    }
    return teil;
  }));
  $('#neuListe').showModal();
}
$('#kontoNeuigkeiten').addEventListener('click', neuZeigen);
$('#neuListeZu').addEventListener('click', () => $('#neuListe').close());
$('#neuListe').addEventListener('close', () => {
  KONTO.focus();
  if ($('#neuListe').contains(document.activeElement)) document.activeElement.blur(); // wie #hilfe (#88)
});

/** Kürzel nur nach der Anmeldung, nie im Eingabefeld, mit Strg/Cmd/Alt oder bei offener Übersicht. */
function tasteDrueckt(e) {
  if (!e.key || e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || e.isComposing || $('#hilfe').open || $('#claude').open || $('#neuListe').open || $('#gebenFenster').open || $('#eigenbelegFenster').open
    || !$('#kontoMenue').hidden || $('#nav').hidden) return;
  const taste = e.key.length === 1 ? e.key.toLowerCase() : e.key;
  if (buchstabenAus && BUCHSTABEN.includes(taste)) return;
  if (e.target.closest('input, textarea, select, [contenteditable]')) {
    if ((e.target === $('#suche') || e.target === $('#aufSuche')) && taste === 'Escape') { e.preventDefault(); if (!zeileFokus()) e.target.blur(); }
    return;
  }
  if (!frageOffen() && !$('#anhaenge').hidden) { // #202: Tab wechselt den Reiter, ← → auf der Reiterleiste ebenso
    if (taste === 'Tab') { e.preventDefault(); return reiterUmschalten('zeile'); }
    if ((taste === 'ArrowLeft' || taste === 'ArrowRight') && e.target.closest('#aufReiter')) { e.preventDefault(); return reiterUmschalten('reiter'); }
  }
  const tabelle = frageOffen() ? FRAGE : AKTIONEN;
  if (!Object.hasOwn(tabelle, taste)) return;
  if (NATIV[taste] && e.target.closest('button, a') && !e.target.classList.contains('gewaehlt')) return;
  if (tabelle[taste](aktiveListe())) e.preventDefault();
}
document.addEventListener('keydown', tasteDrueckt);

// ---- Rücksprung zur Zustimmungsseite für Claude (#66): nur /authorize?…, gemerkt in sessionStorage bis zur Anmeldung ----
const RUECKWEG = 'buha.rueckweg';
const sauber = w => w.startsWith('/authorize?') && !w.includes('//') && !w.includes('\\') && !/[\x00-\x1f\x7f]/.test(w)
  && w.length <= 2048;
/** Nach der Anmeldung (oder schon angemeldet): Eintrag löschen und weiter; true, wenn es weitergeht. */
function weiter() {
  let w = null;
  try { w = sessionStorage.getItem(RUECKWEG); sessionStorage.removeItem(RUECKWEG); } catch {}
  if (!w || !sauber(w)) return false;
  location.assign(w);
  return true;
}
{
  const adresse = new URL(location.href), w = adresse.searchParams.get('rueckweg');
  if (w !== null) {
    adresse.searchParams.delete('rueckweg');
    history.replaceState(history.state, '', adresse.pathname + adresse.search + adresse.hash);
    try { if (sauber(w)) sessionStorage.setItem(RUECKWEG, w); else sessionStorage.removeItem(RUECKWEG); } catch {}
  }
}

$('#nochmal').addEventListener('click', seiteLaden);
texteSetzen(await holen('/api/texte/de'));
buchstabenSetzen(buchstabenAus);
await seiteLaden();
helferStarten(); // ohne ihn läuft die App wie bisher, nur nicht ohne Netz
