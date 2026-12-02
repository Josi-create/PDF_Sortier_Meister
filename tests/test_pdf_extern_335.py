"""Issue #335: "PDF bearbeiten" - Arbeitskopie fuer LibreOffice, Uebernahme der gespeicherten Fassung."""
from __future__ import annotations

import os
import time
from pathlib import Path

import pikepdf
import pymupdf
import pytest

from src.core import pdf_extern as pe
from src.core.duplikate import ORIGINAL_SCHLUESSEL
from src.core.pdf_metadata import PDFMetadata, read_metadata, write_metadata


def _pdf(pfad: Path, text: str | None = "Rechnung Nr. 4711") -> Path:
    """Eine Seite; ``text=None`` ergibt eine Seite ohne Text (wie ein Scan ohne Textebene)."""
    doc = pymupdf.open()
    try:
        seite = doc.new_page()
        if text:
            seite.insert_text((72, 100), text, fontsize=14)
        else:
            seite.draw_rect(pymupdf.Rect(72, 72, 300, 300), fill=(0, 0, 0))
        doc.save(str(pfad))
    finally:
        doc.close()
    return pfad


def _text(pfad: Path) -> str:
    with pymupdf.open(str(pfad)) as doc:
        return " ".join(doc[0].get_text().split())


ANGABEN = dict(
    title="Rechnung Stadtwerke Musterstadt", subject="Nebenkosten", description="Abschlag Strom",
    keywords="Strom, Abschlag", schlagwoerter="Steuer/Werbungskosten", korrespondent="Stadtwerke Musterstadt",
    buchungsdatum="2025-03-14", steuerjahr="2025", betrag="142.50", betrag_netto="119.75",
    betrag_brutto="142.50", iban="DE02120300000000202051", waehrung="EUR", mwst_satz="19",
    steuerlich_absetzbar="ja", einheit="Wohnung 3", notiz="Zeile eins\nZeile zwei",
)


def test_uebernehmen_ersetzt_das_original_und_traegt_alle_angaben_wieder_ein(tmp_path):
    (tmp_path / "Scan").mkdir()
    original = _pdf(tmp_path / "Scan" / "Mäppchen.pdf")
    assert write_metadata(original, PDFMetadata(**ANGABEN))
    vorher = original.read_bytes()
    stichwoerter = read_metadata(original).keywords
    with pikepdf.open(str(original)) as pdf:
        pruefsumme = str(pdf.docinfo["/" + ORIGINAL_SCHLUESSEL])
    # so kommt die Datei aus LibreOffice: neuer Inhalt, keine Angaben des Programms
    bearbeitet = _pdf(tmp_path / "arbeit.pdf", "Rechnung Nr. 4711 geschwaerzt")
    sicherung = tmp_path / "sicherung" / "1" / original.name

    ergebnis = pe.uebernehmen(original, bearbeitet, sicherung)

    assert ergebnis.ziel == original and not ergebnis.als_kopie and not ergebnis.text_verloren
    assert _text(original) == "Rechnung Nr. 4711 geschwaerzt"
    neu = read_metadata(original)
    for feld, wert in ANGABEN.items():
        if feld == "keywords":
            assert neu.keywords == stichwoerter and "Steuer/Werbungskosten" in stichwoerter
        else:
            assert getattr(neu, feld) == wert, feld
    with pikepdf.open(str(original)) as pdf:
        assert str(pdf.docinfo["/" + ORIGINAL_SCHLUESSEL]) == pruefsumme  # nicht die der neuen Fassung
    assert sicherung.read_bytes() == vorher
    assert read_metadata(bearbeitet).korrespondent is None  # die Arbeitskopie bleibt, wie LibreOffice sie schrieb
    assert sorted(p.name for p in original.parent.iterdir()) == [original.name]  # keine Reste im Ordner


def test_uebernehmen_ohne_angaben_im_original(tmp_path):
    original = _pdf(tmp_path / "a.pdf")
    bearbeitet = _pdf(tmp_path / "b.pdf", "neu")

    pe.uebernehmen(original, bearbeitet, tmp_path / "s" / "a.pdf")

    assert _text(original) == "neu"
    assert not read_metadata(original).has_any_data()


def test_verlorene_textebene_wird_gemeldet(tmp_path):
    original = _pdf(tmp_path / "a.pdf", "durchsuchbarer Scan")
    bearbeitet = _pdf(tmp_path / "b.pdf", text=None)

    assert pe.uebernehmen(original, bearbeitet, tmp_path / "s" / "a.pdf").text_verloren


def test_signierte_pdf_bleibt_und_die_neue_fassung_liegt_als_kopie_daneben(tmp_path):
    original = _pdf(tmp_path / "Vertrag.pdf")
    assert write_metadata(original, PDFMetadata(korrespondent="Max Mustermann", steuerjahr="2025"))
    with pikepdf.open(str(original), allow_overwriting_input=True) as pdf:
        pdf.Root.AcroForm = pdf.make_indirect(pikepdf.Dictionary(Fields=pikepdf.Array(), SigFlags=3))
        pdf.save(str(original))
    vorher = original.read_bytes()
    (tmp_path / "Vertrag (bearbeitet).pdf").write_bytes(b"schon da")
    bearbeitet = _pdf(tmp_path / "arbeit.pdf", "geaendert")
    sicherung = tmp_path / "s" / "Vertrag.pdf"

    ergebnis = pe.uebernehmen(original, bearbeitet, sicherung)

    assert ergebnis.als_kopie and ergebnis.ziel == tmp_path / "Vertrag (bearbeitet 2).pdf"
    assert original.read_bytes() == vorher
    assert _text(ergebnis.ziel) == "geaendert"
    assert read_metadata(ergebnis.ziel).korrespondent == "Max Mustermann"
    assert not sicherung.exists()


def test_halb_geschriebene_datei_wird_nicht_uebernommen(tmp_path):
    original = _pdf(tmp_path / "a.pdf")
    vorher = original.read_bytes()
    halb = tmp_path / "b.pdf"
    halb.write_bytes(vorher[: len(vorher) // 3])
    sicherung = tmp_path / "s" / "a.pdf"

    assert not pe.ist_fertige_pdf(halb)
    assert not pe.ist_fertige_pdf(tmp_path / "fehlt.pdf")
    assert pe.ist_fertige_pdf(original)
    with pytest.raises(pe.KeinePdf):
        pe.uebernehmen(original, halb, sicherung)
    assert original.read_bytes() == vorher and not sicherung.exists()


def test_original_weg_meldet_es(tmp_path):
    bearbeitet = _pdf(tmp_path / "b.pdf")
    with pytest.raises(FileNotFoundError):
        pe.uebernehmen(tmp_path / "fehlt.pdf", bearbeitet, tmp_path / "s" / "fehlt.pdf")


def test_arbeitskopie_heisst_wie_das_original_und_weicht_vergebenen_namen_aus(tmp_path):
    (tmp_path / "Scan").mkdir()
    original = _pdf(tmp_path / "Scan" / "Brief März.pdf")
    ordner = tmp_path / "arbeit"

    erste = pe.arbeitskopie_anlegen(original, ordner)
    zweite = pe.arbeitskopie_anlegen(original, ordner, vergeben=("brief märz.pdf",))

    assert erste == ordner / "Brief März.pdf" and erste.read_bytes() == original.read_bytes()
    assert zweite == ordner / "Brief März (2).pdf"
    assert pe.stand(erste) is not None and pe.stand(ordner / "fehlt.pdf") is None


def test_alte_arbeitskopien_werden_entfernt_laufende_nicht(tmp_path):
    alt, laufend, neu = (tmp_path / n for n in ("alt.pdf", "laufend.pdf", "neu.pdf"))
    for datei in (alt, laufend, neu):
        datei.write_bytes(b"x")
    vor_40_tagen = time.time() - 40 * 86400
    for datei in (alt, laufend):
        os.utime(datei, (vor_40_tagen, vor_40_tagen))

    pe.alte_arbeitskopien_entfernen(tmp_path, behalten=(laufend,))
    pe.alte_arbeitskopien_entfernen(tmp_path / "gibt es nicht")

    assert sorted(p.name for p in tmp_path.iterdir()) == ["laufend.pdf", "neu.pdf"]


def test_starten_ruft_libreoffice_mit_der_datei_und_wartet_nicht(tmp_path, monkeypatch):
    aufrufe = []
    monkeypatch.setattr(pe.subprocess, "Popen", lambda befehl, **kw: aufrufe.append((befehl, kw)))

    pe.starten("C:/Programme/LibreOffice/program/soffice.exe", tmp_path / "Brief März.pdf")

    befehl, optionen = aufrufe[0]
    assert befehl == ["C:/Programme/LibreOffice/program/soffice.exe", str(tmp_path / "Brief März.pdf")]
    assert "shell" not in optionen


def test_download_seite_folgt_der_sprache(monkeypatch):
    monkeypatch.setattr(pe, "current_language", lambda: "de")
    assert pe.download_url() == pe.DOWNLOAD_URL_DE
    monkeypatch.setattr(pe, "current_language", lambda: "en")
    assert pe.download_url() == pe.DOWNLOAD_URL
    assert all(u.startswith("https://") and "libreoffice.org" in u for u in (pe.DOWNLOAD_URL, pe.DOWNLOAD_URL_DE))
