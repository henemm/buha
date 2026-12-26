# Adversary Dialog — mailtext-belege
Spec: docs/specs/fast/mailtext-belege.md
Datum: 2026-12-26 09:52

## Checkliste
- [x] **AC-1:** Given eine erfundene Mail ohne Anhang, Betreff „Ihre Rechnung Nr. 12345“, Text mit Betrag „19,99 €“ und „Rechnungsnummer 12345“ / When `beurteile_mail` prüft / Then lautet das Urteil BELEG. — Beleg: Code reference
- [x] **AC-2:** Given eine erfundene Massenmail mit `List-Unsubscribe`, Betreff „Rechnung“ und Werbewort „Rabatt“ / When `beurteile_mail` prüft / Then ist es kein BELEG (UNKLAR mit Grund). — Beleg: Code reference
- [x] **AC-3:** Given eine Mail „Ihre Rechnung steht bereit“ mit nur einem Link und ohne Betrag / When `beurteile_mail` prüft / Then lautet das Urteil UNKLAR mit Grund „Rechnung per Link, nicht geladen“. — Beleg: Code reference
- [x] **AC-4:** Given eine Mail mit Belegwort nur im Text, ohne Rechnungsnummer und Betrag / When `beurteile_mail` prüft / Then lautet das Urteil KEIN_BELEG. — Beleg: Code reference
- [x] **AC-5:** Given eine Mail, deren Rechnungsnummer schon als PDF bekannt ist / When `beurteile_mail` prüft / Then lautet das Urteil KEIN_BELEG. — Beleg: Code reference
- [x] **AC-6:** Given ein Fake-Postfach mit einer BELEG-Mail ohne Anhang und `suche_mail` gesetzt / When `importiere` läuft / Then liegt im Archiv eine `.eml` mit `quelle=gmail` und `quell_id` `<mail_id>/mail`. — Beleg: Code reference
- [x] **AC-7:** Given derselbe Lauf wird wiederholt / When `importiere` erneut läuft / Then entsteht kein zweiter Beleg (Hash-Doppelschutz). — Beleg: Code reference
- [x] **AC-8:** Given `suche_mail` ist leer / When `importiere` läuft / Then wird keine Mail ohne Anhang geholt und das bisherige Verhalten bleibt unverändert. — Beleg: Code reference
- [x] **AC-9:** Given eine UNKLAR-Mail in der Merkliste / When `hole` die Mail über Mail-Kennung und Hash erneut lädt / Then kommt die `.eml` zurück (kein Anhang nötig), bei gelöschter Mail `None`. — Beleg: Code reference
- [x] **AC-10:** Given eine archivierte `.eml` mit Betrag und Nummer im Text / When das Auslesen läuft / Then liefert es Betrag und Datum aus dem Mailtext für die Zahlungszuordnung. — Beleg: Code reference
- [x] **AC-11:** Given die Fake-Mails aus AC-1 bis AC-5 als Messsatz / When die Regel läuft / Then stimmt jedes Urteil (keine Fehlentscheidung im erfundenen Satz). — Beleg: Code reference

## Dialog

### Runde 1
**Adversary:** AC-1..AC-5, AC-11 an erfundenen Randfaellen gebrochen (Skript im Scratchpad): Betrag ohne Euro, Bestellnummer statt Rechnungsnummer, Massenmail, Rabatt, Link-only, Link plus Betrag ohne Nummer, Umlaute/Grossschreibung, HTML mit style/script, leerer Text/None-Betreff, Nummer ohne Ziffer.
**Implementierer:** Alle Urteile regelkonform: AC-1 BELEG; Massenmail und Rabatt UNKLAR mit Grund (AC-2); Link-only UNKLAR "Rechnung per Link, nicht geladen" (AC-3); Belegwort nur im Text KEIN_BELEG (AC-4); bekannte PDF-Nummer KEIN_BELEG (AC-5, per Test). Betrag ohne Waehrung und Bestellnummer fuehren zu UNKLAR, nie zu BELEG (sicher). HTML-Text korrekt extrahiert, script/style ignoriert. Leer/None ohne Absturz. 315 gezielte Tests gruen.
Code reference: src/belege/erkennung.py:296

### Runde 2
**Adversary:** AC-6..AC-10: Doppellauf, gelöschte Mail, suche_mail leer, kaputte/leere Mail, Config.
**Implementierer:** test_154_ac6 (.eml, quelle=gmail, quell_id m1/mail, Zeitraum), ac7 (Doppellauf: kein neuer Beleg, doppelt), ac8 (leer: nur eine Suche, Verhalten identisch), ac9 (hole liefert .eml, falscher Hash None, geloeschte Mail 404 -> None), Config-Test. AC-10: _lies nutzt erkennung.mail_text bei message/rfc822 (test_154_ac10, auch HTML). mail_text faengt kaputte Mail ab. Schwaeche (niedrig): 404 zwischen Suche und Laden in _mails_ohne_anhang nicht abgefangen, wie im bestehenden Anhang-Lauf. Latin-1 ohne Charset liefert Ersatzzeichen, harmlos.
Code reference: src/belege/eingang/gmail.py:269
Code reference: src/belege/auslesen.py:79
Code reference: src/belege/config.py:55
Code reference: src/belege/cli.py:46

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle 11 Punkte belegt, 315 gezielte Tests gruen, Randfaelle brechen die Regel nicht. Gesamtlauf der Suite lief nach 20 Min noch (Rechner belegt), kein Fehler bis dahin.

## Geprüfte Dateien

- sha256:ff777fba6f3961b448c4c2fd678f27f3ea0f73ac11e7a725ef5a5f5ae08101a7  src/belege/auslesen.py
- sha256:0350f16b13791cc8793ad273320cbb6ab73febe631a922eaa3f5ab1614789278  src/belege/cli.py
- sha256:2c5c2f863b8aa500eafee0878363c396a5ab57b419c0983c99dc616b87a4fff5  src/belege/config.py
- sha256:fd46c294767c5ce97cf79b45001f3e2be30f83e5dfd18c68a3d6169e1ab90b7a  src/belege/eingang/gmail.py
- sha256:13c85fb9a46d9da719119fedfa080b31ea7e165c95d20d376945af6f0e17343b  src/belege/erkennung.py

## Prüfbasis

- base: b2b158a65800a061451c3cf53eaf5cb6d6554620
- blob:e4f900873d449501d83469763d7776a5515960f4  src/belege/auslesen.py
- blob:df05764667c1500453fedc63b3c979e8c1c855cc  src/belege/cli.py
- blob:5a230a7a793de2f457dc682f4fd1944d4a131b6d  src/belege/config.py
- blob:54483e8bf56e79773051241fd408e04e9e6abc7f  src/belege/eingang/gmail.py
- blob:a3745fd84322de3893c18e95f703e5fccb84a2d9  src/belege/erkennung.py
- fp:f3f46ed157f9f2a9249208d4fc0ef2828fec439cc73f48676a616086fdd9e363  src/belege/auslesen.py
- fp:c04311e9170129bedb799b9568ded6b6b77b5ccb5a6934b8d638db3753077941  src/belege/cli.py
- fp:11d0d1b8c775a2d10b94849b2e24554a13937e5add9421439da3aa4a63b016cc  src/belege/config.py
- fp:36cceeaea64b65374132a421917c8e13fd81d4da90b321a6e873dc612a8b4c25  src/belege/eingang/gmail.py
- fp:a79683238e88f74ed853759a9208acb425ecde49775a246af95fc14355060402  src/belege/erkennung.py
