"""#244: Ticket zum fehlenden Abrufweg anlegen oder ergänzen (erfundene Daten, Attrappe statt GitHub)."""
import pytest

from belege import abrufweg_ticket as t

REPO = "beispiel/buha-test"


class _Github:
    def __init__(self, offen):
        self.offen, self.aufrufe = offen, []

    def __call__(self, methode, url, daten, token):
        self.aufrufe.append((methode, url, daten, token))
        return 200, (self.offen if methode == "GET" else {"number": 77})


def test_244_neues_ticket_nur_mit_firmenname():
    g = _Github([{"number": 5, "title": "Anderes Thema"}, {"number": 6, "title": t.TITEL.format(anbieter="Beispiel Versand"),
                                                         "pull_request": {}}])
    assert t.melde(REPO, "tok", "Beispiel Versand", aufruf=g) == (77, True)
    methode, url, daten, token = g.aufrufe[-1]
    assert (methode, url, token) == ("POST", f"{t.API}/repos/{REPO}/issues", "tok")
    assert daten["title"] == "Abrufweg für Rechnungen von Beispiel Versand" and "Beispiel Versand" in daten["body"]
    assert not any(ch.isdigit() for ch in daten["body"].replace("#244", "").replace("#243", ""))  # keine Beträge, Zählungen


def test_244_vorhandenes_ticket_wird_ergaenzt_statt_doppelt_angelegt():
    g = _Github([{"number": 9, "title": "ABRUFWEG FÜR RECHNUNGEN VON BEISPIEL VERSAND"}])
    assert t.melde(REPO, "tok", "Beispiel Versand", aufruf=g) == (9, False)
    assert [a[0] for a in g.aufrufe] == ["GET", "POST"] and g.aufrufe[-1][1].endswith("/issues/9/comments")


@pytest.mark.parametrize("repo,offen", [("kein repo", []), (REPO, "keine liste")])
def test_244_falsche_angaben_oder_antwort_werfen(repo, offen):
    with pytest.raises(ValueError):
        t.melde(repo, "tok", "Beispiel Versand", aufruf=_Github(offen))
