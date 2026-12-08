"""Issue #492 (GUI): Fenster "Vorder- und Rückseiten zusammensetzen", Menüeintrag, Hauptfenster, Strg+Z."""
from __future__ import annotations

import os
from pathlib import Path

import pymupdf
import pytest
from PyQt6.QtWidgets import QDialogButtonBox, QMessageBox

from src.gui import duplex_zusammensetzen as dz
from src.gui import original_wegraeumen as ow
from tests.test_bild_gui import cursor_aufraeumen, scan  # noqa: F401 - Fixtures
from tests.test_kachelmenue_gruppen_354_gui import SEITEN, _auswahl, _gruppen
from tests.test_office_gui import _prime_cache_on_load, fresh_singletons, main_window  # noqa: F401 - Fixtures
from tests.test_pdf_drehen_150_gui import thumbnail  # noqa: F401 - Fixture

EINTRAG = "Vorder- und Rückseiten zusammensetzen…"


def _pdf(pfad: Path, texte: list[str], alter: int = 0) -> Path:
    """PDF mit je einer Zeile Text je Seite; ``alter``: Sekunden, um die die Datei älter ist."""
    doc = pymupdf.open()
    try:
        for text in texte:
            doc.new_page().insert_text((72, 100), text, fontsize=14)
        doc.save(str(pfad))
    finally:
        doc.close()
    if alter:
        zeit = pfad.stat().st_mtime - alter
        os.utime(pfad, (zeit, zeit))
    return pfad


def _texte(pfad: Path) -> list[str]:
    with pymupdf.open(str(pfad)) as doc:
        return [seite.get_text().strip() for seite in doc]


def _ok(d):
    return d.knoepfe.button(QDialogButtonBox.StandardButton.Ok)


def _beschriftungen(d) -> list[str]:
    return [d.liste.item(i).text() for i in range(d.liste.count())]


def _quellen(d) -> list[tuple[str, int]]:
    return [(pfad.name, nr) for pfad, nr in d.reihenfolge()]


@pytest.fixture
def paar(tmp_path):
    """Zuerst gescannt (älter): Vorderseiten 1, 3, 5; danach der gewendete Stapel 6, 4, 2.

    Die Namen unterscheiden sich nicht nur in der Zahl ("ä"), also entscheidet die Zeit (#563).
    """
    vorder = _pdf(tmp_path / "Scän 0001.pdf", ["Seite 1", "Seite 3", "Seite 5"], alter=120)
    rueck = _pdf(tmp_path / "Scan 0002.pdf", ["Seite 6", "Seite 4", "Seite 2"])
    return vorder, rueck


@pytest.fixture
def dialog(qtbot, paar, fresh_config):
    vorder, rueck = paar
    d = dz.DuplexDialog([rueck, vorder])  # Reihenfolge der Auswahl ist egal, es zählt das Alter
    qtbot.addWidget(d)
    d.alle_laden()
    yield d
    d.done(0)


# --- Fenster ---------------------------------------------------------------


def test_vorbelegung_aeltere_datei_ist_vorderseite_und_rueckseiten_umgekehrt(dialog, paar):
    vorder, rueck = paar
    assert dialog.wahl() == (vorder, rueck, True, "Scän 0001_beidseitig.pdf")
    assert dialog.wahl_knoepfe[0].isChecked() and "Scän 0001.pdf" in dialog.wahl_knoepfe[0].text()
    assert "3" in dialog.wahl_knoepfe[0].text()
    assert dialog.umgekehrt.isChecked()
    assert _ok(dialog).isEnabled()


def test_miniaturen_zeigen_die_neue_reihenfolge(dialog):
    assert _quellen(dialog) == [
        ("Scän 0001.pdf", 1), ("Scan 0002.pdf", 3), ("Scän 0001.pdf", 2),
        ("Scan 0002.pdf", 2), ("Scän 0001.pdf", 3), ("Scan 0002.pdf", 1)]
    assert _beschriftungen(dialog) == [
        "Seite 1 – Vorderseite", "Seite 2 – Rückseite", "Seite 3 – Vorderseite",
        "Seite 4 – Rückseite", "Seite 5 – Vorderseite", "Seite 6 – Rückseite"]
    assert len(dialog._bilder) == 6 and not dialog._offen  # jede Seite hat ihre Miniatur
    assert "6" in dialog.stand.text()


def test_haken_aus_rueckseiten_in_gleicher_richtung(dialog):
    dialog.umgekehrt.setChecked(False)
    assert _quellen(dialog)[1] == ("Scan 0002.pdf", 1) and _quellen(dialog)[5] == ("Scan 0002.pdf", 3)
    assert dialog.liste.count() == 6
    assert not dialog._offen  # die Miniaturen sind schon da, nichts wird neu gerechnet
    assert dialog.wahl()[2] is False


def test_andere_datei_als_vorderseiten_dreht_die_rollen_und_den_namen(dialog, paar):
    vorder, rueck = paar
    dialog.wahl_knoepfe[1].setChecked(True)
    assert dialog.wahl()[:2] == (rueck, vorder)
    assert dialog.name.text() == "Scan 0002_beidseitig.pdf"
    assert _quellen(dialog)[0] == ("Scan 0002.pdf", 1)
    assert _beschriftungen(dialog)[:2] == ["Seite 1 – Vorderseite", "Seite 2 – Rückseite"]



def test_namenszusatz_englisch_562(qtbot, paar, fresh_config):
    """Issue #562: in der englischen Oberfläche kein deutsches "_beidseitig" im vorgeschlagenen Namen."""
    from src import i18n

    vorder, rueck = paar
    i18n.set_language("en")
    try:
        d = dz.DuplexDialog([vorder, rueck])
        qtbot.addWidget(d)
        try:
            assert d.name.text() == "Scän 0001_combined.pdf"
            d.wahl_knoepfe[1].setChecked(True)
            assert d.name.text() == "Scan 0002_combined.pdf"
        finally:
            d.done(0)
    finally:
        i18n.set_language("de")


# --- Vorbelegung der Vorderseiten (Issue #563) -------------------------------


def test_563_nummer_im_namen_schlaegt_die_zeiten(qtbot, tmp_path, fresh_config):
    """Die Texterkennung hat scan_0052 neu gespeichert: trotzdem ist sie die Vorderseite."""
    rueck = _pdf(tmp_path / "scan_0053.pdf", ["Seite 6", "Seite 4", "Seite 2"], alter=300)
    vorder = _pdf(tmp_path / "scan_0052.pdf", ["Seite 1", "Seite 3", "Seite 5"])  # jünger in beiden Zeiten
    d = dz.DuplexDialog([rueck, vorder])
    qtbot.addWidget(d)
    try:
        assert d.wahl()[:2] == (vorder, rueck)
    finally:
        d.done(0)


@pytest.mark.parametrize(("a", "b", "erwartet"), [
    ("scan_0052", "scan_0053", -1),
    ("Scan_0010", "scan_0009", 1),     # Groß-/Kleinschreibung zählt nicht, die Zahl als Zahl
    ("2026-12-08 scan 7", "2026-12-08 scan 12", -1),
    ("scan_0052", "scan_0052", 0),
    ("scan_052", "scan_0052", 0),     # gleiche Zahl: nichts entschieden
    ("rechnung_1", "brief_2", 0),     # verschiedener Text
    ("scan_1_a", "scan_2_b", 0),      # mehr als eine Stelle verschieden
    ("scan_1", "scan_1_2", 0),
    ("vorne", "hinten", 0),
])
def test_563_nummer_entscheidet(a, b, erwartet):
    assert dz._nummer_entscheidet(Path(a + ".pdf"), Path(b + ".pdf")) == erwartet


def test_563_erstellzeit_vor_aenderungszeit(monkeypatch, tmp_path):
    vorder = _pdf(tmp_path / "vorne.pdf", ["1"])
    rueck = _pdf(tmp_path / "hinten.pdf", ["2"], alter=300)  # ältere Änderungszeit
    erstellt = {vorder: 100.0, rueck: 200.0}
    monkeypatch.setattr(dz, "_erstellzeit", lambda pfad: erstellt[pfad])
    assert dz._zuerst_gescannt_zuerst([rueck, vorder]) == [vorder, rueck]


def test_563_ohne_erstellzeit_wie_bisher_die_aenderungszeit(monkeypatch, tmp_path):
    vorder = _pdf(tmp_path / "vorne.pdf", ["1"], alter=300)
    rueck = _pdf(tmp_path / "hinten.pdf", ["2"])
    monkeypatch.setattr(dz, "_erstellzeit", lambda pfad: None)
    assert dz._zuerst_gescannt_zuerst([rueck, vorder]) == [vorder, rueck]
    monkeypatch.setattr(dz, "_erstellzeit", lambda pfad: 5.0)  # gleich: entscheidet nicht
    assert dz._zuerst_gescannt_zuerst([rueck, vorder]) == [vorder, rueck]


def test_563_gleichstand_laesst_die_auswahl_und_fehlende_datei_stoert_nicht(monkeypatch, tmp_path):
    a, b = tmp_path / "fehlt_a.pdf", tmp_path / "fehlt_b.pdf"
    assert dz._zuerst_gescannt_zuerst([a, b]) == [a, b]
    assert dz._zuerst_gescannt_zuerst([b, a]) == [b, a]

def test_selbst_getippter_name_bleibt_beim_wechsel(dialog, qtbot):
    dialog.name.clear()
    qtbot.keyClicks(dialog.name, "Mietvertrag.pdf")
    dialog.wahl_knoepfe[1].setChecked(True)
    assert dialog.wahl()[3] == "Mietvertrag.pdf"
    dialog.name.clear()
    assert not _ok(dialog).isEnabled()  # ohne Namen kein Zusammensetzen


def test_weniger_rueckseiten_ist_erlaubt(qtbot, tmp_path, fresh_config):
    vorder = _pdf(tmp_path / "v.pdf", ["1", "3", "5", "6"], alter=60)
    rueck = _pdf(tmp_path / "r.pdf", ["4", "2"])
    d = dz.DuplexDialog([vorder, rueck])
    qtbot.addWidget(d)
    try:
        assert _quellen(d) == [("v.pdf", 1), ("r.pdf", 2), ("v.pdf", 2), ("r.pdf", 1), ("v.pdf", 3), ("v.pdf", 4)]
        assert _beschriftungen(d)[4:] == ["Seite 5 – Vorderseite", "Seite 6 – Vorderseite"]
        assert "ohne Rückseite" in d.stand.text() and _ok(d).isEnabled()
    finally:
        d.done(0)


def test_mehr_rueckseiten_als_vorderseiten_meldung_und_kein_zusammensetzen(qtbot, tmp_path, fresh_config):
    kurz = _pdf(tmp_path / "kurz.pdf", ["1"], alter=60)  # älter, also als Vorderseiten vorbelegt
    lang = _pdf(tmp_path / "lang.pdf", ["a", "b", "c"])
    d = dz.DuplexDialog([kurz, lang])
    qtbot.addWidget(d)
    try:
        assert d.liste.count() == 0
        assert not _ok(d).isEnabled()
        assert "lang.pdf" in d.stand.text() and "mehr Seiten" in d.stand.text()
        d.wahl_knoepfe[1].setChecked(True)  # andersherum geht es
        assert d.liste.count() == 4 and _ok(d).isEnabled()
    finally:
        d.done(0)


def test_schliessen_gibt_die_dateien_frei(qtbot, paar, fresh_config):
    vorder, rueck = paar
    d = dz.DuplexDialog([vorder, rueck])
    qtbot.addWidget(d)
    d.done(0)
    vorder.unlink()  # unter Windows ginge das mit offener Datei nicht
    rueck.unlink()


# --- Rechtsklick-Menü der Kachel ------------------------------------------


def _eintraege(menu) -> list[str]:
    return [text for gruppe in _gruppen(menu) for text in gruppe]


def test_eintrag_nur_bei_genau_zwei_pdfs_in_der_gruppe_seiten(thumbnail, monkeypatch):  # noqa: F811
    _auswahl(monkeypatch, thumbnail, ["a.pdf", "b.pdf"])
    gruppen = _gruppen(thumbnail._build_context_menu())
    assert len(gruppen) == 5
    assert gruppen[2] == ["PDFs zusammenfügen (2)…", EINTRAG] + SEITEN

    for pfade in ([], ["a.pdf"], ["a.pdf", "b.pdf", "c.pdf"], ["a.pdf", "Foto.jpg"]):
        _auswahl(monkeypatch, thumbnail, pfade)
        assert EINTRAG not in _eintraege(thumbnail._build_context_menu()), pfade

    _auswahl(monkeypatch, thumbnail, ["a.pdf", "Foto.jpg", "b.PDF"])  # Bilder zählen nicht mit
    assert EINTRAG in _eintraege(thumbnail._build_context_menu())


def test_eintrag_sendet_signal(thumbnail, monkeypatch):  # noqa: F811
    _auswahl(monkeypatch, thumbnail, ["a.pdf", "b.pdf"])
    empfangen = []
    thumbnail.duplex_requested.connect(lambda: empfangen.append(True))
    next(a for a in thumbnail._build_context_menu().actions() if a.text() == EINTRAG).trigger()
    assert empfangen == [True]


def test_englische_uebersetzung_vorhanden():
    po = (Path(__file__).resolve().parents[1] / "src" / "i18n" / "locale" / "en.po").read_text(encoding="utf-8")
    assert f'msgid "{EINTRAG}"\nmsgstr "Combine front and back pages…"' in po


# --- Hauptfenster ---------------------------------------------------------


@pytest.fixture
def zwei(main_window, scan, monkeypatch):  # noqa: F811
    vorder = _pdf(scan / "Scan 0001.pdf", ["Seite 1", "Seite 3", "Seite 5"], alter=120)
    rueck = _pdf(scan / "Scan 0002.pdf", ["Seite 6", "Seite 4", "Seite 2"])
    main_window._navigate_to_folder(scan)
    main_window.selected_pdfs = [rueck, vorder]
    # Keine echten Hintergrund-Worker für das neue PDF
    monkeypatch.setattr(main_window.pdf_cache, "vorziehen", lambda pfad, mit_ki, analysiert=None: None)
    return vorder, rueck


def _fragen(monkeypatch, antwort):
    gestellt = []
    monkeypatch.setattr(ow, "_frage", lambda parent, text: gestellt.append(text) or antwort)
    return gestellt


def _fenster_bestaetigen(monkeypatch, qtbot, aendern=None):
    """Statt ``exec``: das echte Fenster bauen und wie vorbelegt (oder nach ``aendern``) übernehmen."""
    gesehen = []

    def dialog(main, pdfs):
        d = dz.DuplexDialog(pdfs, parent=main)
        qtbot.addWidget(d)
        if aendern:
            aendern(d)
        wahl = d.wahl()
        gesehen.append(wahl)
        d.done(1)
        return wahl

    monkeypatch.setattr(dz, "_dialog", dialog)
    return gesehen


def test_zusammensetzen_neue_pdf_papierkorb_und_strg_z(main_window, scan, zwei, monkeypatch, qtbot):  # noqa: F811
    vorder, rueck = zwei
    gesehen = _fenster_bestaetigen(monkeypatch, qtbot)
    gestellt = _fragen(monkeypatch, (True, False))

    main_window.on_pdf_duplex()

    neu = scan / "Scan 0001_beidseitig.pdf"
    assert gesehen == [(vorder, rueck, True, neu.name)]
    assert _texte(neu) == [f"Seite {i}" for i in range(1, 7)]
    assert len(gestellt) == 1 and neu.name in gestellt[0] and vorder.name in gestellt[0]
    assert not vorder.exists() and not rueck.exists()
    assert main_window._undo_stack[-1]["type"] == "wegraeumen"
    assert "Papierkorb" in main_window.statusbar.currentMessage()
    assert {w.pdf_path.name for w in main_window.pdf_widgets} == {neu.name}

    main_window.undo_last_action()
    assert vorder.exists() and rueck.exists() and neu.exists()
    assert _texte(vorder) == ["Seite 1", "Seite 3", "Seite 5"]


def test_einzel_pdfs_bleiben_auf_wunsch_und_neues_pdf_wird_vorgezogen(main_window, scan, zwei, monkeypatch, qtbot):  # noqa: F811
    vorder, rueck = zwei
    _fenster_bestaetigen(monkeypatch, qtbot, lambda d: d.name.setText("Vertrag"))
    _fragen(monkeypatch, (False, False))
    vorgezogen = []
    monkeypatch.setattr(main_window.pdf_cache, "vorziehen",
                        lambda pfad, mit_ki, analysiert=None: vorgezogen.append(pfad))

    main_window.on_pdf_duplex()

    assert vorder.exists() and rueck.exists()
    assert _texte(scan / "Vertrag.pdf") == [f"Seite {i}" for i in range(1, 7)]
    assert vorgezogen == [scan / "Vertrag.pdf"]
    assert "Vertrag.pdf" in main_window.statusbar.currentMessage()


def test_abbruch_aendert_nichts(main_window, scan, zwei, monkeypatch):  # noqa: F811
    monkeypatch.setattr(dz, "_dialog", lambda main, pdfs: None)
    monkeypatch.setattr(ow, "_frage", lambda *x: pytest.fail("Frage trotz Abbruch"))
    main_window.on_pdf_duplex()
    assert sorted(p.name for p in scan.iterdir()) == ["Scan 0001.pdf", "Scan 0002.pdf"]


def test_mehr_rueckseiten_meldung_und_nichts_geaendert(main_window, scan, zwei, monkeypatch):  # noqa: F811
    """Auch wenn das Fenster es nicht verhindert hätte: Der Kern schreibt dann nichts."""
    _vorder, rueck = zwei
    kurz = _pdf(scan / "kurz.pdf", ["x"])
    main_window.selected_pdfs = [kurz, rueck]
    monkeypatch.setattr(dz, "_dialog", lambda main, pdfs: (kurz, rueck, True, "neu.pdf"))
    monkeypatch.setattr(ow, "_frage", lambda *x: pytest.fail("Frage trotz Fehler"))
    gezeigt = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda p, t, text, *x, **k: gezeigt.append(text)))

    main_window.on_pdf_duplex()

    assert len(gezeigt) == 1 and "mehr Seiten" in gezeigt[0]
    assert not (scan / "neu.pdf").exists() and kurz.exists() and rueck.exists()


def test_nicht_genau_zwei_pdfs_nur_hinweis(main_window, scan, zwei, monkeypatch):  # noqa: F811
    vorder, _rueck = zwei
    main_window.selected_pdfs = [vorder]
    monkeypatch.setattr(dz, "_dialog", lambda *x: pytest.fail("Fenster trotz falscher Auswahl"))
    gezeigt = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda p, t, text, *x, **k: gezeigt.append(text)))
    main_window.on_pdf_duplex()
    assert len(gezeigt) == 1 and "2 PDFs" in gezeigt[0]


def test_verschluesselte_pdf_wird_abgelehnt(main_window, scan, zwei, monkeypatch):  # noqa: F811
    import pikepdf

    _vorder, rueck = zwei
    with pikepdf.open(str(rueck), allow_overwriting_input=True) as pdf:
        pdf.save(str(rueck), encryption=pikepdf.Encryption(owner="besitzer", user=""))
    monkeypatch.setattr(dz, "_dialog", lambda *x: pytest.fail("Fenster trotz verschlüsselter PDF"))
    gezeigt = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda p, t, text, *x, **k: gezeigt.append(text)))
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda p, t, text, *x, **k: gezeigt.append(text)))
    main_window.on_pdf_duplex()
    assert len(gezeigt) == 1 and "Scan 0002.pdf" in gezeigt[0]
    assert sorted(p.name for p in scan.iterdir()) == ["Scan 0001.pdf", "Scan 0002.pdf"]
