"""Issue #564: Ordnervorschlag ohne KI schon in einer frischen Installation.

Ohne Lerndaten kam bisher kein Vorschlag, obwohl gleichartige Dokumente schon
in der Ablage lagen (Suchindex). Jetzt schlagen die Ablageorte der aehnlichsten
Dokumente hoechstens zwei Ordner vor, zurueckhaltend bewertet.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.core import similar_documents as sd
from src.core.pdf_cache import PDFAnalysisResult
from src.gui.ordner_verschieben_gui import KEINE_VORSCHLAEGE_TEXT, STANDARD_PLATZHALTER
from src.ml.classifier import Suggestion
from tests.test_auto_next_after_move_gui import (  # noqa: F401 - Fixtures werden importiert
    _make_scan_folder,
    fresh_singletons,
    main_window,
)

TEXT = ("Stadtwerke Musterstadt GmbH\nStromrechnung Januar 2026\nDatum: 31.01.2026\n"
        "Kundennummer 123\nMax Mustermann\nGesamtbetrag 84,20 EUR")


def _ablage(tmp_path: Path) -> Path:
    ablage = tmp_path / "Ablage"
    for sub in ("Strom und Gas", "Steuer 2025", "Steuer 2026", "Versicherung"):
        (ablage / sub).mkdir(parents=True)
    return ablage


def _index_zeilen(ablage: Path) -> list[dict]:
    """Drei aehnliche Stromrechnungen in "Strom und Gas", eine fremde Police."""
    return [
        {"file_path": str(ablage / "Strom und Gas" / f"Stromrechnung Stadtwerke {j}.pdf")}
        for j in (2023, 2024, 2025)
    ] + [{"file_path": str(ablage / "Versicherung" / "Police Hausrat.pdf")}]


class _FakeDb:
    def __init__(self, index=(), history=()):
        self._index, self._history = list(index), list(history)

    def get_history_brief(self, limit=20000):
        return self._history[:limit]

    def get_indexed_documents_brief(self, limit=20000):
        return self._index[:limit]


def test_drei_aehnliche_im_index_ergeben_den_ordner(tmp_path):
    ablage = _ablage(tmp_path)
    roots = [ablage]
    aehnliche = sd.find_similar_documents(TEXT, None, roots, db=_FakeDb(_index_zeilen(ablage)), limit=10)

    vorschlaege = sd.folder_suggestions_from_similar(aehnliche, roots, 2026)

    assert [Path(v.folder_path) for v in vorschlaege] == [ablage / "Strom und Gas"]
    v = vorschlaege[0]
    assert v.confidence == sd.VERTRAUEN_AEHNLICHE < 0.85
    assert v.relative_path == "Ablage/Strom und Gas"
    assert "(3)" in v.reason


def test_jahresordner_wird_angepasst_und_hoechstens_zwei(tmp_path):
    ablage = _ablage(tmp_path)
    (ablage / "Steuer 2024").mkdir()
    roots = [ablage]
    aehnliche = [
        sd.SimilarDocument("a.pdf", "Ablage/Steuer 2025", 2025, 5),
        sd.SimilarDocument("b.pdf", "Ablage/Steuer 2025", 2025, 4),
        sd.SimilarDocument("c.pdf", "Ablage/Versicherung", None, 6),
        sd.SimilarDocument("d.pdf", "Ablage/Strom und Gas", None, 3),
        sd.SimilarDocument("e.pdf", "Ablage/Fehlt", None, 9),  # Ordner gibt es nicht mehr
    ]

    vorschlaege = sd.folder_suggestions_from_similar(aehnliche, roots, 2026)

    # zwei Dokumente in "Steuer 2025" -> "Steuer 2026" (existiert), dann der beste Einzeltreffer
    assert [Path(v.folder_path) for v in vorschlaege] == [ablage / "Steuer 2026", ablage / "Versicherung"]
    assert vorschlaege[0].confidence > vorschlaege[1].confidence

    # ohne passenden Jahresordner bleibt der Ordner des Beispiels
    ohne = sd.folder_suggestions_from_similar(aehnliche[:2], roots, 2030)
    assert [Path(v.folder_path) for v in ohne] == [ablage / "Steuer 2025"]


def test_eigener_ordner_wird_nicht_vorgeschlagen(tmp_path):
    ablage = _ablage(tmp_path)
    aehnliche = [sd.SimilarDocument("a.pdf", "Ablage/Strom und Gas", None, 5)]
    assert sd.folder_suggestions_from_similar(aehnliche, [ablage], None, ausser=ablage / "Strom und Gas") == []
    assert sd.folder_suggestions_from_similar([], [ablage], None) == []


# --- Hauptfenster -----------------------------------------------------------------


def _vorbereiten(main_window, fresh_singletons, monkeypatch, index: bool = True) -> Path:
    tmp_path = fresh_singletons["tmp_path"]
    ablage = _ablage(tmp_path)
    main_window.folder_manager.add_folder(ablage)
    scan = _make_scan_folder(tmp_path, ["scan.pdf"])
    pdf = scan / "scan.pdf"
    main_window.pdf_cache._cache[pdf] = PDFAnalysisResult(
        pdf_path=pdf, file_modified=pdf.stat().st_mtime, extracted_text=TEXT)
    monkeypatch.setattr(main_window.db, "get_indexed_documents_brief",
                        lambda limit=20000: _index_zeilen(ablage) if index else [])
    main_window._navigate_to_folder(scan)
    return pdf


def test_frische_installation_bekommt_vorschlag_aus_dem_index(main_window, fresh_singletons, monkeypatch):
    pdf = _vorbereiten(main_window, fresh_singletons, monkeypatch)
    assert main_window.classifier.get_training_count() == 0

    main_window.on_pdf_clicked(pdf)

    ablage = fresh_singletons["tmp_path"] / "Ablage"
    assert [Path(s.folder_path) for s in main_window._shown_suggestions] == [ablage / "Strom und Gas"]
    assert main_window.no_suggestions_label.isHidden()


def test_gelernte_vorschlaege_haben_vorrang(main_window, fresh_singletons, monkeypatch):
    pdf = _vorbereiten(main_window, fresh_singletons, monkeypatch)
    gelernt = fresh_singletons["tmp_path"] / "Ablage" / "Versicherung"
    basis = [Suggestion(folder_path=gelernt, folder_name="Versicherung", confidence=0.7, reason="Gelernt")]

    ergebnis = main_window._with_ki_folder(pdf, basis)

    assert [Path(s.folder_path) for s in ergebnis] == [gelernt]


def test_ohne_vorschlag_steht_ein_passender_satz(main_window, fresh_singletons, monkeypatch):
    pdf = _vorbereiten(main_window, fresh_singletons, monkeypatch, index=False)

    main_window.on_pdf_clicked(pdf)

    assert main_window._shown_suggestions == []
    assert not main_window.no_suggestions_label.isHidden()
    assert main_window.no_suggestions_label.text() == KEINE_VORSCHLAEGE_TEXT

    # Auswahl aufgehoben: wieder die Aufforderung, eine PDF auszuwaehlen
    main_window.selected_pdf = None
    main_window.clear_suggestions()
    assert main_window.no_suggestions_label.text() == STANDARD_PLATZHALTER


@pytest.mark.parametrize("text", ["", None])
def test_ohne_text_keine_suche(main_window, fresh_singletons, monkeypatch, text):
    pdf = _vorbereiten(main_window, fresh_singletons, monkeypatch)
    assert main_window._aehnliche_ordner(pdf, text or "", 2026) == []
