"""Einfache PDF-Dateien aus Text (#361, auch für Mail-Belege #357): Titel, Angaben (Name und Wert), Absätze.

Reines Python ohne Browser und ohne neue Abhängigkeit: der Dienst sieht auf dem Server keinen Browser (ADR-0040). Gleiche
Eingabe ergibt gleiche Bytes (kein Zeitstempel, keine Zufallskennung), damit die Prüfsumme im Archiv nachvollziehbar bleibt.
Schrift ist Helvetica (in jedem PDF-Programm vorhanden) mit dem Zeichensatz WinAnsi; andere Zeichen werden auf ihren
Grundbuchstaben zurückgeführt, sonst als „[U+1F697]“ geschrieben: nichts verschwindet und nichts wird zu „?“.
"""
from __future__ import annotations

import unicodedata

BREITE, HOEHE, RAND = 595, 842, 62  # A4 in Punkt
SPALTE = 150  # Breite der Namen links neben den Werten
_NORMAL = ("278 278 355 556 556 889 667 191 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556 278 278 584 "
           "584 584 556 1015 667 667 722 722 667 611 778 722 278 500 667 556 833 722 778 667 778 722 667 611 722 667 944 667 667 "
           "611 278 278 278 469 556 333 556 556 500 556 556 278 556 556 222 222 500 222 833 556 556 556 556 333 500 278 556 500 "
           "722 500 500 500 334 260 334 584")  # Zeichenbreiten 32 bis 126 aus den Adobe-Maßen von Helvetica
_WEITEN = dict(enumerate(map(int, _NORMAL.split()), 32))
_FETT = 1.08  # Helvetica-Bold läuft höchstens so viel breiter; reicht für den Umbruch


_OHNE_ZERLEGUNG = str.maketrans("ŁłĐđĦħıŦŧ", "LlDdHhiTt")  # Unicode kennt für sie keinen Grundbuchstaben


def _grund(z: str) -> bytes:
    """Ein Zeichen außerhalb von WinAnsi als Grundbuchstabe, sonst leer."""
    return unicodedata.normalize("NFKD", z.translate(_OHNE_ZERLEGUNG)).encode("ascii", "ignore")


def lesbar(text: str) -> str | None:
    """Der Text ohne Zeichen, die nur als „[U+…]“ erschienen (Emoji); None, wenn dabei Buchstaben oder Ziffern verloren gingen."""
    fertig = []
    for z in unicodedata.normalize("NFC", text):
        if z.isspace() or z.encode("cp1252", "ignore") or _grund(z):
            fertig.append(z)
        elif unicodedata.category(z)[0] in "LN":
            return None
    return " ".join("".join(fertig).split())


def _bytes(text: str) -> bytes:
    """Der Text in WinAnsi; Steuerzeichen fallen weg."""
    fertig = bytearray()
    for z in unicodedata.normalize("NFC", text):
        if unicodedata.category(z) in ("Cc", "Cf"):
            z = " " if z == "\t" else ""
        try:
            fertig += z.encode("cp1252")
        except UnicodeEncodeError:
            fertig += _grund(z) or (b"" if unicodedata.category(z)[0] == "M" else b"[U+%04X]" % ord(z))
    return bytes(fertig)


def _weite(text: str, groesse: float, fett: bool = False) -> float:
    summe = 0
    for b, z in ((b, bytes([b]).decode("cp1252", "replace")) for b in _bytes(text)):
        grund = unicodedata.normalize("NFD", z)[0]
        summe += _WEITEN.get(b) or _WEITEN.get(ord(grund)) or 1000  # Umlaut so breit wie sein Grundbuchstabe, Unbekanntes breit
    return summe * groesse / 1000 * (_FETT if fett else 1)


def umbrechen(text: str, breite: float, groesse: float, fett: bool = False) -> list[str]:
    """Zeilen, die in `breite` passen; vorhandene Zeilenumbrüche bleiben, überlange Wörter werden getrennt."""
    zeilen = []
    for absatz in text.splitlines() or [""]:
        zeile = ""
        for wort in absatz.split():
            while _weite(wort, groesse, fett) > breite:
                n = next(i for i in range(len(wort), 0, -1) if i == 1 or _weite(wort[:i], groesse, fett) <= breite)
                zeilen += [zeile] if zeile else []
                zeile = ""
                zeilen.append(wort[:n])
                wort = wort[n:]
            if zeile and _weite(f"{zeile} {wort}", groesse, fett) > breite:
                zeilen.append(zeile)
                zeile = wort
            else:
                zeile = f"{zeile} {wort}".strip()
        zeilen.append(zeile)
    return zeilen


class _Satz:
    """Setzt Zeilen von oben nach unten und beginnt bei Bedarf eine neue Seite."""

    def __init__(self):
        self.seiten: list[list[bytes]] = [[]]
        self.y = HOEHE - RAND

    def platz(self, hoehe: float) -> None:
        if self.y - hoehe < RAND:
            self.seiten.append([])
            self.y = HOEHE - RAND
        self.y -= hoehe

    def text(self, x: float, text: str, groesse: float, fett: bool = False) -> None:
        roh = _bytes(text).replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
        self.seiten[-1].append(b"BT /%s %g Tf %g %g Td (%s) Tj ET" % (b"F2" if fett else b"F1", groesse, x, self.y, roh))


def erzeuge(titel: str, angaben: list[tuple[str, str]] = (), absaetze: list[str] = ()) -> bytes:
    """Das PDF: Titel, darunter die Angaben (Name links, Wert rechts, mit Umbruch), darunter die Absätze."""
    s, voll = _Satz(), BREITE - 2 * RAND
    for zeile in umbrechen(titel, voll, 18, True):
        s.platz(24)
        s.text(RAND, zeile, 18, True)
    s.platz(10)
    for name, wert in angaben:
        links, rechts = umbrechen(name, SPALTE - 10, 10, True), umbrechen(wert, voll - SPALTE, 10)
        for i in range(max(len(links), len(rechts))):
            s.platz(14)
            if i < len(links):
                s.text(RAND, links[i], 10, True)
            if i < len(rechts):
                s.text(RAND + SPALTE, rechts[i], 10)
        s.platz(5)
    for absatz in absaetze:
        s.platz(8)
        for zeile in umbrechen(absatz, voll, 10):
            s.platz(14)
            s.text(RAND, zeile, 10)
    return _datei(titel, [b"\n".join(seite) for seite in s.seiten])


def _datei(titel: str, seiten: list[bytes]) -> bytes:
    """Die Objekte der Datei mit Querverweistabelle; Objekt 1 Katalog, 2 Seitenbaum, 3 und 4 Schriften, 5 Titel."""
    kinder = " ".join(f"{6 + 2 * i} 0 R" for i in range(len(seiten)))
    schrift = "<< /Type /Font /Subtype /Type1 /BaseFont /%s /Encoding /WinAnsiEncoding >>"
    objekte = [b"<< /Type /Catalog /Pages 2 0 R /Lang (de) >>",
               f"<< /Type /Pages /Kids [{kinder}] /Count {len(seiten)} >>".encode(),
               (schrift % "Helvetica").encode(), (schrift % "Helvetica-Bold").encode(),
               b"<< /Title <FEFF%s> /Producer (BuHa) >>" % titel.encode("utf-16-be", "replace").hex().upper().encode()]
    for i, inhalt in enumerate(seiten):
        objekte += [f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {BREITE} {HOEHE}] /Contents {7 + 2 * i} 0 R "
                    "/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>".encode(),
                    b"<< /Length %d >>\nstream\n%s\nendstream" % (len(inhalt), inhalt)]
    aus, stellen = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"), []
    for nr, o in enumerate(objekte, 1):
        stellen.append(len(aus))
        aus += b"%d 0 obj\n%s\nendobj\n" % (nr, o)
    tabelle = len(aus)
    aus += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objekte) + 1) + b"".join(b"%010d 00000 n \n" % x for x in stellen)
    aus += b"trailer\n<< /Size %d /Root 1 0 R /Info 5 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objekte) + 1, tabelle)
    return bytes(aus)
