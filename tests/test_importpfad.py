"""Tests importieren immer das src des Ordners, in dem pytest läuft (#328)."""
from pathlib import Path

import belege


def test_belege_kommt_aus_dem_eigenen_ordner():
    erwartet = Path(__file__).resolve().parent.parent / "src"
    assert Path(belege.__file__).resolve().is_relative_to(erwartet)
