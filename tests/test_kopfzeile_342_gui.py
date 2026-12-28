"""Kopfzeile über den Kacheln ohne die Knöpfe "Zurück" und "Nach oben" (Issue #342).

"Nach oben" entfällt (es gibt die Zeile ".."), "Zurück" steht in dieser Zeile. Die
Tastenkürzel bleiben. Vorgabe des CEO: Bei der kleinsten Spaltenbreite (300 px) ist die
Kopfzeile vollständig lesbar, auf Deutsch und auf Englisch - mit jedem der acht Einträge
der Reihenfolge.

Offscreen kennt unter Windows keine Schrift (jedes Zeichen ist so breit wie die
Schrift hoch): Die Tests zur Lesbarkeit bei 300 px laden deshalb die Schrift der echten
Oberfläche (Segoe UI, 9 pt) aus dem Windows-Ordner und laufen nur dort. Der Stil ist wie
im Programm Fusion. Alle übrigen Tests vergleichen Lagen statt fester Pixelwerte.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QFont, QFontDatabase
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QComboBox, QPushButton, QStyle, QStyleOptionComboBox, QWidget

from src import i18n
from src.gui.folder_tile import FolderTileWidget
from src.gui.ordner_titel import KOPF_ZEILEN_HOEHE
from tests.test_main_window_gui import fresh_singletons, main_window  # noqa: F401

ORDNER = "Steuer 2026"
_SCHRIFTEN = [Path(r"C:\Windows\Fonts") / name for name in ("segoeui.ttf", "segoeuib.ttf")]


@pytest.fixture
def windows_schrift(qapp):
    """Segoe UI 9 pt wie in der echten Oberfläche; muss vor ``main_window`` angefordert werden."""
    if sys.platform != "win32" or not all(p.exists() for p in _SCHRIFTEN):
        pytest.skip("braucht die Windows-Schrift Segoe UI")
    vorher = QApplication.font()
    kennungen = [QFontDatabase.addApplicationFont(str(p)) for p in _SCHRIFTEN]
    QApplication.setFont(QFont("Segoe UI", 9))
    yield
    QApplication.setFont(vorher)
    for kennung in kennungen:
        QFontDatabase.removeApplicationFont(kennung)


def _scan(tmp_path):
    scan = tmp_path / ORDNER
    (scan / "Belege").mkdir(parents=True)
    return scan


def _zeige(win, scan, schmal: bool):
    win.resize(1500, 720)
    QWidget.show(win)  # MainWindow.show() ist in der Fixture ersetzt
    splitter = win.main_splitter
    kleinste, groesste = splitter.getRange(1)
    splitter.moveSplitter(kleinste if schmal else groesste, 1)
    win._navigate_to_folder(scan)
    _setzen_lassen(win)
    return win


def _setzen_lassen(win):
    for _ in range(3):  # Anordnung der Kopfzeile folgt auf die neue Breite
        QApplication.processEvents()
    win.centralWidget().layout().activate()


def _elternzeile(win) -> FolderTileWidget:
    return next(t for t in win.folder_tiles if t.is_parent)


def _textfeld_breite(auswahl) -> int:
    """Breite des Bereichs, in den die geschlossene Auswahl ihren Eintrag malt."""
    option = QStyleOptionComboBox()
    auswahl.initStyleOption(option)
    return auswahl.style().subControlRect(
        QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxEditField, auswahl
    ).width()


def _ganz_lesbar(auswahl) -> bool:
    return _textfeld_breite(auswahl) >= auswahl.fontMetrics().horizontalAdvance(auswahl.currentText())


# --------------------------------------------------------------------- #
# Knöpfe: "Nach oben" entfällt, "Zurück" steht in der Zeile ".."
# --------------------------------------------------------------------- #


def test_kopfzeile_hat_keine_knoepfe_mehr(main_window, tmp_path):
    win = _zeige(main_window, _scan(tmp_path), schmal=False)
    assert not hasattr(win, "navigate_up_btn")
    assert not hasattr(win, "navigate_back_btn")
    assert win.kachel_kopf.findChildren(QPushButton) == []
    # der Ordnername beginnt am linken Rand der Kopfzeile
    assert win.pdf_header.geometry().left() == 0


def test_zurueck_steht_in_der_elternzeile_und_ist_anfangs_grau(main_window, tmp_path):
    win = _zeige(main_window, _scan(tmp_path), schmal=False)
    knopf = _elternzeile(win).zurueck_btn
    assert knopf is not None and not knopf.isEnabled()
    assert knopf.toolTip() == "Kein vorheriger Ordner"
    # nur die Zeile ".." hat den Knopf
    assert all(t.zurueck_btn is None for t in win.folder_tiles if not t.is_parent)


@pytest.mark.parametrize("aktion", ["klick", "Alt+Left", "aufwaerts"])
def test_ordnernavigation(main_window, fresh_singletons, tmp_path, aktion):  # noqa: F811
    scan = _scan(tmp_path)
    win = _zeige(main_window, scan, schmal=False)
    ziel = tmp_path / "Archiv"
    ziel.mkdir()
    win._navigate_to_folder(ziel)
    _setzen_lassen(win)
    zeile = _elternzeile(win)
    knopf = zeile.zurueck_btn
    assert knopf.isEnabled()
    assert knopf.toolTip() == f"Zurück zu: {ORDNER} (Alt+Left)"
    assert str(ziel.parent) in zeile.toolTip()
    assert knopf.text() == "⬅"
    if aktion == "aufwaerts":
        QTest.mouseClick(zeile, Qt.MouseButton.LeftButton, pos=zeile.icon_label.geometry().center())
        assert fresh_singletons["config"].get_scan_folder() == ziel.parent
        return
    if aktion == "Alt+Left":
        next(a for a in win.findChildren(QAction) if a.shortcut().toString() == aktion).trigger()
    else:
        QTest.mouseClick(knopf, Qt.MouseButton.LeftButton)
    assert fresh_singletons["config"].get_scan_folder() == scan
    # zurück am Anfang des Verlaufs: der Knopf der neu gebauten Zeile ist wieder grau
    assert not _elternzeile(win).zurueck_btn.isEnabled()


def test_klick_auf_grauen_zurueck_knopf_wechselt_nicht_nach_oben(main_window, fresh_singletons, tmp_path):  # noqa: F811
    scan = _scan(tmp_path)
    win = _zeige(main_window, scan, schmal=False)
    zeile = _elternzeile(win)
    assert not zeile.zurueck_btn.isEnabled()
    QTest.mouseClick(zeile, Qt.MouseButton.LeftButton, pos=zeile.zurueck_btn.geometry().center())
    assert fresh_singletons["config"].get_scan_folder() == scan
    # daneben wirkt die Zeile weiter als "nach oben"
    QTest.mouseClick(zeile, Qt.MouseButton.LeftButton, pos=zeile.icon_label.geometry().center())
    assert fresh_singletons["config"].get_scan_folder() == scan.parent


def test_tastenkuerzel_bleiben(main_window):
    kuerzel = {a.shortcut().toString(): a.text() for a in main_window.findChildren(type(main_window.menuBar().actions()[0]))
               if not a.shortcut().isEmpty()}
    assert kuerzel.get("Alt+Left") == "Zurück"
    assert kuerzel.get("Alt+Up") == "Übergeordneter Ordner"


def test_elternzeile_passt_mit_knopf_in_die_schmale_spalte(windows_schrift, main_window, tmp_path):
    win = _zeige(main_window, _scan(tmp_path), schmal=True)
    zeile = _elternzeile(win)
    assert zeile.zurueck_btn.geometry().right() < zeile.icon_label.geometry().left()
    assert zeile.icon_label.geometry().right() < zeile.count_label.geometry().left()
    assert zeile.count_label.geometry().right() < zeile.width()
    # "übergeordneter Ordner" steht ungekürzt da
    assert zeile.count_label.width() >= zeile.count_label.fontMetrics().horizontalAdvance(zeile.count_label.text())


# --------------------------------------------------------------------- #
# Breite Spalte: einzeilig wie bisher
# --------------------------------------------------------------------- #


def test_breit_bleibt_die_kopfzeile_einzeilig_und_so_hoch_wie_vorher(main_window, tmp_path):
    win = _zeige(main_window, _scan(tmp_path), schmal=False)
    assert win.kachel_kopf.einzeilig
    assert win.kachel_kopf.height() == max(KOPF_ZEILEN_HOEHE, win.pdf_header.sizeHint().height())
    assert win.pdf_header.angezeigter_text() == f"PDFs in: {ORDNER}"


# --------------------------------------------------------------------- #
# 300 px: alles lesbar, Deutsch und Englisch
# --------------------------------------------------------------------- #


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_bei_300_px_ist_die_kopfzeile_ganz_lesbar(windows_schrift, main_window, tmp_path, sprache):
    win = _zeige(main_window, _scan(tmp_path), schmal=True)
    assert win.left_tabs.width() == 300
    kopf = win.kachel_kopf
    if sprache == "en":
        # die Einträge wurden beim Import deutsch angelegt: hier wie in der englischen Oberfläche
        try:
            i18n.set_language("en")
            for auswahl in (win.tile_view_combo, win.sort_combo):
                # die Wunschbreite gilt sonst ab dem ersten Anzeigen (da waren die Einträge deutsch)
                auswahl.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
                for i in range(auswahl.count()):
                    englisch = i18n.tr(auswahl.itemText(i))
                    assert englisch != auswahl.itemText(i) or "A–Z" in englisch or "Z–A" in englisch, englisch
                    auswahl.setItemText(i, englisch)
            win.pdf_folder_count_label.setText(i18n.tr("{anzahl} Dateien").format(anzahl=27) + " · 12 folders")
        finally:
            i18n.set_language("de")
    else:
        win.pdf_folder_count_label.setText("27 Dateien · 12 Ordner")
    assert win.sort_combo.count() == 12

    for ansicht in range(win.tile_view_combo.count()):
        for reihenfolge in range(win.sort_combo.count()):
            win.tile_view_combo.setCurrentIndex(ansicht)
            win.sort_combo.setCurrentIndex(reihenfolge)
            _setzen_lassen(win)
            wo = f"{sprache}: {win.tile_view_combo.currentText()} / {win.sort_combo.currentText()}"
            # Ordnername ganz (samt "PDFs in:"), beide Auswahlfelder ungekürzt
            assert win.pdf_header.angezeigter_text() == f"PDFs in: {ORDNER}", wo
            assert not kopf.einzeilig, wo  # springt nicht beim Umstellen der Reihenfolge
            assert _ganz_lesbar(win.tile_view_combo), wo
            assert _ganz_lesbar(win.sort_combo), wo
            # die Anzahl ist nicht abgeschnitten
            zahl = win.pdf_folder_count_label
            assert zahl.width() >= zahl.fontMetrics().horizontalAdvance(zahl.text()), wo
            # nichts ragt aus der Kopfzeile, nichts liegt übereinander
            teile = [win.pdf_header, zahl, win.tile_view_combo, win.sort_combo]
            for teil in teile:
                assert kopf.rect().contains(teil.geometry()), wo
            for i, a in enumerate(teile):
                for b in teile[i + 1:]:
                    assert not a.geometry().intersects(b.geometry()), wo
    assert kopf.width() <= 300


def test_bei_300_px_stehen_die_auswahlfelder_in_einer_zweiten_zeile(main_window, tmp_path):
    win = _zeige(main_window, _scan(tmp_path), schmal=True)
    kopf = win.kachel_kopf
    assert not kopf.einzeilig
    assert win.tile_view_combo.geometry().top() > win.pdf_header.geometry().bottom()
    assert win.sort_combo.geometry().right() == kopf.width() - 1
    # wieder breit gezogen: zurück in eine Zeile
    win.main_splitter.moveSplitter(win.main_splitter.getRange(1)[1], 1)
    _setzen_lassen(win)
    assert kopf.einzeilig
