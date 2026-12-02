"""Tests für #488 und #318: Netzwerkpfade im Suchfeld und Schutz vor toten Freigaben."""
from __future__ import annotations

from pathlib import Path

from src.core.ordnersuche import PfadEingabe, pfad_eingabe
from src.gui.search_view import fehlt_meldung
from src.utils import netzpfad
from tests.netz_attrappe import TOTE_FREIGABE, NetzAttrappe


def test_unc_teile_und_netz_wurzel():
    assert netzpfad.unc_teile(r"\\nas\archiv\2026") == ("nas", "archiv")
    assert netzpfad.unc_teile(r"\\nas") == ("nas", "")
    assert netzpfad.netz_wurzel(r"\\nas") is None
    assert netzpfad.netz_wurzel(r"\\nas\archiv\2026") == "\\\\nas\\archiv\\"


def test_pfad_eingabe_ignoriert_halben_unc_server():
    assert pfad_eingabe(r"\\nur-server") is None
    assert pfad_eingabe("//nur-server") is None


def test_pfad_eingabe_tote_freigabe_blockiert_nicht_im_hauptthread(monkeypatch):
    netzpfad.vergessen()
    attrappe = NetzAttrappe(monkeypatch, wartezeit_s=0.1)
    erg = pfad_eingabe(TOTE_FREIGABE + r"\Rechnungen")
    assert erg == PfadEingabe(None, [])
    assert attrappe.zugriffe == []


def test_fehlt_meldung_unterscheidet_totes_netz_von_geloescht(monkeypatch, tmp_path):
    netzpfad.vergessen()
    NetzAttrappe(monkeypatch, wartezeit_s=0.1)
    assert "Netzlaufwerk" in fehlt_meldung(TOTE_FREIGABE + r"\Brief.pdf")
    assert "existiert nicht mehr" in fehlt_meldung(str(tmp_path / "weg.pdf"))
