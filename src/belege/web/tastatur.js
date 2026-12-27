// Die Bildschirmtastatur auf dem iPhone (#282, PWA-09; Vorbild Paula, eigene Kopie). Safari verkleinert bei offener
// Tastatur nur den sichtbaren Teil (visualViewport), nicht das Fenster: Was unten angeheftet ist, läge darunter.
// Darum wird die Höhe der Tastatur gemessen und in `--tastatur` auf <html> gelegt; solange sie offen ist, trägt
// <html> die Klasse `tastatur` (app.css heftet dann die Speichern-Knöpfe über die Tastatur). Browser ohne
// visualViewport bleiben unberührt.

/** Weniger als das ist die eingeblendete Adressleiste, keine Tastatur. */
const ADRESSLEISTE = 80;

/** Reine Rechnung, damit sie ohne Gerät prüfbar bleibt: der Teil des Fensters unter dem sichtbaren Teil. */
export function tastaturHoehe({ innen, hoehe, oben }) {
  const fehlt = innen - hoehe - oben;
  return fehlt >= ADRESSLEISTE ? fehlt : 0;
}

/** Ein Feld, in das man tippt (dann ist die Tastatur wirklich gemeint). */
function tippfeld(e) {
  return !!e && (e.isContentEditable || !!e.matches?.('textarea, select, input:not([type=checkbox],[type=radio],[type=button],[type=submit],[type=reset],[type=range],[type=color],[type=file])'));
}

export function tastaturBeobachten() {
  const vv = window.visualViewport;
  if (!vv) return;
  const html = document.documentElement;

  /** Das Feld in die Mitte des sichtbaren Teils rücken, nur bei offener Tastatur. */
  const ruecken = () => {
    const feld = document.activeElement;
    if (!html.classList.contains('tastatur') || !tippfeld(feld)) return;
    const r = feld.getBoundingClientRect();
    window.scrollBy({ top: r.top + r.height / 2 - (vv.offsetTop + vv.height / 2) });
  };

  const messen = () => {
    const px = tastaturHoehe({ innen: window.innerHeight, hoehe: vv.height, oben: vv.offsetTop });
    const neu = px > 0 && !html.classList.contains('tastatur');
    html.style.setProperty('--tastatur', px + 'px');
    html.classList.toggle('tastatur', px > 0);
    if (neu) setTimeout(ruecken, 300);
  };

  vv.addEventListener('resize', messen);
  vv.addEventListener('scroll', messen);
  addEventListener('focusin', e => { if (tippfeld(e.target)) setTimeout(ruecken, 300); });
  messen();
}
