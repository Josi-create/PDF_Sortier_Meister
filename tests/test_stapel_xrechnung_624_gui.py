"""GUI-Tests zu Issue #624: Mehrere markierte XRechnungen (XML) umbenennen und Metadaten speichern,
kein falscher Rat "erst in PDF umwandeln" bei reiner XML-Auswahl, und der Standort des Originals
geht beim Verschieben mehrerer Dateien auch an XRechnungen (Suchindex) - fuer Word, Excel und
Bilder nennt das Fenster die Zahl der Dateien, die ihn nicht bekommen.

Fixtures aus tests/test_office_gui.py (tmp-Pfade, nie die echte Config). Alle Angaben erfunden.
"""
from __future__ import annotations

from pathlib import Path

from src.core.pdf_cache import LLMSuggestion, PDFAnalysisResult
from src.gui import stapel_rueckfrage
from src.search.meldungen import meldungen
from tests.helfer_xrechnung import ubl_xml
from tests.test_office_gui import fresh_singletons, main_window  # noqa: F401 - Fixtures

KI = {
    "Rechnung A.xml": ("2026-11-30_Muster_Werkstatt_Rechnung.pdf", "Muster Werkstatt GmbH"),
    "Rechnung B.xml": ("2026-12-01_Beispiel_Handel_Rechnung.pdf", "Beispiel Handel KG"),
}


def _scan(tmp_path: Path) -> Path:
    scan = tmp_path / "Scan"
    scan.mkdir()
    (scan / "Rechnung A.xml").write_bytes(ubl_xml(nummer="UBL-2026-001"))
    (scan / "Rechnung B.xml").write_bytes(ubl_xml(nummer="UBL-2026-002", verkaeufer="Beispiel Handel KG"))
    (scan / "Brief.docx").write_bytes(b"PK")
    return scan


def _analyse(win, pfad: Path) -> None:
    """Analyse samt KI-Vorschlag synchron in den Cache (kein Hintergrund-Worker, keine KI)."""
    dateiname, korrespondent = KI.get(pfad.name, (None, None))
    win.pdf_cache._cache[pfad] = PDFAnalysisResult(
        pdf_path=pfad, extracted_text=f"Rechnung von {korrespondent}", keywords=["rechnung"],
        file_modified=pfad.stat().st_mtime,
        llm_suggestions=([LLMSuggestion(filename=dateiname, confidence=0.9,
                                        metadata={"korrespondent": korrespondent})] if dateiname else []),
        llm_fetched=True,
    )


def _vorbereiten(win, scan: Path) -> None:
    win._navigate_to_folder(scan)
    for p in scan.iterdir():
        _analyse(win, p)


def _markieren(win, *pfade: Path) -> None:
    win._clear_selection()
    win.on_pdf_clicked(pfade[0])
    for p in pfade[1:]:
        win.on_pdf_ctrl_clicked(p)
    assert set(win.selected_pdfs) == set(pfade)


def _index(win, pfad) -> dict:
    assert meldungen.warten(10.0)
    return win.db.suchindex.dokument_nach_pfad(str(pfad)) or {}


def _frage(monkeypatch, wahl=stapel_rueckfrage.UMBENENNEN, standort_wert=None) -> list[dict]:
    fragen: list[dict] = []

    def frage(parent, titel, text, zeilen, ja_text, nur_text, standort=None):
        fragen.append({"titel": titel, "text": text, "zeilen": list(zeilen),
                       "standort": dict(standort) if standort is not None else None})
        if standort is not None:
            standort["wert"] = standort_wert
        return wahl

    monkeypatch.setattr(stapel_rueckfrage, "frage", frage)
    return fragen


def test_umbenennen_und_speichern_nimmt_xrechnungen_mit(main_window, fresh_singletons, monkeypatch):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    _vorbereiten(main_window, scan)
    a, b, docx = scan / "Rechnung A.xml", scan / "Rechnung B.xml", scan / "Brief.docx"
    vorher = {a.name: a.read_bytes(), b.name: b.read_bytes()}
    fragen = _frage(monkeypatch)
    _markieren(main_window, a, b, docx)

    main_window.detail_panel.rename_and_save_metadata_requested.emit()

    (f,) = fragen
    assert "2 Dateien umbenennen" in f["text"] and "1 weitere Datei(en)" in f["text"]
    assert "keine PDF" not in f["text"]
    neue = {alt: neu for alt, neu in f["zeilen"]}
    assert set(neue) == {a.name, b.name}  # Word bleibt draussen
    for alt, neu in neue.items():
        ziel = scan / (neu or alt)
        assert ziel.suffix == ".xml" and ziel.exists()
        assert ziel.read_bytes() == vorher[alt]  # die XRechnung bleibt unveraendert
    assert docx.exists()
    assert not list(scan.glob("*.pdf"))
    # die Angaben stehen im Suchindex
    korrespondenten = {_index(main_window, scan / (neu or alt)).get("korrespondent") for alt, neu in neue.items()}
    assert korrespondenten == {"Muster Werkstatt GmbH", "Beispiel Handel KG"}
    assert "nur in PDFs" not in main_window.statusbar.currentMessage()


def test_nur_xrechnungen_markiert_kein_falscher_rat(main_window, fresh_singletons, monkeypatch):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    _vorbereiten(main_window, scan)
    a, b = scan / "Rechnung A.xml", scan / "Rechnung B.xml"
    fragen = _frage(monkeypatch)
    _markieren(main_window, a, b)
    main_window.statusbar.clearMessage()

    main_window.detail_panel.rename_and_save_metadata_requested.emit()

    assert "erst in PDF umwandeln" not in main_window.statusbar.currentMessage()
    (f,) = fragen
    assert f["titel"] == "Mehrere Dateien umbenennen"
    assert "weitere Datei" not in f["text"]


def test_nur_word_markiert_rat_bleibt(main_window, fresh_singletons, monkeypatch):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    (scan / "Zahlen.xlsx").write_bytes(b"PK")
    _vorbereiten(main_window, scan)
    fragen = _frage(monkeypatch)

    main_window.stapel_umbenennen_speichern([scan / "Brief.docx", scan / "Zahlen.xlsx"])

    assert fragen == []
    assert "erst in PDF umwandeln" in main_window.statusbar.currentMessage()


def test_verschieben_setzt_den_standort_auch_an_xrechnungen(main_window, fresh_singletons, monkeypatch):  # noqa: F811
    tmp = fresh_singletons["tmp_path"]
    scan = _scan(tmp)
    ziel = tmp / "Ziel"
    ziel.mkdir()
    _vorbereiten(main_window, scan)
    a, b, docx = scan / "Rechnung A.xml", scan / "Rechnung B.xml", scan / "Brief.docx"
    fragen = _frage(monkeypatch, standort_wert="Ordner 7, Keller")

    main_window.stapel_verschieben([a, b, docx], ziel)

    (f,) = fragen
    assert f["standort"] is not None and f["standort"]["ohne"] == 1  # nur die Word-Datei
    xmls = sorted(ziel.glob("*.xml"))
    assert len(xmls) == 2
    for p in xmls:
        assert _index(main_window, p).get("standort") == "Ordner 7, Keller"
    assert len(list(ziel.glob("*.docx"))) == 1


def test_nur_verschieben_notiert_den_standort_an_xrechnungen(main_window, fresh_singletons, monkeypatch):  # noqa: F811
    tmp = fresh_singletons["tmp_path"]
    scan = _scan(tmp)
    ziel = tmp / "Ziel"
    ziel.mkdir()
    _vorbereiten(main_window, scan)
    a, b = scan / "Rechnung A.xml", scan / "Rechnung B.xml"
    vorher = a.read_bytes()
    fragen = _frage(monkeypatch, wahl=stapel_rueckfrage.NUR_VERSCHIEBEN, standort_wert="Schrank Büro")

    main_window.stapel_verschieben([a, b], ziel)

    assert fragen[0]["standort"]["ohne"] == 0
    for name in ("Rechnung A.xml", "Rechnung B.xml"):  # Namen bleiben bei "Nur verschieben"
        eintrag = _index(main_window, ziel / name)
        assert eintrag.get("standort") == "Schrank Büro"
    assert (ziel / "Rechnung A.xml").read_bytes() == vorher


def test_dialog_nennt_dateien_ohne_standort(qtbot):
    standort = {"vorschlag": "", "liste": [], "ohne": 2}
    dialog = stapel_rueckfrage.StapelDialog("Titel", "Text", [("a.xml", None)], "Ja", "Nur", standort=standort)
    qtbot.addWidget(dialog)
    assert dialog.standort_ohne_label is not None
    assert dialog.standort_ohne_label.text().startswith("2 Datei(en)")

    dialog = stapel_rueckfrage.StapelDialog("Titel", "Text", [("a.xml", None)], "Ja", "Nur",
                                            standort={"vorschlag": "", "liste": [], "ohne": 0})
    qtbot.addWidget(dialog)
    assert dialog.standort_ohne_label is None
