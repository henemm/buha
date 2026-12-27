"""Versionswort (#236): ein merkbarer Name aus zwei Wörtern für jede Fassung der Web-App, z. B. „Fuchs-Laterne“.

Der Name folgt allein aus dem Stand der App (dienst.STAND_DER_APP, 16 Hex-Zeichen): die ersten 8 Hex-Zeichen als Zahl n,
vorn LISTE_VORN[n % 40], hinten LISTE_HINTEN[(n // 40) % 40]. Rein, ohne Zustand, ohne Uhr.

Die beiden Listen sind nach der ersten Auslieferung festgeschrieben: nie ändern, nie umsortieren, auch nichts anhängen.
Jede Änderung gäbe allen Fassungen neue Namen und machte alte Hinweise irreführend. Der Name ist ein Eigenname und wird
nie übersetzt; er steht nur hier, nicht im Textkatalog und nicht in app.js oder sw.js.
"""
import re

LISTE_VORN = (  # Tiere
    "Adler", "Biber", "Dachs", "Delfin", "Eisvogel", "Elch", "Eule", "Falke", "Fasan", "Fink",
    "Frosch", "Gams", "Gecko", "Igel", "Iltis", "Kauz", "Kranich", "Krebs", "Lachs", "Luchs",
    "Marder", "Molch", "Otter", "Fuchs", "Pirol", "Rabe", "Reh", "Robbe", "Specht", "Star",
    "Storch", "Taube", "Tiger", "Uhu", "Wal", "Wiesel", "Wolf", "Zander", "Zebra", "Zeisig",
)
LISTE_HINTEN = (  # Dinge
    "Anker", "Becher", "Bogen", "Brunnen", "Buch", "Deckel", "Eimer", "Feder", "Fahne", "Flasche",
    "Glocke", "Hammer", "Harfe", "Kamm", "Kerze", "Kessel", "Kompass", "Korb", "Laterne", "Leiter",
    "Mantel", "Muschel", "Nadel", "Pinsel", "Ruder", "Sanduhr", "Schale", "Schirm", "Seil", "Spiegel",
    "Teller", "Trommel", "Truhe", "Vase", "Waage", "Wagen", "Zange", "Zelt", "Ziegel", "Zither",
)
_ANFANG = re.compile(r"[0-9a-fA-F]{8}")


def name(stand: str) -> str:
    """Name der Fassung zum Stand; ValueError, wenn der Stand nicht mit mindestens 8 Hex-Zeichen beginnt."""
    if not _ANFANG.match(stand):
        raise ValueError("Stand beginnt nicht mit 8 Hex-Zeichen")
    n = int(stand[:8], 16)
    vorn = LISTE_VORN[n % len(LISTE_VORN)]
    hinten = LISTE_HINTEN[(n // len(LISTE_VORN)) % len(LISTE_HINTEN)]
    return f"{vorn}-{hinten}"
