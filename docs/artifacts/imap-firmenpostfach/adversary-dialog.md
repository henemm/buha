# Adversary Dialog — imap-firmenpostfach
Spec: docs/specs/fast/imap-firmenpostfach.md
Datum: 2026-12-27 18:55

## Checkliste
- [x] **AC-1:** Given ein Firmenpostfach mit einer Mail samt PDF-Rechnung (Regeln erkennen sie als Beleg) / When `belege imap` läuft / Then liegt das PDF im Archiv mit `quelle = "imap"` und Kennung `imap:INBOX:<uidvalidity>:<uid>/<teil>`, der Lauf meldet „1 neu archiviert“. — Beleg: 191 passed, 0 failed
- [x] **AC-2:** Given dieselbe Mail ist schon archiviert oder ihre Prüfsumme steht im DATEV-Bestand oder in der Weglass-Liste / When `belege imap` erneut läuft / Then wird nichts doppelt oder neu archiviert (schon vorhanden, DATEV-Bestand ausgelassen, Weggelassenes bleibt weg). — Beleg: 191 passed, 0 failed
- [x] **AC-3:** Given eine Mail mit einem Anhang, den die Regeln nicht sicher einordnen / When `belege imap` läuft / Then steht er in der Merkliste als offen mit Kennung `imap:…`, Absender, Betreff, Datum, mit Relevanzurteil, wenn die Relevanzstufe an ist; ins Archiv kommt er nicht. — Beleg: 191 passed, 0 failed
- [x] **AC-4:** Given eine Mail ohne Anhang mit „Rechnung“ im Betreff und eine ohne Anhang ohne Stichwort / When `belege imap` läuft / Then wird nur die erste als ganze Mail (`.eml`, Teil `mail`) beurteilt, die zweite gar nicht; „Rechnungsnummer“ allein zählt nicht als Stichwort. — Beleg: 191 passed, 0 failed
- [x] **AC-5:** Given ein Firmenpostfach / When `belege imap` läuft / Then öffnet er jeden Ordner nur mit `EXAMINE`, holt nur mit `BODY.PEEK[]`, sendet nie `STORE`, `COPY`, `MOVE`, `EXPUNGE`, `DELETE` oder `SELECT`, und liest nur die eingestellten Ordner. — Beleg: 191 passed, 0 failed
- [x] **AC-6:** Given ein erster erfolgreicher Lauf am Tag X / When der nächste Lauf startet / Then sucht er Mails ab X minus drei Tage (`SINCE`), mit `--seit` ab dem angegebenen Tag; der Stempel `imap_letzter_lauf` wird nur nach vollständigem Lauf ohne `--trocken` gesetzt; mit `--trocken` ändern sich Archiv, Merkliste und Zustand nicht. — Beleg: 191 passed, 0 failed
- [x] **AC-7:** Given kein Abschnitt `[imap]` in `config.toml` / When `belege imap` läuft / Then meldet er „Firmenpostfach nicht eingerichtet“, verbindet sich nicht und endet mit 0; der tägliche Lauf läuft weiter. — Beleg: 191 passed, 0 failed
- [x] **AC-8:** Given das Postfach ist nicht erreichbar oder die Anmeldung scheitert / When `belege imap` läuft / Then endet er mit Fehlercode ungleich 0, nennt nur die Art des Fehlers (nie Passwort, nie Mailinhalte), speichert keinen neuen Stempel, und der tägliche Lauf setzt keinen Erfolgsstempel. — Beleg: 191 passed, 0 failed
- [x] **AC-9:** Given die Passwortdatei ist für andere als den Eigentümer lesbar oder fehlt / When `belege imap` läuft / Then bricht er vor der Anmeldung mit einer Meldung ohne Passwort ab und ändert nichts. — Beleg: 191 passed, 0 failed
- [x] **AC-10:** Given ein offener Firmenpostfach-Anhang ohne Relevanzmarke / When `belege relevanz` läuft / Then wird er über die Weiche aus dem Firmenpostfach geholt und beurteilt; gibt es die Mail nicht mehr, zählt er als „nicht mehr im Postfach“ und der Lauf bricht nicht ab; Gmail-Einträge laufen wie bisher. — Beleg: 191 passed, 0 failed
- [x] **AC-11:** Given bestehende Gmail-Läufe / When `belege gmail`, `nachsuchen`, `relevanz` laufen / Then ist ihr Verhalten unverändert (alle bisherigen Tests grün), archivierte Gmail-Belege tragen weiter `quelle = "gmail"`. — Beleg: 191 passed, 0 failed

## Dialog

### Runde 1
**Adversary:** Nachprüfung F001/F002. Gezielter Lauf: 191 passed, 0 failed. Versuch, die Fixes zu brechen.
**Implementierer/Befund:** F001: hole_vorgemerkt wandelt IMAP4.error/OSError nur im imap:-Zweig in Fehler; der Gmail-Zweig steht vor dem try, Gmail-Fehler bleiben unverändert. Postfach() (Bedarf, erster Verbindungsaufbau) liegt im try; verbinde wirft schon Fehler (durchgereicht, da Fehler weder IMAP4.error noch OSError ist), Netzfehler dort -> Fehler; cmd_relevanz fängt IMAPFEHLER, Exit 1. Meldung nur Typname. F002: eigener Versuch utf7: '' -> '', 'Entwürfe' -> 'Entw&APw-rfe', 'a&b' -> 'a&-b', Emoji -> '&2D3eAA-', Tab -> '&AAk-', CJK ok; Rundlauf-Dekodierung stimmt in allen Fällen, Ergebnis immer ASCII. Einzelner Surrogat-Codepunkt wirft UnicodeEncodeError, aus TOML aber nicht erzeugbar (UTF-8). Kennung behält lesbaren Namen, hole() vergleicht über _oeffne mit demselben Namen. AC-5 (EXAMINE weiter readonly), AC-8, AC-10, AC-11 durch grünen Lauf und unveränderte cli/gmail-Logik nicht gebrochen. Keine neuen Befunde.
Code reference: src/belege/eingang/imap.py:88
Code reference: src/belege/eingang/imap.py:201
Code reference: src/belege/cli.py:268
Code reference: src/belege/config.py:190
Code reference: src/belege/eingang/gmail.py:350

### Runde 2
**Adversary:** Gesamtgegenprüfung AC-1..AC-11 nach Fix-Stand. Gezielter Lauf test_imap/gmail/relevanz/taeglicher_lauf/cli/nachsuche: 191 passed, 0 failed. Täglicher Lauf: scripts/taeglicher-lauf.sh hat set -e, imap steht direkt nach gmail und vor finom, touch STEMPEL erst nach allen Schritten; schlägt imap fehl (Exit 1) endet das Skript vor dem Erfolgsstempel (Tests test_ac8_taeglicher_lauf_imap_fehler_setzt_keinen_erfolgsstempel, ..._ruft_imap_direkt_nach_gmail, test_taeglicher_lauf Reihenfolge gmail,imap,finom,...). Ohne [imap] Exit 0 (test_ac7), Lauf geht weiter.
**Implementierer:** AC-6: cmd_imap setzt imap_letzter_lauf nur nach vollem Lauf, nicht bei --trocken (return 0 vor Stempel/Speichern, kein vorlage.aktualisiere), nicht bei Lücke durch --seit (schliesst_an); Fehler im Abruf -> return 1 vor Stempel; Tests test_ac6_* (SINCE = letzter Lauf minus 3 Tage, --seit, Lücke, trocken ändert nichts) grün. AC-5/AC-8/AC-10/AC-11: EXAMINE readonly mit utf7-Ordnername, Netzfehler im Abruf und in relevanz kontrolliert Exit 1 ohne Traceback und ohne Passwort, Gmail-Zweig der Weiche unverändert, quelle bleibt "gmail". AC-1..4, AC-9 unverändert grün. Keine neuen Befunde.
Code reference: scripts/taeglicher-lauf.sh:21
Code reference: src/belege/cli.py:95
Code reference: src/belege/eingang/imap.py:201

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

F001 und F002 behoben, keine Regression, 191 Tests grün.

## Geprüfte Dateien

- sha256:7a663c03a36647cd8ab3dce94cc30f5b67eba7bdf80ff7e6a36d4cfc085588ce  src/belege/cli.py
- sha256:55f07844f7f8bb1e088a6cff0716fe64941d9926b7eef386aaf799d4ff409723  src/belege/config.py
- sha256:8597a93c211545cfc0e49c3a7b9e48727ae48317e6d778c63cd126a6382bd18c  src/belege/eingang/gmail.py
- sha256:f06874c134d978261bea6edf1c4866907f982e74b306124b8ec7e8e76e60b0d8  src/belege/eingang/imap.py

## Prüfbasis

- base: b88aeb6a1a9cb4b31b686094f94ed1793c4ed59f
- blob:ac48a19d4b6bded9eca95c0f7be7c3c2e12ffb2e  src/belege/cli.py
- blob:601186a029e04b7713acd6a86b8dedd8bc7fb3a5  src/belege/config.py
- blob:bf2e1b725d277be50a81ebf33f26257c25672a8b  src/belege/eingang/gmail.py
- blob:a7fa020f393f33081850426ec8a3068307b15f3d  src/belege/eingang/imap.py
- fp:f11faaa8c1dec31ba5993bdc56d2440c715725ec23c1140859998e42c6a5684c  src/belege/cli.py
- fp:49c170b3e0cd6627c4fb7b0d062c7d2f21ba7a63081782c9ff11ba78d48e92bd  src/belege/config.py
- fp:2092dff9db8701fab18edeeb887417c8be93564db39ec14bb48ccaf38af7c1a9  src/belege/eingang/gmail.py
- fp:da599e8c55b28a2f91257dd92142e337c34a23ba62529f72548ab5af9c6062fd  src/belege/eingang/imap.py

## Verdict
**VERIFIED**

Nach Fix-Stand 191 Tests grün, alle AC über zwei Runden belegt, keine offenen Befunde.

## Geprüfte Dateien

- sha256:4ce969693b80dd589974838c70049c7460f24403ca549da818616b379b331ae5  scripts/taeglicher-lauf.sh
- sha256:7a663c03a36647cd8ab3dce94cc30f5b67eba7bdf80ff7e6a36d4cfc085588ce  src/belege/cli.py
- sha256:55f07844f7f8bb1e088a6cff0716fe64941d9926b7eef386aaf799d4ff409723  src/belege/config.py
- sha256:8597a93c211545cfc0e49c3a7b9e48727ae48317e6d778c63cd126a6382bd18c  src/belege/eingang/gmail.py
- sha256:f06874c134d978261bea6edf1c4866907f982e74b306124b8ec7e8e76e60b0d8  src/belege/eingang/imap.py

## Prüfbasis

- base: b88aeb6a1a9cb4b31b686094f94ed1793c4ed59f
- blob:5c03a83a808bce18943192b05e0c116fbfb8d844  scripts/taeglicher-lauf.sh
- blob:ac48a19d4b6bded9eca95c0f7be7c3c2e12ffb2e  src/belege/cli.py
- blob:601186a029e04b7713acd6a86b8dedd8bc7fb3a5  src/belege/config.py
- blob:bf2e1b725d277be50a81ebf33f26257c25672a8b  src/belege/eingang/gmail.py
- blob:a7fa020f393f33081850426ec8a3068307b15f3d  src/belege/eingang/imap.py
- fp:a2fe5f603c31fe532141a10ab12061478e0a52ee4d6ea0137a090079530e6083  scripts/taeglicher-lauf.sh
- fp:f11faaa8c1dec31ba5993bdc56d2440c715725ec23c1140859998e42c6a5684c  src/belege/cli.py
- fp:49c170b3e0cd6627c4fb7b0d062c7d2f21ba7a63081782c9ff11ba78d48e92bd  src/belege/config.py
- fp:2092dff9db8701fab18edeeb887417c8be93564db39ec14bb48ccaf38af7c1a9  src/belege/eingang/gmail.py
- fp:da599e8c55b28a2f91257dd92142e337c34a23ba62529f72548ab5af9c6062fd  src/belege/eingang/imap.py
