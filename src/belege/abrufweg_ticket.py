"""Ticket für einen fehlenden Abrufweg (#244, ADR-0032): legt im Projekt ein Ticket an oder ergänzt das vorhandene.

Das macht der Dienst, nicht Claude (Claude hat kein Werkzeug): `hinweis_claude` liefert nur den Firmennamen, geprüft gegen
die feste Liste. Das Ticket enthält nur den Firmennamen, nie Beträge, Namen aus dem Bestand oder Zählungen (öffentliches
Repo). Das Token (`BUHA_TICKET_TOKEN`, nur Recht auf Tickets dieses Repos) steht nur in der Umgebungsdatei des Dienstes.
"""
from __future__ import annotations

import json
import re
import urllib.request

API = "https://api.github.com"
REPO = re.compile(r"[\w.-]+/[\w.-]+")
ZEITGRENZE = 20  # Sekunden je Anfrage
TITEL = "Abrufweg für Rechnungen von {anbieter}"
ANLASS = ("Anlass: Eine Zahlung an {anbieter} bleibt ohne Beleg, weil BuHa für diesen Anbieter keinen Abrufweg hat (die "
          "Rechnung liegt nur beim Anbieter). Von Claude im Dienst angelegt (#244).\n\n"
          "**Ziel:** Abrufweg für {anbieter} im Aufbau „Abrufweg je Anbieter“ (#243); danach kommt der Beleg im täglichen "
          "Lauf von selbst.\n\n**Grenzen:** keine echten Beträge, Namen oder Zählungen im Ticket (öffentliches Repo).")
ERGAENZUNG = "Eine weitere Zahlung an {anbieter} wartet auf diesen Abrufweg. (Von Claude im Dienst vermerkt, #244.)"


def _anfrage(methode: str, url: str, daten: dict | None, token: str):
    """(Status, JSON) einer Anfrage an GitHub; wirft OSError bei Netz- oder Statusfehler, ValueError bei falscher Antwort."""
    anfrage = urllib.request.Request(url, method=methode, data=None if daten is None else json.dumps(daten).encode(),
                                     headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                              "User-Agent": "buha-dienst", "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(anfrage, timeout=ZEITGRENZE) as antwort:  # noqa: S310 (fester https-Ursprung)
        return antwort.status, json.loads(antwort.read() or b"null")


def melde(repo: str, token: str, anbieter: str, *, aufruf=None) -> tuple[int, bool]:
    """(Nummer, neu): ergänzt das offene Ticket zu diesem Anbieter (Titel gleich, ohne Rücksicht auf Groß-/Kleinschreibung),
    sonst legt es eins an. Wirft OSError oder ValueError; `aufruf(methode, url, daten, token)` ersetzt die Anfrage im Test."""
    if not REPO.fullmatch(repo):
        raise ValueError("repo")
    senden, titel = aufruf or _anfrage, TITEL.format(anbieter=anbieter)
    _, offen = senden("GET", f"{API}/repos/{repo}/issues?state=open&per_page=100", None, token)
    if not isinstance(offen, list):
        raise ValueError("antwort")
    vorhanden = next((i for i in offen if isinstance(i, dict) and "pull_request" not in i
                      and str(i.get("title", "")).casefold() == titel.casefold()), None)
    if vorhanden is not None:
        senden("POST", f"{API}/repos/{repo}/issues/{int(vorhanden['number'])}/comments",
               {"body": ERGAENZUNG.format(anbieter=anbieter)}, token)
        return int(vorhanden["number"]), False
    _, neu = senden("POST", f"{API}/repos/{repo}/issues", {"title": titel, "body": ANLASS.format(anbieter=anbieter)}, token)
    if not isinstance(neu, dict) or not isinstance(neu.get("number"), int):
        raise ValueError("antwort")
    return neu["number"], True
