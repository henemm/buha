bump: patch

### Browser-Tests starten je Lauf nur einen Browser je Art
- #263 Die Browser-Tests teilen sich je Lauf und Browserart einen Browser; jeder Test bekommt frische Kontexte, die danach geschlossen werden. Am Ende des Laufs steht die Zeile `Browserstarts: …`. Nur Testcode, keine Änderung an der App.
