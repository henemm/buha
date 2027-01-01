# Entscheidungen des Betreibers (ADR)

Hier steht, was der Betreiber entschieden hat. **Vor jeder Frage an den Betreiber diesen Ordner lesen.** Was hier entschieden ist, wird nicht gefragt, sondern befolgt. Neue Betreiber-Entscheidungen bekommen im selben Zug eine ADR (Vorlage: [0000-vorlage.md](0000-vorlage.md), nächste freie Nummer). Nur der Betreiber hebt eine ADR auf.

Technische Entscheidungen zum Aufbau stehen weiter in [../architektur.md](../architektur.md), Abschnitt „Entscheidungen“.

| Nr. | Entscheidung | Datum |
|---|---|---|
| [0001](0001-echte-belege-lesen.md) | Echte Belege lesen und daraus lernen | 2026-12-22 |
| [0002](0002-datev-bestand-nur-lernmaterial.md) | DATEV-Bestand nur als Lernmaterial | 2026-12-21 |
| [0003](0003-buha-einzelnutzer-mail-ueber-stalwart.md) | BuHa hat genau einen Nutzer, Anmeldecode über den eigenen Mailserver | 2026-12-22 |
| [0004](0004-buha-desktop-zuerst.md) | BuHa für den Desktop bauen, Handy nur zur Not | 2026-12-22 |
| [0005](0005-web-app-selbst-pruefen.md) | Anzeige der Web-App selbst prüfen, nie den Betreiber fragen | 2026-12-22 |
| [0006](0006-browser-schritte-selbst-machen.md) | Schritte in Web-Oberflächen macht Claude selbst im Browser | 2026-12-21 |
| [0007](0007-ein-personen-app-einfachster-weg.md) | Ein-Personen-App: wenig Aufwand, einfachster Weg | 2026-12-22 |
| [0008](0008-archiv-unveraenderbar.md) | Archiv ist unveränderbar; Sperre des Buckets setzt nur der Betreiber | 2026-11-08 |
| [0009](0009-auslieferung-von-selbst.md) | Neue Stände kommen nach grünen Tests von selbst auf den Server | 2026-12-22 |
| [0010](0010-claude-holt-weggelassenes-zurueck.md) | Claude holt weggelassene Anhänge auf Ja zurück | 2026-12-23 |
| [0011](0011-zahlungen-ohne-beleg-ab-startdatum.md) | Zahlungen ohne Beleg: eine Aufgabenliste, ab festem Startdatum | 2026-12-23 |
| [0012](0012-buchungen-pruefen-mit-beleg-daneben.md) | Buchungen in einer eigenen Prüfansicht mit dem Beleg daneben prüfen | 2026-12-23 |
| [0013](0013-quartalsuebergabe-eigene-seite-paket-bei-offenem.md) | Quartalsübergabe auf eigener Seite, Paket auch bei Offenem | 2026-12-23 |
| [0014](0014-beleg-nachreichen-mit-bestaetigung.md) | Fehlenden Beleg in BuHa nachreichen, erst nach Bestätigung ablegen | 2026-12-23 |
| [0015](0015-wiederkehrende-rechnungen-ohne-rueckfrage-vorkontieren.md) | Wiederkehrende Rechnungen ohne Rückfrage vorkontieren | 2026-12-24 |
| [0016](0016-hinweistext-beim-pruefen.md) | Hinweistext beim Prüfen | 2026-12-24 |
| [0017](0017-jedes-tastenkuerzel-steht-am-knopf.md) | Jedes Tastenkürzel steht am Knopf | 2026-12-24 |
| [0018](0018-verrechnungskonto-pflicht-statt-platzhalter.md) | Verrechnungskonto ist Pflicht, kein Platzhalter im Paket | 2026-12-24 |
| [0019](0019-vorsteuer-nur-bei-rechnung-an-die-firma.md) | Vorsteuer nur, wenn die Rechnung auf die Firma lautet | 2026-12-25 |
| [0020](0020-texterkennung-fuer-scans.md) | Gescannte Belege werden mit Tesseract gelesen | 2026-12-25 |
| [0021](0021-fremdwaehrung-ezb-kurs-kursdifferenz.md) | Fremdwährung zum EZB-Referenzkurs, Differenz als Kursdifferenz-Buchung | 2026-12-25 |
| [0022](0022-rechnung-im-mailtext.md) | Rechnung im Mailtext wird nach Regeln als Mail archiviert | 2026-12-26 |
| [0023](0023-relevanz-unklarer-anhaenge-durch-claude.md) | Unklare Anhänge prüft Claude auf Relevanz, nur „sicher irrelevant“ wird weggelassen | 2026-12-26 |
| [0024](0024-gestaltungslinie-wie-andere-pwas.md) | Gestaltungslinie wie die anderen PWAs (Farben, Glas-Leiste unten) | 2026-12-26 |
| [0025](0025-beleg-zuordnen-per-klick.md) | Beleg per Klick einer Zahlung zuordnen, Vorschläge nach festen Regeln | 2026-12-26 |
| [0026](0026-gezielte-nachsuche-je-zahlung.md) | Gezielte Postfachsuche je offener Zahlung, Belegquelle aus den Paaren abgeleitet | 2026-12-26 |
| [0027](0027-kein-beleg-noetig-als-regel-je-gegenpartei.md) | „Kein Beleg nötig“ als Regel je Gegenpartei, wirksam beim Lesen | 2026-12-26 |
| [0028](0028-belegquelle-aenderungen-des-betreibers.md) | Belegquelle je Gegenpartei: gelernt beim Lesen, gespeichert nur Änderungen des Betreibers | 2026-12-26 |
| [0029](0029-belegrecherche-durch-claude.md) | Belegrecherche durch Claude: Programm sammelt, Claude urteilt, Sicherheit höchstens der Deckel der Regeln; baut auf [ADR-0023](0023-relevanz-unklarer-anhaenge-durch-claude.md) auf (Status: gilt, seit 28.12.2026 im Lauf eingeschaltet, ohne Schwellen) | 2026-12-26 |
| [0030](0030-datev-bestand-als-kandidatenquelle.md) | DATEV-Bestand als Kandidatenquelle der Recherche, Funde nur als Vorschlag „Beleg liegt bei DATEV“; baut auf [ADR-0029](0029-belegrecherche-durch-claude.md) auf (Status: gilt, Schalter aus bis zur Messung); Nachtrag #499: liegt der zugeordnete Beleg bytegleich bei DATEV, ist die Zahlung erledigt | 2026-12-27 |
| [0031](0031-finanzamt-zahlungen-automatisch-beim-lesen.md) | Zahlungen an Finanzbehörden automatisch als „Kein Beleg nötig“, wirksam beim Lesen; baut auf [ADR-0027](0027-kein-beleg-noetig-als-regel-je-gegenpartei.md) auf | 2026-12-27 |
| [0032](0032-claude-deutet-zahlungshinweise-im-hintergrund.md) | Claude deutet Hinweise zu Zahlungen im Hintergrund, nur als Vorschlag oder Rückfrage; baut auf [ADR-0029](0029-belegrecherche-durch-claude.md) auf (Status: gilt, Schalter aus bis zur Anmeldung auf dem Server) | 2026-12-27 |
| [0033](0033-web-app-baut-auf-den-erprobten-pwas-auf.md) | Die Web-App baut auf den erprobten PWAs des Betreibers auf (Paula, Frieda, Kotoba, Gregor), Abweichung nur mit Grund | 2026-12-27 |
| [0034](0034-rechnung-per-link-laden.md) | Rechnung hinter einem Link lädt BuHa einmal lesend und archiviert sie nur nach erkannter Rechnung; baut auf [ADR-0022](0022-rechnung-im-mailtext.md) auf | 2026-12-27 |
| [0035](0035-firmenpostfach-direkt-per-imap-nur-lesend.md) | Firmenpostfach direkt per IMAP lesen, nur lesend, mit denselben Regeln wie Gmail (Status: gilt, eingeschaltet erst mit #260) | 2026-12-27 |
| [0036](0036-abrufweg-je-anbieter.md) | Abrufweg je Anbieter: Mail vor Schnittstelle vor Kundenbereich; Anbieterliste in [abrufwege.md](../abrufwege.md) | 2026-12-27 |
| [0037](0037-link-fall-nur-mit-der-rechnung.md) | Archivieren und Zuordnen einer Mail mit Rechnungslink nur mit der Rechnung aus dem Link, sonst Ablehnung mit Grund; baut auf [ADR-0034](0034-rechnung-per-link-laden.md) auf | 2026-12-27 |
| [0038](0038-hilfe-zum-installieren.md) | BuHa zeigt auf dem Handy einmal, wie die App auf den Startbildschirm kommt; hebt diesen Punkt aus [ADR-0033](0033-web-app-baut-auf-den-erprobten-pwas-auf.md) auf | 2026-12-27 |
| [0039](0039-pruefungen-reparieren-ohne-rueckfrage.md) | Reparaturen an den eigenen Prüfungen (wackelnde Tests, Prüftechnik) startet der Leitstand ohne Rückfrage; alles Sichtbare fragt weiter den Betreiber | 2026-12-28 |
| [0040](0040-eigenbeleg-aus-dem-hinweis.md) | Eigenbeleg aus dem Hinweis: sofort nur, wenn der Betreiber ihn ausdrücklich fordert, sonst als Vorschlag; ohne Vorsteuer, nie automatisch; Ausnahme zu [ADR-0032](0032-claude-deutet-zahlungshinweise-im-hintergrund.md) | 2026-12-28 |
| [0041](0041-stimmt-nicht-nur-ergaenzend.md) | „Stimmt nicht“ zu einer Buchung (kein Beleg, falsche Zahlung), gespeichert nur als Ergänzung; ergänzt [ADR-0025](0025-beleg-zuordnen-per-klick.md) | 2026-12-28 |
| [0042](0042-auslieferungsordner-bewegt-nur-die-auslieferung.md) | Den Auslieferungsordner auf dem Server bewegt nur die Auslieferung: sie schaltet dort das Vorziehen durch Sitzungen ab | 2026-12-28 |
| [0043](0043-neuer-lieferant-beim-pruefen.md) | Neuen Lieferanten beim Prüfen einer Buchung anlegen, Nummer vergibt BuHa mit „Stimmt so“; Claude legt nicht an | 2026-12-28 |
| [0044](0044-neue-kreditoren-nur-in-der-anleitung.md) | Neue Kreditoren gehen nur als Nennung in der Anleitung des Quartalspakets ans Steuerbüro, kein DATEV-Stammdatensatz; folgt aus [ADR-0043](0043-neuer-lieferant-beim-pruefen.md) | 2026-12-28 |
| [0045](0045-rechnung-ersetzt-eigenbeleg.md) | Spätere Rechnung ersetzt den Eigenbeleg, gespeichert nur als Ergänzung in `einspruch`; baut auf [ADR-0040](0040-eigenbeleg-aus-dem-hinweis.md) und [ADR-0041](0041-stimmt-nicht-nur-ergaenzend.md) auf | 2026-12-29 |
| [0046](0046-sichere-funde-selbst-ablegen.md) | Sichere Funde der Belegrecherche selbst ablegen (Postfach ins Archiv, DATEV nur decken), Schalter `selbst_ablegen`; baut auf [ADR-0029](0029-belegrecherche-durch-claude.md) auf | 2026-12-29 |
| [0047](0047-zwischenstand-an-stand-der-lesart.md) | Gespeicherte Belegangaben gelten nur für einen Stand der Lesart (`auslesen.STAND`); jede Änderung am Auslesen erhöht ihn, der nächste Lauf liest neu | 2026-12-29 |
| [0048](0048-gespraech-beim-pruefen.md) | Gespräch mit Claude beim Prüfen einer Buchung: gebucht wird nur der gespeicherte, gegen die Auswahl geprüfte Vorschlag, auf ein kurzes Ja ohne Claude; Verlauf in `gespraech`, nur einfügen | 2026-12-29 |
| [0049](0049-handgriffe-statt-anleitungstexte.md) | Handgriffe statt Anleitungstexte: die Ansicht zeigt Tatsachen und bietet den passenden Handgriff als Hauptknopf mit sichtbarer Folge; kein Satz, der einen Weg beschreibt, keiner vom Modell | 2026-12-29 |
| [0050](0050-buchungen-des-steuerbueros-im-gespraech.md) | Buchungen des Steuerbüros als Kontext im Gespräch: Buchungen desselben Lieferanten und Übersicht je Konto aus dem Kontoblatt, nach Regeln geordnet und begrenzt; ergänzt [ADR-0048](0048-gespraech-beim-pruefen.md) | 2026-12-29 |
| [0051](0051-ersetzen-zuruecknehmen-und-ohne-buchung-offen.md) | Von Hand ersetzte Belege zählen nicht mehr, solange die Zahlung einen anderen hat; das Ersetzen geht an der Zahlung ganz zurück; belegte Zahlungen ohne Buchung nennt die Übergabe als offen; ergänzt [ADR-0041](0041-stimmt-nicht-nur-ergaenzend.md), [ADR-0045](0045-rechnung-ersetzt-eigenbeleg.md) | 2026-12-31 |
| [0052](0052-abweichung-beim-zuordnen-bestaetigen.md) | Weicht ein von Hand zugeordneter Beleg nach Datum oder Betrag klar von der Zahlung ab (feste Regeln), wird erst nach „Trotzdem zuordnen“ geschrieben; ein Weg für alle Handgriffe | 2026-12-31 |
| [0053](0053-schreibsperre-und-laufsperre.md) | Zwei Sperren: `lauf.lock` verhindert zwei Läufe zugleich, `schreiben.lock` schützt nur das Schreiben; BuHa bleibt während eines Laufs benutzbar, bei gleichzeitiger Änderung gilt BuHa | 2027-01-01 |
| [0054](0054-haeufiger-abruf.md) | Bank und Postfächer alle 10 Minuten abrufen und Neues zuordnen, ohne Claude; Nachsuche, Claude und Prüfung bleiben täglich; baut auf [ADR-0053](0053-schreibsperre-und-laufsperre.md) auf | 2027-01-01 |
| [0055](0055-tastenkuerzel-im-konto-menue.md) | „Tastenkürzel“ steht im Konto-Menü, nicht mehr in der Kopfzeile | 2027-01-01 |
| [0056](0056-claude-liest-kontobewegungen.md) | Claude sucht Kontobewegungen und sieht den Stand des Belegs, nur lesend und mit dem Stand der Web-App; kein Zuordnen, kein Kontostand, keine Überweisung | 2027-01-01 |
