// Fahrtenschreiber der App (#286, PWA-25; Muster Kotoba trace.js, eigene Kopie): schreibt Fehler, Hänger und den Lauf der
// Anfragen auf dem Gerät mit, app.js schickt die Zeilen an POST /api/geraetelog. Keine Belegdaten: Pfade nur mit festen
// Wörtern der Routen, Meldungen bereinigt. Nichts hier wirft oder wartet; ohne localStorage bleibt alles im Speicher des Laufs.

const SCHLUESSEL = 'buha.spur', GESENDET = 'buha.spur.gesendet', GERAET = 'buha.spur.geraet';
const HOECHSTENS = 3000, AUFBEWAHREN_MS = 7 * 864e5, PAKET = 500, PAKETE = 10, SCHREIBEN_MS = 1000;
const HAENGT_MS = [5000, 30000, 120000], TAKT_MS = 1000, STAU_MS = 5000;
// Feste Pfadstücke der Routen von BuHa (dienst.app_bauen); jedes andere Stück wird {x}.
const WORTE = new Set(['api', 'app', 'gesundheit', 'texte', 'de', 'aufgaben', 'uebergabe', 'uebergaben', 'paket', 'datei',
  'archivieren', 'weglassen', 'zurueck', 'hinweis', 'uebernehmen', 'verwerfen', 'zahlungen', 'kein-beleg', 'regeln',
  'aufheben', 'automatik', 'beleg', 'pruefen', 'zuordnen', 'suche', 'fund', 'ablehnen', 'quelle', 'buchungen', 'entscheiden',
  'privat', 'sw.js', 'belege', 'geraetelog', 'manifest.webmanifest', 'mcp', 'finom', 'verbinden', 'rueckruf', 'token',
  'register', 'authorize', '.well-known', 'oauth-protected-resource', 'oauth-authorization-server', 'anmeldung', 'code',
  'abmelden', 'version', 'ablegen', 'claude', 'trennen', 'stimmt-nicht', 'eigenbeleg', 'ersetzen-zurueck']);

let zeilen = null, gesendet = 0, geraet = null, schreibUhr = 0, laeuft = null, takt = 0, erwartet = 0, anfrageNr = 0;
const offen = new Map(); // laufende Anfragen: Nummer -> { pfad, beginn, stufe }

const lesen = s => { try { return localStorage.getItem(s); } catch { return null; } };
const schreiben = (s, w) => { try { localStorage.setItem(s, w); } catch {} };

/** Nur die neuesten 3000 Zeilen der letzten 7 Tage (Zeilen stehen in der Reihenfolge ihrer Nummern). */
export function gekuerzt(liste, jetzt) {
  return liste.filter(z => jetzt - z.t <= AUFBEWAHREN_MS).slice(-HOECHSTENS);
}

function laden() {
  if (zeilen) return zeilen;
  let roh = null;
  try { roh = JSON.parse(lesen(SCHLUESSEL)); } catch {}
  gesendet = Math.max(0, Number.parseInt(lesen(GESENDET), 10) || 0);
  zeilen = gekuerzt(Array.isArray(roh) ? roh.filter(z => Number.isInteger(z?.s) && Number.isInteger(z?.t)) : [], Date.now());
  return zeilen;
}

function sichern() {
  clearTimeout(schreibUhr);
  schreibUhr = 0;
  try { zeilen = gekuerzt(laden(), Date.now()); schreiben(SCHLUESSEL, JSON.stringify(zeilen)); } catch {}
}

/** Eine Zeile {s, t, k, d}; die Nummer steigt und liegt immer über der zuletzt gesendeten. */
export function notieren(art, angaben = {}) {
  try {
    const z = laden();
    z.push({ s: Math.max(z.at(-1)?.s ?? 0, gesendet) + 1, t: Date.now(), k: art, d: angaben });
    if (z.length > HOECHSTENS) z.splice(0, z.length - HOECHSTENS);
    if (!schreibUhr) schreibUhr = setTimeout(sichern, SCHREIBEN_MS);
  } catch {}
}

/** Pfad ohne Abfrage und Anker; jedes Stück außerhalb der Wortliste wird {x}. */
export function spurPfad(pfad) {
  try {
    return String(pfad).split(/[?#]/)[0].split('/').map(t => t === '' || WORTE.has(t) ? t : '{x}').join('/');
  } catch { return '{x}'; }
}

const heil = t => t.replace(/([\uD800-\uDBFF][\uDC00-\uDFFF])|[\uD800-\uDFFF]/g, '$1'); // Paare bleiben, allein stehende Hälften gehen
const EIGENE = new Set(['app.js', 'spur.js', 'sw.js', 'tastatur.js', 'installieren.js', 'viewport.js']); // Dateien der App bleiben stehen (fehler: app.js:<Zeile>)
// Name: alles ohne Leerraum und ohne die Trenner / \ : ; , " ' < > | ? # vor einer Endung aus 2–4 Buchstaben oder Ziffern, samt Pfad.
const DATEINAME = /(?:[^\s\/\\:;,"'<>|?#]*\/)*[^\s\/\\:;,"'<>|?#]+\.[\p{L}\p{N}]{2,4}(?![\p{L}\p{N}_-])/gu;
const ohneDatei = w => EIGENE.has(w.slice(w.lastIndexOf('/') + 1)) ? w : '{datei}';

/** Meldung ohne Pfadkennungen, Abfragen, Adressen, Dateinamen, lange Hex- und Ziffernfolgen; höchstens 200 Zeichen. */
export function spurText(text) {
  try {
    return heil(heil(String(text).slice(0, 1000)).normalize('NFC')
      .replace(/\/(?:api|app)\/[^\s?#]*/g, spurPfad)
      .replace(/\?\S*/g, '')
      .replace(/[^\s@]*@[^\s@]*/g, '{adresse}')
      .replace(DATEINAME, ohneDatei)
      .replace(/[0-9a-f](?:-?[0-9a-f]){15,}/gi, '{x}')
      .replace(/\d{4,}/g, '{n}')
      .slice(0, 200));
  } catch { return ''; }
}

/** Beginn einer Anfrage; die zurückgegebene Funktion meldet ihr Ende (Status, 'netz' oder 'zeitgrenze'). */
export function spurAnfrage(pfad) {
  try {
    const nr = ++anfrageNr, a = { pfad: spurPfad(pfad), beginn: performance.now(), stufe: 0 };
    offen.set(nr, a);
    return ergebnis => {
      offen.delete(nr);
      notieren('anfrage', { pfad: a.pfad, dauer: Math.round(performance.now() - a.beginn), ergebnis });
    };
  } catch { return () => {}; }
}

function geraetHolen() {
  if (geraet) return geraet;
  geraet = lesen(GERAET);
  if (!/^[A-Za-z0-9-]{8,64}$/.test(geraet ?? '')) {
    geraet = crypto.randomUUID?.() ?? Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 12);
    schreiben(GERAET, geraet);
  }
  return geraet;
}

async function durchgang(post) {
  for (let i = 0; i < PAKETE; i++) {
    const paket = laden().filter(z => z.s > gesendet).slice(0, PAKET);
    if (!paket.length) return;
    let status = 0;
    try { status = await post({ geraet: geraetHolen(), zeilen: paket }); } catch { return; } // Netz: später erneut
    // 400/413: das Paket gälte nie, es hielte sonst alle späteren auf. 401 oder anderes: später erneut.
    if (!(status >= 200 && status < 300) && status !== 400 && status !== 413) return;
    gesendet = Math.max(gesendet, paket.at(-1).s);
    schreiben(GESENDET, String(gesendet));
  }
}

/** Ungesendete Zeilen in Paketen zu höchstens 500 an `post` (gibt den Status zurück); immer nur ein Durchgang zugleich. */
export function spurSenden(post) {
  if (!laeuft) laeuft = durchgang(post).catch(() => {}).finally(() => { laeuft = null; });
  return laeuft;
}

function wachen() {
  const jetzt = performance.now();
  if (erwartet && jetzt - erwartet > STAU_MS) notieren('stau', { dauer: Math.round(jetzt - erwartet) });
  erwartet = jetzt + TAKT_MS;
  for (const a of offen.values()) {
    while (a.stufe < HAENGT_MS.length && jetzt - a.beginn >= HAENGT_MS[a.stufe]) {
      a.stufe++;
      notieren('haengt', { pfad: a.pfad, dauer: Math.round(jetzt - a.beginn) });
    }
  }
}

/** Wachhund im Sekundentakt, nur bei sichtbarer Seite (verborgen bremst der Browser die Uhren, das ist kein Stau). */
function wachhund() {
  clearInterval(takt);
  erwartet = 0;
  if (document.visibilityState !== 'visible') return;
  erwartet = performance.now() + TAKT_MS;
  takt = setInterval(wachen, TAKT_MS);
}

const datei = name => { try { return /^\/app\/([\w.-]+\.js)$/.exec(new URL(name).pathname)?.[1] ?? null; } catch { return null; } };

/** Ereignisse anmelden und `start` notieren; `fassung` darf ein Versprechen sein, die App wartet nie darauf. */
export function spurStarten({ fassung = null } = {}) {
  try {
    laden();
    addEventListener('error', e => {
      const d = datei(e.filename);
      notieren('fehler', { meldung: spurText(e.message), ort: d && d + ':' + e.lineno });
    });
    addEventListener('unhandledrejection', e => notieren('ablehnung', { meldung: spurText(e.reason?.message ?? e.reason) }));
    addEventListener('online', () => notieren('online'));
    addEventListener('offline', () => notieren('offline'));
    addEventListener('pagehide', sichern);
    document.addEventListener('visibilitychange', () => {
      const sichtbar = document.visibilityState === 'visible';
      notieren(sichtbar ? 'sichtbar' : 'verborgen');
      if (!sichtbar) sichern();
      wachhund();
    });
    wachhund();
    const lage = { online: navigator.onLine, installiert: matchMedia('(display-mode: standalone)').matches || navigator.standalone === true,
      helfer: !!navigator.serviceWorker?.controller };
    Promise.resolve(fassung).catch(() => null)
      .then(f => notieren('start', { fassung: typeof f === 'string' ? f.slice(0, 64) : null, ...lage }));
  } catch {}
}
