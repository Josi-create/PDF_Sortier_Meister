"""Papierkorb- und Systemordner werden nirgends angeboten oder indiziert (Issue #633).

Gemeinsame Pruefung ``src/core/systemordner.py``; abgedeckt sind "Aehnliche Ordner",
der letzte Filter vor der Vorschlagsliste, gelernte Ordner, Ordnerkacheln, Ordnersuche,
Dateiverwaltung und der Suchindex (auch alte Eintraege).
"""

from pathlib import Path
from types import SimpleNamespace

import pytest

import helfer_suche as h
from src.core import similar_documents as sd
from src.core import systemordner as so
from src.core.ordnersuche import suche_ordner
from src.search import db
from src.search.indexer import Indexer

PAPIERKORB_NAMEN = ("$RECYCLE.BIN", "$Recycle.Bin", ".Trashes", ".Trash", ".Trash-1000",
                    "System Volume Information", "lost+found", "$WinREAgent")


# --- gemeinsame Pruefung -------------------------------------------------------

@pytest.mark.parametrize("name", PAPIERKORB_NAMEN + (".Spotlight-V100", ".fseventsd", "system volume information"))
def test_systemnamen(name):
    assert so.ist_systemname(name)


@pytest.mark.parametrize("name", ("Steuer 2025", "Ablage", "Müller & Söhne", "1A Frisch gescannt", "Kosten$", ""))
def test_normale_namen(name):
    assert not so.ist_systemname(name)


@pytest.mark.parametrize("pfad", (
    r"I:\$RECYCLE.BIN\S-1-5-21-1\$R1A2B3C\Ordner\Unterordner",
    "I:/$Recycle.Bin/S-1-5-21-1/$R1A2B3C/Ordner",
    "/Volumes/Archiv/.Trashes/501/Ordner",
    "/Users/max/.Trash/Ordner",
    r"\\nas\daten\System Volume Information\x",
    "/$RECYCLE.BIN/S-1-5/Ordner",          # relativ zur Laufwerkswurzel (similar_documents)
    "Ablage/.Trashes/Steuer",
))
def test_pfad_im_papierkorb(pfad):
    assert so.liegt_in_systemordner(pfad)


@pytest.mark.parametrize("pfad", (
    "I:\\", r"E:\Ablage\Steuer 2025", "/Volumes/Archiv/Steuer", r"\\nas\C$\Ablage",
    r"..\Ablage\Bäume", "./Ablage", "", None,
))
def test_pfad_normal(pfad):
    assert not so.liegt_in_systemordner(pfad)


# --- Aehnliche Ordner (Issue #564) -----------------------------------------------

@pytest.fixture
def laufwerk(tmp_path):
    """Ein ganzes "Laufwerk" als Zielordner, mit Papierkorb darunter."""
    wurzel = tmp_path / "Laufwerk"
    (wurzel / "Steuer 2026").mkdir(parents=True)
    for name in ("$RECYCLE.BIN", "$Recycle.Bin", ".Trashes"):
        (wurzel / name / "S-1-5-21" / "$R1A2B3C" / "Steuer 2026").mkdir(parents=True, exist_ok=True)
    return wurzel


@pytest.mark.parametrize("korb", ("$RECYCLE.BIN", "$Recycle.Bin", ".Trashes"))
def test_aehnliche_ordner_nicht_im_papierkorb(laufwerk, korb):
    rel = f"{laufwerk.name}/{korb}/S-1-5-21/$R1A2B3C/Steuer 2026"
    aehnlich = [sd.SimilarDocument("Rechnung Stadtwerke.pdf", rel, 2026, 40)]
    assert sd.folder_suggestions_from_similar(aehnlich, [laufwerk], 2026) == []
    assert sd.resolve_relative_folder(rel, [laufwerk]) is None


def test_aehnliche_dokumente_aus_dem_papierkorb_fallen_weg(laufwerk):
    korb = laufwerk / "$RECYCLE.BIN" / "S-1-5-21" / "$R1A2B3C" / "Steuer 2026"
    daten = SimpleNamespace(
        get_history_brief=lambda limit=20000: [
            {"new_filename": "Stadtwerke Rechnung 2026.pdf", "target_folder": str(korb)}],
        get_indexed_documents_brief=lambda limit=20000: [
            {"file_path": str(korb / "Stadtwerke Abschlag 2026.pdf"), "filename": "Stadtwerke Abschlag 2026.pdf"},
            {"file_path": str(laufwerk / "Steuer 2026" / "Stadtwerke Strom 2026.pdf"),
             "filename": "Stadtwerke Strom 2026.pdf"}],
    )
    treffer = sd.find_similar_documents("Stadtwerke Musterstadt Rechnung Strom 2026", ["Stadtwerke"],
                                        [laufwerk], db=daten)
    assert [t.folder for t in treffer] == [f"{laufwerk.name}/Steuer 2026"]


def test_ki_zielordner_im_papierkorb_wird_verworfen(laufwerk):
    meta = {"zielordner": f"{laufwerk.name}/$RECYCLE.BIN/S-1-5-21/$R1A2B3C/Steuer 2026"}
    assert sd.folder_suggestion_from_metadata(meta, [laufwerk], 2026) is None


def test_letzter_filter_vor_der_vorschlagsliste(laufwerk):
    from src.gui.main_window import MainWindow

    def sug(p):
        return SimpleNamespace(folder_path=p, folder_name=p.name, relative_path=p.name, reason="x", confidence=0.9)

    gut = sug(laufwerk / "Steuer 2026")
    schlecht = sug(laufwerk / "$RECYCLE.BIN" / "S-1-5-21" / "$R1A2B3C" / "Steuer 2026")
    assert MainWindow._ordnen(laufwerk / "Eingang" / "a.pdf", [schlecht, gut]) == [gut]


# --- Ziele: Ordnerliste, Ordnersuche, gelernte Ordner --------------------------

def test_ordnerlisten_ohne_systemordner(laufwerk):
    from src.core.file_manager import FolderManager
    from src.gui.folder_widget import unterordner

    (laufwerk / "System Volume Information").mkdir()
    (laufwerk / "lost+found").mkdir()
    assert unterordner(laufwerk) == ["Steuer 2026"]
    assert [p.name for p in FolderManager().get_subfolders(laufwerk)] == ["Steuer 2026"]


def test_ordnersuche_ohne_papierkorb(laufwerk):
    (laufwerk / "System Volume Information").mkdir()
    treffer = suche_ordner([laufwerk], "Steuer")
    assert [t.pfad for t in treffer] == [laufwerk / "Steuer 2026"]
    assert suche_ordner([laufwerk], "System Volume") == []
    assert suche_ordner([laufwerk], "recycle") == []


def test_gelernte_ordnernamen_nicht_aus_dem_papierkorb(laufwerk):
    from src.ml.classifier import PDFClassifier

    cache = PDFClassifier._scan_folder_cache([laufwerk])
    assert cache["steuer 2026"] == laufwerk / "Steuer 2026"
    assert not any(so.liegt_in_systemordner(p.relative_to(laufwerk)) for p in cache.values())


# --- Suchindex -------------------------------------------------------------------

def _lauf(konfig):
    ix = Indexer(konfig, synchron=True)
    assert ix.lauf() == 0
    return ix.stat


def _namen(konfig):
    con = db.verbinde(konfig.db_datei, nur_lesen=True)
    try:
        return sorted(Path(z[0]).name for z in con.execute("SELECT pfad FROM dokumente"))
    finally:
        con.close()


def test_index_ohne_papierkorb_auch_ohne_ausschlussliste(tmp_path, laufwerk, monkeypatch):
    (laufwerk / "Steuer 2026" / "Rechnung.md").write_text("Rechnung Stadtwerke", encoding="utf-8")
    (laufwerk / "$RECYCLE.BIN" / "S-1-5-21" / "$R1A2B3C" / "Steuer 2026" / "Alt.md").write_text(
        "Rechnung Stadtwerke alt", encoding="utf-8")
    # Eigene Ausschlussliste ohne $Recycle.Bin (aeltere oder von Hand gekuerzte Einstellung)
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(laufwerk)], ordner_ausschliessen=set())

    # Stand vor dem Fix: der Papierkorb wurde mit indiziert
    monkeypatch.setattr(so, "ist_system_eintrag", lambda e: False)
    _lauf(konfig)
    assert _namen(konfig) == ["Alt.md", "Rechnung.md"]

    # Nach dem Fix: der alte Eintrag fliegt beim naechsten Abgleich heraus
    monkeypatch.undo()
    stat = _lauf(konfig)
    assert _namen(konfig) == ["Rechnung.md"]
    assert stat["entfernt"] == 1


@pytest.mark.skipif(not hasattr(__import__("os"), "add_dll_directory"), reason="Attribut versteckt nur unter Windows")
def test_versteckter_ordner_unter_windows(laufwerk):
    import ctypes

    from src.gui.folder_widget import unterordner

    versteckt = laufwerk / "Versteckt"
    versteckt.mkdir()
    assert ctypes.windll.kernel32.SetFileAttributesW(str(versteckt), 0x2)  # FILE_ATTRIBUTE_HIDDEN
    assert so.ist_system_ordner(versteckt)
    assert unterordner(laufwerk) == ["Steuer 2026"]
