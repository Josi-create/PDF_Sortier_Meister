"""Issue #492: Vorder- und Rückseiten aus zwei einseitigen Scans zusammensetzen (Kern, ohne Qt)."""
from __future__ import annotations

from pathlib import Path

import pikepdf
import pymupdf
import pytest

from src.core import pdf_seiten
from src.core.file_manager import FileManager
from src.core.pdf_rotate import DrehenNichtMoeglich
from src.core.pdf_seiten import RUECK, VORDER


def _pdf(pfad: Path, texte: list[str]) -> Path:
    doc = pymupdf.open()
    try:
        for text in texte:
            doc.new_page().insert_text((72, 100), text, fontsize=14)
        doc.save(str(pfad))
    finally:
        doc.close()
    return pfad


def _texte(pfad: Path) -> list[str]:
    with pymupdf.open(str(pfad)) as doc:
        return [seite.get_text().strip() for seite in doc]


def _rohinhalt(seite) -> list[bytes]:
    """Die Inhaltsströme der Seite, wie sie in der Datei stehen (nicht entpackt)."""
    inhalt = seite.Contents
    return [strom.read_raw_bytes() for strom in (inhalt if isinstance(inhalt, pikepdf.Array) else [inhalt])]


def test_reihenfolge_gewendeter_stapel():
    # Vorderseiten 1, 3, 5 - Rückseiten kamen als 6, 4, 2
    assert pdf_seiten.duplex_reihenfolge(3, 3) == [
        (VORDER, 1), (RUECK, 3), (VORDER, 2), (RUECK, 2), (VORDER, 3), (RUECK, 1)]


def test_reihenfolge_rueckseiten_in_gleicher_richtung():
    assert pdf_seiten.duplex_reihenfolge(3, 3, umgekehrt=False) == [
        (VORDER, 1), (RUECK, 1), (VORDER, 2), (RUECK, 2), (VORDER, 3), (RUECK, 3)]


def test_weniger_rueckseiten_hintere_blaetter_einseitig():
    # Vier Blatt, nur die ersten zwei haben eine Rückseite (gewendet: Blatt 2 zuerst)
    assert pdf_seiten.duplex_reihenfolge(4, 2) == [
        (VORDER, 1), (RUECK, 2), (VORDER, 2), (RUECK, 1), (VORDER, 3), (VORDER, 4)]
    assert pdf_seiten.duplex_reihenfolge(4, 2, umgekehrt=False) == [
        (VORDER, 1), (RUECK, 1), (VORDER, 2), (RUECK, 2), (VORDER, 3), (VORDER, 4)]


def test_ein_blatt():
    assert pdf_seiten.duplex_reihenfolge(1, 1) == [(VORDER, 1), (RUECK, 1)]


def test_mehr_rueckseiten_als_vorderseiten_ist_ein_fehler():
    with pytest.raises(ValueError, match="mehr Seiten"):
        pdf_seiten.duplex_reihenfolge(2, 3)


def test_schreiben_verschraenkt_und_laesst_die_scans_liegen(tmp_path):
    ordner = tmp_path / "Verträge März"
    ordner.mkdir()
    vorder = _pdf(ordner / "Vörderseiten.pdf", ["Seite 1", "Seite 3", "Seite 5"])
    rueck = _pdf(ordner / "Rückseiten.pdf", ["Seite 6", "Seite 4", "Seite 2"])
    vorher = vorder.read_bytes(), rueck.read_bytes()

    ziel = pdf_seiten.duplex_schreiben(vorder, rueck, ordner / "Vertrag.pdf")

    assert _texte(ziel) == [f"Seite {i}" for i in range(1, 7)]
    assert (vorder.read_bytes(), rueck.read_bytes()) == vorher
    assert sorted(p.name for p in ordner.iterdir()) == ["Rückseiten.pdf", "Vertrag.pdf", "Vörderseiten.pdf"]


def test_schreiben_uebernimmt_drehung_und_textebene_unveraendert(tmp_path):
    vorder = _pdf(tmp_path / "v.pdf", ["Vorne"])
    rueck = _pdf(tmp_path / "r.pdf", ["Hinten"])
    with pikepdf.open(str(rueck), allow_overwriting_input=True) as pdf:
        pdf.pages[0].rotate(180, relative=True)
        pdf.save(str(rueck))
    with pikepdf.open(str(vorder)) as pdf:
        inhalt_vorher = _rohinhalt(pdf.pages[0])

    ziel = pdf_seiten.duplex_schreiben(vorder, rueck, tmp_path / "neu.pdf")

    with pymupdf.open(str(ziel)) as doc:
        assert [seite.rotation for seite in doc] == [0, 180]
    with pikepdf.open(str(ziel)) as pdf:
        assert _rohinhalt(pdf.pages[0]) == inhalt_vorher  # nicht neu berechnet


def test_mehr_rueckseiten_schreibt_nichts(tmp_path):
    vorder = _pdf(tmp_path / "v.pdf", ["1"])
    rueck = _pdf(tmp_path / "r.pdf", ["4", "2"])
    with pytest.raises(ValueError):
        pdf_seiten.duplex_schreiben(vorder, rueck, tmp_path / "neu.pdf")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["r.pdf", "v.pdf"]


def test_verschluesselte_pdf_wird_nicht_verwendet(tmp_path):
    vorder = _pdf(tmp_path / "v.pdf", ["1"])
    rueck = _pdf(tmp_path / "r.pdf", ["2"])
    with pikepdf.open(str(rueck), allow_overwriting_input=True) as pdf:
        pdf.save(str(rueck), encryption=pikepdf.Encryption(owner="besitzer", user=""))
    with pytest.raises(DrehenNichtMoeglich):
        pdf_seiten.duplex_schreiben(vorder, rueck, tmp_path / "neu.pdf")
    assert not (tmp_path / "neu.pdf").exists()


def test_vorhandenes_ziel_wird_nicht_ueberschrieben(tmp_path):
    vorder = _pdf(tmp_path / "v.pdf", ["1"])
    rueck = _pdf(tmp_path / "r.pdf", ["2"])
    with pytest.raises(FileExistsError):
        pdf_seiten.duplex_schreiben(vorder, rueck, vorder)
    assert _texte(vorder) == ["1"]


def test_file_manager_haengt_endung_an_und_weicht_namen_aus(tmp_path, monkeypatch):
    gemeldet = []
    monkeypatch.setattr("src.core.file_manager.index_melden", lambda art, pfad: gemeldet.append((art, pfad)))
    vorder = _pdf(tmp_path / "v.pdf", ["1", "3"])
    rueck = _pdf(tmp_path / "r.pdf", ["4", "2"])
    fm = FileManager.__new__(FileManager)

    ziel = fm.duplex_zusammensetzen(vorder, rueck, tmp_path, "v")

    assert ziel == tmp_path / "v (1).pdf"  # "v.pdf" gibt es schon
    assert _texte(ziel) == ["1", "2", "3", "4"]
    assert _texte(vorder) == ["1", "3"]
    assert gemeldet == [("datei_aufnehmen", str(ziel))]
