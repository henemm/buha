bump: minor

### Rechnung hinter einem Link lädt BuHa selbst
- #235 Steht die Rechnung nur als Link in der Mail, lädt der tägliche Lauf sie selbst (nur lesend, ohne Anmeldung, nur zu öffentlichen `https`-Adressen, mit Größen- und Zeitgrenze) und archiviert sie zusammen mit der Mail. Liegt die Rechnung nur im Kundenportal, ist der Link nicht erreichbar oder ist die Datei kein Beleg, bleibt die Mail offen mit genauem Grund. Abbestell-, Tracking- und Signaturlinks zählen nicht. Entscheidung: ADR-0034.
