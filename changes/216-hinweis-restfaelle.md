bump: patch

### Verlauf eines Hinweises stimmt mit dem Ergebnis überein
- #216 Gleichzeitiges Übernehmen, Verwerfen und ein neuer Hinweis werden nacheinander abgearbeitet. Text mit einzelnen Ersatzzeichen wird mit 400 abgelehnt statt mit Serverfehler. Bei gesperrter Bankdatenbank führen „archivieren“ und „weglassen“ nichts aus (409 `lauf`), der Vorschlag bleibt offen.
