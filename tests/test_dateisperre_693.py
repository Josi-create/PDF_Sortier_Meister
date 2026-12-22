"""#693: Eine lesbare, aber nicht löschbare Quelle darf keine Kopie hinterlassen."""
import errno
import os
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QMessageBox

from src.core import file_manager
from src.core.file_manager import FileManager
from src.search.indexer import Indexer
from src.search.suchindex import Suchindex
from tests import helfer_suche as h
from tests.test_hierhin_kopieren_179_gui import aufbau, main_window, fresh_singletons  # noqa: F401


@pytest.mark.skipif(os.name != "nt", reason="Windows-Dateisperre")
@pytest.mark.parametrize("anderes_laufwerk", [False, True])
def test_sperre_und_neuer_versuch(tmp_path, monkeypatch, anderes_laufwerk):
    root = tmp_path / "Archiv"
    ziel = root / "Ziel"
    ziel.mkdir(parents=True)
    quelle = h.pdf_mit_text(root / "Brief.pdf", ["Musterrechnung"])
    original = quelle.read_bytes()
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(root)])
    assert Indexer(konfig, synchron=True).lauf() == 0
    idx = Suchindex(konfig)
    monkeypatch.setattr(file_manager, "index_melden", lambda name, *args: getattr(idx, name)(*args))
    monkeypatch.setattr(FileManager, "MOVE_RETRY_DELAYS", (0,))
    if anderes_laufwerk:
        def exdev(*args):
            raise OSError(errno.EXDEV, "anderes Laufwerk")
        monkeypatch.setattr(Path, "rename", exdev)
    fm = FileManager()
    with quelle.open("rb"), pytest.raises(PermissionError) as fehler:
        fm.move_file(quelle, ziel)
    assert fehler.value.winerror == 32
    assert quelle.read_bytes() == original and not list(ziel.iterdir())
    assert idx.dokument_nach_pfad(str(quelle))
    assert idx.dokument_nach_pfad(str(ziel / quelle.name)) is None
    neu = fm.move_file(quelle, ziel)
    assert list(ziel.iterdir()) == [ziel / quelle.name]
    assert neu.read_bytes() == original and not quelle.exists()
    assert idx.dokument_nach_pfad(str(quelle)) is None
    assert idx.dokument_nach_pfad(str(neu))


@pytest.mark.parametrize("kopieren", [True, False])
def test_kopie_nur_auf_wunsch(aufbau, monkeypatch, kopieren):
    win, quelle, ziel = aufbau["win"], aufbau["a"], aufbau["ziel"]
    def gesperrt(*args, **kwargs):
        e = PermissionError()
        e.winerror = 32
        raise e
    fragen = []
    def antwort(parent, titel, text, buttons, default):
        if titel == "Datei in Verwendung":
            fragen.append(text)
            assert default == QMessageBox.StandardButton.No
            if not kopieren:
                return QMessageBox.StandardButton.No
        return QMessageBox.StandardButton.Yes
    monkeypatch.setattr(win.file_manager, "move_file", gesperrt)
    monkeypatch.setattr(QMessageBox, "question", antwort)
    win._move_rename_and_learn(quelle, ziel)
    assert len(fragen) == 1 and str(quelle) in fragen[0] and str(ziel) in fragen[0]
    assert quelle.exists() and win.selected_pdf == quelle
    assert len(list(ziel.iterdir())) == int(kopieren)


@pytest.mark.parametrize("inhalt", [b"gleich", b"anders"])
def test_belegtes_ziel_nach_sperre(tmp_path, monkeypatch, inhalt):
    fm = FileManager()
    quelle = tmp_path / "Brief.pdf"
    quelle.write_bytes(b"gleich")
    ziel = tmp_path / "Ziel"
    ziel.mkdir()
    def sperre(*args):
        raise PermissionError()
    with monkeypatch.context() as m:
        m.setattr(fm, "_move_with_retry", sperre)
        with pytest.raises(PermissionError):
            fm.move_file(quelle, ziel)
    datei = ziel / quelle.name
    datei.write_bytes(inhalt)
    with pytest.raises(FileExistsError):
        fm.move_file(quelle, ziel)
    assert list(ziel.iterdir()) == [datei] and datei.read_bytes() == inhalt
    assert quelle.read_bytes() == b"gleich"
