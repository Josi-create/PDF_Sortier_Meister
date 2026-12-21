"""Analyse von .docx/.xlsx fuer die Ordner-Vorschlaege (Issue #9) - Qt-frei.

Text kommt aus dem Suchmodul (``src.search.office``), Schluesselwoerter und
Daten aus derselben Logik wie bei PDFs. Bei .docx mit Datumsfeldern
(PRINTDATE/DATE/TIME) steht das ``lastPrinted``-Datum vorn: Das im Text
gespeicherte Feldergebnis ist das Datum irgendeines frueheren Ausdrucks.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from src.core import eml_ansicht
from src.core.bild_convert import ist_bild_datei
from src.core.office_convert import WORD_ENDUNGEN, druckdatum, hat_datumsfelder


def _mailtext(pfad: Path, mail: eml_ansicht.Mail) -> str:
    """Nur fuer Vorschlaege. Die Suche behaelt auch den zitierten Verlauf."""
    kopf = eml_ansicht.kopfzeilen(mail)
    kopf.append(f"An: {mail.an} {mail.cc}".strip())
    if mail.anhaenge:
        kopf.append("Anhänge: " + ", ".join(a.name for a in mail.anhaenge))
    aktuell = []
    for zeile in mail.text.splitlines():
        if re.match(r"^\s*(?:-{2,}\s*(?:Original Message|Ursprüngliche Nachricht)|"
                    r"On .+ wrote:|Am .+ schrieb .+:|(?:From|Von): .+<.+@.+>)", zeile, re.I):
            break
        if not zeile.lstrip().startswith(">"):
            aktuell.append(zeile)
    nachricht = "\n".join(aktuell).strip() or mail.text
    # Bei kurzen KI-Textlimits Platz fuer den PDF-Auszug lassen.
    kopf.append(nachricht[:800])
    if any(a.name.lower().endswith(".pdf") or a.typ == "application/pdf" for a in mail.anhaenge):
        try:
            pdfs = eml_ansicht.pdf_anhaenge(pfad)
        except eml_ansicht.MailFehler:
            pdfs = []
        for name, daten in pdfs[:3]:
            if len(daten) > 10 * 1024 * 1024 or b"%PDF-" not in daten[:1024]:
                continue
            try:
                import fitz

                with fitz.open(stream=daten, filetype="pdf") as doc:
                    if not doc.needs_pass and doc.page_count:
                        text = doc[0].get_text()[:1500].strip()
                        if text:
                            kopf.append(f"PDF ({name}): {text}")
            except Exception:  # Defekter Anhang darf die Mail nicht blockieren.
                continue
    if len(nachricht) > 800:
        kopf.append(nachricht[800:])
    return "\n".join(kopf)


def analysiere(pfad: Path | str) -> tuple[str, list[str], list[datetime]]:
    """Text, Schluesselwoerter und Daten fuer Office-Dateien und einzelne Mails."""
    from src.core.pdf_analyzer import PDFAnalyzer  # erst hier: zieht fitz/Qt

    pfad = Path(pfad)
    text = ""
    gesendet = None
    if eml_ansicht.ist_mail(pfad):
        try:
            mail = eml_ansicht.lesen(pfad)
            gesendet = mail.datum
            text = _mailtext(pfad, mail)
        except eml_ansicht.MailFehler:
            pass
    elif not ist_bild_datei(pfad):
        try:
            from src.search.office import office_text

            seiten = office_text(str(pfad), pfad.suffix.lower().lstrip(".")).get("seiten") or []
            text = "\n".join(str(s[2]) for s in seiten)
        except Exception:
            pass
    analyzer = PDFAnalyzer.from_text(pfad, text)
    keywords = analyzer.extract_keywords()
    daten = analyzer.extract_dates()
    if gesendet is not None:
        gesendet = gesendet.astimezone().replace(tzinfo=None) if gesendet.tzinfo else gesendet
        daten = [gesendet] + [d for d in daten if d.date() != gesendet.date()]
    if pfad.suffix.lower() in WORD_ENDUNGEN and hat_datumsfelder(pfad):
        gedruckt, quelle = druckdatum(pfad)
        if quelle == "lastPrinted":
            daten = [gedruckt] + [d for d in daten if d.date() != gedruckt.date()]
    return text, keywords, daten
