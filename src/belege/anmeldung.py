"""Anmeldung per Code (Dienst der Web-App BuHa); Code und Token nie im Klartext in Datenbank oder Protokoll, nur SHA-256."""
from __future__ import annotations

import dataclasses
import hashlib
import html
import json
import logging
import os
import re
import secrets
import smtplib
import sqlite3
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import urlsplit

from . import texte_de

log = logging.getLogger(__name__)

CODE_GILT, NACHFRIST, VERSUCHE = 10 * 60, 60, 5
SITZUNG_GILT, VERLAENGERN = 365 * 86400, 86400
TABELLEN = """
CREATE TABLE IF NOT EXISTS code(adresse TEXT PRIMARY KEY, hash BLOB, ablauf REAL, versuche INTEGER);
CREATE TABLE IF NOT EXISTS versand(schluessel TEXT, zeit REAL);
CREATE TABLE IF NOT EXISTS sitzung(hash BLOB PRIMARY KEY, angelegt REAL, zuletzt REAL, ablauf REAL);
"""


class EinstellungsFehler(ValueError):
    """Eine Umgebungsvariable ist ungültig; der Satz nennt Variable und Grund."""


@dataclasses.dataclass(frozen=True)
class Einstellungen:
    adresse: str
    basis: str
    daten: Path
    smtp: tuple[str, int, str, str]  # Host, Port, Benutzer, Kennwort
    absender: str
    mail_datei: Path | None
    cookie: str  # https: `__Host-buha` (mit Secure), sonst `buha`
    nur_lesen: bool = False  # BUHA_NUR_LESEN=1: Abnahme-Instanz, jeder ändernde Weg antwortet 403 (#62)


def einstellungen_aus_umgebung(port: int) -> Einstellungen:
    """Liest die Variablen BUHA_* (Vorgaben siehe README); eine ungültige BUHA_BASIS ergibt EinstellungsFehler."""
    u = os.environ.get
    basis = _basis(u("BUHA_BASIS") or f"http://127.0.0.1:{port}")
    return Einstellungen(
        adresse=(u("BUHA_ADRESSE") or "").strip(), basis=basis,
        daten=Path(u("BUHA_DATEN") or "~/.local/share/buha").expanduser(),
        smtp=(u("BUHA_SMTP_HOST") or "smtp.resend.com", _smtp_port(u("BUHA_SMTP_PORT")), u("BUHA_SMTP_USER") or "resend",
              u("BUHA_SMTP_PASS") or ""),
        absender=u("BUHA_ABSENDER") or "BuHa <buha@henemm.com>",
        mail_datei=Path(u("BUHA_MAIL_DATEI")) if u("BUHA_MAIL_DATEI") else None,
        cookie="__Host-buha" if basis.startswith("https://") else "buha", nur_lesen=_nur_lesen(u("BUHA_NUR_LESEN")))


def _gueltiger_port(wert: str) -> bool:
    return wert.isascii() and wert.isdigit() and 1 <= int(wert) <= 65535


def _smtp_port(wert: str | None) -> int:
    if wert is None or wert == "":
        return 587
    if not _gueltiger_port(wert):
        raise EinstellungsFehler(f"BUHA_SMTP_PORT ist ungültig ({wert!r}): erlaubt ist eine ganze Zahl von 1 bis 65535.")
    return int(wert)


def _nur_lesen(wert: str | None) -> bool:
    if wert is None or wert == "":
        return False
    if wert != "1":
        raise EinstellungsFehler(f"BUHA_NUR_LESEN ist ungültig ({wert!r}): erlaubt ist 1 (nur lesen) oder leer.")
    return True


def _basis(roh: str) -> str:
    """Prüft BUHA_BASIS streng; -> Schema und Host kleingeschrieben, ohne den (einen) Schrägstrich am Ende."""
    basis = roh[:-1] if roh.endswith("/") else roh
    try:
        teile = urlsplit(basis)
    except ValueError:  # etwa eine nicht geschlossene Klammer
        teile = urlsplit("")
    netz = re.fullmatch(r"([a-z0-9.-]+|\[[0-9a-f:.]+\])(?::([^:]*))?", teile.netloc.lower())
    host, port = netz.groups("") if netz else ("", "")
    lokal = teile.scheme == "http" and host in ("127.0.0.1", "localhost")
    if not (teile.scheme == "https" or lokal) or not netz or teile.path or teile.query or teile.fragment \
            or (netz.group(2) is not None and not _gueltiger_port(port)):
        raise EinstellungsFehler(f"BUHA_BASIS ist ungültig ({roh}): erlaubt ist https://<host>[:port] oder http:// nur mit "
                                 "127.0.0.1 oder localhost, Port 1 bis 65535, ohne Pfad und Abfrage.")
    return f"{teile.scheme}://{host}" + (f":{port}" if port else "")


def _hash(*teile: str) -> bytes:
    return hashlib.sha256("\0".join(teile).encode()).digest()


class Anmeldung:
    """Datenbank `<daten>/anmeldung.sqlite` mit Codes, Zählern und Sitzungen; `jetzt` ist die Uhr."""

    def __init__(self, einstellungen: Einstellungen, jetzt):
        self.e, self.jetzt = einstellungen, jetzt
        einstellungen.daten.mkdir(mode=0o700, parents=True, exist_ok=True)
        pfad = einstellungen.daten / "anmeldung.sqlite"
        pfad.touch(mode=0o600, exist_ok=True)
        os.chmod(pfad, 0o600)
        self.db = sqlite3.connect(pfad, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(TABELLEN)

    def _hinterlegt(self, adresse: str) -> bool:
        return bool(self.e.adresse) and secrets.compare_digest(adresse.encode(), self.e.adresse.lower().encode())

    def anfordern(self, eingabe: str, anfragender: str) -> tuple[bool, str | None]:
        """Zählt eine Anforderung. -> (erlaubt, neuer Code oder None bei fremder Adresse)."""
        t, adresse = self.jetzt(), eingabe.strip().lower()
        schluessel_a = "adresse:" + hashlib.sha256(adresse.encode()).hexdigest()
        schluessel_i = "ip:" + anfragender
        self.db.execute("DELETE FROM versand WHERE zeit <= ?", (t - 86400,))
        def anzahl(schluessel, fenster):
            sql = "SELECT COUNT(*) FROM versand WHERE schluessel = ? AND zeit > ?"
            return self.db.execute(sql, (schluessel, t - fenster)).fetchone()[0]
        if anzahl(schluessel_a, 900) >= 3 or anzahl(schluessel_a, 86400) >= 10 or anzahl(schluessel_i, 3600) >= 10:
            return False, None  # Grenze erreicht: nichts wird gezählt
        self.db.executemany("INSERT INTO versand VALUES (?, ?)", ((schluessel_a, t), (schluessel_i, t)))
        if not self._hinterlegt(adresse):
            return True, None
        code = f"{secrets.randbelow(10**6):06d}"
        self.db.execute("INSERT OR REPLACE INTO code VALUES (?, ?, ?, 0)", (adresse, _hash(adresse, code), t + CODE_GILT))
        return True, code

    def pruefen(self, eingabe: str, code: str) -> str | None:
        """Regeln siehe Docstring und Spec. -> Token einer neuen Sitzung oder None (jeder Fehlschlag gleich)."""
        t, adresse, code = self.jetzt(), eingabe.strip().lower(), "".join(code.split())
        zeile = self.db.execute("SELECT hash, ablauf, versuche FROM code WHERE adresse = ?", (adresse,)).fetchone()
        if not zeile or not self._hinterlegt(adresse):
            return None
        gespeichert, ablauf, versuche = zeile
        richtig = secrets.compare_digest(gespeichert, _hash(adresse, code))
        if ablauf < t or versuche >= VERSUCHE or (versuche < 0 and not richtig):
            self.db.execute("DELETE FROM code WHERE adresse = ?", (adresse,))  # abgelaufen, ausgereizt, Nachfrist beendet
            return None
        if not richtig:
            self.db.execute("UPDATE code SET versuche = versuche + 1 WHERE adresse = ?", (adresse,))
            return None
        if versuche >= 0:
            self.db.execute("UPDATE code SET versuche = -1, ablauf = ? WHERE adresse = ?", (t + NACHFRIST, adresse))
        token = secrets.token_urlsafe(32)
        self.db.execute("INSERT INTO sitzung VALUES (?, ?, ?, ?)", (_hash(token), t, t, t + SITZUNG_GILT))
        return token

    def sitzung(self, token) -> tuple[bool, bool]:
        """-> (gültig, verlängert); ein Wert, der kein Text von 20 bis 100 Zeichen ist, zählt wie kein Cookie."""
        if not isinstance(token, str) or not 20 <= len(token) <= 100:
            return False, False
        t, schluessel = self.jetzt(), _hash(token)
        zeile = self.db.execute("SELECT zuletzt, ablauf FROM sitzung WHERE hash = ?", (schluessel,)).fetchone()
        if not zeile or zeile[1] < t:  # unbekannt oder abgelaufen (wird beim Antreffen gelöscht)
            self.db.execute("DELETE FROM sitzung WHERE hash = ?", (schluessel,))
            return False, False
        if t - zeile[0] <= VERLAENGERN:
            return True, False
        self.db.execute("UPDATE sitzung SET zuletzt = ?, ablauf = ? WHERE hash = ?", (t, t + SITZUNG_GILT, schluessel))
        return True, True

    def abmelden(self, token) -> None:
        if isinstance(token, str):
            self.db.execute("DELETE FROM sitzung WHERE hash = ?", (_hash(token),))


def mail_html(code: str) -> str:
    """Gestaltete Fassung der Mail: Code groß im Kasten, nur style-Attribute, kein Link, kein Bild, kein Skript."""
    t = {k: html.escape(v) for k, v in texte_de.TEXTE.items()}
    schrift = "font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
    return (
        '<!doctype html><html lang="de"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1"></head>'
        f'<body style="margin:0;padding:0;background:#F2F4F0;color:#1A2521;{schrift}">'
        '<div style="padding:24px 12px">'
        '<div style="max-width:480px;margin:0 auto;background:#FFFFFF;border:1px solid #D3D9D0;border-radius:12px;'
        'padding:24px 20px;text-align:center">'
        f'<h1 style="margin:0 0 18px;font-size:20px;line-height:1.3;color:#1A2521">{t["mail.code.titel"]}</h1>'
        '<div style="display:inline-block;margin:0 0 18px;padding:14px 18px;background:#E8EBE5;'
        'border:1px solid #D3D9D0;border-radius:10px">'
        '<span style="font-size:32px;line-height:1;font-weight:700;letter-spacing:6px;color:#1F6F5B;'
        f"font-family:ui-monospace,Menlo,Consolas,monospace\">{html.escape(code)}</span></div>"
        f'<p style="margin:0 0 14px;font-size:15px;line-height:1.5">{t["mail.code.hinweis"]}</p>'
        '<p style="margin:0;font-size:13.5px;line-height:1.5;color:#4C5752">'
        f'<strong style="font-weight:700;color:#1A2521">{t["mail.code.nicht.titel"]}</strong> {t["mail.code.nicht.satz"]}</p>'
        '</div></div></body></html>')


def versenden(e: Einstellungen, code: str) -> None:
    """Schickt die Mail mit dem Code an BUHA_ADRESSE (läuft im Hintergrund); Fehler nur ins Protokoll, ohne Code."""
    t = texte_de.TEXTE
    betreff = t["mail.code.betreff"].format(code=code)
    text = "\n\n".join([t["mail.code.titel"], t["mail.code.code"].format(code=code), t["mail.code.hinweis"],
                       t["mail.code.nicht.titel"] + "\n" + t["mail.code.nicht.satz"]]) + "\n"
    gestaltet = mail_html(code)
    try:
        if e.mail_datei:
            zeile = json.dumps({"an": e.adresse, "von": e.absender, "betreff": betreff, "text": text, "html": gestaltet},
                               ensure_ascii=False)
            with open(e.mail_datei, "a", encoding="utf-8") as datei:
                datei.write(zeile + "\n")
            return
        nachricht = EmailMessage()
        nachricht["From"], nachricht["To"], nachricht["Subject"] = e.absender, e.adresse, betreff
        nachricht.set_content(text, charset="utf-8")
        nachricht.add_alternative(gestaltet, subtype="html", charset="utf-8")  # gestaltete Fassung zuletzt: bevorzugt
        host, port, user, kennwort = e.smtp
        with smtplib.SMTP(host, port, timeout=20) as smtp:  # ohne Kennwort scheitert login: steht im Protokoll
            smtp.starttls()
            smtp.login(user, kennwort)
            smtp.send_message(nachricht)
    except (OSError, smtplib.SMTPException, ValueError) as ex:
        log.warning("Mail mit dem Anmeldecode nicht verschickt: %s: %s", type(ex).__name__, str(ex).replace(code, "******"))
