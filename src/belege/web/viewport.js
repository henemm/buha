// Die Höhe, die iOS in der installierten App zeitweise vergisst (Muster aus kotoba_line, ADR-0033; eigene Kopie).
// `100dvh` liefert dort gelegentlich die Layout- statt der sichtbaren Höhe, bis die App beendet wird. Darum wird
// nicht neu gemessen, sondern die größte je Breite gesehene Höhe gemerkt: ein zu früh gelesener Wert ist zu klein
// und wird ignoriert. `--viewport-h` nimmt app.css zusammen mit dvh (das Größere gilt). Nach Breite getrennt, weil
// Querformat wirklich niedriger ist und eine Hochformat-Höhe es sonst herausschieben würde.

/** Breite in CSS-Pixeln → größte gesehene Höhe */
const hoechste = new Map();

/** Reine Rechnung, damit sie ohne Fenster prüfbar bleibt. Leere Werte (versteckte Seite) sind keine Messung. */
export function merken(bisher, { breite, hoehe }) {
  if (!breite || !hoehe) return bisher;
  return Math.max(bisher || 0, hoehe);
}

function notieren() {
  const breite = window.innerWidth;
  const hoehe = merken(hoechste.get(breite) ?? 0, { breite, hoehe: window.innerHeight });
  if (!hoehe) return;
  hoechste.set(breite, hoehe);
  document.documentElement.style.setProperty('--viewport-h', `${hoehe}px`);
}

export function hoeheBeobachten() {
  notieren();
  // resize deckt Drehen und Tastatur, die übrigen die Rückkehr in die App, wo kein resize sicher kommt.
  for (const ereignis of ['resize', 'orientationchange', 'pageshow', 'focus']) addEventListener(ereignis, notieren);
  addEventListener('visibilitychange', () => { if (!document.hidden) notieren(); });
}
