"""#458: Jeder Grund, den die Erkennung für einen offenen Anhang speichert, hat einen Satz; unbekannte Gründe nie roh."""
import re
from pathlib import Path

import pytest

from belege import erkennung, texte_de

QUELLE = Path(erkennung.__file__).read_text(encoding="utf-8")


def _gruende_der_erkennung() -> set[str]:
    """Alle Gründe, mit denen erkennung.py ein UNKLAR-Urteil bildet (Wortlaut oder Konstante)."""
    gruende = set()
    for m in re.finditer(r"Urteil\(UNKLAR,\s*(?:\"([^\"]+)\"|([A-Z_]+))\)", QUELLE):
        gruende.add(m[1] or getattr(erkennung, m[2]))
    return gruende


def test_458_die_erkennung_liefert_gruende():
    assert len(_gruende_der_erkennung()) >= 10  # die Suche findet die Urteile wirklich


@pytest.mark.parametrize("grund", sorted(_gruende_der_erkennung() | {"im Probelauf als Beleg erkannt", "unklar", "beleg"}))
def test_458_jeder_gespeicherte_grund_hat_einen_satz(grund):
    satz, kurz = texte_de.grund_satz(grund), texte_de.grund_kurz(grund)
    assert satz and satz != grund and satz.endswith(".")
    assert kurz and kurz not in ("unklar", "beleg")


@pytest.mark.parametrize("roh", [None, "", "interner_schluessel", 5, "Beleg"])
def test_458_unbekannter_grund_ergibt_keinen_text(roh):
    assert texte_de.grund_satz(roh) is None and texte_de.grund_kurz(roh) is None

