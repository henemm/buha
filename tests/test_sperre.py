"""#52: Jeder schreibende Befehl nimmt die gemeinsame Sperre daten/lauf.lock; belegt: klarer Abbruch, nichts geändert."""

import fcntl

import pytest

from belege.cli import main


@pytest.fixture
def cfg(tmp_path):
    (tmp_path / "config.toml").write_text(
        '[archiv]\ntyp = "lokal"\npfad = "archiv"\n[index]\npfad = "manifest.jsonl"\nzustand = "zustand.json"\n',
        encoding="utf-8",
    )
    return ["--config", str(tmp_path / "config.toml")]


@pytest.fixture
def sperre_belegt(tmp_path):
    f = open(tmp_path / "lauf.lock", "a")
    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    yield
    f.close()


@pytest.mark.parametrize("befehl", [["entscheiden"], ["gmail", "--trocken"], ["index"], ["datei", "x.pdf"], ["ordner", "."]])
def test_belegte_sperre_bricht_ab(cfg, tmp_path, capsys, sperre_belegt, befehl):
    assert main(cfg + befehl) == 3
    err = capsys.readouterr().err
    assert "schon ein Lauf" in err and "Nichts geändert" in err
    assert not (tmp_path / "zustand.json").exists() and not (tmp_path / "manifest.jsonl").exists()


def test_freie_sperre_laeuft_und_gibt_frei(cfg):
    assert main(cfg + ["index"]) == 0
    assert main(cfg + ["index"]) == 0  # Sperre wurde wieder freigegeben


def test_lesende_befehle_ignorieren_die_sperre(cfg, sperre_belegt):
    assert main(cfg + ["liste"]) == 0


def test_vom_skript_gehaltene_sperre_gilt(cfg, monkeypatch, sperre_belegt):
    monkeypatch.setenv("BELEGE_SPERRE_GEHALTEN", "1")
    assert main(cfg + ["index"]) == 0
