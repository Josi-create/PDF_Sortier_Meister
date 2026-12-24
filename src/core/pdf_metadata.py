"""
PDF-Metadaten-Writer für XMP-Standard.

Schreibt Metadaten direkt in PDF-Dateien (dual: XMP in PDF + SQLite-Index).
Lesbar in Adobe Acrobat, DEVONthink und den Windows-Eigenschaften.
paperless-ngx wertet eingebettete PDF-Metadaten beim Import NICHT aus
(Maintainer in Discussion #5053); dort zaehlt nur der Dateiname.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from src.core import schlagwoerter as schlagwort_regeln
from src.core.metadata_choices import clean_category


# Custom XMP-Namespace für PDF Sortier Meister
CUSTOM_NS = "http://pdfsortiermeister.de/ns/1.0/"
CUSTOM_PREFIX = "psm"


@dataclass
class PDFMetadata:
    """Metadaten-Container für eine PDF-Datei."""
    # Standard XMP-Felder
    title: Optional[str] = None            # dc:title
    subject: Optional[str] = None          # dc:subject (Kategorie)
    description: Optional[str] = None      # dc:description (Zusammenfassung)
    keywords: Optional[str] = None         # pdf:Keywords (kommagetrennt)
    # Schlagwoerter des Nutzers (Issue #231), z.B. "Steuer/Werbungskosten, Haus". Sie stehen
    # zusammen mit den automatischen Stichwoertern in pdf:Keywords. Beim Schreiben:
    # None = die der Datei bleiben, "" = alle entfernen. Beim Lesen: None = keine.
    schlagwoerter: Optional[str] = None

    # Custom-Felder (Steuer/Buchhaltung)
    korrespondent: Optional[str] = None    # Firmenname/Absender
    buchungsdatum: Optional[str] = None    # ISO: YYYY-MM-DD
    steuerjahr: Optional[str] = None       # z.B. "2024"
    betrag: Optional[str] = None           # z.B. "142.50" (Brutto, Fallback)
    betrag_netto: Optional[str] = None     # Nettobetrag z.B. "119.75"
    betrag_brutto: Optional[str] = None    # Bruttobetrag z.B. "142.50"
    iban: Optional[str] = None             # IBAN des Absenders
    waehrung: Optional[str] = None         # EUR/USD
    mwst_satz: Optional[str] = None        # 7 / 19
    steuerlich_absetzbar: Optional[str] = None  # ja / nein / teilweise
    einheit: Optional[str] = None          # Verbrauchsstelle/Wohnung (Issue #257)
    # Eigene Notiz zum Dokument (Issue #298), Freitext, auch mehrzeilig. Beim Schreiben:
    # None = die der Datei bleibt, "" = entfernen. Beim Lesen: None = keine.
    notiz: Optional[str] = None
    # Frist aus dem Dokument (Issue #393): Tag als ISO YYYY-MM-DD und kurzer Text wie
    # "Einspruch bis". Beim Schreiben: None = die der Datei bleibt, "" = entfernen
    # (eine entfernte Frist nimmt ihren Text mit). Beim Lesen: None = keine.
    frist: Optional[str] = None
    frist_text: Optional[str] = None
    # Standort des Papier-Originals (Issue #593), z. B. "Ordner 7, Keller". Beim Schreiben:
    # None = der der Datei bleibt, "" = entfernen. Beim Lesen: None = keiner.
    standort: Optional[str] = None
    wiedervorlage: Optional[str] = None
    wiedervorlage_notiz: Optional[str] = None

    def has_any_data(self) -> bool:
        """Prüft ob mindestens ein Feld gesetzt ist."""
        return any([
            self.title, self.subject, self.description, self.keywords,
            self.korrespondent, self.buchungsdatum, self.steuerjahr,
            self.betrag, self.betrag_netto, self.betrag_brutto,
            self.iban, self.waehrung, self.mwst_satz,
            self.steuerlich_absetzbar, self.einheit,
        ]) or any(wert is not None for wert in (
            self.schlagwoerter, self.notiz, self.frist, self.frist_text, self.standort,
            self.wiedervorlage, self.wiedervorlage_notiz))

    def to_dict(self) -> dict:
        """Gibt alle gesetzten Felder als Dictionary zurück."""
        result = {}
        for field_name in [
            "title", "subject", "description", "keywords", "schlagwoerter",
            "korrespondent", "buchungsdatum", "steuerjahr",
            "betrag", "betrag_netto", "betrag_brutto", "iban",
            "waehrung", "mwst_satz", "steuerlich_absetzbar", "einheit", "notiz",
            "frist", "frist_text", "standort", "wiedervorlage", "wiedervorlage_notiz",
        ]:
            value = getattr(self, field_name)
            if value:
                result[field_name] = value
        return result


def ist_pdf(pfad) -> bool:
    """True fuer Dateien mit Endung .pdf - nur dort gibt es XMP-Metadaten zu lesen/schreiben."""
    return Path(pfad).suffix.lower() == ".pdf"


def nur_im_suchindex(pfad) -> bool:
    """True fuer Dateien, die unveraendert bleiben und deren Angaben nur im Suchindex stehen.

    Das sind E-Rechnungen als PDF (ZUGFeRD, Factur-X; Issue #601) und reine
    XRechnungen als XML-Datei (Issue #617): ``write_metadata`` schreibt dort
    nichts und liefert True, der Aufrufer meldet die Angaben dem Suchindex.
    """
    from src.core.erechnung import ist_erechnung
    from src.core.office_convert import ist_xrechnung

    return ist_erechnung(pfad) if ist_pdf(pfad) else ist_xrechnung(pfad)


def write_metadata(pdf_path: Path, metadata: PDFMetadata) -> bool:
    """
    Schreibt XMP-Metadaten in eine PDF-Datei.

    Args:
        pdf_path: Pfad zur PDF-Datei
        metadata: PDFMetadata-Objekt mit den zu schreibenden Feldern

    ``pdf:Keywords`` traegt die automatischen Stichwoerter (``metadata.keywords``)
    und die Schlagwoerter des Nutzers (``metadata.schlagwoerter``). Was nicht
    uebergeben wird, bleibt wie in der Datei - ein spaeteres Umbenennen loescht
    also keine Schlagwoerter. ``metadata.keywords`` enthaelt danach den
    geschriebenen Gesamtwert (fuer den Suchindex).

    E-Rechnungen (ZUGFeRD, Factur-X; Issue #601) bleiben unveraendert: Sie muessen so
    aufbewahrt werden, wie sie angekommen sind. Fuer sie wird nichts geschrieben und
    True geliefert; die Angaben stehen dann nur im Suchindex.
    ``metadata.keywords`` traegt auch
    dann den Gesamtwert, gebildet aus dem Stand im Suchindex (Issue #613).
    Dasselbe gilt fuer eine reine XRechnung als XML-Datei (Issue #617).

    Returns:
        True bei Erfolg, False bei Fehler oder wenn die Datei keine PDF ist
    """
    if not ist_pdf(pdf_path) and not nur_im_suchindex(pdf_path):
        return False  # Word/Excel/Bilder tragen keine XMP-Metadaten
    if not metadata.has_any_data():
        return True  # Nichts zu schreiben
    from src.core.erechnung import keywords_stand
    if nur_im_suchindex(pdf_path):
        print(f"{Path(pdf_path).name} ist eine E-Rechnung: Angaben nur im Suchindex, Datei bleibt unveraendert")
        if metadata.keywords or metadata.schlagwoerter is not None:
            # Issue #613: der Gesamtwert fuer den Suchindex, wie nach einem Schreiben
            metadata.keywords = _keywords_gesamt(keywords_stand(pdf_path), metadata) or None
        return True

    try:
        import pikepdf

        with pikepdf.open(pdf_path, allow_overwriting_input=True) as pdf:
            with pdf.open_metadata() as meta:
                from src.core import wiedervorlage
                wiedervorlage.schreiben(meta, metadata.wiedervorlage, metadata.wiedervorlage_notiz)
                # Standard XMP-Felder setzen
                if metadata.title:
                    meta["dc:title"] = metadata.title
                subject = clean_category(metadata.subject)
                if subject:
                    meta["dc:subject"] = subject
                if metadata.description:
                    meta["dc:description"] = metadata.description
                if metadata.keywords or metadata.schlagwoerter is not None:
                    alt = meta.get("pdf:Keywords", None)
                    neu = _keywords_gesamt(alt, metadata)
                    if neu:
                        meta["pdf:Keywords"] = neu
                    elif alt:
                        del meta["pdf:Keywords"]
                    metadata.keywords = neu or None

            # Custom-Felder als XMP Custom Properties schreiben
            # pikepdf unterstützt custom namespaces über die XML-Ebene
            _write_custom_fields(pdf, metadata)
            # Issue #307: Pruefsumme des Originals merken (nur beim ersten Schreiben)
            from src.core.duplikate import original_eintragen_pikepdf
            original_eintragen_pikepdf(pdf, pdf_path)

            pdf.save()

        return True

    except ImportError:
        print("pikepdf nicht installiert. Metadaten werden nicht in PDF geschrieben.")
        return False
    except Exception as e:
        print(f"Fehler beim Schreiben der Metadaten in {pdf_path.name}: {e}")
        return False


def read_metadata(pdf_path: Path) -> Optional[PDFMetadata]:
    """
    Liest XMP-Metadaten aus einer PDF-Datei.

    Args:
        pdf_path: Pfad zur PDF-Datei

    Returns:
        PDFMetadata-Objekt oder None bei Fehler (und fuer Nicht-PDFs wie
        Word-/Excel-Dateien oder Bilder, die keine XMP-Metadaten tragen)
    """
    if not ist_pdf(pdf_path):
        return None
    try:
        import pikepdf

        metadata = PDFMetadata()

        with pikepdf.open(pdf_path) as pdf:
            with pdf.open_metadata() as meta:
                from src.core import wiedervorlage
                metadata.wiedervorlage = meta.get(wiedervorlage.DATUM)
                metadata.wiedervorlage_notiz = meta.get(wiedervorlage.NOTIZ)
                metadata.title = meta.get("dc:title", None)
                # dc:subject ist ein XMP-Bag (pikepdf liefert dann ein set); alte
                # Dateien tragen mitunter dessen Textform "{'Sonstiges'}"
                metadata.subject = clean_category(meta.get("dc:subject", None)) or None
                metadata.description = _clean_foreign_description(
                    meta.get("dc:description", None)
                )
                metadata.keywords = meta.get("pdf:Keywords", None)
                metadata.schlagwoerter = schlagwort_regeln.als_text(
                    schlagwort_regeln.eigene(metadata.keywords)) or None

            # Custom-Felder lesen
            _read_custom_fields(pdf, metadata)

        return metadata

    except ImportError:
        return None
    except Exception as e:
        print(f"Fehler beim Lesen der Metadaten aus {pdf_path.name}: {e}")
        return None


def _keywords_gesamt(alt, metadata: PDFMetadata) -> str:
    """Neuer Wert fuer ``pdf:Keywords`` aus dem Stand der Datei und den uebergebenen Teilen."""
    auto_alt, eigene_alt = schlagwort_regeln.aufteilen(str(alt) if alt else "")
    auto = schlagwort_regeln.aufteilen(metadata.keywords)[0] if metadata.keywords else auto_alt
    if metadata.schlagwoerter is not None:
        eigene = schlagwort_regeln.aus_eingabe(metadata.schlagwoerter)
    else:
        eigene = eigene_alt
        if metadata.keywords:
            # Aufrufer, die noch alles in keywords uebergeben: deren eigene Eintraege nicht verlieren
            eigene = eigene + schlagwort_regeln.eigene(metadata.keywords)
    return schlagwort_regeln.zusammenfuehren(auto, eigene)


_FILENAME_LIKE = re.compile(r"[^\s/\\]+\.pdf", re.IGNORECASE)


def looks_like_filename(value) -> bool:
    """True, wenn ein Text nur aus einem Dateinamen wie ``2024-01-31_Brief.pdf`` besteht."""
    if value is None:
        return False
    return bool(_FILENAME_LIKE.fullmatch(str(value).strip()))


def _clean_foreign_description(value):
    """Verwirft dc:description-Werte, die kein Inhalt sind.

    Manche Dokumentensysteme (z.B. M/TEXT bei Versicherungen) schreiben ihren
    internen Dateinamen in dc:description. Das ist keine Zusammenfassung und
    wuerde sonst als "aus PDF gelesen" im Feld Zusammenfassung landen.
    """
    if value is None:
        return None
    text = str(value).strip()
    if not text or looks_like_filename(text):
        return None
    return text


def _write_custom_fields(pdf, metadata: PDFMetadata):
    """Schreibt Custom-Felder als PDF Document Info Dictionary."""
    # Für maximale Kompatibilität: Custom-Felder im Info-Dictionary speichern
    # (wird von Adobe Acrobat, Foxit, etc. gelesen)
    info = pdf.docinfo if pdf.docinfo else {}

    custom_fields = {
        "/Korrespondent": metadata.korrespondent,
        "/Buchungsdatum": metadata.buchungsdatum,
        "/Steuerjahr": metadata.steuerjahr,
        "/Betrag": metadata.betrag,
        "/BetragNetto": metadata.betrag_netto,
        "/BetragBrutto": metadata.betrag_brutto,
        "/IBAN": metadata.iban,
        "/Waehrung": metadata.waehrung,
        "/MwStSatz": metadata.mwst_satz,
        "/SteuerlichAbsetzbar": metadata.steuerlich_absetzbar,
        "/Einheit": metadata.einheit,
    }

    for key, value in custom_fields.items():
        if value:
            info[key] = value

    # Notiz (Issue #298): gesetzt, entfernt ("") oder - bei None - wie in der Datei
    if metadata.notiz is not None:
        notiz = str(metadata.notiz).strip()
        if notiz:
            info["/Notiz"] = notiz
        elif "/Notiz" in info:
            del info["/Notiz"]

    # Frist (Issue #393): wie die Notiz; ohne Frist bleibt auch kein Text zur Frist stehen
    if metadata.frist is not None:
        frist = str(metadata.frist).strip()
        if frist:
            info["/Frist"] = frist
        else:
            for key in ("/Frist", "/FristText"):
                if key in info:
                    del info[key]
    if metadata.frist_text is not None and (metadata.frist is None or str(metadata.frist).strip()):
        frist_text = str(metadata.frist_text).strip()
        if frist_text:
            info["/FristText"] = frist_text
        elif "/FristText" in info:
            del info["/FristText"]

    # Standort des Papier-Originals (Issue #593): wie die Notiz
    if metadata.standort is not None:
        standort = " ".join(str(metadata.standort).split())
        if standort:
            info["/StandortOriginal"] = standort
        elif "/StandortOriginal" in info:
            del info["/StandortOriginal"]

    pdf.docinfo = info


def _read_custom_fields(pdf, metadata: PDFMetadata):
    """Liest Custom-Felder aus dem PDF Document Info Dictionary."""
    if not pdf.docinfo:
        return

    info = pdf.docinfo
    field_mapping = {
        "/Korrespondent": "korrespondent",
        "/Buchungsdatum": "buchungsdatum",
        "/Steuerjahr": "steuerjahr",
        "/Betrag": "betrag",
        "/BetragNetto": "betrag_netto",
        "/BetragBrutto": "betrag_brutto",
        "/IBAN": "iban",
        "/Waehrung": "waehrung",
        "/MwStSatz": "mwst_satz",
        "/SteuerlichAbsetzbar": "steuerlich_absetzbar",
        "/Einheit": "einheit",
        "/Notiz": "notiz",  # Issue #298
        "/Frist": "frist",  # Issue #393
        "/FristText": "frist_text",
        "/StandortOriginal": "standort",  # Issue #593
    }

    for pdf_key, attr_name in field_mapping.items():
        try:
            value = info.get(pdf_key)
            if value is not None:
                setattr(metadata, attr_name, str(value))
        except Exception:
            pass
