"""Einstellungen > Dateinamen (Widgets liegen auf einem Tab, daher isHidden()
statt isVisibleTo()): Vorlage-Combo, Muster-Feld, Chips, Live-Vorschau
samt Zeile "Beim Ablegen"; Initialen unter "Persoenliche Daten"."""
from PyQt6.QtTest import QTest


def _dialog(qtbot, monkeypatch, tmp_path, provider=None, **config_values):
    from src.utils import config as cfg_mod
    from src.utils.config import Config
    cfg = Config.__new__(Config)
    cfg.config_path = tmp_path / "config.json"
    cfg._config = {}
    cfg.load()
    for key, value in config_values.items():
        cfg.set(key, value, auto_save=False)
    monkeypatch.setattr(cfg_mod, "get_config", lambda: cfg)
    monkeypatch.setattr("src.gui.settings_dialog.get_config", lambda: cfg, raising=False)
    from src.gui.settings_dialog import SettingsDialog
    dlg = SettingsDialog(example_values_provider=provider)
    qtbot.addWidget(dlg)
    return dlg, cfg


def test_default_state_is_standard_with_example_preview(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    assert dlg.pattern_preset_combo.currentIndex() == 0
    assert not dlg.pattern_export.isEnabled()
    assert dlg.pattern_input.text() == ""
    assert dlg.pattern_preview_label.text().startswith("KI entscheidet selbst")
    assert dlg.pattern_warning_label.isHidden()
    # Issue #599: es gibt nur noch eine Vorlage, kein zweites Feld "Beim Verschieben"
    assert not hasattr(dlg, "folder_naming_template_input")
    # Issue #638: kein Abschnitt "Beim Verschieben" mehr, keine Liste "Alle Platzhalter"
    assert not hasattr(dlg, "folder_naming_prefix_radio")
    assert not hasattr(dlg, "folder_naming_keep_radio")
    assert not hasattr(dlg, "pattern_legend_toggle")
    # ohne Ordner-Bausteine im Muster keine Zeile "Beim Ablegen"
    assert dlg.ablage_vorschau_widget.isHidden()


def test_preset_fills_pattern_and_preview(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.pattern_preset_combo.setCurrentIndex(1)
    dlg.pattern_preset_combo.activated.emit(1)
    assert dlg.pattern_input.text() == "{datum}_{kategorie}_{kontakt}_{betreff}"
    assert dlg.pattern_preview_label.text() == (
        "2024-03-12_Behoerde_Agentur-fuer-Arbeit_Arbeitsuchendmeldung.pdf"
    )
    assert dlg.pattern_preset_combo.currentIndex() == 1


def test_typing_switches_combo_to_custom(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    QTest.keyClicks(dlg.pattern_input, "{datum}_{lieferant}")
    assert dlg.pattern_preset_combo.currentText() == "Eigenes Muster"
    assert dlg.pattern_preview_label.text() == "2024-03-12_Lieferant.pdf"


def test_chip_inserts_placeholder_at_cursor(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.pattern_input.setText("{datum}_")
    dlg.pattern_input.setCursorPosition(len("{datum}_"))
    kontakt_chip = next(b for b in dlg.pattern_chip_buttons if b.property("baustein") == "kontakt")
    assert kontakt_chip.text() == "Korrespondent"  # Klartext statt {kontakt} (Issue #599)
    kontakt_chip.click()
    assert dlg.pattern_input.text() == "{datum}_{kontakt}"


def test_forbidden_chars_show_warning_but_preview_is_clean(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.pattern_input.setText("{initialen}/{datum}.{kontakt}")
    assert not dlg.pattern_warning_label.isHidden()
    assert "/" in dlg.pattern_warning_label.text()
    assert "/" not in dlg.pattern_preview_label.text()


def test_initials_from_personal_tab_feed_preview(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.pattern_input.setText("{initialen}_{datum}")
    dlg.owner_name_input.setText("Dr. med. Jonas Huber-Weber")
    assert dlg.owner_initials_input.placeholderText().startswith("JHW")
    assert dlg.pattern_preview_label.text() == "JHW_2024-03-12.pdf"
    dlg.owner_initials_input.setText("jw")
    assert dlg.pattern_preview_label.text() == "JW_2024-03-12.pdf"


def test_ablage_vorschau_folgt_allein_dem_muster(qtbot, monkeypatch, tmp_path):
    """Issue #638: Ordner-Bausteine im Muster -> Zeile "Beim Ablegen", sonst keine."""
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.owner_initials_input.setText("JW")
    dlg.pattern_input.setText("{datum}_{betreff}")
    assert dlg.ablage_vorschau_widget.isHidden()
    dlg.pattern_input.setText("{initialen} {ordnernummern}-{datum_kompakt}-{betreff}")
    assert not dlg.ablage_vorschau_widget.isHidden()
    assert dlg.pattern_preview_label.text() == "JW 20240312-Arbeitsuchendmeldung.pdf"
    assert dlg.folder_naming_preview_label.text() == "JW 069-03-05-20240312-Arbeitsuchendmeldung.pdf"
    assert "069-03-05 Arbeitsamt" in dlg.ablage_vorschau_titel.text()


def test_legacy_pattern_is_shown_in_new_syntax(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(
        qtbot, monkeypatch, tmp_path,
        filename_pattern="YYYY-MM-DD_Rechnung_Kontakt_Betreff",
    )
    assert dlg.pattern_input.text() == "{datum}_{kategorie}_{kontakt}_{betreff}"
    assert dlg.pattern_preset_combo.currentText() == "Rechnungen & Belege"


def test_save_writes_new_keys(qtbot, monkeypatch, tmp_path):
    dlg, cfg = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.owner_initials_input.setText("jhw")
    dlg.pattern_input.setText("{initialen}_{datum}")
    dlg._save_settings()
    assert cfg.get("owner_initials") == "JHW"
    assert cfg.get("filename_pattern") == "{initialen}_{datum}"
    assert "folder_naming_enabled" not in cfg._config  # Issue #638: kein eigener Schalter mehr
    assert "folder_naming_template" not in cfg._config  # Issue #599: zweite Vorlage gibt es nicht mehr
    assert "folder_naming_initials" not in cfg._config


def test_vorschau_ohne_beispieldaten(qtbot, monkeypatch, tmp_path):
    values = {"betreff": "Schulbuchseite", "_ki_name": "Mathematik.pdf"}
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path, provider=lambda: values)
    dlg.pattern_input.setText("{datum}_{kontakt}_{betreff}")
    assert dlg.pattern_preview_label.text() == "Schulbuchseite.pdf"
    assert "Korrespondent" in dlg.pattern_missing.text()
    dlg.pattern_input.clear()
    assert dlg.pattern_preview_label.text() == "Mathematik.pdf"
    assert dlg.pattern_input.isHidden()
    dlg.pattern_advanced.click()
    assert not dlg.pattern_input.isHidden()


def test_vorschau_ohne_metadaten(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path, provider=lambda: {})
    dlg.pattern_input.clear()
    assert "noch nicht verfügbar" in dlg.pattern_preview_label.text()
    dlg.pattern_input.setText("{ordnernummern}_{kontakt}")
    assert dlg.pattern_preview_label.text() == "(leer)"
    assert not dlg.folder_naming_preview_label.text()


def test_baustein_einfuegen_und_umordnen(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    zeile = dlg.pattern_bausteine
    dlg.pattern_input.setText("{kontakt}_{betreff}")
    datum = next(b for b in dlg.pattern_chip_buttons if b.property("baustein") == "datum")
    zeile.einfuegen(datum, 0)
    assert dlg.pattern_input.text() == "{datum}_{kontakt}_{betreff}"
    zeile.einfuegen(zeile.chips()[0], 5)
    assert dlg.pattern_input.text() == "{kontakt}_{betreff}_{datum}"


def test_connection_test_button_only_on_llm_tab(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    assert dlg.test_button.isVisibleTo(dlg)
    dlg.tab_widget.setCurrentIndex(2)
    assert not dlg.test_button.isVisibleTo(dlg)
    dlg.tab_widget.setCurrentIndex(0)
    assert dlg.test_button.isVisibleTo(dlg)


def test_show_tab_selects_dateinamen(qtbot, monkeypatch, tmp_path):
    dialog, _ = _dialog(qtbot, monkeypatch, tmp_path)
    assert dialog.show_tab("Dateinamen")
    assert dialog.tab_widget.tabText(dialog.tab_widget.currentIndex()) == "Dateinamen"
    assert not dialog.show_tab("Gibt es nicht")


def test_chips_teilen_keine_zelle(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    grid = dlg.pattern_chip_buttons[0].parentWidget().layout()
    cells = {}
    for i in range(grid.count()):
        item = grid.itemAt(i)
        row, col, _rs, _cs = grid.getItemPosition(i)
        cells.setdefault((row, col), []).append(item.widget())
    assert all(len(ws) == 1 for ws in cells.values())


def test_separator_buttons_insert_at_cursor(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.pattern_input.setText("{datum}")
    dlg.pattern_input.setCursorPosition(len("{datum}"))
    by_text = {b.text(): b for b in dlg.pattern_sep_buttons}
    by_text["_"].click()
    by_text["-"].click()
    by_text["Leerzeichen"].click()
    assert dlg.pattern_input.text() == "{datum}_- "


def test_chip_click_auto_inserts_underscore_between_placeholders(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    chip = {"{" + b.property("baustein") + "}": b for b in dlg.pattern_chip_buttons}
    chip["{datum}"].click()
    assert dlg.pattern_input.text() == "{datum}"          # am Anfang kein Trenner
    chip["{kontakt}"].click()
    assert dlg.pattern_input.text() == "{datum}_{kontakt}"  # automatisch "_"
    sep = {b.text(): b for b in dlg.pattern_sep_buttons}
    sep["-"].click()
    chip["{betreff}"].click()
    assert dlg.pattern_input.text() == "{datum}_{kontakt}-{betreff}"  # eigener Trenner bleibt


def test_undo_button_removes_placeholder_with_its_separator(qtbot, monkeypatch, tmp_path):
    """Ein Klick zurueck je Chip-Klick - auch nach Doppelklick auf {jahr}."""
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    chip = {"{" + b.property("baustein") + "}": b for b in dlg.pattern_chip_buttons}
    chip["{datum}"].click()
    chip["{jahr}"].click()
    chip["{jahr}"].click()
    assert dlg.pattern_input.text() == "{datum}_{jahr}_{jahr}"
    dlg.pattern_undo_btn.click()
    assert dlg.pattern_input.text() == "{datum}_{jahr}"
    dlg.pattern_undo_btn.click()
    assert dlg.pattern_input.text() == "{datum}"
    # Getippter Text ohne Trenner: nur der Platzhalter geht weg
    dlg.pattern_input.setText("Akte{datum}")
    dlg.pattern_input.setCursorPosition(len("Akte{datum}"))
    dlg.pattern_undo_btn.click()
    assert dlg.pattern_input.text() == "Akte"
    dlg.pattern_undo_btn.click()  # einzelnes Zeichen
    assert dlg.pattern_input.text() == "Akt"
    # Leeres Feld: nichts passiert
    dlg.pattern_input.setText("")
    dlg.pattern_undo_btn.click()
    assert dlg.pattern_input.text() == ""


def test_undo_button_respects_cursor_position(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.pattern_input.setText("{datum}_{kontakt}_{betreff}")
    dlg.pattern_input.setCursorPosition(len("{datum}_{kontakt}"))
    dlg.pattern_undo_btn.click()
    assert dlg.pattern_input.text() == "{datum}_{betreff}"
    assert dlg.pattern_input.cursorPosition() == len("{datum}")


def test_save_custom_pattern_adds_it_to_combo_and_config(qtbot, monkeypatch, tmp_path):
    from PyQt6.QtWidgets import QInputDialog
    dlg, cfg = _dialog(qtbot, monkeypatch, tmp_path)
    # Eingebaute Vorlage: Speichern gesperrt
    dlg.pattern_input.setText("{datum}_{kategorie}_{kontakt}_{betreff}")
    assert not dlg.pattern_save_btn.isEnabled()
    dlg.pattern_input.setText("{jahr}_{kontakt}_Miete")
    assert dlg.pattern_save_btn.isEnabled()
    assert not dlg.pattern_delete_btn.isEnabled()

    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("Mieter", True)))
    dlg.pattern_save_btn.click()

    names = [dlg.pattern_preset_combo.itemText(i) for i in range(dlg.pattern_preset_combo.count())]
    assert "Mieter" in names
    assert names[-1] == "Eigenes Muster"
    assert dlg.pattern_preset_combo.currentText() == "Mieter"
    assert cfg.get("custom_patterns") == [{"name": "Mieter", "pattern": "{jahr}_{kontakt}_Miete"}]
    assert dlg.pattern_delete_btn.isEnabled()

    # Vorlage aus der Combo waehlen fuellt das Feld
    dlg.pattern_input.setText("")
    idx = names.index("Mieter")
    dlg.pattern_preset_combo.setCurrentIndex(idx)
    dlg.pattern_preset_combo.activated.emit(idx)
    assert dlg.pattern_input.text() == "{jahr}_{kontakt}_Miete"

    # Loeschen entfernt es wieder, Feldinhalt bleibt
    dlg.pattern_delete_btn.click()
    names = [dlg.pattern_preset_combo.itemText(i) for i in range(dlg.pattern_preset_combo.count())]
    assert "Mieter" not in names
    assert cfg.get("custom_patterns") == []
    assert dlg.pattern_input.text() == "{jahr}_{kontakt}_Miete"
    assert dlg.pattern_preset_combo.currentText() == "Eigenes Muster"


def test_save_custom_pattern_cancel_and_builtin_name(qtbot, monkeypatch, tmp_path):
    from PyQt6.QtWidgets import QInputDialog, QMessageBox
    dlg, cfg = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.pattern_input.setText("{jahr}_{kontakt}")
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("", False)))
    dlg.pattern_save_btn.click()
    assert cfg.get("custom_patterns", []) == []

    warned = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: warned.append(a)))
    monkeypatch.setattr(QInputDialog, "getText",
                        staticmethod(lambda *a, **k: ("Rechnungen & Belege", True)))
    dlg.pattern_save_btn.click()
    assert warned and cfg.get("custom_patterns", []) == []


def test_saved_pattern_is_preselected_when_config_matches(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path,
                     filename_pattern="{jahr}_{kontakt}_Miete",
                     custom_patterns=[{"name": "Mieter", "pattern": "{jahr}_{kontakt}_Miete"}])
    assert dlg.pattern_preset_combo.currentText() == "Mieter"
    assert dlg.pattern_delete_btn.isEnabled()



# --------------------------------------------------------------------------- #
# Issue #599: eine Namensvorlage, Ordner-Bausteine, farbige Bausteinzeile
# --------------------------------------------------------------------------- #

def _chip(dlg, key):
    return next(b for b in dlg.pattern_chip_buttons if b.property("baustein") == key)


def test_ordner_baustein_im_muster_wirkt_in_beiden_vorschauen(qtbot, monkeypatch, tmp_path):
    dlg, cfg = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.owner_initials_input.setText("JW")
    dlg.pattern_input.setText("{ordnernummern}_{datum}_{betreff}")
    # vor dem Ablegen ist der Zielordner unbekannt: ohne Ordnernummern
    assert dlg.pattern_preview_label.text() == "2024-03-12_Arbeitsuchendmeldung.pdf"
    # beim Ablegen kommt der Baustein dazu - ohne Schalter (Issue #638)
    assert dlg.folder_naming_preview_label.text() == "069-03-05_2024-03-12_Arbeitsuchendmeldung.pdf"
    dlg._save_settings()
    assert cfg.get("filename_pattern") == "{ordnernummern}_{datum}_{betreff}"


def test_muster_mit_nur_freiem_namen_laesst_die_ki_entscheiden(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.owner_initials_input.setText("JW")
    dlg.pattern_input.setText("{ordnernummern}-{text}")
    assert dlg.pattern_preview_label.text().startswith("KI entscheidet selbst")
    assert dlg.folder_naming_preview_label.text() == "069-03-05-2024-03-12_Behoerde_Arbeitsuchendmeldung.pdf"


def test_freier_name_ist_mit_anderen_bausteinen_kombinierbar(qtbot, monkeypatch, tmp_path):
    """Issue #638: {datum}_{text} -> Datum vorne, der Rest frei von der KI."""
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.pattern_input.setText("{datum}_{text}")
    assert dlg.pattern_preview_label.text() == "2024-03-12_Arbeitsuchendmeldung.pdf"


def test_kontoauszug_ausnahme_steht_in_der_vorschau(qtbot, monkeypatch, tmp_path):
    """Issue #638: solange das Kaestchen an ist, zeigt eine Zeile die Ausnahme."""
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    assert dlg.kontoauszug_check.isChecked()  # neue Konfiguration: ab Werk an
    assert not dlg.kontoauszug_vorschau_label.isHidden()
    assert "2026-11_Musterbank_Konto-1234.pdf" in dlg.kontoauszug_vorschau_label.text()
    dlg.kontoauszug_check.setChecked(False)
    assert dlg.kontoauszug_vorschau_label.isHidden()


def test_bausteinzeile_zeigt_das_muster_und_folgt_dem_textfeld(qtbot, monkeypatch, tmp_path):
    from src.gui.namens_bausteine import KEY, TRENNER, WORT
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    assert dlg.pattern_bausteine.chips() == []
    dlg.pattern_input.setText("Akte {datum}_{kontakt}")
    chips = dlg.pattern_bausteine.chips()
    assert [(c.art, c.wert) for c in chips] == [
        (WORT, "Akte"), (TRENNER, " "), (KEY, "datum"), (TRENNER, "_"), (KEY, "kontakt"),
    ]
    assert [c.name_label.text() for c in chips] == ["Akte", "␣", "Datum", "_", "Korrespondent"]
    assert dlg.pattern_bausteine.muster() == dlg.pattern_input.text()


def test_baustein_mit_x_entfernen_aendert_textfeld_und_vorschau(qtbot, monkeypatch, tmp_path):
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.pattern_input.setText("{datum}_{kontakt}_{betreff}")
    kontakt = next(c for c in dlg.pattern_bausteine.chips() if c.wert == "kontakt")
    kontakt.entfernen_btn.click()
    assert dlg.pattern_input.text() == "{datum}_{betreff}"
    assert dlg.pattern_preview_label.text() == "2024-03-12_Arbeitsuchendmeldung.pdf"
    assert dlg.pattern_bausteine.muster() == "{datum}_{betreff}"


def test_baustein_mit_der_maus_ziehen_sortiert_um(qtbot, monkeypatch, tmp_path):
    from PyQt6.QtCore import QPoint, Qt
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.show_tab("Dateinamen")
    dlg.show()
    dlg.pattern_input.setText("{datum}_{kontakt}-{betreff}")
    qtbot.wait(20)
    zeile = dlg.pattern_bausteine
    betreff = next(c for c in zeile.chips() if c.wert == "betreff")
    datum = next(c for c in zeile.chips() if c.wert == "datum")
    start = QPoint(5, betreff.height() // 2)
    ziel = betreff.mapFrom(zeile, datum.geometry().center())
    QTest.mousePress(betreff, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(betreff, start + QPoint(-30, 0))
    ursprung = betreff.pos()
    QTest.mouseMove(betreff, ziel)
    assert betreff.pos() == ursprung
    QTest.mouseRelease(betreff, Qt.MouseButton.LeftButton, pos=ziel)
    # die Bausteine tauschen die Plaetze, die Trennzeichen bleiben stehen
    assert dlg.pattern_input.text() == "{betreff}_{datum}-{kontakt}"
    assert zeile.muster() == "{betreff}_{datum}-{kontakt}"


def test_eigener_text_wird_als_grauer_baustein_eingefuegt(qtbot, monkeypatch, tmp_path):
    from PyQt6.QtWidgets import QInputDialog
    from src.gui.namens_bausteine import WORT
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.pattern_input.setText("{datum}")
    dlg.pattern_input.setCursorPosition(len("{datum}"))
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("Miete", True)))
    dlg.pattern_text_btn.click()
    assert dlg.pattern_input.text() == "{datum}_Miete"
    assert (WORT, "Miete") in [(c.art, c.wert) for c in dlg.pattern_bausteine.chips()]
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("", False)))
    dlg.pattern_text_btn.click()
    assert dlg.pattern_input.text() == "{datum}_Miete"

def test_neuen_baustein_mit_maus_ziehen(qtbot, monkeypatch, tmp_path):
    from PyQt6.QtCore import QPoint, Qt
    dlg, _ = _dialog(qtbot, monkeypatch, tmp_path)
    dlg.show_tab("Dateinamen")
    dlg.show()
    dlg.pattern_input.setText("{betreff}")
    qtbot.wait(20)
    zeile = dlg.pattern_bausteine
    datum = next(b for b in dlg.pattern_chip_buttons if b.property("baustein") == "datum")
    ziel = datum.mapFromGlobal(zeile.mapToGlobal(QPoint(2, 6)))
    start_x = zeile.chips()[0].x()
    QTest.mousePress(datum, Qt.MouseButton.LeftButton)
    QTest.mouseMove(datum, ziel)
    assert zeile.chips()[0].x() > start_x
    assert datum._kopie.isVisible() and zeile._marke.isVisible()
    QTest.mouseRelease(datum, Qt.MouseButton.LeftButton, pos=ziel)
    assert dlg.pattern_input.text() == "{datum}_{betreff}"
    assert datum._kopie is None and zeile._marke.isHidden()

def test_exchange_template(qtbot, monkeypatch, tmp_path):
    import json
    from src.gui import vorlagentausch as share
    from src.core.filename_placeholders import CUSTOM_PATTERNS_KEY
    dlg, cfg = _dialog(qtbot, monkeypatch, tmp_path, private="secret")
    path = tmp_path / "Post.json"
    monkeypatch.setattr(share.QFileDialog, "getSaveFileName", lambda *a: (str(path), ""))
    monkeypatch.setattr(share.QFileDialog, "getOpenFileName", lambda *a: (str(path), ""))
    previews = []
    monkeypatch.setattr(share, "_confirm", lambda p, t, detail, a: not previews.append(detail))
    dlg.pattern_input.setText("{jahr}")
    assert not dlg.pattern_export.isEnabled()
    share.export_template(dlg, ("Post", "{datum}_{kontakt}"))
    assert json.loads(path.read_bytes()) == {"version": 1, "name": "Post", "pattern": "{datum}_{kontakt}"}
    dlg._import_pattern()
    assert len(previews) == 2 and "2024-03-12" in previews[-1]
    assert dlg._custom_patterns() == [("Post", "{datum}_{kontakt}")]
    assert cfg.get("private") == "secret"
    assert dlg.pattern_input.text() == "{jahr}"
    dlg.pattern_input.setText("{datum}_{kontakt}")
    assert dlg.pattern_export.isEnabled()
    monkeypatch.setattr(share.QMessageBox, "information", lambda *args: None)
    dlg._import_pattern()
    assert len(cfg.get(CUSTOM_PATTERNS_KEY)) == 1

    share.export_template(dlg, ("post", "{monat}"))
    before = cfg.config_path.read_bytes()
    def choose(text):
        def click(box):
            next(b for b in box.buttons() if b.text() == text).click()
        monkeypatch.setattr(share.QMessageBox, "exec", click)
    monkeypatch.setattr(share.QMessageBox, "exec", lambda box: None)
    dlg._import_pattern()
    assert cfg.config_path.read_bytes() == before
    choose("Anderen Namen wählen…")
    monkeypatch.setattr(share.QInputDialog, "getText", lambda *a, **kw: ("Briefe", True))
    assert share.import_template(dlg, dlg._custom_patterns())[-1] == ("Briefe", "{monat}")
    choose("Lokale Vorlage ersetzen")
    dlg._import_pattern()
    assert dlg._custom_patterns() == [("Post", "{monat}")]
    assert dlg.pattern_input.text() == "{datum}_{kontakt}"


def test_reject_foreign_templates(tmp_path):
    import pytest
    from src.gui.vorlagentausch import read_template
    path = tmp_path / "bad.json"
    for raw in ['{"version":1,"name":"x","pattern":"{unbekannt}"}',
                '{"version":1,"name":"x","pattern":"{datum}","key":"y"}',
                '{"version":1,"name":"x","name":"y","pattern":"{jahr}"}',
                '{"version":true,"name":"x","pattern":"{monat}"}',
                '{"version":1,"name":"x","pattern":"../{jahr}"}',
                ' ' * 17000, '[]', 'broken']:
        path.write_text(raw, encoding="utf-8")
        with pytest.raises(ValueError):
            read_template(path)
