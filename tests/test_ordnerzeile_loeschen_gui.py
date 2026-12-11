"""Ordnerzeilen links: "Ordner löschen (in den Papierkorb)" wie im Zielordner-Baum (#93), mit Strg+Z."""
from __future__ import annotations

from pathlib import Path

from src.gui import folder_tree_widget as ftw
from src.gui.folder_tile import FolderTileWidget
from tests.test_hierhin_kopieren_179_gui import (  # noqa: F401 - Fixtures
    _echte_pdf,
    _eintrag,
    _zeile,
    aufbau,
    fresh_singletons,
    main_window,
)

LOESCHEN = "Ordner löschen"


class _Papierkorb:
    """Ersatz fuer QFile.moveToTrash: verschiebt in einen Ordner "Korb" im tmp-Ordner."""

    def __init__(self, korb: Path, mit_pfad: bool = True):
        self.korb, self.mit_pfad, self.pfade = korb, mit_pfad, []

    def moveToTrash(self, pfad):  # noqa: N802 - Name wie in QFile
        self.pfade.append(pfad)
        self.korb.mkdir(exist_ok=True)
        dort = self.korb / Path(pfad).name
        Path(pfad).rename(dort)
        return (True, str(dort) if self.mit_pfad else "")


def _ja(monkeypatch):
    monkeypatch.setattr(ftw.QMessageBox, "question",
                        staticmethod(lambda *a: ftw.QMessageBox.StandardButton.Yes))


def _zeilen(win) -> list[Path]:
    return [k.folder_path for k in win.folder_tiles if not k.is_parent]


def test_menue_nur_fuer_leere_ordner(qtbot, tmp_path):
    leer = tmp_path / "leer"
    leer.mkdir()
    zeile = FolderTileWidget(leer)
    qtbot.addWidget(zeile)
    assert _eintrag(zeile._build_context_menu(), LOESCHEN).isEnabled()

    (leer / "notiz.txt").write_text("x")  # auch ohne PDFs nicht leer
    assert not _eintrag(zeile._build_context_menu(), LOESCHEN).isEnabled()

    (leer / "notiz.txt").unlink()
    zeile.ziel_pruefer = lambda p: True  # gemerkter Zielordner: erst aus der Liste nehmen
    assert not _eintrag(zeile._build_context_menu(), LOESCHEN).isEnabled()

    eltern = FolderTileWidget(tmp_path, is_parent=True)
    qtbot.addWidget(eltern)
    assert not any(LOESCHEN in a.text() for a in eltern._build_context_menu().actions())


def test_loeschen_legt_in_papierkorb_und_strg_z_holt_zurueck(aufbau, monkeypatch, tmp_path_factory):  # noqa: F811
    win = aufbau["win"]
    zeile, unter = _zeile(aufbau, "Förderung")
    korb = _Papierkorb(tmp_path_factory.mktemp("korb"))
    monkeypatch.setattr(ftw, "QFile", korb)
    _ja(monkeypatch)

    _eintrag(zeile._build_context_menu(), LOESCHEN).trigger()

    assert korb.pfade == [str(unter)] and not unter.exists()
    assert unter not in _zeilen(win)
    assert aufbau["a"].exists() and aufbau["b"].exists()  # PDFs bleiben
    assert win._undo_stack[-1]["type"] == "ordner_geloescht"

    win.undo_last_action()

    assert unter.is_dir() and not (korb.korb / "Förderung").exists()
    assert unter in _zeilen(win)
    assert not win._undo_stack or win._undo_stack[-1]["type"] != "ordner_geloescht"


def test_strg_z_ohne_papierkorbpfad_legt_leeren_ordner_neu_an(aufbau, monkeypatch, tmp_path_factory):  # noqa: F811
    win = aufbau["win"]
    zeile, unter = _zeile(aufbau)
    monkeypatch.setattr(ftw, "QFile", _Papierkorb(tmp_path_factory.mktemp("korb"), mit_pfad=False))
    _ja(monkeypatch)
    zeile.delete_requested.emit(unter)
    assert not unter.exists()
    win.undo_last_action()
    assert unter.is_dir()


def test_abgelehnt_oder_nicht_leer_loescht_nichts(aufbau, monkeypatch, tmp_path_factory):  # noqa: F811
    win = aufbau["win"]
    zeile, unter = _zeile(aufbau)
    korb = _Papierkorb(tmp_path_factory.mktemp("korb"))
    monkeypatch.setattr(ftw, "QFile", korb)
    stapel = len(win._undo_stack)

    monkeypatch.setattr(ftw.QMessageBox, "question",
                        staticmethod(lambda *a: ftw.QMessageBox.StandardButton.No))
    zeile.delete_requested.emit(unter)
    assert unter.is_dir() and unter in _zeilen(win)

    _echte_pdf(unter / "x.pdf")  # Inhalt kam nach dem Oeffnen des Menues dazu
    _ja(monkeypatch)
    monkeypatch.setattr(ftw.QMessageBox, "information", staticmethod(lambda *a: None))
    zeile.delete_requested.emit(unter)
    assert (unter / "x.pdf").exists() and korb.pfade == []
    assert len(win._undo_stack) == stapel


def test_loeschen_im_baum_ist_ebenfalls_rueckgaengig(aufbau, monkeypatch, tmp_path_factory):  # noqa: F811
    win, ziel = aufbau["win"], aufbau["ziel"]
    (ziel / "Alt").mkdir()
    win.config.add_target_folder(ziel)
    win.folder_manager.add_folder(ziel)
    win.load_folders()
    monkeypatch.setattr(ftw, "QFile", _Papierkorb(tmp_path_factory.mktemp("korb")))
    _ja(monkeypatch)

    assert win.folder_tree._delete_folder(ziel / "Alt") is True
    assert not win.folder_tree.has_folder(ziel / "Alt")

    win.undo_last_action()
    assert (ziel / "Alt").is_dir() and win.folder_tree.has_folder(ziel / "Alt")
