"""Wiedervorlage je Dokument (#592). XMP-Schlüssel unabhängig vom XML-Präfix."""

from datetime import date
from xml.etree import ElementTree

NS = "https://github.com/Josi-create/PDF_Sortier_Meister/ns/1.0/"
DATUM = f"{{{NS}}}Wiedervorlage"
NOTIZ = f"{{{NS}}}WiedervorlageNotiz"


def schreiben(meta, datum, notiz):
    """None lässt den bisherigen Wert stehen. Ein leeres Datum entfernt auch die Notiz."""
    if datum is not None:
        if datum:
            meta[DATUM] = date.fromisoformat(datum).isoformat()
        else:
            if DATUM in meta:
                del meta[DATUM]
            notiz = ""
    if notiz is not None:
        if notiz and DATUM in meta:
            meta[NOTIZ] = notiz
        elif NOTIZ in meta:
            del meta[NOTIZ]


def aus_xmp(xml: str) -> dict:
    """Für den Suchindex direkt aus dem XMP-Paket lesen, ohne die PDF erneut zu öffnen."""
    if NS not in xml or "<!DOCTYPE" in xml:
        return {}
    try:
        root = ElementTree.fromstring(xml)
        datum = date.fromisoformat(root.findtext(".//" + DATUM) or "")
    except (ElementTree.ParseError, ValueError):
        return {}
    werte = {"wiedervorlage": datum.isoformat()}
    notiz = root.findtext(".//" + NOTIZ)
    if notiz:
        werte["wiedervorlage_notiz"] = notiz
    return werte
