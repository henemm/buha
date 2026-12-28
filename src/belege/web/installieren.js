// Hilfe zum Installieren (#285, PWA-24): Karte unten, einmal je Gerät. Muster aus event-planer (`tippFaellig`: die Karte
// „Neue Version“ hat Vorrang) und kotoba_line (`install.js`: gekapselt, Android-Knopf); eigene Kopie, ADR-0033 und ADR-0038.
// Hier steht kein Wortlaut.

const $ = s => document.querySelector(s);
const MERKER = 'buha-installhinweis';
let getippt = false; // hält bis zum Neuladen, auch wenn sich der Merker nicht schreiben lässt
let eingabeOffen = () => false; // von app.js (#241): hält ein sichtbares Feld ungespeicherten Text?
let angebot = null; // das Installationsangebot des Browsers (`beforeinstallprompt`, nur Android)

const erledigt = () => { try { return getippt || localStorage.getItem(MERKER) !== null; } catch { return getippt; } };
const alsApp = () => navigator.standalone === true || matchMedia('(display-mode: standalone)').matches;
const istAndroid = () => /Android/.test(navigator.userAgent);
/** Das iPad gibt sich als Mac aus, hat aber Berührung. Andere Browser auf iOS (Edge, Yandex) nennen sich zusätzlich, vor oder
 * nach „Safari/“; darum zählt nur genau die Form von Safari am Ende der Kennung, keine Liste von Namen. */
function istAppleSafari() {
  const ua = navigator.userAgent;
  const geraet = /iPhone|iPad/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);
  return geraet && /Version\/[\d.]+ (Mobile\/\w+ )?Safari\/[\d.]+$/.test(ua);
}

export const eingabePruefenMit = f => { eingabeOffen = f; };
/** Blendet die Karte ein oder aus. Gerufen, sobald sich Anmeldung (`#nav` sichtbar), Versionskarte, Eingaben oder Angebot ändern. */
export function installierenPruefen() {
  const android = istAndroid();
  const faellig = !$('#nav').hidden && $('#neu').hidden && !eingabeOffen() && !erledigt() && !alsApp() && (android || istAppleSafari());
  $('#installierenIphone').hidden = android;
  $('#installierenAndroid').hidden = !android || !!angebot;
  $('#installierenVerstanden').hidden = !!angebot;
  $('#installierenSpaeter').hidden = $('#installierenLos').hidden = !angebot;
  $('#installieren').hidden = !faellig;
}
/** Jeder Knopf beendet den Hinweis dauerhaft auf diesem Gerät. */
function beenden() {
  getippt = true;
  try { localStorage.setItem(MERKER, '1'); } catch {}
  installierenPruefen();
}

$('#installierenVerstanden').onclick = $('#installierenSpaeter').onclick = beenden;
$('#installierenLos').onclick = () => {
  angebot?.prompt()?.catch?.(() => {});
  beenden();
};
// Nur solange der Hinweis noch aussteht, hält BuHa die eigene Leiste des Browsers zurück.
addEventListener('beforeinstallprompt', e => {
  if (!istAndroid() || erledigt()) return;
  e.preventDefault();
  angebot = e;
  installierenPruefen();
});
