# PWA-Standard für Hennings Web-Apps

Stand: 2026-12-27 · Fassung 2 · Quelle: `henemm-infra/claude-global/pwa-standard.md` (nur dort ändern) · Herleitung: henemm-infra#1023, Bedienkonzept: #1035

Verbindlich für jede Web-App: `event-planer` (Paula plant), `frieda-reist` (Frieda), `kotoba_line`, `gregor_zwanzig`, `buha`, `unified-inbox-app` und jede neue.

## So wird er benutzt

1. **Vor der Arbeit** an einer Web-App die betroffenen Zeilen unten lesen, dann das Vorbild im Code. Fremden Code zu lesen ist erlaubt und erwünscht; die Regel „Nur das eigene Projekt“ meint fremde Sitzungen. Im Vorbild-Repo nichts ändern.
2. **Vorbild lesen:** `repo:pfad#Name` heißt: Repo unter `github.com/henemm/`, Datei auf dem neuesten `main`, darin nach dem Namen suchen. Die Repos sind öffentlich: `gh api repos/henemm/<repo>/contents/<pfad> -H "Accept: application/vnd.github.raw"`.
3. **Muster übernehmen, nicht neu erfinden.** Bei gleichem Aufbau den Code kopieren und die Herkunft im Kommentar nennen. `gregor_zwanzig` (SvelteKit) übernimmt die Regel, nicht die Datei. Was schon funktioniert und die Anforderung erfüllt, wird nicht umgebaut.
4. **Kennung nennen** (`PWA-05`, `BED-01`) in Issue, Spec und Test. Kennungen bleiben fest und werden nie neu vergeben.
5. **Abweichung** nur als eingetragene Ausnahme (unten). Was bloß noch fehlt, ist eine Lücke und gehört in ein Issue.

## Muss

| Kennung | Anforderung | Vorbild | Warum dieses |
|---|---|---|---|
| PWA-01 | Installierbar: Manifest mit `id`, `name`, `short_name`, `lang`, `start_url`, `scope`, `display: standalone`, Farben; Symbole 192 und 512, dazu ein eigenes maskierbares und `apple-touch-icon` | `event-planer:paula/dienst.py#_manifest` | Vollständigstes Manifest mit fester Kennung |
| PWA-02 | Service Worker mit eigenem Vorrat je Version; die Version entsteht von selbst aus dem Inhalt; ein halb geladenes Update wird verworfen, die alte Version bleibt | `event-planer:paula/web/sw.js#VORRAT`, `event-planer:paula/dienst.py#_stand_der_app`; große Inhalte: `frieda-reist:engine/sw.vorlage.js#arbeiter` | Kein Handgriff beim Ausliefern, kein Mischstand; Frieda lädt nur Geändertes neu |
| PWA-03 | Neue Version **vor** dem Tipp vollständig laden, dann Hinweis zeigen, erst auf Tipp wechseln. Gesucht wird bei jeder Rückkehr und alle 30 Minuten | `unified-inbox-app:inbox/oberflaeche/version.js#starten`, `event-planer:paula/web/app.js#neueVersionZeigen` | Als eigenes Modul am saubersten gekapselt; der Wechsel klappt so auch bei schlechtem Netz. Ort des Hinweises: BED-01, nicht die Leiste oben |
| PWA-04 | Angefangene Eingaben überleben das Update: kein Hinweis und kein Neuladen, solange etwas ungespeichert ist | `event-planer:paula/web/app.js#eingabeOffen`; mit laufendem Speichern: `gregor_zwanzig:frontend/src/lib/pwa/serviceWorkerUpdate.ts#awaitPendingSave` | Eine Zeile genügt; Gregor wartet das Speichern ab |
| PWA-05 | Bei Rückkehr in die App (`visibilitychange`, `focus`, `online`) kommen frische Daten von selbst, ohne Neuladen und ohne beim Tippen zu stören | `event-planer:paula/web/app.js#frisch`, `event-planer:paula/web/app.js#mindestStand`, `event-planer:paula/dienst.py#stand` | Einzige vollständige Lösung: fragt nur „gibt es Neues?“, alte Antworten überschreiben nichts Neues |
| PWA-06 | Jeder Netzabruf hat eine Zeitgrenze (Richtwert 10 s), auch für den Inhalt der Antwort | `buha:src/belege/web/app.js#anfrage`; mit Gerätedaten nach 1,5 s: `kotoba_line:client/src/api.js#answerSoon` | 14 Zeilen, deckt auch hängende Inhalte ab |
| PWA-07 | „Kein Netz“ und „Dienst gestört“ sind verständlich getrennt, nie eine leere Seite, auch beim Start; „wieder da“ erst nach echter Antwort des Dienstes | `unified-inbox-app:inbox/oberflaeche/app.js#netzWeg`, `unified-inbox-app:inbox/oberflaeche/app.js#pruefen`; Seite ohne Netz: `gregor_zwanzig:frontend/static/offline.html` | Erkennt Störungen des Webservers und fragt selbst nach; `online` allein ist unzuverlässig |
| PWA-08 | iPhone: volle Höhe in der installierten App, Inhalte frei von Kerbe und Home-Balken (`safe-area-inset`) | `kotoba_line:client/src/viewport.js#watchViewport` | Löst den Höhenfehler installierter Apps; in `buha` schon übernommen |
| PWA-09 | iPhone: Eingabefelder ab 16 px Schrift (sonst zoomt iOS); Speichern bleibt bei offener Tastatur sichtbar | `event-planer:paula/web/app.js#tastaturMessen` | Rückt das Formular in den sichtbaren Rest |
| PWA-10 | Jeder Zugang (Gerät, Link, Konnektor) lässt sich in der App zurückziehen. Gesperrt ist alles, was nicht ausdrücklich frei ist. Anmeldung per Code oder Passkey statt Mail-Link | `buha:src/belege/dienst.py#schutz`; Passkey und Geräte: `unified-inbox-app:inbox/anmeldung.py#entziehen`; mehrere Nutzer: `frieda-reist:engine/konten.py#_widerrufen` | Neue Adressen sind von selbst geschützt; ein Mail-Link öffnet auf dem iPhone den Browser statt der App |
| PWA-11 | Abmelden leert das Gerät (Vorrat, Datenbank, Merker) und prüft das nach; vor dem Verlust ungesendeter Eingaben wird gewarnt | `gregor_zwanzig:frontend/src/lib/pwa/geraetespeicher.ts#raeumeGeraetespeicher` | Misst nach, ob wirklich leer ist |
| PWA-12 | Schutzangaben an den Browser auf jeder Seite: strenge CSP ohne `unsafe-inline` für Skripte, `frame-ancestors`, `nosniff`, `Referrer-Policy` | `unified-inbox-app:inbox/seiten.py#RICHTLINIE` | Strengste Fassung, alles verboten außer dem Nötigen |
| PWA-13 | Keine Anfragen an fremde Server (Schriften, Skripte, Zählung); per Test gesichert | `event-planer:tests/test_auslieferung.py#test_seiten_laden_nichts_fremdes_und_kennen_ihre_texte` | Der Test hält es dauerhaft fest |
| PWA-14 | Suche nach Geheimnissen bei jeder Änderung in der CI | `unified-inbox-app:.github/workflows/geheimnisse.yml#gitleaks` | Prüft die ganze Geschichte, läuft auch wöchentlich |
| PWA-15 | Browser-Tests in der CI, mindestens Chromium und WebKit, in Handygröße; Tests dürfen nicht still ausfallen | `unified-inbox-app:tests/test_oberflaeche.py#BROWSER`; Mindestzahl: `gregor_zwanzig:.github/workflows/ci.yml#E2E_MIN_SPECS` | Drei Browser, hell und dunkel; WebKit ist die Technik des iPhones |

## Muss, wenn die App die Funktion hat

| Kennung | Merkmal | Anforderung | Vorbild | Warum dieses |
|---|---|---|---|---|
| PWA-16 | `lesen-ohne-netz` | Gespeicherte Daten tragen sichtbar „Stand von …“. Der Vorrat wird ganz oder gar nicht ersetzt, ist je Nutzer getrennt und im Alter begrenzt | ein Nutzer: `unified-inbox-app:inbox/oberflaeche/vorrat.js#ersetzen`; mehrere: `gregor_zwanzig:frontend/src/lib/pwa/datenspeicher.ts#fremdeDatenspeicherLoeschen`; Anzeige: `gregor_zwanzig:frontend/src/lib/pwa/standDokument.ts#standEinschreiben` | Kein halber Stand, kein Blick in fremde Daten |
| PWA-17 | `schreiben-ohne-netz` | Erst auf dem Gerät speichern, dann senden; jede Eingabe hat eine Kennung, doppelt senden schadet nicht | `kotoba_line:client/src/outbox.js#record`, `kotoba_line:server/src/events.js#ingestEvents` | Der Dienst erkennt Wiederholungen dauerhaft an der Kennung |
| PWA-18 | `mitteilungen` | Tipp auf die Mitteilung öffnet die passende Stelle; je Gerät abschaltbar; nichts kommt doppelt | `frieda-reist:engine/sw.vorlage.js#notificationclick`, `frieda-reist:engine/push.py#zustellen`; Adressprüfung: `event-planer:paula/push.py#erlaubt` | Ruhezeit, Warteschlange und Mail-Ersatz sind schon gelöst |
| PWA-19 | `claude` | Claude-Anbindung mit Anmeldung (OAuth); jedes Werkzeug sagt, ob es nur liest; Anleitung und Trennen in der App | `buha:src/belege/oauth.py#Oauth`, `buha:src/belege/konnektor.py#readOnlyHint`; Anleitung und Trennen: `unified-inbox-app:inbox/oberflaeche/app.js#verbinden`, `unified-inbox-app:inbox/oberflaeche/app.js#zugang` | Kürzeste vollständige Anmeldung |

## Muss bei mehreren Nutzern (Merkmal `mehrere-nutzer`)

| Kennung | Anforderung | Vorbild | Warum dieses |
|---|---|---|---|
| PWA-20 | Datenschutzseite in der App, ohne Anmeldung erreichbar | `frieda-reist:engine/anmeldung.py#datenschutz_inhalt` | Text und Betreiberangaben getrennt vom Code |
| PWA-21 | Konto selbst löschen | `frieda-reist:engine/konten.py#loeschen` | Klärt auch, was mit gemeinsamen Daten geschieht |
| PWA-22 | Eigene Daten herunterladen | `frieda-reist:engine/anmeldung.py#export_antwort` | Eine Datei, mit verständlicher Meldung bei Fehlern |
| PWA-23 | „Überall abmelden“, samt Claude-Zugängen | `frieda-reist:engine/konten.py#alle_abmelden` | Ein Schritt für Sitzungen und Konnektor |

## Soll

Fehlt es, ist das keine Lücke, die eine Auslieferung aufhält.

| Kennung | Anforderung | Vorbild | Warum dieses |
|---|---|---|---|
| PWA-24 | Hilfe zum Installieren für iPhone und Android; von selbst nur einmal, danach im Konto-Menü (BED-09) | `event-planer:paula/web/app.js#tippFaellig`, `kotoba_line:client/src/install.js#offerInstall` | Paula drängt sich nie vor den Update-Hinweis; Kotoba ist besser gekapselt, öffnet aber ein Fenster: als Karte zeigen (BED-01) |
| PWA-25 | Fehler und Hänger vom Gerät an den eigenen Dienst melden, ohne Inhalte | `kotoba_line:client/src/trace.js#startTrace`, `kotoba_line:server/src/routes/device-log.js` | Einzige Lösung, erkennt auch Hänger |
| PWA-26 | Barrierefreiheit im Browser-Test prüfen (axe) | `unified-inbox-app:tests/test_oberflaeche_anmelden_code.py#axe_modul` | Läuft in den vorhandenen Tests mit |
| PWA-27 | „Was ist neu“ in Alltagssprache | `event-planer:paula/web/app.js#notizenVon`, `kotoba_line:client/src/whats-new.js#notesSince` | Paula zeigt es schon vor dem Tipp |

## Kann

Noch in keiner App vorhanden, daher ohne Vorbild; wer es zuerst baut, wird eingetragen: PWA-28 Zahl am App-Symbol · PWA-29 Kurzbefehle am Symbol · PWA-30 Teilen in die App hinein · PWA-31 eigener Startbildschirm auf iOS.

## Bedienkonzept

Wo und wie etwas in einer Web-App erscheint, steht hier und ist keine Frage an Henning (seine Vorgabe vom 27.12.2026, henemm-infra#1035). Gilt für alle Web-Apps, am Handy und am Rechner.

- **Anwenden:** Entwürfe, die nur diese Regeln umsetzen, gehen nicht zur Auswahl an Henning. Vorgelegt wird nur, was neu ist und hier keine Regel hat.
- **Regel fehlt:** Eine reine Ortsfrage entscheidet Claude im Sinne des Konzepts und trägt sie hier nach. Passt eine Regel für eine App nicht, wird die Regel hier geändert, statt still abzuweichen. Was Henning für eine App ausdrücklich entschieden hat, bleibt dort.
- **Bestand:** Weicht eine App heute ab, ist das eine Lücke für ein Issue, kein Anlass für einen Umbau nebenbei. Das Vorbild gilt für die genannte Stelle, nicht für die ganze App. `BED-` steht nicht in `docs/pwa-standard.json`, das Prüfskript kennt nur `PWA-`.

| Kennung | Was | Regel | Vorbild |
|---|---|---|---|
| BED-01 | Hinweis, der warten kann (Neue Version, Installieren, Tipp, Angebot) | Karte am unteren Rand, über der Navigation: Titel, ein Satz, höchstens zwei Knöpfe. „Später“ blendet aus; eine neue Version meldet sich beim nächsten Öffnen wieder, alles andere nicht | `event-planer:paula/web/app.js#hinweisZeichnen`, `event-planer:paula/web/app.css#.neu` |
| BED-02 | Mehrere Hinweise | Nie zwei zugleich, nie über einem offenen Fenster oder ungespeicherten Eingaben (PWA-04). Rangfolge: Neue Version, „Aktualisiert“, Installieren, übrige Angebote | `event-planer:paula/web/app.js#tippFaellig`, `event-planer:paula/web/app.js#eingabeOffen` |
| BED-03 | Zustand, der anhält (ohne Netz, Dienst gestört) | Schmale Zeile oben unter der Kopfzeile, nicht schließbar, verschwindet von selbst; keine Karte | `event-planer:paula/web/app.js#netzZeigen` |
| BED-04 | Bestätigung einer Handlung („Archiviert“) | Kurze Zeile am unteren Rand, verschwindet nach einigen Sekunden, mit „Rückgängig“, wo es geht. Sie darf kurz über einer Karte liegen | `unified-inbox-app:inbox/oberflaeche/app.js#hinweisZeigen` |
| BED-05 | Fehler einer Eingabe oder Handlung | Direkt am Feld oder Knopf, bleibt bis zur Lösung, mit „Nochmal“, wo es hilft; nie als Fenster | `unified-inbox-app:inbox/oberflaeche/hinweise.js#ort` |
| BED-06 | Rückfrage | Nur vor Unumkehrbarem und vor dem Verlust von Eingaben: Fenster in der Mitte, der Knopf nennt die Folge, der Fokus liegt auf der folgenlosen Wahl. Umkehrbares geschieht sofort, mit „Rückgängig“ (BED-04). Kein `confirm()` des Browsers | `event-planer:paula/web/app.js#verlassen`; Fokus: `unified-inbox-app:inbox/oberflaeche/app.js#pflegeBlatt` |
| BED-07 | Fenster und Blätter | Öffnen sich nur, wenn der Nutzer tippt, nie von selbst. Am Rechner in der Mitte, am Handy als Blatt von unten; Titel links, Schließen rechts, Esc schließt. Nie zwei Blätter übereinander, nur eine Rückfrage darf darüber liegen | `event-planer:paula/web/app.js#oeffnen`, `event-planer:paula/web/app.css#dialog` |
| BED-08 | Kopfzeile | Links Name oder Titel, rechts höchstens Hilfe/Tastenkürzel und ganz außen Konto. Suche, Filter und Ansichtswahl stehen bei der Liste | `buha:src/belege/web/index.html#tasten`; Ort rechts oben: `unified-inbox-app:inbox/oberflaeche/app.js#kopfSetup` |
| BED-09 | Seltene Funktionen | Im Konto-Menü hinter einem runden Knopf oben rechts, in dieser Reihenfolge: Einstellungen (Mitteilungen, Sprache, Darstellung), Claude-Verbindungen, Geräte und Zugänge, Als App installieren, Was ist neu, eigene Daten und Datenschutz, Abmelden, Konto löschen, zuletzt Version mit „Nach neuer Version suchen“. Kein eigener Punkt in der Navigation | `event-planer:paula/web/app.js#einstellungen`, `event-planer:paula/web/app.js#versionBlock` |
| BED-10 | Navigation zwischen Bereichen | Am Handy schwebende Leiste unten, Symbol über dem Wort, höchstens sechs Punkte. Am Rechner Seitenleiste links; bis drei Bereiche darf die Leiste unten bleiben. Bei nur einem Bereich keine Leiste | `unified-inbox-app:inbox/oberflaeche/app.js#rahmen`; bis drei Bereiche: `buha:src/belege/web/app.css#.top nav` |
| BED-11 | Suche und Filter | Als Feld über der Liste, die sie betreffen. Eine Suche über alles ist ein eigener Bereich der Navigation | `buha:src/belege/web/index.html#aufSuche`; über alles: `unified-inbox-app:inbox/oberflaeche/app.js#seiteSuche` |
| BED-12 | Neues anlegen | Am Handy runder Plus-Knopf unten rechts, über der Navigation; Karten aus BED-01 verdecken ihn nicht. Am Rechner ein Feld oder Knopf an der Liste | `event-planer:paula/web/index.html#fab` |
| BED-13 | Handlungen an einem Eintrag | Häufige als sichtbare Knöpfe am Eintrag, seltene hinter „⋯“. Wischen und Tasten sind nur Abkürzungen, nie der einzige Weg | `unified-inbox-app:inbox/oberflaeche/app.js#handgriffLeiste`, `unified-inbox-app:inbox/oberflaeche/app.js#vorgangMenue` |
| BED-14 | Einzelheiten zu einem Eintrag | Am Handy eigene Ansicht mit „Zurück“ oben links, am Rechner neben der Liste | `unified-inbox-app:inbox/oberflaeche/app.js#seiteGeteilt`, `buha:src/belege/web/index.html#zurueck` |
| BED-15 | Knöpfe | Je Ansicht, Karte oder Fenster ein gefüllter Hauptknopf, rechts; „Später“ und „Abbrechen“ zurückhaltend links davon. Speichern bleibt im Bild (PWA-09) | `event-planer:paula/web/index.html#neu-zeile` |
| BED-16 | Leere Liste | Ein Satz an Stelle der Liste, dazu der Weg zum ersten Eintrag, wenn es einen gibt | `unified-inbox-app:inbox/oberflaeche/hinweise.js#leerstelle` |
| BED-17 | Erlaubnis für Mitteilungen | Die Frage des Browsers kommt erst nach dem Einschalten im Konto-Menü, nie beim Start. Apps, die vor allem am Rechner benutzt werden, brauchen keine Mitteilungen aufs Handy | `event-planer:paula/web/app.js#erinnerungen` |

## Merkmale und Ausnahmen je Projekt

Jedes Projekt führt `docs/pwa-standard.json`. `merkmale` nennt, welche bedingten Funktionen die App hat (`lesen-ohne-netz`, `schreiben-ohne-netz`, `mitteilungen`, `claude`, `mehrere-nutzer`); nur deren Anforderungen gelten. `ausnahmen` nennt bewusste Abweichungen:

```json
{
  "fassung": 1,
  "merkmale": ["lesen-ohne-netz", "mehrere-nutzer"],
  "ausnahmen": [
    {
      "kennung": "PWA-03",
      "grund": "Lädt die neue Version erst nach dem Tipp, um unterwegs Datenvolumen zu sparen.",
      "seit": "2026-12-27",
      "beleg": "henemm-infra#1022"
    }
  ]
}
```

- Alle vier Felder sind Pflicht. `beleg` verweist auf Issue oder ADR mit der Entscheidung. `fassung` ist die Fassung dieses Standards, gegen die das Projekt zuletzt abgeglichen wurde.
- Das Beispiel ist echt: `gregor_zwanzig` darf bei PWA-03 so abweichen (Festlegung vom 27.12.2026), alle anderen laden vorher.
- Ausnahmen, die Henning merkt (sichtbares Verhalten, Zugang, Umgang mit Daten), entscheidet er; technische entscheidet Claude.
- Die Projekt-Repos sind öffentlich: Der Grund beschreibt die Entscheidung, nie eine Schwachstelle.

## Cloud-Sitzungen

Sie lesen weder `~/.claude/` noch `henemm-infra`. Deshalb liegt in jedem Projekt eine unveränderte Kopie dieser Datei unter `docs/pwa-standard.md`, und die CLAUDE.md des Projekts verweist darauf:

> **PWA-Standard:** Vor jeder Arbeit an der Web-App `docs/pwa-standard.md` lesen (Kopie aus henemm-infra, hier nicht ändern) und die Vorbilder daraus übernehmen. Merkmale und bewusste Ausnahmen stehen in `docs/pwa-standard.json`.

## Pflege

Findet oder baut ein Projekt eine bessere Lösung, wird das Vorbild hier ersetzt. Jede Änderung an Anforderungen erhöht die Fassung; danach `scripts/claude-global-verteilen.sh` und die Kopien der Projekte erneuern.
