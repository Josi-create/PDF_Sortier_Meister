"""Direkter Musterzugriff ohne Vorschlagsmenü (#662)."""
from tests.test_detail_panel_pattern_suggestions_gui import (
    _analysis_suggestions, _ki_suggestion, _panel, _select,
)


def test_muster_statt_vorschlagsmenue(qtbot, monkeypatch, tmp_path):
    panel, cfg = _panel(qtbot, monkeypatch, tmp_path)
    cfg.set("suggestions_expanded", True)
    _select(panel, tmp_path, [_ki_suggestion()] + _analysis_suggestions())
    assert panel.suggestions_list.isHidden()
    assert not hasattr(panel, "suggestions_toggle")
    assert panel.edit_pattern_btn.isVisibleTo(panel)
    assert panel.name_input.text() == "2024-01-31_Rechnung_Testfirma"
    assert panel.ki_dateiname() == _ki_suggestion().name
    with qtbot.waitSignal(panel.edit_pattern_requested):
        panel.edit_pattern_btn.click()

def test_einzelnes_feld_und_zurueck_zur_ki(qtbot, monkeypatch, tmp_path):
    panel, cfg = _panel(qtbot, monkeypatch, tmp_path)
    _select(panel, tmp_path, [_ki_suggestion()])
    cfg.set("filename_pattern", "{kontakt}")
    panel.refresh_settings()
    assert panel.name_input.text() == "Testfirma-GmbH"
    cfg.set("filename_pattern", "")
    panel.refresh_settings()
    assert panel.name_input.text() == "2024-01-31_Rechnung_Testfirma"
