// Die Web-App: der Helfer im Hintergrund (Service Worker). Er hält das Gerüst der App für Zeiten ohne Netz bereit; die
// Liste unter /api/aufgaben geht nie über den Vorrat. Hier steht kein Wortlaut.
//
// Aufbau:
//  - Der Dienst setzt Stand und Versionswort der App ein (dienst.helfer_quelltext, #236). Jede neue Fassung ist damit ein neuer Helfer
//    mit eigenem Vorrat „buha-<Stand>“; die laufende Fassung bedient sich nur aus ihrem eigenen Vorrat.
//  - Eine neue Fassung wartet, bis man in der App auf #neuLaden tippt (Nachricht „uebernehmen“). Ohne Tipp
//    übernimmt sie der Browser erst, wenn keine Seite der App mehr offen ist.
//  - Ein Update, das nicht vollständig geladen wurde (Funkloch), wird verworfen; die alte, vollständige Fassung bleibt.
//    Die erste Installation darf unvollständig sein, der Rest füllt sich beim Benutzen.

const KENNUNG = '__KENNUNG__'; // vom Dienst ersetzt
const WORT = '__WORT__'; // vom Dienst ersetzt, folgt nur aus KENNUNG
const PRAEFIX = 'buha-';
const VORRAT = PRAEFIX + KENNUNG;
const GERUEST = '/';
const DATEIEN = [GERUEST, '/app/app.js', '/app/installieren.js', '/app/viewport.js', '/app/tastatur.js', '/app/spur.js', '/app/app.css', '/app/symbol.svg', '/app/symbol-192.png',
  '/app/schriften/bricolage-grotesque-latin-wght-normal.woff2', '/app/schriften/bricolage-grotesque-latin-ext-wght-normal.woff2',
  '/app/schriften/figtree-latin-wght-normal.woff2', '/app/schriften/figtree-latin-ext-wght-normal.woff2',
  '/api/texte/de'];

self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const vorrat = await caches.open(VORRAT);
    let fehlt = 0;
    // Einzeln statt addAll: addAll bricht bei einer fehlenden Datei alles ab und sagt nicht, ob es ein Update war.
    await Promise.all(DATEIEN.map(async d => {
      try {
        const antwort = await fetch(new Request(d, { cache: 'reload' }));
        if (antwort.ok) await vorrat.put(d, antwort); else fehlt++;
      } catch { fehlt++; }
    }));
    if (fehlt && self.registration.active) {
      await caches.delete(VORRAT);
      throw new Error(`${VORRAT}: ${fehlt} Datei(en) nicht geladen, die laufende Fassung bleibt`);
    }
  })());
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    // Alte Vorräte nur räumen, wenn der eigene da ist: ein Helfer, dessen Vorrat das System geleert hat, nähme sonst
    // auch den letzten brauchbaren mit.
    if (await (await caches.open(VORRAT)).match(GERUEST)) {
      for (const name of await caches.keys()) if (name.startsWith(PRAEFIX) && name !== VORRAT) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});

self.addEventListener('message', e => {
  if (e.data?.typ === 'kennung') e.ports[0]?.postMessage(KENNUNG);
  if (e.data?.typ === 'wort') e.ports[0]?.postMessage(WORT);
  if (e.data?.typ === 'uebernehmen') self.skipWaiting();
});

/** Erst der Vorrat dieser Fassung, sonst das Netz (und merken). `als` ist die Adresse, unter der die Antwort liegt. */
async function ausVorrat(anfrage, als, e) {
  const vorrat = await caches.open(VORRAT), da = await vorrat.match(als);
  if (da) return da;
  const antwort = await fetch(anfrage);
  if (antwort.ok && antwort.type === 'basic') e.waitUntil(vorrat.put(als, antwort.clone()).catch(() => {}));
  return antwort;
}

self.addEventListener('fetch', e => {
  const anfrage = e.request, adresse = new URL(anfrage.url);
  if (anfrage.method !== 'GET' || adresse.origin !== location.origin) return;
  if (adresse.pathname === GERUEST && !adresse.search) e.respondWith(ausVorrat(anfrage, GERUEST, e));
  else if (adresse.pathname.startsWith('/app/') || adresse.pathname.startsWith('/api/texte/')) e.respondWith(ausVorrat(anfrage, adresse.pathname, e));
  // Alles andere (/api/aufgaben, /api/gesundheit, sw.js, das Manifest) geht unverändert ins Netz.
});
