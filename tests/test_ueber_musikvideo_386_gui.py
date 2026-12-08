"""Issue #386: Über-Fenster mit Vorschaubild des Musikvideos, ein Klick öffnet YouTube."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QWidget

from src.gui import main_window as mw
from tests.test_main_window_gui import fresh_singletons, main_window  # noqa: F401 - Fixtures

ROOT = Path(__file__).resolve().parent.parent


def test_bilder_liegen_bei_den_programmdateien_und_im_paket():
    assert mw.MUSIKVIDEO_BILD.is_file()
    assert mw.MUSIKVIDEO_BILD.with_name("musikvideo-vorschau@2x.png").is_file()
    spec = (ROOT / "pdf_sortier_meister.spec").read_text(encoding="utf-8")
    assert '(str(SRC_DIR / "gui" / "bilder"), "src/gui/bilder")' in spec


def test_vorschau_ist_ein_link_auf_youtube(qtbot, monkeypatch):
    geoeffnet = []
    monkeypatch.setattr(mw.QDesktopServices, "openUrl", lambda url: geoeffnet.append(url.toString()))
    eltern = QWidget()
    qtbot.addWidget(eltern)
    bild = mw.musikvideo_vorschau(eltern)
    assert bild is not None
    assert not bild.pixmap().isNull()
    assert bild.width() == mw.MUSIKVIDEO_BREITE and bild.height() == 180
    assert bild.cursor().shape() == Qt.CursorShape.PointingHandCursor
    assert mw.MUSIKVIDEO_URL in bild.toolTip()
    assert mw.MUSIKVIDEO_URL.startswith("https://www.youtube.com/")

    QTest.mouseClick(bild, Qt.MouseButton.RightButton)
    assert geoeffnet == []
    QTest.mouseClick(bild, Qt.MouseButton.LeftButton)
    assert geoeffnet == [mw.MUSIKVIDEO_URL]


def test_ohne_bild_kein_platzhalter(monkeypatch, tmp_path):
    monkeypatch.setattr(mw, "MUSIKVIDEO_BILD", tmp_path / "fehlt.png")
    assert mw.musikvideo_vorschau(None) is None


def test_ueber_fenster_zeigt_das_bild_und_alles_passt(main_window, monkeypatch, tmp_path):  # noqa: F811
    from PyQt6.QtWidgets import QDialog

    gezeigt = []

    def exec_(dialog):
        dialog.show()
        gezeigt.append(dialog)
        dialog.grab().save(str(tmp_path / "ueber.png"))
        return 0

    monkeypatch.setattr(QDialog, "exec", exec_)
    main_window.show_about()
    dialog = gezeigt[0]
    bilder = dialog.findChildren(mw._BildLink)
    assert len(bilder) == 1
    assert dialog.layout().minimumSize().height() <= dialog.height()
    dialog.close()
