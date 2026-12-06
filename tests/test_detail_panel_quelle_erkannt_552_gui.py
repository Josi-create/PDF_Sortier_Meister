"""Issue #552: Ohne KI-Antwort heisst die Quelle im Detailbereich nicht „KI-Vorschlag“.

Datum, Steuerjahr und Kategorie aus der eigenen Erkennung zeigen
„Quelle: automatisch erkannt“; „KI-Vorschlag“ nur, wenn die KI geantwortet hat.
"""
from src.gui.rename_dialog import RenameSuggestion
from tests.test_detail_panel_datum_gui import _panel, _show


def test_ohne_ki_zeigt_automatisch_erkannt(qtbot, monkeypatch, tmp_path):
    panel = _panel(qtbot, monkeypatch, tmp_path)
    _show(panel, tmp_path)
    assert panel._metadata_inputs["steuerjahr"].text() == "2004"
    assert panel._metadata_source == "erkannt"
    assert panel.metadata_status_label.text() == (
        "Quelle: automatisch erkannt (noch nicht gespeichert)")
    assert "KI" not in panel.metadata_status_label.text()


def test_mit_ki_antwort_bleibt_ki_vorschlag(qtbot, monkeypatch, tmp_path):
    panel = _panel(qtbot, monkeypatch, tmp_path)
    ki = RenameSuggestion("2004-03-12_Brief_Finanzamt.pdf", "KI-Vorschlag", 0.9,
                          metadata={"buchungsdatum": "2004-03-12", "subject": "Brief"})
    _show(panel, tmp_path, suggestions=[ki])
    assert panel._metadata_source == "llm"
    assert panel.metadata_status_label.text() == "Quelle: KI-Vorschlag (noch nicht gespeichert)"


def test_ohne_ki_auf_englisch(qtbot, monkeypatch, tmp_path):
    from src import i18n
    i18n.set_language("en")
    try:
        panel = _panel(qtbot, monkeypatch, tmp_path)
        _show(panel, tmp_path)
        assert panel.metadata_status_label.text() == (
            "Source: detected automatically (not saved yet)")
    finally:
        i18n.set_language("de")
