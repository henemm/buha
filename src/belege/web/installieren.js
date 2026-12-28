// Hilfe zum Installieren (#285, PWA-24): Karte unten, einmal je Gerät. Muster aus event-planer (`tippFaellig`: die Karte
// „Neue Version“ hat Vorrang) und kotoba_line (`install.js`: gekapselt, Android-Knopf); eigene Kopie, ADR-0033 und ADR-0038.
// #316 (BED-09): danach jederzeit über den Menüpunkt #kontoInstallieren, auf jedem Gerät. Hier steht kein Wortlaut.

const $ = s => document.querySelector(s);
const MERKER = 'buha-installhinweis';
let getippt = false; // hält bis zum Neuladen, auch wenn sich der Merker nicht schreiben lässt
let eingabeOffen = () => false; // von app.js (#241): hält ein sichtbares Feld ungespeicherten Text?
let text = () => undefined; // von app.js (#316): Wortlaut zu einem Schlüssel des Katalogs
let vorrang = () => {}; // von app.js (#316, BED-02): hält die Versionskarte zurück, solange die gerufene Karte steht
let angebot = null; // das Installationsangebot des Browsers (`beforeinstallprompt`), bis zum Gebrauch gemerkt
let ausMenue = false; // #316: aus dem Konto-Menü gerufen, unabhängig vom Merker

const erledigt = () => { try { return getippt || localStorage.getItem(MERKER) !== null; } catch { return getippt; } };
const alsApp = () => navigator.standalone === true || matchMedia('(display-mode: standalone)').matches;
const istAndroid = () => /Android/.test(navigator.userAgent);
/** Das iPad gibt sich als Mac aus, hat aber Berührung. */
const istIos = () => /iPhone|iPad/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
/** Andere Browser auf iOS (Edge, Yandex) nennen sich zusätzlich, vor oder nach „Safari/“; darum zählt nur genau die Form
 * von Safari am Ende der Kennung, keine Liste von Namen. */
const istSafari = () => /Version\/[\d.]+ (Mobile\/\w+ )?Safari\/[\d.]+$/.test(navigator.userAgent);
const istAppleSafari = () => istIos() && istSafari();
const istMacSafari = () => /Macintosh/.test(navigator.userAgent) && !istIos() && istSafari();

export const eingabePruefenMit = f => { eingabeOffen = f; };
export const texteMit = f => { text = f; };
export const vorrangMit = f => { vorrang = f; };
/** Setzt Schlüssel und Wortlaut; vor dem Laden der Texte füllt sie app.js nach dem Schlüssel. */
function textSetzen(el, schluessel) {
  if (el.dataset.t === schluessel) return;
  el.dataset.t = schluessel;
  el.textContent = text(schluessel) ?? '';
}
/** Blendet die Karte ein oder aus. Gerufen, sobald sich Anmeldung (`#nav` sichtbar), Versionskarte, Eingaben oder Angebot
 *  ändern. Variante: Angebot des Browsers, sonst iPhone/iPad in Safari, sonst Android, sonst ein Satz für den Rechner. */
export function installierenPruefen() {
  const android = istAndroid(), iphone = istAppleSafari(), los = !!angebot;
  if ($('#nav').hidden) ausMenue = false; // #336: ohne Anmeldung gibt es keine gerufene Karte, auch nach dem nächsten Anmelden nicht
  const faellig = ausMenue
    || (!$('#nav').hidden && $('#neu').hidden && !eingabeOffen() && !erledigt() && !alsApp() && (android || iphone));
  $('#installierenIphone').hidden = los || !iphone;
  $('#installierenAndroid').hidden = los || !android;
  $('#installierenRechner').hidden = los || android || iphone;
  textSetzen($('#installieren strong'), android || istIos() ? 'installieren.titel' : 'installieren.titel.rechner');
  textSetzen($('#installierenRechner'), istMacSafari() ? 'installieren.mac' : 'installieren.sonst');
  $('#installierenVerstanden').hidden = los;
  $('#installierenSpaeter').hidden = $('#installierenLos').hidden = !los;
  $('#kontoInstallieren').hidden = alsApp();
  $('#installieren').hidden = !faellig;
  vorrang(ausMenue);
  karteMessen();
}
/** #317: Solange die Karte steht, bleibt unter dem Inhalt Platz in ihrer Höhe; so lässt sich alles darunter noch erreichen. */
function karteMessen() {
  const k = $('#installieren');
  document.documentElement.style.setProperty('--karte-h', k.hidden ? '0px' : k.offsetHeight + 'px');
}
new ResizeObserver(karteMessen).observe($('#installieren'));
/** Jeder Knopf beendet den Hinweis dauerhaft auf diesem Gerät. */
function beenden() {
  getippt = true;
  ausMenue = false;
  try { localStorage.setItem(MERKER, '1'); } catch {}
  installierenPruefen();
}

$('#installierenVerstanden').onclick = $('#installierenSpaeter').onclick = beenden;
$('#installierenLos').onclick = () => {
  const a = angebot;
  angebot = null; // das Angebot gilt genau einmal
  a?.prompt()?.catch?.(() => {});
  beenden();
};
$('#kontoInstallieren').onclick = () => { ausMenue = true; installierenPruefen(); };
$('#kontoInstallieren').hidden = alsApp();
// Auf Android hält BuHa die eigene Leiste des Browsers nur zurück, solange der Hinweis aussteht; am Rechner hat der
// Browser keine solche Leiste, dort hält BuHa das Angebot immer (Vorbild Paula). Gemerkt wird es überall.
addEventListener('beforeinstallprompt', e => {
  if (istAndroid() && $('#nav').hidden) return; // #317: vor der Anmeldung bleibt das Angebot beim Browser, nichts wird gemerkt
  if (!istAndroid() || !erledigt()) e.preventDefault();
  angebot = e;
  installierenPruefen();
});
addEventListener('appinstalled', () => { angebot = null; installierenPruefen(); });
