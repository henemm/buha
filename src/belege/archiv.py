"""Unveränderbare Ablage der Originale.

Jedes Objekt wird genau einmal geschrieben und danach nie überschrieben oder
gelöscht. Im Betrieb liegt das Archiv in einem Google-Cloud-Storage-Bucket mit
gesperrter Aufbewahrungsfrist (Bucket Lock); dann verhindert Google selbst jedes
Löschen und Überschreiben. Das lokale Archiv dient nur zum Ausprobieren und für
Tests.

Aufbau:
    dokumente/<sha256>   die Originaldatei, Byte für Byte
    meta/<sha256>.json   Herkunft und Merkmale (siehe manifest.py)
"""

from __future__ import annotations

import os
import stat
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Protocol


class Archiv(Protocol):
    def schreibe_neu(self, schluessel: str, daten: bytes, content_type: str) -> bool:
        """Schreibt das Objekt, falls es noch nicht existiert. True, wenn neu geschrieben."""

    def lese(self, schluessel: str) -> bytes: ...

    def existiert(self, schluessel: str) -> bool: ...

    def liste(self, praefix: str) -> Iterator[str]: ...

    def schutz(self) -> dict:
        """Beschreibt, wie das Archiv gegen Änderung und Löschung geschützt ist."""


def dokument_schluessel(sha256: str) -> str:
    return f"dokumente/{sha256}"


def meta_schluessel(sha256: str) -> str:
    return f"meta/{sha256}.json"


class LokalesArchiv:
    """Archiv in einem lokalen Ordner. Dateien werden schreibgeschützt abgelegt."""

    def __init__(self, wurzel: Path | str):
        self.wurzel = Path(wurzel)
        self.wurzel.mkdir(parents=True, exist_ok=True)

    def _pfad(self, schluessel: str) -> Path:
        if ".." in Path(schluessel).parts or schluessel.startswith("/"):
            raise ValueError(f"ungültiger Schlüssel: {schluessel}")
        return self.wurzel / schluessel

    def schreibe_neu(self, schluessel: str, daten: bytes, content_type: str) -> bool:
        ziel = self._pfad(schluessel)
        if ziel.exists():
            return False
        ziel.parent.mkdir(parents=True, exist_ok=True)
        # Erst vollständig in eine temporäre Datei schreiben, dann atomar verlinken:
        # os.link schlägt fehl, wenn das Ziel schon existiert. So entsteht nie eine
        # halb geschriebene oder überschriebene Datei.
        fd, tmp = tempfile.mkstemp(dir=ziel.parent, prefix=".tmp-")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(daten)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tmp, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
            try:
                os.link(tmp, ziel)
            except FileExistsError:
                return False
            return True
        finally:
            os.unlink(tmp)

    def lese(self, schluessel: str) -> bytes:
        return self._pfad(schluessel).read_bytes()

    def existiert(self, schluessel: str) -> bool:
        return self._pfad(schluessel).exists()

    def liste(self, praefix: str) -> Iterator[str]:
        basis = self._pfad(praefix)
        if not basis.exists():
            return
        for p in sorted(basis.rglob("*")):
            if p.is_file() and not p.name.startswith(".tmp-"):
                yield p.relative_to(self.wurzel).as_posix()

    def schutz(self) -> dict:
        return {
            "typ": "lokal",
            "ort": str(self.wurzel),
            "gesperrt": False,
            "hinweis": "Nur zum Ausprobieren. Kein Schutz gegen Löschen – nicht GoBD-tauglich.",
        }


class GcsArchiv:
    """Archiv in einem Google-Cloud-Storage-Bucket."""

    def __init__(self, bucket: str, client=None):
        from google.cloud import storage  # erst hier importieren: optionale Abhängigkeit

        self._client = client or storage.Client()
        self._bucket_name = bucket
        self._bucket = self._client.bucket(bucket)

    def schreibe_neu(self, schluessel: str, daten: bytes, content_type: str) -> bool:
        from google.api_core.exceptions import PreconditionFailed

        blob = self._bucket.blob(schluessel)
        try:
            # if_generation_match=0: Google schreibt nur, wenn es das Objekt noch nicht gibt.
            blob.upload_from_string(daten, content_type=content_type, if_generation_match=0)
        except PreconditionFailed:
            return False
        return True

    def lese(self, schluessel: str) -> bytes:
        return self._bucket.blob(schluessel).download_as_bytes()

    def existiert(self, schluessel: str) -> bool:
        return self._bucket.blob(schluessel).exists()

    def liste(self, praefix: str) -> Iterator[str]:
        for blob in self._client.list_blobs(self._bucket_name, prefix=praefix):
            yield blob.name

    def schutz(self) -> dict:
        self._bucket.reload()
        b = self._bucket
        sekunden = b.retention_period or 0
        gesperrt = bool(b.retention_policy_locked)
        hinweis = None
        if not sekunden:
            hinweis = "Keine Aufbewahrungsfrist gesetzt – Objekte können gelöscht werden."
        elif not gesperrt:
            hinweis = "Aufbewahrungsfrist gesetzt, aber noch nicht gesperrt (Bucket Lock)."
        return {
            "typ": "gcs",
            "ort": f"gs://{self._bucket_name}",
            "region": b.location,
            "aufbewahrung_jahre": round(sekunden / (365.25 * 86400), 2),
            "gesperrt": gesperrt,
            "hinweis": hinweis,
        }


def oeffne(konfig) -> Archiv:
    if konfig.archiv_typ == "gcs":
        return GcsArchiv(konfig.bucket)
    return LokalesArchiv(konfig.archiv_pfad)
