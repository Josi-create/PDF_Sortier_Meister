"""Textebene ohne Wortpositionen: mit KI entzifferter Text in der PDF (Issue #450, Qt-frei).

"Handschrift mit KI entziffern" (``src/core/handschrift_ki.py``) liefert je
Seite nur den Text, nicht die Lage der Woerter. Damit der Text trotzdem mit
der Datei mitreist (Suche im Explorer, Kopieren in einem anderen Programm),
entsteht hier je Seite eine reine Text-PDF im selben Aufbau wie die von
Tesseract: unsichtbare Schrift ``GlyphLessFont``, die Zeilen gleichmaessig von
oben nach unten ueber die Seite verteilt. Geschrieben wird sie auf demselben
gesicherten Weg wie jede andere Textebene (``textebene.datei_schreiben`` mit
``ersetzen``: Sicherungskopie, Pruefung, Protokoll, Rueckgaengig).

Dazu gehoert das Ersetzen: Eine Textebene, die PDFSM frueher selbst aufgelegt
hat (Tesseract im Indexlauf oder eine fruehere Entzifferung), haengt als
eigener Inhalts-Stream an der Seite und laesst sich abhaengen, ohne den
uebrigen Seiteninhalt anzufassen (``eigene_ebenen`` / ``ebenen_abhaengen``).
Text, der anders in der Seite steht (echter Text, Textebene eines
Scanprogramms), wird nie veraendert; solche Seiten bleiben, wie sie sind.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import base64
import re
import textwrap
import unicodedata
import zlib

from src.search import extract

SCHRIFT_NAME = "f-0-0"
MAX_ZEICHEN_JE_ZEILE = 150
MAX_SCHRIFTGRAD = 12.0
RAND_ANTEIL = 0.05              # Rand oben/unten/links/rechts als Anteil der Seite

# Die 572 Byte grosse Schrift "GlyphLessFont" (ein leeres Zeichen fuer alle Codes) stammt aus Tesseract
# (tessdata/pdf.ttf, Apache License 2.0, https://github.com/tesseract-ocr/tesseract). Dieselbe Schrift betten
# Tesseract und OCRmyPDF in ihre Textebenen ein; daran erkennt ``extract.hat_ocr_textebene`` eine Textebene.
_GLYPHLESS_TTF = base64.b64decode(
    "AAEAAAAKAIAAAwAgT1MvMlbeyJQAAAEoAAAAYGNtYXAACgA0AAABkAAAAB5nbHlmFSJBJAAAAbgA"
    "AAAYaGVhZAt48WUAAACsAAAANmhoZWEMAgQCAAAA5AAAACRobXR4BAAAAAAAAYgAAAAIbG9jYQAM"
    "AAAAAAGwAAAABm1heHAABAAFAAABCAAAACBuYW1l8usW2gAAAdAAAABLcG9zdAABAAEAAAIcAAAA"
    "IAABAAAAAQAAsJRxEF8PPPUEBwgAAAAAAM+a/G4AAAAA1MOn8gAAAAAEAAgAAAAAEAACAAAAAAAA"
    "AAEAAAgA//8AAAQAAAAAAAQAAAEAAAAAAAAAAAAAAAAAAAACAAEAAAACAAQAAQAAAAAAAQAAAAAA"
    "AAAAAAAAAAAAAAAAAwAAAZAABQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAUAAQABAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAR09PRwBAAAAAAAAB//8AAAABAAGAAAAAAAAAAAAAAAAAAAABAAAAAAAABAAA"
    "AAAAAAIAAQAAAAAAFAADAAAAAAAUAAYACgAAAAAAAAAAAAAAAAAMAAAAAQAAAAAEAAgAAAMAADEh"
    "ESEEAPwACAAAAAADACoAAAADAAAABQAWAAAAAQAAAAAABQALABYAAwABBAkABQAWAAAAVgBlAHIA"
    "cwBpAG8AbgAgADEALgAwVmVyc2lvbiAxLjAAAAEAAAAAAAAAAAAAAAAAAQAAAAAAAAAAAAAAAAAA"
    "AAA="
)

_TO_UNICODE = (
    b"/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
    b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
    b"/CMapName /Adobe-Identify-UCS def\n/CMapType 2 def\n"
    b"1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
    b"1 beginbfrange\n<0000> <FFFF> <0000>\nendbfrange\n"
    b"endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n"
)

# Inhalts-Stream, mit dem PyMuPDF (``show_pdf_page``) eine Ueberlagerung aufruft: nur ein XObject (ggf. mit Matrix)
_ZAHL = rb"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_VERWEIS = re.compile(r"/([^\s/<>\[\]()]+)\s+(\d+)\s+0\s+R")
_NUR_XOBJECT = re.compile(rb"\s*q\s+(?:(?:" + _ZAHL + rb"\s+){6}cm\s+)?/([^\s/<>\[\]()]+)\s+Do\s+Q\s*")


def zeilen(text: str) -> list[str]:
    """Den entzifferten Text in Zeilen fuer die Textebene: ohne Leerzeilen, Steuerzeichen und ueberlange Zeilen.

    Zeichen ausserhalb der Grundebene von Unicode (z. B. Emojis) fallen weg:
    Die Schrift kennt nur 16-Bit-Codes.
    """
    erg: list[str] = []
    for roh in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        sauber = "".join(
            " " if ch in "\t\xa0" else ch
            for ch in roh
            if ch in "\t\xa0" or (ord(ch) < 0x10000 and not unicodedata.category(ch).startswith("C"))
        )
        sauber = " ".join(sauber.split())
        if not sauber:
            continue
        erg.extend(textwrap.wrap(sauber, MAX_ZEICHEN_JE_ZEILE, break_long_words=True) or [])
    return erg


def _inhalt(breite: float, hoehe: float, text_zeilen: list[str]) -> bytes:
    """Inhalts-Stream: jede Zeile unsichtbar (``3 Tr``), gleichmaessig von oben nach unten verteilt."""
    rand_x = breite * RAND_ANTEIL
    rand_y = hoehe * RAND_ANTEIL
    nutz_b = max(1.0, breite - 2 * rand_x)
    abstand = max(1.0, hoehe - 2 * rand_y) / len(text_zeilen)
    grad = max(1.0, min(MAX_SCHRIFTGRAD, 0.8 * abstand))
    teile = [b"BT\n3 Tr\n"]
    for i, zeile in enumerate(text_zeilen):
        # Jedes Zeichen der Schrift ist ein halbes Geviert breit; zu lange Zeilen werden gestaucht
        dehnung = min(100.0, 100.0 * nutz_b / (len(zeile) * 0.5 * grad))
        y = hoehe - (rand_y + i * abstand + grad)
        kodiert = zeile.encode("utf-16-be").hex().upper().encode("ascii")
        teile.append(b"/%s %.2f Tf %.2f Tz 1 0 0 1 %.2f %.2f Tm <%s> Tj\n"
                     % (SCHRIFT_NAME.encode("ascii"), grad, dehnung, rand_x, y, kodiert))
    teile.append(b"ET\n")
    return b"".join(teile)


def text_pdf(breite: float, hoehe: float, text: str) -> bytes | None:
    """Reine Text-PDF fuer eine Seite dieser Groesse (wie angezeigt); None, wenn kein Text bleibt."""
    import pymupdf

    text_zeilen = zeilen(text)
    if not text_zeilen or breite <= 0 or hoehe <= 0:
        return None
    doc = pymupdf.open()
    try:
        seite = doc.new_page(width=breite, height=hoehe)

        def objekt(woerterbuch: str, daten: bytes | None = None) -> int:
            xref = doc.get_new_xref()
            doc.update_object(xref, woerterbuch)
            if daten is not None:
                doc.update_stream(xref, daten, compress=True)
            return xref

        datei = objekt(f"<< /Length1 {len(_GLYPHLESS_TTF)} >>", _GLYPHLESS_TTF)
        beschreibung = objekt(
            "<< /Type /FontDescriptor /FontName /GlyphLessFont /Flags 5 /FontBBox [ 0 0 500 1000 ] "
            f"/ItalicAngle 0 /Ascent 1000 /Descent -1 /CapHeight 1000 /StemV 80 /FontFile2 {datei} 0 R >>")
        # Jeder Code zeigt auf das eine (leere) Zeichen der Schrift
        cid_gid = objekt("<< >>", b"\x00\x01" * 65536)
        cid_schrift = objekt(
            "<< /Type /Font /Subtype /CIDFontType2 /BaseFont /GlyphLessFont "
            "/CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> "
            f"/FontDescriptor {beschreibung} 0 R /CIDToGIDMap {cid_gid} 0 R /DW 500 >>")
        unicode_tabelle = objekt("<< >>", _TO_UNICODE)
        schrift = objekt(
            "<< /Type /Font /Subtype /Type0 /BaseFont /GlyphLessFont /Encoding /Identity-H "
            f"/DescendantFonts [ {cid_schrift} 0 R ] /ToUnicode {unicode_tabelle} 0 R >>")
        inhalt = objekt("<< >>", _inhalt(breite, hoehe, text_zeilen))
        doc.xref_set_key(seite.xref, "Resources", f"<< /Font << /{SCHRIFT_NAME} {schrift} 0 R >> >>")
        seite.set_contents(inhalt)
        return doc.tobytes(deflate=True)
    finally:
        doc.close()


# --------------------------------------------------------------------------- vorhandene Textebene ersetzen

def _verweise(doc, xref: int, schluessel: str) -> dict[str, int] | None:
    """Name -> xref eines Woerterbuchs aus lauter Verweisen (``Resources/XObject``, ``Resources/Font``).

    Leer, wenn es das Woerterbuch nicht gibt; None, wenn es etwas anderes als
    Verweise enthaelt (dann wird die Seite nicht angefasst).
    """
    art, wert = doc.xref_get_key(xref, schluessel)
    if art == "null":
        return {}
    if art == "xref":                       # das Woerterbuch ist ein eigenes Objekt
        ziel = int(wert.split()[0])
        erg = {}
        for name in doc.xref_get_keys(ziel):
            art_n, wert_n = doc.xref_get_key(ziel, name)
            if art_n != "xref":
                return None
            erg[name] = int(wert_n.split()[0])
        return erg
    if art != "dict":
        return None
    paare = _VERWEIS.findall(wert)
    if _VERWEIS.sub("", wert).replace("<", "").replace(">", "").strip():
        return None                         # z. B. ein eingebettetes Woerterbuch statt eines Verweises
    return {name: int(nr) for name, nr in paare}


def _nur_textebene(doc, xref: int, tiefe: int = 0) -> bool:
    """Ist das XObject eine reine OCR-Textebene: nur Schrift ``GlyphLessFont``, keine Bilder?

    ``show_pdf_page`` verschachtelt: ein Formular ruft das Formular mit der
    eigentlichen Seite auf; deshalb duerfen Formulare enthalten sein, wenn sie
    selbst reine Textebenen sind.
    """
    if tiefe > 4 or doc.xref_get_key(xref, "Subtype") != ("name", "/Form"):
        return False
    schriften = _verweise(doc, xref, "Resources/Font")
    formulare = _verweise(doc, xref, "Resources/XObject")
    if schriften is None or formulare is None or not (schriften or formulare):
        return False
    for ziel in schriften.values():
        basis = doc.xref_get_key(ziel, "BaseFont")
        if basis[0] != "name" or extract.OCR_SCHRIFT not in basis[1]:
            return False
    return all(_nur_textebene(doc, ziel, tiefe + 1) for ziel in formulare.values())


def eigene_ebenen(doc, seite) -> list[int]:
    """Inhalts-Streams der Seite, die nichts tun, als eine reine OCR-Textebene aufzurufen.

    So legt PDFSM jede Textebene auf (``textebene.ebene_auflegen``). Nur diese
    Streams lassen sich abhaengen, ohne den uebrigen Seiteninhalt anzufassen.
    """
    try:
        xobjects = _verweise(doc, seite.xref, "Resources/XObject") or {}
        erg = []
        for xref in seite.get_contents():
            m = _NUR_XOBJECT.fullmatch(doc.xref_stream(xref) or b"")
            if not m:
                continue
            ziel = xobjects.get(m.group(1).decode("latin-1"))
            if ziel and _nur_textebene(doc, ziel):
                erg.append(xref)
        return erg
    except Exception:  # noqa: BLE001 - ungewoehnlicher Aufbau: dann wird nichts ersetzt
        return []


def ebenen_abhaengen(doc, seite) -> int:
    """Die eigenen Textebenen der Seite aus ``/Contents`` nehmen; liefert ihre Anzahl.

    Die uebrigen Inhalts-Streams bleiben in ihrer Reihenfolge und unveraendert.
    Die abgehaengten Objekte bleiben in der Datei (inkrementelles Speichern),
    werden aber nicht mehr ausgefuehrt: Ihr Text ist weder zu sehen noch zu finden.
    """
    weg = set(eigene_ebenen(doc, seite))
    if not weg:
        return 0
    rest = [x for x in seite.get_contents() if x not in weg]
    doc.xref_set_key(seite.xref, "Contents", "[" + " ".join(f"{x} 0 R" for x in rest) + "]")
    return len(weg)
