"""Issue #354: Das Rechtsklick-Menü der PDF-Kachel ist in fünf Gruppen geordnet.

Vorgabe des CEO: nur Trennlinien, keine Untermenüs. "PDFs zusammenfügen" steht nicht mehr
zuoberst (#294), sondern bei den Einträgen, die die Seiten der PDF ändern.
"""
from pathlib import Path

from tests.test_pdf_drehen_150_gui import thumbnail  # noqa: F401 - Fixture

ANSEHEN_ENDE = "Pfad kopieren"
DATEI = ["Umbenennen...", "Verschieben nach...", "Kopie erstellen"]
SEITEN = ["PDF trennen...", "KI-unterstütztes Trennen...", "Seiten bearbeiten…", "PDF bearbeiten (LibreOffice)…", "Drehen"]
OCR = ["OCR neu durchführen", "OCR wiederholen mit …", "Handschrift mit KI entziffern (Bilderkennung)"]


def _gruppen(menu) -> list[list[str]]:
    """Die Einträge des Menüs, an den Trennlinien in Gruppen geteilt."""
    gruppen, aktuell = [], []
    for aktion in menu.actions():
        if aktion.isSeparator():
            gruppen.append(aktuell)
            aktuell = []
        else:
            aktuell.append(aktion.text())
    gruppen.append(aktuell)
    return gruppen


def _auswahl(monkeypatch, kachel, pfade):
    class _Fenster:
        selected_pdfs = [Path(p) for p in pfade]

    monkeypatch.setattr(kachel, "window", lambda: _Fenster())


def test_fuenf_gruppen_ohne_auswahl(thumbnail, monkeypatch):  # noqa: F811
    _auswahl(monkeypatch, thumbnail, [])
    gruppen = _gruppen(thumbnail._build_context_menu())
    assert len(gruppen) == 5
    assert all(gruppen), "keine leere Gruppe (doppelte Trennlinie)"
    assert gruppen[0][0] == "PDF öffnen" and gruppen[0][-1] == ANSEHEN_ENDE and len(gruppen[0]) == 3
    assert gruppen[1:] == [DATEI, SEITEN, OCR, ["Löschen"]]


def test_zusammenfuegen_steht_bei_den_seiten(thumbnail, monkeypatch):  # noqa: F811
    _auswahl(monkeypatch, thumbnail, ["a.pdf", "b.pdf"])
    gruppen = _gruppen(thumbnail._build_context_menu())
    assert len(gruppen) == 5
    assert gruppen[0][0] == "PDF öffnen"
    # bei genau zwei PDFs steht dahinter "Vorder- und Rückseiten zusammensetzen…" (Issue #492)
    assert gruppen[2] == ["PDFs zusammenfügen (2)…", "Vorder- und Rückseiten zusammensetzen…"] + SEITEN
    _auswahl(monkeypatch, thumbnail, ["a.pdf", "b.pdf", "c.pdf"])
    assert _gruppen(thumbnail._build_context_menu())[2] == ["PDFs zusammenfügen (3)…"] + SEITEN


def test_drehen_bleibt_ein_untermenue_alle_anderen_nicht(thumbnail, monkeypatch):  # noqa: F811
    """Nur Trennlinien: Es kommt kein neues Untermenü dazu (Drehen und OCR-Sprachen gab es schon)."""
    _auswahl(monkeypatch, thumbnail, ["a.pdf", "b.pdf"])
    menu = thumbnail._build_context_menu()
    mit_untermenue = [a.text() for a in menu.actions() if a.menu() is not None]
    assert mit_untermenue == ["Drehen", "OCR wiederholen mit …"]
