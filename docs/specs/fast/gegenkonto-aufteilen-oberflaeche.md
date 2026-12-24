# Mini-Spec: Aufteilen auf mehrere Gegenkonten in der Prüfansicht (#8, Auslieferung 2, Entwurf A)

Baut auf Auslieferung 1 (docs/specs/fast/beleg-gegenkonten-aufteilen.md: Dienst nimmt `teile` mit `{gegenkonto, betrag}`) und auf der Steuer-Aufteilung aus #3 (Kasten `#aufteilen`, Zustand `teile` in `src/belege/web/app.js`) auf. Entwurf: Issue-Kommentar vom 24.12.2026 (Entwurf A, Empfehlung; Alternative B verworfen). Nur Oberfläche: `app.js`, `index.html`, `app.css`, Textdatei der Oberfläche; kein Backend. Geschätzt 150 Zeilen App-Code.

## Acceptance Criteria

- **AC-1:** Given ein Beleg mit genau einem Steuersatz und bekanntem Betrag > 0 in der Prüfansicht / When die Ansicht geöffnet wird / Then sieht man wie bisher Konto und „Stimmt so“, dazu unter dem Konto den Link „Auf mehrere Konten aufteilen“; bei Belegen mit mehreren Steuersätzen oder ohne Betrag fehlt der Link.
- **AC-2:** Given der Link wurde geklickt / When der Kasten „Konto aufteilen“ erscheint / Then zeigt er „Gesamtbetrag {betrag}“, zwei Zeilen mit Konto-Auswahl („– bitte wählen –“) und Betragsfeld, „+ Weiteres Konto“, „Zusammen“, „Restbetrag“, den Hinweis „Steuer: 19 % Vorsteuer, wie beim Beleg“ (Satz des Belegs) und „Aufteilung aufheben“; die Konto-Zeile, die Steuer-Zeile und der Regel-Hinweis sind dann ausgeblendet.
- **AC-3:** Given der Kasten ist offen / When Beträge eingegeben werden / Then rechnen Zusammen und Restbetrag live (Restbetrag grün bei 0,00 €), und „Stimmt so“ ist nur aktiv, wenn jede Zeile ein Konto und einen Betrag > 0 hat, kein Konto doppelt vorkommt und der Restbetrag genau 0,00 € ist; sonst steht der Grund als Meldung im Kasten.
- **AC-4:** Given ein gültig ausgefüllter Kasten / When „Stimmt so“ geklickt wird / Then sendet die Seite die Entscheidung mit Lieferant, dem Vorschlagskonto als Konto, dem Steuerschlüssel des Belegs und `teile` = Liste `{gegenkonto, betrag in Cent}`; es entsteht keine Regel; danach ist der Beleg gebucht und die Ansicht zeigt den nächsten.
- **AC-5:** Given der Kasten ist offen / When „Aufteilung aufheben“ geklickt wird oder zu einem anderen Beleg gewechselt wird / Then ist der Kasten weg und die Ansicht wie in AC-1; ein Wechsel nimmt keine halbe Aufteilung mit.
- **AC-6:** Given ein Beleg mit mehreren Steuersätzen / When der Steuer-Kasten aus #3 benutzt wird / Then verhält er sich unverändert; ebenso die Auswahl und „Stimmt so“ ohne Aufteilen.

## Was darf sich nicht ändern

- Prüfansicht ohne Klick auf den Link verhält sich wie vor der Änderung (Regel-Hinweis, Konto-Zeile, Steuer-Aufteilung aus #3).
- Der Dienst und die Speicherung bleiben unverändert.
- Keine echten Belegdaten in Tests, Doku, Issues; nur erfundene.

## Manuelle Test-Schritte

1. Dienst lokal starten, erfundenen Beleg (119,00 €, 19 %) offen lassen, Prüfansicht öffnen.
2. Link klicken, 80,00 € auf ein Konto und 39,00 € auf ein anderes eintragen, „Stimmt so“ klicken; im Paket zwei Zeilen prüfen.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] Playwright-Tests in tests/test_oberflaeche.py für AC-1 bis AC-6 (pruef_seite-Fixture), zuerst rot.

## Implementation Details

- Der Link „Auf mehrere Konten aufteilen“ erscheint nur, wenn der Beleg ein Vorschlagskonto hat (Klarstellung Tech Lead nach Adversary-Befund F001, 24.12.2026): Die Entscheidung sendet immer das Vorschlagskonto; ohne eines bliebe „Stimmt so“ im Kasten gesperrt.
- Zwei Zeilen sind das Minimum (der Dienst braucht mindestens zwei Teile); beide starten leer.
