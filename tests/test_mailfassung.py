"""#357: Mail-Belege als PDF-Fassung: ablegen, zeigen, ans Steuerbüro geben, auslesen. Alle Mails erfunden."""

from email.message import EmailMessage

from belege.archiv import LokalesArchiv
from belege.cli import main
from belege.eingang.kern import nimm_auf
from test_buchungen import CONFIG, KONTOBLATT, kontieren, kontoblatt, zeilen

TEXT = ("Guten Tag,\nvielen Dank für Ihren Einkauf bei der Alpha Software GmbH.\nRechnungsnummer: ERF-501\n"
        "Rechnungsdatum: 03.04.2026\n1 Leistung 119,00 €\nMwSt 19 %\nGesamtbetrag 119,00 €\n")


MAILNAME = "Mail_2026-04-03_Ihre_Quittung_ERF-501.eml"


def quittung(text: str = TEXT, html: bool = True) -> bytes:
    """Eine erfundene Quittungsmail in Rohform, wie Gmail sie liefert: HTML-Teil und Textteil, Base64-kodiert."""
    m = EmailMessage()
    m["From"] = "Alpha Software GmbH <quittung@alpha.example>"
    m["To"] = "buchhaltung@muster.example"
    m["Subject"] = "Ihre Quittung ERF-501"
    m["Date"] = "Fri, 3 Apr 2026 10:00:00 +0200"
    m["Message-ID"] = "<357-1@alpha.example>"
    m["Sender"] = "Bravo Druck GmbH <versand@bravo.example>"  # Versand über einen Dienstleister
    m.set_content(text, cte="base64")
    if html:
        m.add_alternative("<html><body>" + "".join(f"<p>{z}</p>" for z in text.splitlines()) + "</body></html>",
                          subtype="html", cte="base64")
        m.set_boundary("357-grenze")  # feste Grenze: gleiche Mail, gleiche Bytes
    return m.as_bytes()


def mail_bestand(tmp_path, daten: bytes = None) -> list[str]:
    (tmp_path / "config.toml").write_text(CONFIG, encoding="utf-8")
    kontoblatt(tmp_path, KONTOBLATT)
    nimm_auf(LokalesArchiv(tmp_path / "archiv"), daten or quittung(), dateiname=MAILNAME, quelle="gmail",
             quell_id="m1/mail", quell_info={"betreff": "Ihre Quittung ERF-501"},
             empfangen_am="2026-04-03T10:00:00+02:00", index_pfad=tmp_path / "manifest.jsonl")
    return ["--config", str(tmp_path / "config.toml")]


def test_357_kontieren_liest_den_mailtext_nicht_die_rohform(tmp_path):
    kontieren(mail_bestand(tmp_path))
    konto, gruende = zeilen(tmp_path, "SELECT konto, gruende FROM vorschlag")[0]
    assert konto == 70001, gruende
    text = zeilen(tmp_path, "SELECT text FROM beleg_text")[0][0]
    assert "Content-Type" not in text and "Gesamtbetrag 119,00" in text


def test_357_kontieren_liest_frueher_roh_gespeicherten_mailtext_neu(tmp_path):
    import sqlite3

    cfg = mail_bestand(tmp_path)
    kontieren(cfg)
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    with db:  # Stand vor #357: Rohform der Mail als Belegtext gespeichert
        db.execute("UPDATE beleg_text SET text = ?", (quittung().decode(),))
    db.close()
    kontieren(cfg)
    assert "Content-Type" not in zeilen(tmp_path, "SELECT text FROM beleg_text")[0][0]
    assert zeilen(tmp_path, "SELECT konto FROM vorschlag")[0][0] == 70001


# ---- die PDF-Fassung ------------------------------------------------------------------------------------------------

def test_357_fassung_zeigt_kopf_und_text_wie_im_mailprogramm():
    from belege import erkennung, mailfassung

    pdf = mailfassung.erzeuge(quittung())
    assert pdf.startswith(b"%PDF") and pdf == mailfassung.erzeuge(quittung())  # gleiche Mail, gleiche Bytes
    text = erkennung.pdf_text(pdf)
    for teil in ("Ihre Quittung ERF-501", "Von:", "Alpha Software GmbH <quittung@alpha.example>",
                 "An:", "buchhaltung@muster.example", "Datum:", "03.04.2026, 10:00 Uhr (UTC+02:00)",
                 "Rechnungsnummer: ERF-501", "Gesamtbetrag 119,00 €"):
        assert teil in text, teil
    assert "Content-Type" not in text and "base64" not in text


def test_357_fassung_einer_html_mail_ohne_textteil_und_einer_leeren_mail():
    from belege import erkennung, mailfassung

    m = EmailMessage()
    m["Subject"] = "Beleg"
    m.set_content("<html><body><p>Betrag 5,00 €</p><script>x()</script></body></html>", subtype="html")
    assert "Betrag 5,00 €" in erkennung.pdf_text(mailfassung.erzeuge(m.as_bytes()))
    leer = erkennung.pdf_text(mailfassung.erzeuge(b"From: a@b.example\r\n\r\n"))
    assert "Mail ohne Betreff" in leer and "keinen lesbaren Text" in leer


def test_357_fassungen_nachtragen_nur_ergaenzend_und_einmal(tmp_path, capsys):
    import hashlib

    from belege import archiv, manifest, mailfassung
    from conftest import text_pdf

    cfg = mail_bestand(tmp_path)
    arch = LokalesArchiv(tmp_path / "archiv")
    nimm_auf(arch, text_pdf(["Rechnung"]), dateiname="r.pdf", quelle="datei", index_pfad=tmp_path / "manifest.jsonl")
    sha = hashlib.sha256(quittung()).hexdigest()
    vorher = sorted(p.relative_to(arch.wurzel) for p in arch.wurzel.rglob("*") if p.is_file())
    assert main(cfg + ["mailfassungen"]) == 0
    assert "1 Mail-Belege, 1 PDF-Fassungen neu abgelegt" in capsys.readouterr().out
    nachher = sorted(p.relative_to(arch.wurzel) for p in arch.wurzel.rglob("*") if p.is_file())
    assert set(nachher) - set(vorher) == {__import__("pathlib").Path(mailfassung.schluessel(sha))}  # nur ergänzt
    assert arch.lese(archiv.dokument_schluessel(sha)) == quittung()  # Original unverändert
    assert arch.lese(mailfassung.schluessel(sha)) == mailfassung.erzeuge(quittung())
    assert main(cfg + ["mailfassungen"]) == 0
    assert "1 Mail-Belege, 0 PDF-Fassungen neu abgelegt" in capsys.readouterr().out
    assert mailfassung.nachtragen(arch, manifest.lese_index(tmp_path / "manifest.jsonl")) == (0, 1)


def test_357_beschaedigtes_original_bekommt_keine_fassung(tmp_path, capsys):
    import hashlib
    import os
    import stat

    cfg = mail_bestand(tmp_path)
    pfad = tmp_path / "archiv" / "dokumente" / hashlib.sha256(quittung()).hexdigest()
    os.chmod(pfad, stat.S_IWUSR | stat.S_IRUSR)  # nur das Test-Archiv unter tmp_path
    pfad.write_bytes(b"kaputt")
    assert main(cfg + ["mailfassungen"]) == 1
    assert "beschädigt" in capsys.readouterr().err
    assert not (tmp_path / "archiv" / "fassungen").exists() or not any((tmp_path / "archiv" / "fassungen").iterdir())


# ---- Übergabepaket ans Steuerbüro ----------------------------------------------------------------------------------

def test_357_paket_enthaelt_die_pdf_statt_der_mail(tmp_path):
    import hashlib

    from belege import mailfassung
    from belege.datev import belegzip, paket

    mail_bestand(tmp_path)
    arch, sha = LokalesArchiv(tmp_path / "archiv"), hashlib.sha256(quittung()).hexdigest()
    for abgelegt in (False, True):  # vor und nach dem Lauf, der die Fassung ablegt: dieselbe Datei
        q = paket._archivbeleg(arch, sha)
        assert q.mime == "application/pdf" and q.daten == mailfassung.erzeuge(quittung()) and q.sha256 == sha
        z = belegzip.ZipBeleg(sha256=q.sha256, daten=q.daten, mime=q.mime, belegkreis=belegzip.EINGANG, beschreibung="ERF-501")
        assert z.dateiname(1).endswith(".pdf") and z.guid == belegzip.guid_fuer(sha)  # GUID bleibt die des Originals
        if not abgelegt:
            mailfassung.nachtragen(arch, __import__("belege").manifest.lese_index(tmp_path / "manifest.jsonl"))


def test_357_paket_laesst_andere_belege_unveraendert(tmp_path):
    import hashlib

    from belege.datev import paket
    from conftest import text_pdf

    mail_bestand(tmp_path)
    arch, daten = LokalesArchiv(tmp_path / "archiv"), text_pdf(["Rechnung"])
    nimm_auf(arch, daten, dateiname="r.pdf", quelle="datei", index_pfad=tmp_path / "manifest.jsonl")
    q = paket._archivbeleg(arch, hashlib.sha256(daten).hexdigest())
    assert q.daten == daten and q.mime == "application/pdf"
