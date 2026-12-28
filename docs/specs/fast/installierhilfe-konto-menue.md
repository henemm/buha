# Mini-Spec: Hilfe zum Installieren dauerhaft im Konto-Menü (#316, PWA-24/BED-09)

Issue: #316 (Epic #234, Herkunft #285). Workflow: `installierhilfe-konto-menue`, Fast Track. Freigabe PO 28.12.2026: „ja, alle vier bauen“ (#316, #317, #318, #326).

## Problem und Ziel

Heute erscheint die Karte „BuHa auf den Startbildschirm“ genau einmal je Gerät (#285); wer sie wegtippt, findet sie nicht wieder, und am Rechner gibt es sie gar nicht. Danach steht im Konto-Menü „Als App installieren“. Ein Tipp zeigt dieselbe Karte unten (BED-01), auf jedem Gerät, am Rechner mit einem Satz, der zum Browser passt. In der installierten App fehlt der Eintrag.

## Grundlage

- PWA-Standard (`docs/pwa-standard.md`): PWA-24 „von selbst nur einmal, danach im Konto-Menü (BED-09)“; BED-09 Reihenfolge „Claude-Verbindungen, …, Als App installieren, Was ist neu, …, Abmelden“; BED-01 Karte unten; BED-02 nie zwei Karten zugleich. Gestaltung nach Bedienkonzept, keine Auswahl beim PO (henemm-infra#1035).
- Vorbild: `event-planer:paula/web/app.js#installieren` (Menüpunkt außer in der installierten App; Knopf bei Angebot des Browsers, sonst Apple-Schritte, sonst ein Satz; Angebot immer gemerkt).
- Bestehende Karte aus #285 (`docs/specs/fast/installieren-hilfe.md`, ADR-0038).

## Scope

| Datei | Änderung |
|---|---|
| `src/belege/web/installieren.js` | Aufruf aus dem Menü (zeigt die Karte unabhängig vom Merker); Auswahl der Variante je Gerät und Browser; Angebot des Browsers immer gemerkt, nach Gebrauch und nach `appinstalled` verworfen; Menüpunkt in der installierten App verborgen |
| `src/belege/web/index.html` | Menüpunkt `#kontoInstallieren`; „Was ist neu“ rückt nach BED-09 hinter ihn; ein Absatz für den Satz am Rechner in der Karte |
| `src/belege/web/app.js` | Versionskarte und „Aktualisiert“ halten sich zurück, solange die aus dem Menü gerufene Karte steht |
| `src/belege/texte_de.py` | neue Wortlaute (unten), Änderungsnotiz 7 |
| `tests/notizen_stand.json` | neuer Stand mit Notiz 7 |

Rund 40 bis 60 Zeilen App-Code. Doku: Nachtrag in ADR-0038 (Folge „keine Stelle zum erneuten Aufrufen“ entfällt, Rechner bekommt die Hilfe auf Abruf), `docs/architektur.md` Absatz „Konto-Menü“. Nicht dabei: die Karte, die von selbst einmal erscheint (bleibt wie in #285, auch nicht am Rechner); die Lage des Versionsknopfs oben im Menü (#237); andere Punkte aus BED-09.

## Festlegungen

- **Menüpunkt:** „Als App installieren“, ohne Pfeil, nach „Claude“ und vor „Was ist neu“. Reihenfolge der Menüpunkte damit: [Versionsknopf, wenn vorhanden], „Claude“, „Als App installieren“, „Was ist neu“, „Abmelden“. Verborgen, wenn BuHa als installierte App läuft (`display-mode: standalone` oder `navigator.standalone`); sonst auf jedem Gerät und in jedem Browser sichtbar.
- **Tipp:** Das Menü schließt sich (wie bei jedem Menüpunkt), die Karte `#installieren` erscheint unten, auch wenn auf diesem Gerät schon einmal ein Knopf der Karte getippt wurde. Sie erscheint auch über ungespeicherten Eingaben, weil der Nutzer sie selbst ruft; sie ersetzt dort nichts.
- **Variante, in dieser Rangfolge:**
  1. Der Browser bietet die Installation an (`beforeinstallprompt`, Android oder Rechner): Satz, Knöpfe „Später“ und „Installieren“, keine Schritte.
  2. iPhone oder iPad in Safari: die drei iPhone-Schritte aus #285, Knopf „Verstanden“.
  3. Android ohne Angebot: die zwei Android-Schritte aus #285, Knopf „Verstanden“.
  4. Mac in Safari (Mac ohne Berührung, Safari-Kennung wie in `istAppleSafari`): Satz für Safari am Mac, Knopf „Verstanden“.
  5. Sonst (andere Browser am Rechner, andere Browser auf iPhone/iPad): allgemeiner Satz, Knopf „Verstanden“.
- **Titel:** auf iPhone, iPad und Android „BuHa auf den Startbildschirm“ (wie bisher), sonst „BuHa als App installieren“. Der Satz „Dann öffnet sich BuHa wie eine eigene App, ohne Adresszeile.“ bleibt in allen Varianten.
- **Knöpfe:** Jeder Knopf schließt die Karte und setzt wie bisher den Merker `buha-installhinweis`. „Installieren“ ruft das Angebot genau einmal auf; danach ist es verbraucht, ein neuer Aufruf aus dem Menü zeigt die Variante ohne Angebot.
- **Angebot merken:** BuHa merkt `beforeinstallprompt` auf jedem Gerät, auch nach erledigtem Hinweis, damit „Installieren“ im Menü später geht; nach Gebrauch und nach `appinstalled` ist es verworfen. Auf Android bleibt das Zurückhalten wie in #285: Nur solange der einmalige Hinweis aussteht, unterdrückt BuHa die eigene Leiste des Browsers (`preventDefault`); danach zeigt Android sie wieder von selbst. Am Rechner hat der Browser keine solche Leiste; dort hält BuHa das Angebot immer zurück (Vorbild Paula). Die von selbst kommende Karte erscheint weiter nur auf Android und iPhone/iPad in Safari.
- **Vorrang (BED-02):** Die aus dem Menü gerufene Karte steht allein. Wartet eine neue Version oder ist „Aktualisiert“ fällig, ist deren Karte verborgen, solange die Installieren-Karte steht, und erscheint wieder, sobald sie geschlossen ist.

## Neue Wortlaute

| Schlüssel | Wortlaut | Wann |
|---|---|---|
| `konto.installieren` | Als App installieren | Menüpunkt |
| `installieren.titel.rechner` | BuHa als App installieren | Titel der Karte außer auf iPhone, iPad und Android |
| `installieren.mac` | In Safari oben im Menü „Ablage“ auf „Zum Dock hinzufügen“ klicken. | Variante 4 |
| `installieren.sonst` | Im Menü des Browsers gibt es dafür „App installieren“ oder „Zum Startbildschirm hinzufügen“. | Variante 5 |
| `notiz.7.satz` | Die Hilfe zum Installieren findest du jetzt jederzeit im Konto-Menü. | Änderungsnotiz |
| `notiz.7.punkt.1` | „Als App installieren“ zeigt, wie BuHa auf den Startbildschirm oder ins Dock kommt, auch am Rechner. | Änderungsnotiz |

## Acceptance Criteria

- **AC-1:** Given angemeldet am Rechner im Browser (Chromium ohne Angebot) / When man „Konto“ öffnet / Then stehen die Menüpunkte „Claude“, „Als App installieren“, „Was ist neu“, „Abmelden“ in dieser Reihenfolge (davor der Versionsknopf, wenn ein Helfer angemeldet ist), und Pfeiltasten wandern über alle.
- **AC-2:** Given AC-1 / When man „Als App installieren“ wählt / Then schließt sich das Menü, unten erscheint die Karte mit „BuHa als App installieren“, dem Satz, „Im Menü des Browsers gibt es dafür „App installieren“ oder „Zum Startbildschirm hinzufügen“.“ und „Verstanden“; „Verstanden“ schließt sie, ein zweiter Aufruf aus dem Menü zeigt sie wieder.
- **AC-3:** Given ein iPhone in Safari, auf dem „Verstanden“ der Karte schon getippt wurde (Merker gesetzt) / When man im Konto-Menü „Als App installieren“ wählt / Then zeigt die Karte „BuHa auf den Startbildschirm“, die drei iPhone-Schritte und „Verstanden“, vollständig oberhalb der Navigationsleiste.
- **AC-4:** Given ein Gerät, dessen Browser die Installation anbietet, Merker schon gesetzt (das Angebot kam erst nach dem Hinweis) / When man den Menüpunkt wählt / Then zeigt die Karte „Später“ und „Installieren“ ohne Schritte; „Installieren“ ruft das Angebot genau einmal auf und schließt die Karte; ein weiterer Aufruf zeigt danach die Variante ohne Angebot.
- **AC-5:** Given ein Mac in Safari / When man den Menüpunkt wählt / Then zeigt die Karte „BuHa als App installieren“, den Satz und „In Safari oben im Menü „Ablage“ auf „Zum Dock hinzufügen“ klicken.“ mit „Verstanden“.
- **AC-6:** Given ein Android-Handy ohne Angebot, Merker gesetzt / When man den Menüpunkt wählt / Then zeigt die Karte die zwei Android-Schritte und „Verstanden“.
- **AC-7:** Given BuHa läuft als installierte App (`display-mode: standalone` oder `navigator.standalone`) / When man „Konto“ öffnet / Then fehlt „Als App installieren“, und die Pfeiltasten überspringen ihn.
- **AC-8:** Given eine neue Version wartet und ihre Karte ist sichtbar / When man den Menüpunkt wählt / Then ist nur die Installieren-Karte sichtbar; nach „Verstanden“ erscheint die Versionskarte wieder.
- **AC-9:** Given ein erster Besuch am Rechner und ein erster Besuch auf iPhone in Safari (kein Merker) / When die Seite geladen ist / Then verhält sich die von selbst kommende Karte wie in #285: am Rechner keine Karte, auf dem iPhone die Karte mit den drei Schritten; auf Android mit gesetztem Merker ruft BuHa bei `beforeinstallprompt` kein `preventDefault` auf (die Leiste des Browsers bleibt), merkt das Angebot aber für den Menüpunkt; die Tests `test_285_*` bleiben grün.
- **AC-10:** Given der Textkatalog nach der Änderung / When die Notiz-Prüfungen laufen / Then sind alle neuen Wortlaute im Katalog (keiner in `app.js` oder `installieren.js`), Notiz 7 hat Satz und Punkt, und `tests/notizen_stand.json` endet mit dem neuen Stand und Notiz 7.

## Test Plan

- UI-Tests `test_316_*` in `tests/test_oberflaeche.py` (Playwright, erfundene Daten): Gerätekennung je Test gesetzt (Chromium am Rechner, iPhone-Safari, Android, Mac-Safari), Merker per `localStorage` vorbelegt, Angebot als nachgestelltes `beforeinstallprompt`-Ereignis mit gezähltem `prompt()`, installierte App per `matchMedia`-Ersatz wie in `test_285_ac5`; AC-1 bis AC-8.
- Bestehende Menü-Tests `test_266_*` und `test_237_*`, die die Reihenfolge „Was ist neu, Claude, Abmelden“ prüfen, werden auf die neue Reihenfolge umgestellt (sonst unverändert).
- `tests/test_notizen.py` für AC-10; `test_285_*` unverändert für AC-9.
- Zuerst rot, dann grün; danach `tests/test_oberflaeche.py` und `tests/test_notizen.py` vollständig, ein Browser je Art (Memory „MacBook: Browsertests mit Auflage“).

## Definition of Done

- Alle AC durch Tests belegt, betroffene Testdateien grün.
- Ablauf in der lokal gestarteten BuHa im Browser selbst durchgespielt (ADR-0005), Bild hell mit erfundenen Daten im Issue.
- ADR-0038-Nachtrag und `docs/architektur.md` aktualisiert.
- Zusammengeführt, auf dem Server ausgeliefert, Dienst antwortet; Issue geschlossen.
