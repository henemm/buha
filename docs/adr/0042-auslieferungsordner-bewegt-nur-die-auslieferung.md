# ADR-0042: Den Auslieferungsordner auf dem Server bewegt nur die Auslieferung

- **Status:** gilt
- **Datum:** 2026-12-28
- **Quelle:** Issue #388 (Folge aus #386)
- **Entscheidung von:** Tech Lead, Reparatur der eigenen Auslieferung ohne Rückfrage (Leitstand 28.12.2026, sinngemäß [ADR-0039](0039-pruefungen-reparieren-ohne-rueckfrage.md)).

## Kontext

Der Hauptordner `~/henemm-buchfuhrung` auf dem Server ist zugleich der Auslieferungsordner. Die Sitzungswerkzeuge (agent-os-openspec) ziehen ihn beim Sitzungsstart und nach jeder Übernahme vor. Bis zum nächsten Neustart passen dann Web-Dateien (neu) und laufendes Programm (alt) nicht zusammen, und es liegen ungeprüfte Stände im Ordner. Seit #386 blockiert das die Auslieferung nicht mehr; das kurze Durcheinander blieb.

## Entscheidung

`scripts/auslieferung.sh` legt bei jedem Lauf in der örtlichen Schalterdatei der Sitzungswerkzeuge `main_folder.auto_sync: false` und `session_banner.behind_check: false` ab (erste gültige Datei in der Lesereihenfolge der Werkzeuge, sonst `.claude/.settings.local.json`). Die Datei ist von Git ausgenommen und wirkt nur in diesem Ordner; iMac und MacBook bleiben unberührt. Sitzungen dürfen die Datei weiter nicht schreiben, das tut allein der Cron-Lauf der Auslieferung.

## Alternativen

- **In agent-os-openspec: ein Ordner mit `daten/auslieferung/ausgeliefert` wird nie vorgezogen, auch nicht per `sync-main`:** wirkt auf allen Wegen, verlangt aber eine Änderung in einem anderen Repo mit eigener Auslieferung. Kippt diese Entscheidung, sobald das Werkzeug eine solche Erkennung mitbringt; dann entfällt der Schritt im Skript.
- **Schalter in `openspec.yaml`:** verworfen, gälte auch auf iMac und MacBook, deren Hauptordner dann veraltet.
- **Eigener Klon nur für die Auslieferung:** in der Spec zu #51 verworfen (zwei Codestände auf denselben Daten).

## Folgen

- Von Hand getipptes Nachziehen (`git pull --ff-only`, `sync-main`) fällt unter keinen der Schalter; das fängt die Auslieferung seit #386 ab.
- Eine Sitzung, die den Ordner nach einer Übernahme aktuell braucht, arbeitet ohnehin in ihrer eigenen Arbeitskopie vom neuesten Stand.
