"""#236: Jede Fassung der App hat einen Namen aus zwei Wörtern, der sich nur aus dem Stand der App ergibt."""
import pytest

from belege import versionswort

FESTER_STAND = "0123456789abcdef"
FESTES_WORT = "Fuchs-Laterne"  # festgeschrieben: ändert sich das Wort, haben alle Fassungen neue Namen


def test_ac1_festes_beispiel():
    assert versionswort.name(FESTER_STAND) == FESTES_WORT
    assert versionswort.name(FESTER_STAND) == versionswort.name(FESTER_STAND)


def test_ac2_listen_fest_und_eindeutig():
    for liste in (versionswort.LISTE_VORN, versionswort.LISTE_HINTEN):
        assert len(liste) == 40
        assert len(set(liste)) == len(liste)
        assert all(w.isalpha() and w.isascii() and w[0].isupper() for w in liste)
    assert versionswort.LISTE_VORN[23] == "Fuchs" and versionswort.LISTE_HINTEN[18] == "Laterne"
    namen = {f"{v}-{h}" for v in versionswort.LISTE_VORN for h in versionswort.LISTE_HINTEN}
    assert len(namen) == 1600


@pytest.mark.parametrize("stand", ["", "xyz", "0123456", "ghijklmnopqrstuv", "0123456g89abcdef"])
def test_ac2_ungueltiger_stand(stand):
    with pytest.raises(ValueError):
        versionswort.name(stand)


def test_ac2_gleicher_anfang_gleiches_wort_anderer_anfang_meist_anderes():
    assert versionswort.name("0123456789abcdef") == versionswort.name("01234567ffffffff")
    woerter = {versionswort.name(f"{i * 40503:08x}{i:08x}") for i in range(200)}
    assert len(woerter) > 100
