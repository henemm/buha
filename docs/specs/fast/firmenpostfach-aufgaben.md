# Mini-Spec: Firmenpostfach-Anhänge unter Aufgaben archivieren und Abruf einschalten

Issue: #260 (Schritt 2 von 2 zu #255, Epic #14). Workflow: `issue-260-firmenpostfach-aufgaben`, Fast Track.

## Problem und Ziel

Seit #255 kann der tägliche Lauf das Firmenpostfach per IMAP lesen und merkt unklare Anhänge mit einer Kennung
`imap:<ordner>:<uidvalidity>:<uid>` vor. Ansehen und Archivieren unter „Aufgaben“, `belege entscheiden --nimm` und
`belege relevanz --messen` holen den Anhang aber nur aus Gmail; ein vorgemerkter Anhang aus dem Firmenpostfach ließe
sich weder ansehen noch archivieren. Deshalb ist `[imap]` auf dem Server noch nicht gesetzt.

Nach diesem Schritt holt jeder dieser Wege den Anhang über die Weiche `imap.hole_vorgemerkt` aus dem richtigen
Postfach, Belege aus dem Firmenpostfach tragen in der Belegliste das Mail-Zeichen, und der Abruf ist auf dem Server
eingeschaltet.

## Grundlage

- Freigabe: #255 „Möglichkeit 1“ (Leitstand 27.12.2026), #260 als zweiter Teil derselben Freigabe; ADR-0035
  (Firmenpostfach direkt per IMAP, nur lesend).
- Bausteine aus #255: `imap.hole_vorgemerkt`, `imap.Bedarf`, `imap.IMAPFEHLER`, `imap.PRAEFIX`, Attrappe `FakeImap` in
  `tests/test_imap.py`.

## Scope

App-Code rund 60 Zeilen:

| Datei | Änderung |
|---|---|
| `src/belege/vorlage.py` | `archiviere(…, postfach=None)` holt über `imap.hole_vorgemerkt` statt `gmail.hole` |
| `src/belege/cli.py` | `_nimm_vorgemerkte` und `_relevanz_messen` über die Weiche, IMAP-Fehler wie in `cmd_relevanz` |
| `src/belege/dienst.py` | `_hole` und `_archivieren` über die Weiche; Gmail nur bauen, wenn die Kennung aus Gmail ist; `app_bauen(…, firmenpostfach=None)` |
| `src/belege/web/app.js` | Mail-Zeichen auch für `quelle === 'imap'` |
| `src/belege/texte_de.py` | `quelle.imap` = „Firmenpostfach“ |
| `scripts/taeglicher-lauf.sh` | Fehler von `belege imap` hält die übrigen Schritte nicht an, verhindert aber den Erfolgsstempel |

Doku: `docs/einrichtung.md` (Abschnitt 6 und 7), ADR-0035 (Nachtrag zur Fehlerbehandlung im Lauf), README falls dort
„nur Gmail“ steht. Tests (zählen nicht): `tests/test_vorlage.py`, `tests/test_dienst.py`, `tests/test_imap.py`,
`tests/test_taeglicher_lauf.py`, `tests/test_oberflaeche.py`; nur erfundene Daten.

Betrieb (kein Code): auf dem Server ein eigenes Anwendungspasswort für das Firmenpostfach, Passwortdatei mit Rechten
600, `[imap]` in `config.toml`, erst `belege imap --trocken`, dann ein echter Lauf; geprüft wird nur lesend, Zahlen
bleiben auf dem Server.

Nicht dabei: Nachsuche und Recherche im Firmenpostfach (`recherche.py`, `nachsuche.py` bleiben bei Gmail),
Weiterleitung.

## Festlegungen

**Weiche überall.** Wo ein vorgemerkter Anhang erneut geholt wird, entscheidet allein die Kennung: beginnt sie mit
`imap:`, kommt er aus dem Firmenpostfach, sonst aus Gmail. Die Prüfsumme muss passen; sonst „nicht mehr gefunden“
wie bisher.

**`vorlage.archiviere(zustand, h, service, archiv, index_pfad, postfach=None)`.** `postfach` ist ein `imap.Bedarf`
(oder eine gleichwertige Funktion, die eine Verbindung liefert). Ohne `postfach` und mit `imap:`-Kennung meldet die
Weiche „Firmenpostfach nicht eingerichtet“ (`imap.Fehler`). Der Anhang bleibt dann offen, nichts wird archiviert.

**Web-App.** `_hole` und `_archivieren` bauen den Gmail-Dienst nur für Gmail-Kennungen; ein gestörtes Gmail stört
Anhänge aus dem Firmenpostfach also nicht und umgekehrt. Für `imap:`-Kennungen öffnet die Anfrage eine eigene
Verbindung (`imap.Bedarf(konfig.imap)`, im Test die Fabrik `firmenpostfach`) und schließt sie am Ende der Anfrage.
Fehler des Firmenpostfachs (nicht erreichbar, Anmeldung falsch, `[imap]` fehlt) ergeben wie bei Gmail
503 `{"fehler": "postfach"}`; die Mail gibt es nicht mehr: 410 `{"fehler": "weg"}`. Meldungen nennen nie Passwort oder
Mail-Inhalte.

**`belege entscheiden --nimm`.** Wie bisher, aber über die Weiche; die IMAP-Verbindung entsteht erst beim ersten
`imap:`-Eintrag und wird am Ende geschlossen. Scheitert das Firmenpostfach: eine Zeile
„Fehler beim Lesen des Firmenpostfachs: <Art>“ auf stderr, Exit 1, schon archivierte Einträge bleiben archiviert, der
Rest bleibt offen.

**`belege relevanz --messen`.** Gruppe a nimmt archivierte Belege mit `quelle` „gmail“ oder „imap“; die Kennung ist
`quell_id` ohne den letzten Teil nach „/“ (`rsplit("/", 1)[0]`, weil Ordnernamen im Firmenpostfach „/“ enthalten
können). Beide Gruppen holen über die Weiche.

**Belegliste.** `quelle === 'imap'` zeigt das Mail-Zeichen wie Gmail; in den Angaben des Belegs steht als Herkunft
„Firmenpostfach“.

**Täglicher Lauf (Entscheidung Tech Lead, Hinweis aus #255).** `belege imap` ist eine zweite, unabhängige Quelle.
Scheitert sie (Exit ≠ 0 oder Zeitgrenze), laufen `finom`, `nachsuchen`, `zuordnen`, `kontieren`, `relevanz` und am
Monatsersten `pruefen` trotzdem; am Ende gibt es keinen Erfolgsstempel, das Skript meldet
„Firmenpostfach nicht gelesen, kein Erfolgsstempel.“ und endet mit Exit 1. Begründung: Zuordnung, Kontierung und
Relevanz hängen nicht vom Firmenpostfach ab; ein Ausfall des eigenen Mailservers soll nicht einen ganzen Tag Gmail-
und Bankarbeit kosten, der Alarm über den fehlenden Stempel bleibt. Ein Fehler von `belege gmail` hält den Lauf
weiter sofort an (unverändert, ADR-0026). Alternative verworfen: alles bleibt bei `set -e` (einfacher, aber ein
Mailserver-Ausfall hält dann auch Bank und Zuordnung an).

Sichtbarer Text, neu: `quelle.imap` → „Firmenpostfach“.

## Acceptance Criteria

- **AC-1:** Given eine Merkliste mit einem offenen Anhang mit `imap:`-Kennung und eine `FakeImap` mit dieser Mail /
  When `vorlage.archiviere` mit `postfach` läuft / Then liegt der Anhang im Archiv (Manifest `quelle` „imap“), er ist
  aus der Merkliste gestrichen, und Gmail wurde nicht gefragt.
- **AC-2:** Given derselbe Anhang, aber ohne `postfach` / When `vorlage.archiviere` läuft / Then `imap.Fehler`, nichts
  im Archiv, der Anhang bleibt offen.
- **AC-3:** Given BuHa mit einem offenen `imap:`-Anhang und einem Gmail-Dienst, dessen Aufbau scheitert / When
  `GET /api/aufgaben/<h>/datei` / Then 200 mit genau den Bytes des Anhangs; die IMAP-Verbindung ist danach geschlossen.
- **AC-4:** Given derselbe Anhang / When `POST …/archivieren` / Then 200, der Anhang ist archiviert und nicht mehr
  offen.
- **AC-5:** Given ein `imap:`-Anhang, dessen Mail im Firmenpostfach fehlt (oder UIDVALIDITY geändert) / When ansehen
  oder archivieren / Then 410 `weg`; ist das Firmenpostfach nicht erreichbar oder `[imap]` fehlt: 503 `postfach`; der
  Anhang bleibt offen, die Antwort enthält kein Passwort.
- **AC-6:** Given ein Gmail-Anhang / When ansehen und archivieren / Then wie bisher, keine IMAP-Verbindung.
- **AC-7:** Given `belege entscheiden --nimm <h>` für einen `imap:`-Anhang / When das Firmenpostfach erreichbar ist /
  Then archiviert, Exit 0; ist es nicht erreichbar: Zeile auf stderr ohne Passwort, Exit 1, Anhang bleibt offen.
- **AC-8:** Given ein archivierter Beleg mit `quelle` „imap“ und Ordnername mit „/“ / When `belege relevanz --messen` /
  Then wird er in Gruppe a über das Firmenpostfach geholt und gezählt.
- **AC-9:** Given BuHa mit einem Beleg `quelle` „imap“ in der Belegliste / When die Liste erscheint / Then trägt die
  Zeile das Mail-Zeichen, und die Angaben nennen als Herkunft „Firmenpostfach“.
- **AC-10:** Given der tägliche Lauf mit einem `belege`-Ersatz, bei dem `imap` mit Exit 1 endet / When das Skript
  läuft / Then laufen `finom`, `nachsuchen`, `zuordnen`, `kontieren` und `relevanz` trotzdem, der Stempel wird nicht
  erneuert, Exit 1; endet `gmail` mit Exit 1, läuft danach nichts mehr (wie bisher).
- **AC-11 (nachgelagert):** Given der Server / When `[imap]` gesetzt und ein echter Lauf von `belege imap` gelaufen ist / Then endet
  er mit 0, die Passwortdatei hat Rechte 600 und gehört dem Dienstnutzer, und der nächste tägliche Lauf erneuert den
  Stempel (Beleg nur qualitativ im Issue, keine Zahlen).
