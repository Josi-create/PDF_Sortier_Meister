"""
Lesbare Ansicht fuer reine XRechnung-Dateien (.xml, Issue #606) - Qt-frei.

Eine XRechnung ist eine XML-Datei in einer von zwei Schreibweisen: UBL
(``Invoice`` / ``CreditNote``) oder UN/CEFACT CII (``CrossIndustryInvoice``).
Beide sind in Deutschland zulaessig, beide werden erkannt
(``art_der_rechnung``). Die Datei selbst ist das Original und bleibt
unveraendert; ``ansicht_pdf`` setzt daneben bzw. im Vorschau-Cache ein PDF,
das nur zum Lesen da ist.

Die Ansicht entsteht in drei Schritten:

1. Die offizielle KoSIT-Visualisierung (XSLT 2.0/3.0, Apache-2.0, Ordner
   ``kosit_visualisierung``) wandelt UBL bzw. CII in ein gemeinsames
   Zwischenformat und daraus in ihre HTML-Ansicht. Ausgefuehrt wird sie mit
   SaxonC-HE (Paket ``saxonche``, MPL-2.0).
2. Aus dem Ergebnis werden nur Ueberschriften, Bezeichnungen und Werte als
   reiner Text uebernommen (``_eintraege``). Gestaltung, Skripte, Verweise
   und alles andere Aktive aus der KoSIT-Ansicht oder aus der Rechnung
   kommen so nicht ins PDF (Hinweis aus #606). Leere Felder entfallen.
3. Daraus wird mit PyMuPDF ein PDF (A4) mit durchsuchbarem Text gesetzt (``_Setzer``).

Fehlt ``saxonche``, gibt es keine Ansicht, aber eine klare Meldung
(``KeinUmwandlerGefunden``); sortieren und ablegen laesst sich die Rechnung
trotzdem. Geprueft wird die Rechnung nicht (kein Schematron).

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import os
import re
import threading
from pathlib import Path
from xml.etree import ElementTree as ET

from src.i18n import current_language, tr

ENDUNGEN = (".xml",)
KOSIT_ORDNER = Path(__file__).resolve().parent / "kosit_visualisierung"
KOSIT_STAND = "v2026-12-03"
WERKZEUG = "KoSIT, SaxonC-HE"
MAX_XML_BYTES = 20 * 1024 * 1024  # wie erechnung.MAX_XML_BYTES

# Wurzelelement (Namensraum, Name) -> (Art, erstes Stylesheet)
_ARTEN = {
    ("urn:oasis:names:specification:ubl:schema:xsd:Invoice-2", "Invoice"): ("UBL", "ubl-invoice-xr.xsl"),
    ("urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2", "CreditNote"): ("UBL", "ubl-creditnote-xr.xsl"),
    ("urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100", "CrossIndustryInvoice"): ("CII", "cii-xr.xsl"),
}
_HTML_XSL = "xrechnung-html.xsl"


# ---------------------------------------------------------------------------------------------- Erkennen

MAX_TIEFE = 50  # eine Rechnung nach EN 16931 ist keine 15 Ebenen tief


class _OhneDoctype(ET.TreeBuilder):
    """Baut den Baum, lehnt aber jede DOCTYPE ab (keine Entitaeten, nichts wird nachgeladen)
    und ebenso uebertrieben tief verschachteltes XML (Schutz fuer die Umwandlung)."""

    _tiefe = 0

    def doctype(self, *_):
        raise ValueError("DOCTYPE")

    def start(self, tag, attrs):
        self._tiefe += 1
        if self._tiefe > MAX_TIEFE:
            raise ValueError("zu tief verschachtelt")
        return super().start(tag, attrs)

    def end(self, tag):
        self._tiefe -= 1
        return super().end(tag)


class _Wurzel(Exception):  # noqa: N818 - kein Fehler, nur "weit genug gelesen"
    """Das Wurzelelement ist erreicht (``tag``) - oder eine DOCTYPE (``tag`` None)."""

    def __init__(self, tag):
        super().__init__(tag)
        self.tag = tag


class _NurWurzel:
    """Liest nur bis zum Wurzelelement; eine Datei mit DOCTYPE gilt nicht als Rechnung."""

    def doctype(self, *_):
        raise _Wurzel(None)

    def start(self, tag, _attribute):
        raise _Wurzel(tag)

    def end(self, _tag):
        pass

    def data(self, _daten):
        pass

    def close(self):
        return None


def _wurzel_art(tag) -> tuple[str, str] | None:
    if not isinstance(tag, str) or not tag.startswith("{"):
        return None
    namensraum, _, name = tag[1:].partition("}")
    return _ARTEN.get((namensraum, name))


def _lesen(xml: bytes):
    """Wurzelelement von ``xml``; ``ValueError`` bei DOCTYPE, kaputtem XML oder zu grosser Datei."""
    if not xml or len(xml) > MAX_XML_BYTES:
        raise ValueError("leer oder zu gross")
    parser = ET.XMLParser(target=_OhneDoctype())
    try:
        parser.feed(xml)
        return parser.close()
    except ET.ParseError as e:
        raise ValueError(str(e)) from e


_cache: dict[tuple, str | None] = {}
_cache_sperre = threading.Lock()
_CACHE_HOECHSTENS = 4096


def art_der_rechnung(pfad: Path | str) -> str | None:
    """``"UBL"`` oder ``"CII"``, wenn ``pfad`` eine XRechnung (.xml) ist, sonst None.

    Gelesen wird nur der Anfang der Datei bis zum Wurzelelement; das Ergebnis
    wird je Pfad, Groesse und Aenderungszeit gemerkt (der Scan-Ordner fragt oft).
    """
    pfad = Path(pfad)
    if pfad.suffix.lower() not in ENDUNGEN:
        return None
    try:
        st = pfad.stat()
    except OSError:
        return None
    schluessel = (os.path.normcase(str(pfad)), st.st_size, st.st_mtime_ns)
    with _cache_sperre:
        if schluessel in _cache:
            return _cache[schluessel]
    art = None
    if 0 < st.st_size <= MAX_XML_BYTES:
        parser = ET.XMLParser(target=_NurWurzel())
        try:
            with open(pfad, "rb") as f:
                while True:
                    stueck = f.read(65536)
                    if not stueck:
                        break
                    parser.feed(stueck)
        except _Wurzel as e:
            gefunden = _wurzel_art(e.tag)
            art = gefunden[0] if gefunden else None
        except Exception:  # noqa: BLE001 - kein XML, nicht lesbar: keine Rechnung
            art = None
    with _cache_sperre:
        if len(_cache) >= _CACHE_HOECHSTENS:
            _cache.clear()
        _cache[schluessel] = art
    return art


def ist_xrechnung_datei(pfad: Path | str) -> bool:
    """True, wenn ``pfad`` eine reine XRechnung ist (.xml, UBL oder CII)."""
    return art_der_rechnung(pfad) is not None


def ansicht_name(quelle: Path | str) -> str:
    """Name des Ansichts-PDFs neben der Rechnung: ``Rechnung (Ansicht).pdf``."""
    return tr("{name} (Ansicht).pdf").format(name=Path(quelle).stem)


# ---------------------------------------------------------------------------------------------- KoSIT + Saxon

def saxon_verfuegbar() -> bool:
    """Ist ``saxonche`` installiert? (Fehlt es, gibt es keine Ansicht.) Geladen wird es hier nicht."""
    import importlib.util

    try:
        return importlib.util.find_spec("saxonche") is not None
    except (ImportError, ValueError):
        return False


def fehlt_text() -> str:
    """Meldung, wenn ``saxonche`` fehlt."""
    return tr("Für die lesbare Ansicht einer XRechnung fehlt der Baustein \"saxonche\" (SaxonC-HE). "
              "Die Rechnung lässt sich trotzdem umbenennen und ablegen; die XML-Datei bleibt unverändert.\n"
              "Wer das Programm aus dem Quelltext startet: python -m pip install -r requirements.txt")


# SaxonC (eine eingebaute Java-Laufzeit) haengt an dem Thread, der mit ihm arbeitet: Gibt ein anderer
# Thread seine Objekte frei, beendet das das ganze Programm ("Fatal error", ausprobiert mit 13.1.1 -
# auch beim Beenden, wenn Python uebrig gebliebene Objekte im Hauptthread aufraeumt). Deshalb laeuft
# jede Umwandlung in einem eigenen kurzen Thread, der ``saxonche`` selbst laedt und alle Saxon-Objekte
# nur als lokale Variablen haelt; nach aussen geht nur Text (auch im Fehlerfall, ``_im_saxon_thread``).
# Nichts davon in Modul-Variablen merken,
# ``saxonche`` nirgends sonst importieren. Das Uebersetzen der Stylesheets kostet je Aufruf rund 0,2 s.
_saxon_sperre = threading.Lock()


def _im_saxon_thread(funktion, *argumente):
    ergebnis: list = []

    def lauf():
        try:
            ergebnis.append((funktion(*argumente), None))
        except BaseException as e:  # noqa: BLE001
            # Nur den Text weiterreichen, nie die Ausnahme selbst: An ihr haengen (Traceback) die
            # Saxon-Objekte, und der aufrufende Thread wuerde sie freigeben.
            ergebnis.append((None, f"{type(e).__name__}: {e}"))

    with _saxon_sperre:
        thread = threading.Thread(target=lauf, name="pdfsm-saxon")
        thread.start()
        thread.join()
    wert, fehler = ergebnis[0]
    if fehler is not None:
        raise ValueError(fehler)
    return wert


def _kosit(xml_text: str, erstes_xsl: str, sprache: str) -> str:
    """UBL/CII -> Zwischenformat -> KoSIT-Ansicht als wohlgeformtes XML (laeuft im Saxon-Thread)."""
    import saxonche

    proc = saxonche.PySaxonProcessor(license=False)
    xslt = proc.new_xslt30_processor()
    schritt1 = xslt.compile_stylesheet(stylesheet_file=str(KOSIT_ORDNER / erstes_xsl))
    zwischen = schritt1.transform_to_string(xdm_node=proc.parse_xml(xml_text=xml_text))
    if not zwischen:
        raise ValueError("leeres Zwischenformat")
    schritt2 = xslt.compile_stylesheet(stylesheet_file=str(KOSIT_ORDNER / _HTML_XSL))
    schritt2.set_parameter("lang", proc.make_string_value(sprache))
    # als XML statt HTML ausgeben, damit es sich sicher wieder einlesen laesst
    schritt2.set_property("!method", "xml")
    schritt2.set_property("!undeclare-prefixes", "no")
    schritt2.set_property("!omit-xml-declaration", "yes")
    ansicht = schritt2.transform_to_string(xdm_node=proc.parse_xml(xml_text=zwischen))
    if not ansicht:
        raise ValueError("leere Ansicht")
    return ansicht


# ---------------------------------------------------------------------------------------------- Ansicht lesen

def _lokal(tag) -> str:
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def _klassen(knoten) -> set[str]:
    return set((knoten.get("class") or "").split())


def _text(knoten) -> str:
    return " ".join("".join(knoten.itertext()).split())


_UEBERGEHEN = {"script", "style", "noscript", "form", "button", "head", "title", "meta", "link"}
_ZEILE = {"boxzeile", "rechnungsZeile"}
_WERT = re.compile(r"\w")


def _eintraege(wurzel) -> list[tuple]:
    """Die KoSIT-Ansicht als flache Liste: ("h", Stufe, Text) und ("z", [Zellen]).

    Stufe 1 ist ein Reiter der KoSIT-Ansicht (Uebersicht, Details ...), Stufe 2
    und 3 sind die Kaesten darin. Zeilen ohne Wert entfallen, danach auch die
    Ueberschriften, unter denen nichts mehr steht.
    """
    reiter = {}  # id des Reiters -> Beschriftung seines Knopfs
    for knopf in wurzel.iter():
        if _lokal(knopf.tag) == "button" and knopf.get("aria-controls"):
            reiter[knopf.get("aria-controls")] = _text(knopf)
    roh: list[tuple] = []
    hinweise: list[str] = []

    def gehe(knoten):
        name = _lokal(knoten.tag)
        if name in _UEBERGEHEN:
            return
        klassen = _klassen(knoten)
        if "haftungausschluss" in klassen:
            text = _text(knoten)
            if text and text not in hinweise:
                hinweise.append(text)
            return
        if knoten.get("role") == "tabpanel":
            roh.append(("h", 1, reiter.get(knoten.get("id") or "", "")))
        elif "boxtitel" in klassen or knoten.get("role") == "heading":
            roh.append(("h", 3 if "boxtitelSub" in klassen or knoten.get("aria-level") == "3" else 2, _text(knoten)))
            return
        elif name == "strong":
            roh.append(("h", 3, _text(knoten).rstrip(": ")))
            return
        elif klassen & _ZEILE or name == "tr":
            zellen = [k for k in knoten if "boxdaten" in _klassen(k) or _lokal(k.tag) in ("td", "th")]
            if zellen and not any(len(z) and _hat_block(z) for z in zellen):
                texte = [_text(z) for z in zellen]
                # Bezeichnung ohne Wert weglassen (auch wenn nur "netto" oder "%" dabeisteht)
                if any(texte) and (len(texte) == 1 or _WERT.search(texte[-1])):
                    roh.append(("z", texte))
                return
        elif not len(knoten):
            text = _text(knoten)
            if text:
                roh.append(("z", [text]))
            return
        elif knoten.text and knoten.text.strip():
            eigen = " ".join(knoten.text.split())
            if any(k.get("data-title") for k in knoten) and not _hat_block(knoten):
                # "Bezeichnung: <span>Wert</span>" in einem Element
                wert = " ".join(t for t in (_text(k) + " " + " ".join((k.tail or "").split()) for k in knoten) if t.strip())
                if _WERT.search(wert):
                    roh.append(("z", [eigen, " ".join(wert.split())]))
                return
            roh.append(("z", [eigen]))
        for kind in knoten:
            gehe(kind)
            if kind.tail and kind.tail.strip() and name not in ("html", "body"):
                roh.append(("z", [" ".join(kind.tail.split())]))

    gehe(wurzel)
    # Ueberschriften ohne Inhalt streichen (von hinten: erst die tiefste Stufe)
    eintraege: list[tuple] = []
    for eintrag in reversed(roh):
        if eintrag[0] == "h":
            folgt = eintraege[-1] if eintraege else None
            if not eintrag[2] or folgt is None or (folgt[0] == "h" and folgt[1] <= eintrag[1]):
                continue
        eintraege.append(eintrag)
    eintraege.reverse()
    return eintraege + [("z", [h]) for h in hinweise]


def _hat_block(zelle) -> bool:
    """Enthaelt die Zelle selbst wieder Zeilen oder Kaesten? Dann ist sie Behaelter, kein Wert."""
    return any(_klassen(k) & (_ZEILE | {"boxtabelle", "box", "boxtitel"}) for k in zelle.iter() if k is not zelle)


# ---------------------------------------------------------------------------------------------- PDF setzen

_SEITE = (595, 842)  # A4 in Punkt
_RAND = 50
_SPALTE = 190        # Breite der Spalte mit den Bezeichnungen
_SPALTE_MITTE = 60   # Breite der mittleren Spalten (z. B. "netto" / "brutto" bei den Summen)
_ABSTAND = 8
_SCHWARZ, _GRAU, _BLAU, _ROT = (0, 0, 0), (0.3, 0.3, 0.3), (0.12, 0.31, 0.47), (0.61, 0.17, 0)
_STEUERZEICHEN = re.compile(r"[\x00-\x1f\x7f]")


class _Setzer:
    """Kleiner Schriftsatz fuer die Ansicht: Ueberschriften, Absaetze und Zeilen mit Spalten, mit Umbruch.

    (Die Tabellen des HTML-Satzes von PyMuPDF schieben Spalten uebereinander; deshalb von Hand.)
    """

    def __init__(self):
        import pymupdf

        self.doc = pymupdf.open()
        self.schrift = {False: pymupdf.Font("helv"), True: pymupdf.Font("hebo")}
        self.seite = None
        self.y = 0.0
        self.breite = _SEITE[0] - 2 * _RAND

    def _neue_seite(self):
        self.seite = self.doc.new_page(width=_SEITE[0], height=_SEITE[1])
        for fett, schrift in self.schrift.items():
            self.seite.insert_font(fontname="F1" if fett else "F0", fontbuffer=schrift.buffer)
        self.y = _RAND

    def _platz(self, hoehe: float):
        if self.seite is None or self.y + hoehe > _SEITE[1] - _RAND - 14:
            self._neue_seite()

    def _zeilen(self, text: str, breite: float, groesse: float, fett: bool) -> list[str]:
        schrift = self.schrift[fett]
        text = "".join(z if schrift.has_glyph(ord(z)) else "?" for z in _STEUERZEICHEN.sub(" ", text))
        lang = lambda t: schrift.text_length(t, fontsize=groesse)  # noqa: E731
        zeilen, zeile = [], ""
        for wort in text.split():
            while lang(wort) > breite:  # sehr langes Wort (Kennung, Adresse): hart teilen
                n = max(1, next((i for i in range(1, len(wort) + 1) if lang(wort[:i]) > breite), len(wort)) - 1)
                if zeile:
                    zeilen.append(zeile)
                    zeile = ""
                zeilen.append(wort[:n])
                wort = wort[n:]
            probe = f"{zeile} {wort}".strip()
            if zeile and lang(probe) > breite:
                zeilen.append(zeile)
                zeile = wort
            else:
                zeile = probe
        if zeile:
            zeilen.append(zeile)
        return zeilen

    def _schreiben(self, x: float, zeilen: list[str], groesse: float, fett: bool, farbe) -> None:
        for i, zeile in enumerate(zeilen):
            self.seite.insert_text((x, self.y + groesse + i * groesse * 1.3), zeile,
                                   fontname="F1" if fett else "F0", fontsize=groesse, color=farbe)

    def absatz(self, text: str, groesse: float = 9, fett: bool = False, farbe=_SCHWARZ, davor: float = 0,
               danach: float = 2, linie: bool = False, mit_folge: float = 0) -> None:
        zeilen = self._zeilen(text, self.breite, groesse, fett)
        if not zeilen:
            return
        hoehe = len(zeilen) * groesse * 1.3
        self._platz(davor + hoehe + danach + mit_folge)  # Ueberschrift nicht allein am Seitenende
        if self.y > _RAND:
            self.y += davor
        self._schreiben(_RAND, zeilen, groesse, fett, farbe)
        self.y += hoehe
        if linie:
            self.seite.draw_line((_RAND, self.y + 2), (_SEITE[0] - _RAND, self.y + 2), color=farbe, width=0.7)
            self.y += 3
        self.y += danach

    def zeile(self, zellen: list[str]) -> None:
        """Bezeichnung links, Wert rechts; bei mehr Zellen schmale Spalten dazwischen."""
        mitte = len(zellen) - 2
        breiten = [_SPALTE] + [_SPALTE_MITTE] * mitte
        breiten.append(self.breite - sum(breiten) - _ABSTAND * (len(zellen) - 1))
        spalten = [self._zeilen(z, b, 9, False) for z, b in zip(zellen, breiten, strict=True)]
        hoehe = max(len(sp) for sp in spalten) * 9 * 1.3
        self._platz(hoehe + 2)
        x = _RAND
        for i, (sp, b) in enumerate(zip(spalten, breiten, strict=True)):
            self._schreiben(x, sp, 9, False, _SCHWARZ if i == len(zellen) - 1 else _GRAU)
            x += b + _ABSTAND
        self.y += hoehe + 2

    def speichern(self, ziel: Path, titel: str) -> int:
        seiten = self.doc.page_count
        for i, seite in enumerate(self.doc, start=1):
            seite.insert_text((_SEITE[0] - _RAND - 40, _SEITE[1] - _RAND + 14), f"{i} / {seiten}",
                              fontname="F0", fontsize=8, color=_GRAU)
        try:
            self.doc.subset_fonts()  # nur die benutzten Zeichen einbetten
        except Exception:  # noqa: BLE001 - aeltere pymupdf ohne fontTools: PDF wird nur etwas groesser
            pass
        self.doc.set_metadata({"title": titel, "creator": "PDF Sortier Meister", "producer": WERKZEUG})
        self.doc.save(str(ziel), garbage=3, deflate=True)
        return seiten


def _pdf_setzen(eintraege: list[tuple], titel: str, hinweis: str, warnungen: list[str], ziel: Path) -> int:
    """Setzt die Ansicht als A4-PDF nach ``ziel``; liefert die Seitenzahl."""
    setzer = _Setzer()
    try:
        setzer.absatz(titel, groesse=14, fett=True, danach=4)
        setzer.absatz(hinweis, groesse=8, farbe=_GRAU, danach=4)
        for warnung in warnungen:
            setzer.absatz(warnung, farbe=_ROT)
        for eintrag in eintraege:
            if eintrag[0] == "h":
                if eintrag[1] == 1:
                    setzer.absatz(eintrag[2], groesse=12, fett=True, farbe=_BLAU, davor=12, danach=4, linie=True,
                                  mit_folge=40)
                else:
                    setzer.absatz(eintrag[2], groesse=10 if eintrag[1] == 2 else 9, fett=True,
                                  farbe=_SCHWARZ if eintrag[1] == 2 else _GRAU, davor=8 if eintrag[1] == 2 else 5,
                                  mit_folge=16)
            elif len(eintrag[1]) == 1:
                setzer.absatz(eintrag[1][0])
            else:
                setzer.zeile(eintrag[1])
        return setzer.speichern(ziel, titel)
    finally:
        setzer.doc.close()


def ansicht_pdf(quelle: Path | str, ziel: Path | str) -> int:
    """Schreibt die lesbare Ansicht der XRechnung ``quelle`` als PDF nach ``ziel``; liefert die Seitenzahl.

    ``quelle`` wird nur gelesen.

    Raises:
        KeinUmwandlerGefunden: ``saxonche`` fehlt
        UmwandlungFehler: keine XRechnung, kaputtes XML oder die Ansicht liess sich nicht erzeugen
    """
    from src.core import erechnung
    from src.core.office_convert import KeinUmwandlerGefunden, UmwandlungFehler

    quelle, ziel = Path(quelle), Path(ziel)
    try:
        if quelle.stat().st_size > MAX_XML_BYTES:
            raise ValueError("zu gross")
        xml = quelle.read_bytes()
        wurzel = _lesen(xml)
    except (OSError, ValueError) as e:
        raise UmwandlungFehler(tr("Die XML-Datei lässt sich nicht lesen: {name}").format(name=quelle.name)) from e
    art = _wurzel_art(wurzel.tag)
    if art is None:
        raise UmwandlungFehler(tr("Die XML-Datei ist keine XRechnung (weder UBL noch CII): {name}")
                               .format(name=quelle.name))
    if not saxon_verfuegbar():
        raise KeinUmwandlerGefunden(fehlt_text())
    sprache = "de" if current_language().lower().startswith("de") else "en"
    try:
        # Neu geschrieben statt roh weitergereicht: ohne DOCTYPE, Kommentare und Verarbeitungsanweisungen
        ansicht = _im_saxon_thread(_kosit, ET.tostring(wurzel, encoding="unicode"), art[1], sprache)
        eintraege = _eintraege(ET.fromstring(ansicht))
    except Exception as e:  # noqa: BLE001 - Saxon meldet Fehler als eigene Ausnahmen
        raise UmwandlungFehler(tr("Die Ansicht der XRechnung ließ sich nicht erzeugen: {name}")
                               .format(name=quelle.name)) from e
    if not any(e[0] == "z" and len(e[1]) > 1 for e in eintraege):
        raise UmwandlungFehler(tr("Die XRechnung enthält keine lesbaren Angaben: {name}").format(name=quelle.name))
    daten = erechnung.rechnungsdaten(xml)
    titel = tr("Ansicht der E-Rechnung {name}").format(name=quelle.name)
    hinweis = tr("Diese Ansicht hat PDF Sortier Meister mit der KoSIT-Visualisierung aus der XML-Datei erzeugt "
                 "(XRechnung, Schreibweise {art}). Sie dient nur zum Lesen. Maßgeblich ist allein die XML-Datei: "
                 "Sie muss unverändert aufbewahrt und so auch an den Steuerberater weitergegeben werden.").format(art=art[0])
    try:
        return _pdf_setzen(eintraege, titel, hinweis, daten.warnungen if daten else [], ziel)
    except Exception as e:  # noqa: BLE001
        ziel.unlink(missing_ok=True)
        raise UmwandlungFehler(tr("Die Ansicht der XRechnung ließ sich nicht erzeugen: {name}")
                               .format(name=quelle.name)) from e


# ---------------------------------------------------------------------------------------------- Text (Suche)

def rechnungstext(pfad: Path | str) -> str:
    """Kurzer Text der Rechnung fuer Suche, Kachel und Ordner-Vorschlag (ohne Saxon); "" wenn unlesbar."""
    from src.core import erechnung

    try:
        pfad = Path(pfad)
        if pfad.stat().st_size > MAX_XML_BYTES:
            return ""
        daten = erechnung.rechnungsdaten(pfad.read_bytes())
    except OSError:
        return ""
    if daten is None:
        return ""
    zeilen = [tr("E-Rechnung") + (f" {daten.nummer}" if daten.nummer else "")]
    for bezeichnung, wert in ((tr("Rechnungsdatum"), daten.datum), (tr("Verkäufer"), daten.verkaeufer),
                              (tr("Käufer"), daten.kaeufer)):
        if wert:
            zeilen.append(f"{bezeichnung}: {wert}")
    for name, betrag in daten.positionen:
        if name:
            zeilen.append(f"{name} {betrag}".strip())
    waehrung = f" {daten.waehrung}" if daten.waehrung else ""
    for bezeichnung, wert in ((tr("Netto"), daten.netto), (tr("Umsatzsteuer"), daten.steuer),
                              (tr("Brutto"), daten.brutto), ("IBAN", daten.iban)):
        if wert:
            zeilen.append(f"{bezeichnung}: {wert}{'' if bezeichnung == 'IBAN' else waehrung}")
    return "\n".join(zeilen)
