bump: minor

### Fehlt ein Abrufweg, legt BuHa selbst ein Ticket an
- #244 Erkennt Claude bei einem Hinweis zu einer Zahlung, dass die Rechnung nur beim Anbieter liegt und BuHa dafür keinen Abrufweg hat, legt der Dienst selbst ein Ticket an (oder ergänzt das vorhandene) und vermerkt es im Verlauf. Der Betreiber muss weder selbst herunterladen noch Entwicklung beauftragen. Braucht `[hinweis] ticket_repo` und `BUHA_TICKET_TOKEN`; ohne beides fragt Claude wie bisher zurück.
