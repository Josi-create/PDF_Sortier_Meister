"""Issue #410: Standardknöpfe heißen in der deutschen Oberfläche „Ja“/„Nein“/„Abbrechen“.

Qt beschriftet seine Standardknöpfe ohne eigene Übersetzungsdatei englisch, gleich welche
Sprache das Programm hat. ``qt_texte_einrichten`` lädt beim Start die deutsche Datei von Qt.
"""
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication, QDialogButtonBox, QMessageBox

from src import i18n
from src.gui import qt_sprache
from src.gui.qt_sprache import qt_texte_einrichten

KNOEPFE = (
    QMessageBox.StandardButton.Yes,
    QMessageBox.StandardButton.No,
    QMessageBox.StandardButton.Cancel,
    QMessageBox.StandardButton.Save,
    QMessageBox.StandardButton.Discard,
)


@pytest.fixture
def qt_sprache_zurueck(qapp):
    """Nach dem Test spricht Qt wieder wie in allen anderen Tests (ohne Übersetzer)."""
    yield qapp
    qt_texte_einrichten(qapp, "en")
    i18n.set_language("de")


def _beschriftungen(qtbot) -> list[str]:
    box = QMessageBox()
    qtbot.addWidget(box)
    alle = KNOEPFE[0]
    for knopf in KNOEPFE[1:]:
        alle |= knopf
    box.setStandardButtons(alle)
    return [box.button(knopf).text().replace("&", "") for knopf in KNOEPFE]


def test_deutsche_oberflaeche_hat_deutsche_standardknoepfe(qtbot, qt_sprache_zurueck):
    i18n.set_language("de")
    assert qt_texte_einrichten(QApplication.instance()) is True
    assert _beschriftungen(qtbot) == ["Ja", "Nein", "Abbrechen", "Speichern", "Verwerfen"]

    leiste = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    qtbot.addWidget(leiste)
    assert leiste.button(QDialogButtonBox.StandardButton.Cancel).text().replace("&", "") == "Abbrechen"


def test_englische_oberflaeche_hat_englische_standardknoepfe(qtbot, qt_sprache_zurueck):
    i18n.set_language("en")
    assert qt_texte_einrichten(QApplication.instance()) is True
    assert _beschriftungen(qtbot) == ["Yes", "No", "Cancel", "Save", "Discard"]


def test_wechsel_von_deutsch_auf_englisch_nimmt_die_deutschen_texte_zurueck(qtbot, qt_sprache_zurueck):
    app = QApplication.instance()
    qt_texte_einrichten(app, "de")
    assert _beschriftungen(qtbot)[0] == "Ja"
    qt_texte_einrichten(app, "en")
    assert _beschriftungen(qtbot)[0] == "Yes"


def test_fehlende_datei_laesst_das_programm_englisch_weiterlaufen(qtbot, qt_sprache_zurueck, monkeypatch,
                                                                 tmp_path):
    monkeypatch.setattr(qt_sprache, "_ordner", lambda: [str(tmp_path)])
    assert qt_texte_einrichten(QApplication.instance(), "de") is False
    assert _beschriftungen(qtbot)[:2] == ["Yes", "No"]


def test_die_deutsche_qt_datei_liegt_bei_pyqt6():
    """PyInstaller nimmt die Übersetzungen der benutzten Qt-Module aus diesem Ordner mit."""
    assert any((Path(ordner) / "qtbase_de.qm").is_file() for ordner in qt_sprache._ordner())


def test_programmstart_richtet_die_qt_texte_ein():
    quelle = (Path(i18n.__file__).resolve().parents[1] / "main.py").read_text(encoding="utf-8")
    assert "qt_texte_einrichten(app)" in quelle
