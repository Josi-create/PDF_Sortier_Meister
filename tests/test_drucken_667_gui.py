from pathlib import Path

import fitz
import pytest
from PyQt6.QtPrintSupport import QPrinter

from src.gui import drucken
from src.gui.pdf_preview_widget import PdfPreviewWidget
from tests.test_pdf_drehen_150_gui import thumbnail  # noqa: F401

pytestmark = pytest.mark.usefixtures("fresh_config")


def test_druckbereich_und_vorschau(qtbot, tmp_path, monkeypatch):
    ausgabe = tmp_path / "ausgabe.pdf"

    class Dialog:
        def __init__(self, drucker, parent):
            drucker.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
            drucker.setOutputFileName(str(ausgabe))
            drucker.setFromTo(2, 2)

        def setMinMax(self, start, ende):
            assert (start, ende) == (1, 2)

        def exec(self):
            return True

        def deleteLater(self):
            pass

    monkeypatch.setattr(drucken, "QPrintDialog", Dialog)
    w = PdfPreviewWidget(compact=True)
    qtbot.addWidget(w)
    assert not w.print_btn.isEnabled()
    with fitz.open() as pdf:
        pdf.new_page()
        pdf.new_page().insert_text((50, 60), "Test")
        assert w.load_bytes(tmp_path / "ä.pdf", pdf.tobytes())
    assert [a.text() for a in w._build_selection_menu().actions()] == ["Drucken…"]
    w.print_btn.click()
    with fitz.open(ausgabe) as pdf:
        assert len(pdf) == 1 and pdf[0].get_images()
    w.clear()
    assert not w.print_btn.isEnabled()


def test_stapel_abbruch(thumbnail, monkeypatch):
    aufrufe = []
    pfade = [thumbnail.pdf_path, Path("b.pdf")]
    monkeypatch.setattr(thumbnail, "selected_pdfs", pfade, raising=False)
    monkeypatch.setattr(drucken, "_pdf", lambda w, p, daten: aufrufe.append(p))
    menu = thumbnail._build_context_menu()
    next(a for a in menu.actions() if a.text() == "Ausgewählte drucken (2)…").trigger()
    assert aufrufe == pfade[:1]


def test_systemdruck_nein(monkeypatch):
    monkeypatch.setattr(drucken.QMessageBox, "question", lambda *a: drucken.QMessageBox.StandardButton.No)
    monkeypatch.setattr(drucken.subprocess, "run", lambda *a, **k: pytest.fail())
    monkeypatch.setattr(drucken.os, "startfile", lambda *a: pytest.fail(), raising=False)
    drucken.drucken(None, [Path("beispiel.docx")])


def test_systemdruck_windows_neutraler_startordner(monkeypatch, tmp_path):
    aufrufe = []
    monkeypatch.setattr(drucken.QMessageBox, "question", lambda *a: drucken.QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(drucken, "neutraler_startordner", lambda: str(tmp_path))
    monkeypatch.setattr(drucken.sys, "platform", "win32")
    monkeypatch.setattr(drucken.os, "startfile",
                        lambda datei, aktion, cwd: aufrufe.append((datei, aktion, cwd)), raising=False)
    drucken.drucken(None, [Path("Brief.docx")])
    assert aufrufe == [(str(Path("Brief.docx").absolute()), "print", str(tmp_path))]


def test_vorschau_passt_in_schmales_fenster(qtbot):
    from PyQt6.QtCore import Qt
    w = PdfPreviewWidget(compact=False)
    qtbot.addWidget(w)
    w.resize(640, 720)
    w.show()
    assert w.width() == 640
    for knopf in (w.print_btn, w.external_btn):
        assert not knopf.icon().isNull()
        assert knopf.accessibleName() and knopf.toolTip()
    w.resize(1400, 720)
    assert w.print_btn.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonTextBesideIcon
