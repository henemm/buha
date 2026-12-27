# ADR-0036: Abrufweg je Anbieter: Mail vor Schnittstelle vor Kundenbereich

- **Status:** gilt
- **Datum:** 2026-12-27
- **Quelle:** Issue #243, Spec `docs/specs/fast/rechnungsabruf-anbieter.md`; Beschreibung und Anbieterliste in
  [abrufwege.md](../abrufwege.md)
- **Entscheidung von:** Tech Lead (Leitstand, „Mailweg statt Abrufprogramm“, Kommentar in #243)

## Kontext

Zu manchen Abbuchungen fehlen Belege, weil der Anbieter die Rechnung nicht ins Belegpostfach schickt (zuerst GitHub:
Quittung nur an die Hauptadresse des Kontos). Der Betreiber will, dass die Rechnungen von selbst kommen; ob per Mail
oder per Abrufprogramm, ist das Wie.

## Entscheidung

- **Feste Rangfolge je Anbieter:** (1) Mail ins Belegpostfach, (2) Rechnung hinter einem Link in der Mail (Ladeteil
  #235), (3) offizielle Schnittstelle mit eigenem Zugang (kleiner Abrufteil je Anbieter, wie Finom), (4) Kundenbereich
  mit hinterlegtem Zugang, nur wenn 1 bis 3 fehlen. Gewählt wird der erste Weg, den der Anbieter hergibt.
- **Eine Aufnahme für alle Wege:** Jeder Weg gibt die Datei an `eingang.kern.nimm_auf`; Doppelschutz über die
  Prüfsumme, danach Zuordnung im täglichen Lauf. Archiv nur ergänzt (ADR-0008).
- **Lücken in der Vergangenheit** werden einmalig von Hand geladen und mit `belege datei` aufgenommen.
- **GitHub = Weg 1:** keine Schnittstelle für Quittungen; Erkennung, Auslesen und Zuordnung der Quittungsmail arbeiten
  schon richtig. Kein Code je Anbieter.

## Verworfen

- **Abrufprogramm für den GitHub-Kundenbereich (Weg 4):** bräuchte Passwort und Zwei-Faktor-Code auf dem Server und
  bricht bei jeder Änderung der Seite; die Mail kommt ohnehin.
- **Eigener Abrufteil je Anbieter als Regelfall:** mehr Code und Zugänge, ohne Gewinn, wo eine Mail genügt.

## Folgen

- Neue Anbieter bekommen eine Zeile in der Anbieterliste von [abrufwege.md](../abrufwege.md); Code entsteht erst ab Weg 2.
- Bei GitHub (persönliches Konto) gibt es keine zusätzlichen Rechnungsempfänger. Die Quittungsmail kommt über einen
  Filter im Postfach der Hauptadresse ins Belegpostfach, der nur `noreply@github.com` mit „Payment Receipt“ weiterleitet
  (Zustimmung des Betreibers, eingerichtet 27.12.2026, #243).

## Was die Entscheidung kippen würde

Bietet ein Anbieter eine Schnittstelle, die Rechnungen sicherer oder vollständiger liefert als die Mail (z. B. Mails
gehen verloren oder enthalten keine Datei), rückt für ihn Weg 3 vor Weg 1.
