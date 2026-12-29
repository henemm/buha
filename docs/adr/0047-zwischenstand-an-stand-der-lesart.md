# ADR-0047: Gespeicherte Belegangaben gelten nur für einen Stand der Lesart

- **Status:** gilt
- **Datum:** 2026-12-29
- **Quelle:** Issue #446 (Epic #367), Folge aus #439
- **Entscheidung von:** Tech Lead

## Kontext

Der tägliche Lauf (`belege zuordnen`) speichert die ausgelesenen Angaben je Beleg als Zwischenstand in `beleg_angaben`
und liest einen Beleg nur dann wieder aus dem Archiv, wenn sein Zwischenstand fehlt oder unter einem anderen Programmnamen
gespeichert ist. Der Programmname `belege <Version>` änderte sich nie, die Version steht fest. Verbesserungen am Auslesen
(z. B. #439, Rechnungsbetrag statt zu zahlender Betrag) erreichten so nie Belege, die schon im Archiv lagen: Zahlungen
blieben offen, Beträge im Buchungsstapel falsch.

## Entscheidung

- **Eigener Stand der Lesart:** `auslesen.STAND` ist eine ganze Zahl. Jede Änderung am Auslesen, die für einen schon
  gelesenen Beleg andere Angaben ergeben kann (Beträge, Datum, Nummer, Aussteller, Steuer, Art), erhöht sie im selben
  Commit um eins und nennt das Issue im Kommentar daneben. Reine Umformulierungen ohne andere Ergebnisse erhöhen nicht.
- **Gültigkeit:** `beleg_angaben.programm` trägt `belege <Version> auslesen <STAND>` (`zuordnung.ANGABEN`). Nur der Lauf
  prüft die Gültigkeit: Passt der Eintrag nicht, liest er den Beleg aus dem Archiv neu und ersetzt den Zwischenstand.
- **Leser außerhalb des Laufs** (Buchungsstapel, Teilzahlungen, Prüfansicht, Recherche) nehmen den jüngsten Zwischenstand,
  gleich welchen Stands: Bis zum nächsten Lauf ist der alte Stand besser als keiner.
- **Was sich ändert und was nicht:** Der Zwischenstand ist abgeleitet und wird ersetzt. Originale, Manifest und vorhandene
  Zeilen in `zuordnung` bleiben unverändert; der Lauf ergänzt nur neue Paare (unverändert seit #19). Eine schon getroffene
  Zuordnung, die nach neuer Lesart anders ausfiele, bleibt bestehen.
- **Aufwand:** Nach jeder Erhöhung liest der nächste Lauf einmal das ganze Archiv. Liefert das Archiv ein Dokument nicht,
  speichert der Lauf wie bisher nichts und scheitert; der nächste Lauf versucht es erneut.

## Alternative

Die Programmversion bei jeder Auslieferung erhöhen: einfacher, liest aber nach jeder Auslieferung alles neu, auch wenn das
Auslesen gleich blieb, und vermischt den Stand der Lesart mit der Herkunft der übrigen Tabellen. Eine Prüfsumme über den
Quelltext von `auslesen.py`: kein Vergessen möglich, aber jede Kommentaränderung löst das Neulesen aus. Diese Entscheidung
kippt, wenn das Neulesen des Archivs so teuer wird, dass es nur noch für betroffene Belege laufen darf; dann braucht es je
Änderung eine Auswahl der betroffenen Belege.
