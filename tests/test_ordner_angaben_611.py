"""Angaben aus Ordnernamen uebernehmen (Issue #611): Steuerjahr und Kategorie bzw. Korrespondent aus
"Steuer 2025/Handwerker_Meyer/scan001.pdf" - Uebersicht, nur leere Felder, E-Rechnungen nur im
Suchindex, Fehler mittendrin, Abbrechen und ein Strg+Z fuer alles.

Alle Dokumente, Namen und Werte sind erfunden.
"""
from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt

from src.core import feld_fuer_alle as felder
from src.core import ordner_angaben as kern
from src.core.pdf_metadata import PDFMetadata, read_metadata, write_metadata
from src.search.meldungen import meldungen
from tests import helfer_suche as h
from tests.helfer_erechnung import zugferd_pdf
from tests.test_notiz_298_gui import hauptfenster  # noqa: F401 - Fixture

JAHR, KAT, KORR = felder.STEUERJAHR, felder.KATEGORIE, felder.KORRESPONDENT


def _pdf(pfad: Path, **meta) -> Path:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    h.pdf_mit_text(pfad, ["Rechnung " + pfad.stem])
    if meta:
        assert write_metadata(pfad, PDFMetadata(**meta))
    return pfad


def _angaben(pfad: Path) -> tuple:
    m = read_metadata(pfad)
    return m.steuerjahr, m.subject, m.korrespondent


def _summe(pfad: Path) -> str:
    return hashlib.sha256(pfad.read_bytes()).hexdigest()


BEKANNT = kern.bekannte_korrespondenten(
    [{"name": "Tischlerei Müller", "aliases": ["Mueller Holzbau"]}], ["Meyer", "Bank", "XY", "Max Mustermann"],
    ["Max Mustermann"])


# --------------------------------------------------------------------------- Erkennen

@pytest.mark.parametrize("name, erwartet", [
    ("Meyer", "Meyer"),
    ("Handwerker_Meyer", "Meyer"),
    ("handwerker-MEYER GmbH", "Meyer"),
    ("Tischlerei Mueller", "Tischlerei Müller"),
    ("Belege Mueller Holzbau", "Tischlerei Müller"),  # Alias der Verwaltung
    ("Meyerhof", None),  # nur ganze Woerter
    ("XY", "XY"), ("Belege XY", None),  # Kuerzel nur, wenn der Ordner genau so heisst
    ("Bank", None),  # Standardkategorie
    ("Max Mustermann", None),  # der Nutzer selbst
    ("Versicherungen", None),
])
def test_korrespondent_im_ordnernamen(name, erwartet):
    assert kern.korrespondent_im_namen(name, BEKANNT) == erwartet


@pytest.mark.parametrize("unter, jahr, art, name", [
    ("Steuer 2025/Handwerker_Meyer", "2025", KORR, "Meyer"),
    ("Steuer 2025/Handwerker_Schulz", "2025", KAT, "Handwerker_Schulz"),
    ("Steuer 2025", "2025", KAT, "Steuer"),
    ("2025", "2025", KAT, ""),
    ("Steuerjahr 2025", "2025", KAT, ""),
    ("Strom/2024", "2024", KAT, "Strom"),  # Thema oben, Jahr unten
    ("Versicherungen", "", KAT, "Versicherungen"),
    ("Nebenkosten 2023-2024", "", KAT, "Nebenkosten 2023-2024"),  # zwei Jahre: nicht raten
    ("Öl & Gas 2025", "2025", KAT, "Öl & Gas"),
    ("Zukunft 2099", "", KAT, "Zukunft"),  # kein plausibles Jahr
])
def test_vorschlag_je_ordner(unter, jahr, art, name):
    wurzel = Path(os.path.abspath(os.sep)) / "Ablage"
    zeile = kern.zeile_fuer(wurzel / unter, wurzel, [], BEKANNT)
    assert (zeile.jahr, zeile.art, zeile.namen[art]) == (jahr, art, name)


def test_gewaehlter_unterordner_kennt_das_jahr_darueber():
    ordner = Path(os.path.abspath(os.sep)) / "Steuer 2025" / "Handwerker_Meyer"
    zeile = kern.zeile_fuer(ordner, ordner, [], BEKANNT)
    assert (zeile.jahr, zeile.namen[zeile.art], zeile.anzeige) == ("2025", "Meyer", "Handwerker_Meyer")
    assert zeile.namen[KAT] == "Handwerker_Meyer"  # zum Umstellen


def test_erkennen_nur_der_gewaehlte_ordner_nur_pdfs(tmp_path):
    wurzel = tmp_path / "Steuer 2025"
    _pdf(wurzel / "Handwerker_Meyer" / "scan001.pdf")
    _pdf(wurzel / "Handwerker_Meyer" / "scan002.PDF")
    (wurzel / "Handwerker_Meyer" / "brief.docx").write_bytes(b"x")
    (wurzel / "Nur Word").mkdir()
    (wurzel / "Nur Word" / "brief.docx").write_bytes(b"x")
    _pdf(wurzel / ".versteckt" / "a.pdf")
    _pdf(tmp_path / "Steuer 2024" / "b.pdf")  # Nachbarordner
    zeilen = kern.erkennen(wurzel, BEKANNT)
    assert [(z.anzeige, [p.name for p in z.pdfs]) for z in zeilen] == [
        (os.path.join("Steuer 2025", "Handwerker_Meyer"), ["scan001.pdf", "scan002.PDF"])]
    assert kern.erkennen(wurzel, BEKANNT, lambda: True) is None
    assert kern.erkennen(wurzel / "Nur Word", BEKANNT) == []


# --------------------------------------------------------------------------- Schreiben

def test_fuellt_nur_leere_felder_und_nimmt_nur_diese_zurueck(tmp_path):
    leer = _pdf(tmp_path / "Ölofen Übung.pdf")
    teils = _pdf(tmp_path / "b.pdf", steuerjahr="2023", notiz="bleibt")
    voll = _pdf(tmp_path / "c.pdf", steuerjahr="2023", subject="Vertrag")
    stand = _summe(voll)
    werte = {JAHR: "2025", KAT: "Haus, Garten & Co"}
    erg = felder.leere_fuellen(leer, werte)
    assert (erg.status, erg.index_felder) == ("gesetzt", {"steuerjahr": "2025", "kategorie": "Haus, Garten & Co"})
    assert felder.leere_fuellen(teils, werte).index_felder == {"kategorie": "Haus, Garten & Co"}
    assert felder.leere_fuellen(voll, werte).status == "unveraendert" and _summe(voll) == stand
    assert _angaben(leer) == ("2025", "Haus, Garten & Co", None)
    assert _angaben(teils) == ("2023", "Haus, Garten & Co", None)

    zurueck = felder.gefuellte_leeren(leer, werte)
    assert (zurueck.status, set(zurueck.index_felder["_leeren"])) == ("gesetzt", {"steuerjahr", "kategorie"})
    assert _angaben(leer) == (None, None, None)
    felder.gefuellte_leeren(teils, {KAT: "Haus, Garten & Co"})
    assert _angaben(teils) == ("2023", None, None) and read_metadata(teils).notiz == "bleibt"


def test_korrespondent_setzen_und_zurueck(tmp_path):
    pdf = _pdf(tmp_path / "a.pdf", subject="Rechnung")
    assert felder.leere_fuellen(pdf, {KORR: "Müller & Söhne"}).index_felder == {"korrespondent": "Müller & Söhne"}
    assert _angaben(pdf) == (None, "Rechnung", "Müller & Söhne")
    assert felder.gefuellte_leeren(pdf, {KORR: "Müller & Söhne"}).status == "gesetzt"
    assert _angaben(pdf) == (None, "Rechnung", None)


def test_angabe_nur_im_suchindex_gilt_als_vorhanden(tmp_path, monkeypatch):
    """Nach „Nur verschieben“ stehen Steuerjahr und Kategorie nur im Index, nicht in der PDF."""
    from src.core import erechnung

    pdf = _pdf(tmp_path / "a.pdf")
    monkeypatch.setattr(erechnung, "_index_eintrag",
                        lambda p: {"metadaten_quelle": "pdfsm", "kategorie": "Vertrag", "steuerjahr": None})
    assert felder.leere_fuellen(pdf, {JAHR: "2025", KAT: "Handwerker"}).index_felder == {"steuerjahr": "2025"}
    assert _angaben(pdf) == ("2025", None, None)


def test_spaeter_geaenderter_wert_bleibt_bei_strg_z(tmp_path):
    pdf = _pdf(tmp_path / "a.pdf")
    felder.leere_fuellen(pdf, {JAHR: "2025", KAT: "Handwerker"})
    assert write_metadata(pdf, PDFMetadata(subject="Vertrag"))  # der Nutzer korrigiert
    assert felder.gefuellte_leeren(pdf, {JAHR: "2025", KAT: "Handwerker"}).index_felder == {"_leeren": ("steuerjahr",)}
    assert _angaben(pdf) == (None, "Vertrag", None)


def test_abbrechen_mittendrin_nennt_den_rest(tmp_path):
    pdfs = [_pdf(tmp_path / f"{i}.pdf") for i in range(4)]
    antworten = iter([False, False, True])
    bilanz = kern.uebernehmen([(p, {JAHR: "2025"}) for p in pdfs], lambda *a: True, abbruch=lambda: next(antworten))
    assert [p for p, _ in bilanz.geaendert] == pdfs[:2] and [p for p, _ in bilanz.offen] == pdfs[2:]
    assert [_angaben(p)[0] for p in pdfs] == ["2025", "2025", None, None]


def test_wartet_auf_den_suchindex_und_laesst_sich_dabei_abbrechen(tmp_path):
    pdf = _pdf(tmp_path / "a.pdf")
    stand = iter([False, False, True])
    assert len(kern.uebernehmen([(pdf, {JAHR: "2025"})], lambda *a: True, warten=lambda s: next(stand)).geaendert) == 1
    bilanz = kern.uebernehmen([(pdf, {KAT: "X"})], lambda *a: True, abbruch=lambda: True, warten=lambda s: False)
    assert bilanz.offen and not bilanz.geaendert


def test_erechnung_ohne_index_ist_ein_fehler(tmp_path):
    """Der Suchindex ist bei E-Rechnungen der einzige Ort: Scheitert er, darf nichts als erledigt gelten."""
    rechnung = zugferd_pdf(tmp_path / "r.pdf")
    bilanz = kern.uebernehmen([(rechnung, {JAHR: "2025"})], lambda *a: False)
    assert not bilanz.geaendert and [p for p, _ in bilanz.fehler] == [rechnung]


# --------------------------------------------------------------------------- Uebersicht

def _zeilen(tmp_path) -> list[kern.Zeile]:
    w = tmp_path / "Ablage"
    return [
        kern.Zeile(w / "a", "Ablage/a", [w / "a" / "1.pdf", w / "a" / "2.pdf"], "2025", KORR,
                   {KORR: "Meyer", KAT: "Handwerker_Meyer"}),
        kern.Zeile(w / "b", "Ablage/b", [w / "b" / "3.pdf"], "2024", KAT, {KORR: "Strom", KAT: "Strom"}),
        kern.Zeile(w / "c", "Ablage/c", [w / "c" / "4.pdf"], "", KAT, {KORR: "", KAT: ""}),
    ]


@pytest.fixture
def dialog(qtbot, tmp_path):
    from src.gui.ordner_angaben import OrdnerAngabenDialog

    dlg = OrdnerAngabenDialog(None, _zeilen(tmp_path))
    qtbot.addWidget(dlg)
    return dlg


def test_dialog_zeigt_vorschlaege_und_zaehlt_die_pdfs(dialog):
    t = dialog.tabelle
    assert [t.item(0, s).text() for s in (0, 1, 2, 4)] == ["Ablage/a", "2", "2025", "Meyer"]
    assert dialog.art(0) == KORR and dialog.art(1) == KAT
    assert t.item(2, 0).checkState() == Qt.CheckState.Unchecked  # nichts erkannt
    assert dialog.ja_knopf.text() == "Übernehmen (3 PDFs)" and dialog.ja_knopf.isEnabled()
    assert dialog.alle_check.checkState() == Qt.CheckState.PartiallyChecked
    assert [(p.name, w) for p, w in dialog.auftraege()] == [
        ("1.pdf", {JAHR: "2025", KORR: "Meyer"}), ("2.pdf", {JAHR: "2025", KORR: "Meyer"}),
        ("3.pdf", {JAHR: "2024", KAT: "Strom"})]


def test_dialog_abwaehlen_aendern_umstellen(dialog):
    t = dialog.tabelle
    t.item(0, 0).setCheckState(Qt.CheckState.Unchecked)
    assert dialog.ja_knopf.text() == "Übernehmen (1 PDF)"
    assert [p.name for p, _ in dialog.auftraege()] == ["3.pdf"]
    # Umstellen setzt den anderen Vorschlag ein, die Zeile bleibt abgewaehlt
    dialog._combos[0].setCurrentIndex(0)
    assert t.item(0, 4).text() == "Handwerker_Meyer" and t.item(0, 0).checkState() == Qt.CheckState.Unchecked
    # ein selbst geschriebener Name bleibt beim Umstellen stehen
    t.item(1, 4).setText("Stadtwerke")
    dialog._combos[1].setCurrentIndex(1)
    assert dialog.auftraege()[0][1] == {JAHR: "2024", KORR: "Stadtwerke"}
    # wer in eine leere Zeile etwas eintraegt, will sie uebernehmen
    t.item(2, 2).setText("2023")
    assert dialog.auftraege()[-1][1] == {JAHR: "2023"}


def test_dialog_ungueltiges_jahr_sperrt_den_knopf(dialog):
    dialog.tabelle.item(0, 2).setText("25")
    assert not dialog.ja_knopf.isEnabled() and "vier Ziffern" in dialog.hinweis.text()
    dialog.tabelle.item(0, 2).setText("")  # leer ist erlaubt: nur der Korrespondent
    assert dialog.ja_knopf.isEnabled() and dialog.auftraege()[0][1] == {KORR: "Meyer"}


def test_dialog_alle_auswaehlen(dialog):
    dialog.alle_check.click()
    assert dialog.alle_check.checkState() == Qt.CheckState.Checked
    dialog.alle_check.click()
    assert dialog.auftraege() == [] and not dialog.ja_knopf.isEnabled()


def test_dialog_hinweis_ab_einigen_tausend(qtbot, tmp_path):
    from src.gui.ordner_angaben import OrdnerAngabenDialog

    zeilen = _zeilen(tmp_path)
    zeilen[0].pdfs = [tmp_path / f"{i}.pdf" for i in range(kern.HINWEIS_AB)]
    dlg = OrdnerAngabenDialog(None, zeilen)
    qtbot.addWidget(dlg)
    assert str(kern.HINWEIS_AB + 1) in dlg.hinweis.text()
    dlg.tabelle.item(0, 0).setCheckState(Qt.CheckState.Unchecked)
    assert not dlg.hinweis.text()


# --------------------------------------------------------------------------- Menue und Hauptfenster

def _menuetexte(menue) -> list[str]:
    return [a.text() for a in menue.actions()]


def test_menueeintrag_im_baum_und_an_der_ordnerzeile(qtbot, hauptfenster, tmp_path, monkeypatch):
    from src.gui import ordner_angaben as gui
    from src.gui.folder_tile import FolderTileWidget

    ordner = tmp_path / "Ablage"
    gestartet = []
    monkeypatch.setattr(gui, "starten", lambda main, o: gestartet.append(o))
    eintrag = "🏷️ Angaben aus Ordnernamen übernehmen…"
    zeile = FolderTileWidget(ordner)
    qtbot.addWidget(zeile)
    hauptfenster.verbinde_ordnerzeile(zeile)
    for menue in (zeile._build_context_menu(), hauptfenster.folder_tree._build_context_menu(ordner)):
        next(a for a in menue.actions() if a.text() == eintrag).trigger()
    assert gestartet == [ordner, ordner]
    hoch = FolderTileWidget(ordner, is_parent=True)
    qtbot.addWidget(hoch)
    assert eintrag not in _menuetexte(hoch._build_context_menu())


@pytest.fixture
def ablage(tmp_path):
    wurzel = tmp_path / "Sammlung" / "Steuer 2025"
    meyer, strom = wurzel / "Handwerker_Meyer", wurzel / "Strom Übersicht"
    return {
        "wurzel": wurzel,
        "a": _pdf(meyer / "scan001.pdf"),
        "b": _pdf(meyer / "scan002.pdf", steuerjahr="2023", korrespondent="Schulz"),
        "c": _pdf(strom / "scan001.pdf"),
        "rechnung": zugferd_pdf(strom / "rechnung.pdf"),
    }


def _laufen(qtbot, win, aktion) -> None:
    aktion()
    qtbot.waitUntil(lambda: not win._ordner_laeuft, timeout=20000)
    assert meldungen.warten(10.0)


def _index(win, pfad) -> dict:
    return win.db.suchindex.dokument_nach_pfad(str(pfad)) or {}


def test_hauptfenster_uebernimmt_und_ein_strg_z_nimmt_alles_zurueck(
        qtbot, hauptfenster, ablage, monkeypatch):
    from src.gui import ordner_angaben as gui

    win = hauptfenster
    win.db.add_or_update_korrespondent("Meyer")
    # die E-Rechnung hat schon eine Kategorie - nur im Suchindex
    assert win.db.set_document_metadata(str(ablage["rechnung"]), {"kategorie": "Vertrag"})
    summe = _summe(ablage["rechnung"])
    gesehen = []

    def fragen(parent, zeilen):
        gesehen.extend((z.ordner.name, z.jahr, z.art, z.namen[z.art], len(z.pdfs)) for z in zeilen)
        return [(p, {JAHR: z.jahr, z.art: z.namen[z.art]}) for z in zeilen for p in z.pdfs]

    monkeypatch.setattr(gui, "fragen", fragen)
    _laufen(qtbot, win, lambda: gui.starten(win, ablage["wurzel"]))
    qtbot.waitUntil(lambda: bool(win._undo_stack), timeout=20000)
    assert meldungen.warten(10.0)
    assert gesehen == [("Handwerker_Meyer", "2025", KORR, "Meyer", 2), ("Strom Übersicht", "2025", KAT, "Strom Übersicht", 2)]
    assert _angaben(ablage["a"]) == ("2025", None, "Meyer")
    assert _angaben(ablage["b"]) == ("2023", None, "Schulz")  # nichts ueberschrieben
    assert _angaben(ablage["c"]) == ("2025", "Strom Übersicht", None)
    assert _index(win, ablage["a"])["korrespondent"] == "Meyer"
    r = _index(win, ablage["rechnung"])
    assert (r["steuerjahr"], r["kategorie"]) == ("2025", "Vertrag") and _summe(ablage["rechnung"]) == summe
    assert len(win._undo_stack) == 1 and len(win._undo_stack[0]["aenderungen"]) == 3
    assert "1 hatten schon Angaben" in win.statusbar.currentMessage()

    _laufen(qtbot, win, win.undo_last_action)
    assert not win._undo_stack
    assert _angaben(ablage["a"]) == _angaben(ablage["c"]) == (None, None, None)
    assert _angaben(ablage["b"]) == ("2023", None, "Schulz")
    assert _index(win, ablage["a"])["korrespondent"] is None and _index(win, ablage["c"])["steuerjahr"] is None
    r = _index(win, ablage["rechnung"])
    assert (r["steuerjahr"], r["kategorie"]) == (None, "Vertrag") and _summe(ablage["rechnung"]) == summe


def test_schreibgeschuetzte_und_kaputte_datei_mittendrin(qtbot, hauptfenster, tmp_path, monkeypatch):
    from src.gui import ordner_angaben as gui

    if hasattr(os, "geteuid") and os.geteuid() == 0:
        pytest.skip("root darf schreibgeschützte Dateien schreiben")
    win = hauptfenster
    wurzel = tmp_path / "Sammlung" / "Strom"
    pdfs = [_pdf(wurzel / f"scan{i:03}.pdf") for i in range(12)]
    fest, kaputt = pdfs[4], pdfs[7]
    os.chmod(fest, stat.S_IREAD)
    kaputt.write_bytes(b"%PDF-1.4 kaputt")
    summe = _summe(fest)
    gewarnt = []
    monkeypatch.setattr(gui.QMessageBox, "warning", lambda parent, titel, text: gewarnt.append(text))
    monkeypatch.setattr(gui, "fragen", lambda parent, zeilen: [(p, {JAHR: "2025", KAT: "Strom"}) for p in zeilen[0].pdfs])
    try:
        _laufen(qtbot, win, lambda: gui.starten(win, wurzel))
        qtbot.waitUntil(lambda: bool(gewarnt), timeout=20000)
        assert "Bei 2 Dateien" in gewarnt[0]
        assert os.path.join("Strom", fest.name) in gewarnt[0] and kaputt.name in gewarnt[0]
        assert _summe(fest) == summe
        gut = [p for p in pdfs if p not in (fest, kaputt)]
        assert all(_angaben(p) == ("2025", "Strom", None) for p in gut)

        # Strg+Z: eine inzwischen gesperrte Datei bleibt fuer ein zweites Strg+Z stehen
        os.chmod(gut[3], stat.S_IREAD)
        _laufen(qtbot, win, win.undo_last_action)
        assert len(gewarnt) == 2 and gut[3].name in gewarnt[1]
        assert [p for p, _ in win._undo_stack[-1]["aenderungen"]] == [gut[3]]
        os.chmod(gut[3], stat.S_IREAD | stat.S_IWRITE)
        _laufen(qtbot, win, win.undo_last_action)
        assert all(_angaben(p) == (None, None, None) for p in gut) and not win._undo_stack
    finally:
        for p in pdfs:
            os.chmod(p, stat.S_IREAD | stat.S_IWRITE)


def test_abbrechen_der_uebersicht_und_ordner_ohne_pdf(qtbot, hauptfenster, ablage, tmp_path, monkeypatch):
    from src.gui import ordner_angaben as gui

    win = hauptfenster
    summen = {k: _summe(p) for k, p in ablage.items() if k != "wurzel"}
    gefragt = []
    monkeypatch.setattr(gui, "fragen", lambda parent, zeilen: gefragt.append(len(zeilen)))
    _laufen(qtbot, win, lambda: gui.starten(win, ablage["wurzel"]))
    assert gefragt == [2] and not win._undo_stack
    assert summen == {k: _summe(p) for k, p in ablage.items() if k != "wurzel"}
    leer = tmp_path / "leer"
    leer.mkdir()
    _laufen(qtbot, win, lambda: gui.starten(win, leer))
    assert gefragt == [2] and "keine PDF" in win.statusbar.currentMessage()


def test_detailpanel_und_fenster_bleiben_bedienbar(qtbot, hauptfenster, tmp_path, monkeypatch):
    """Geschrieben wird nicht im Thread der Oberflaeche; das Detail-Panel zeigt danach die Angabe."""
    import threading

    from src.gui import ordner_angaben as gui

    win = hauptfenster
    pdf = _pdf(tmp_path / "Sammlung" / "Strom" / "a.pdf")
    threads = []
    echt = felder.leere_fuellen
    monkeypatch.setattr(felder, "leere_fuellen",
                        lambda *a: threads.append(threading.current_thread() is threading.main_thread()) or echt(*a))
    monkeypatch.setattr(win.detail_panel, "_current_pdf", pdf)
    monkeypatch.setattr(gui, "fragen", lambda parent, zeilen: [(pdf, {KAT: "Strom"})])
    _laufen(qtbot, win, lambda: gui.starten(win, pdf.parent))
    qtbot.waitUntil(lambda: bool(win._undo_stack), timeout=20000)
    assert threads == [False]
    assert read_metadata(pdf).subject == "Strom" and win.detail_panel._metadata.get("subject") == "Strom"
    _laufen(qtbot, win, win.undo_last_action)
    assert read_metadata(pdf).subject is None and not win.detail_panel._metadata.get("subject")


def test_abbrechen_knopf_waehrend_des_schreibens(qtbot, hauptfenster, tmp_path, monkeypatch):
    """„Abbrechen“ im Fortschritt: Was schon notiert ist, meldet die Statuszeile, und Strg+Z nimmt genau das zurueck."""
    import time

    from PyQt6.QtWidgets import QProgressDialog, QPushButton

    from src.gui import ordner_angaben as gui

    win = hauptfenster
    wurzel = tmp_path / "Sammlung" / "Strom"
    pdfs = [_pdf(wurzel / f"{i:02}.pdf") for i in range(40)]
    geschrieben = []
    echt = felder.leere_fuellen

    def langsam(pfad, werte):
        if len(geschrieben) >= 3:
            time.sleep(0.25)
        geschrieben.append(pfad)
        return echt(pfad, werte)

    monkeypatch.setattr(felder, "leere_fuellen", langsam)
    monkeypatch.setattr(gui, "fragen", lambda parent, zeilen: [(p, {KAT: "Strom"}) for p in zeilen[0].pdfs])
    gui.starten(win, wurzel)
    qtbot.waitUntil(lambda: len(geschrieben) >= 3, timeout=20000)
    dlg = next(d for d in win.findChildren(QProgressDialog) if d.labelText().startswith("Angaben werden"))
    dlg.findChild(QPushButton).click()
    qtbot.waitUntil(lambda: not win._ordner_laeuft and bool(win._undo_stack), timeout=20000)
    fertig = [p for p, _ in win._undo_stack[-1]["aenderungen"]]
    assert 0 < len(fertig) < len(pdfs) and fertig == geschrieben
    assert f"Abgebrochen: {len(pdfs) - len(fertig)} Dateien" in win.statusbar.currentMessage()
    assert [p for p in pdfs if read_metadata(p).subject] == fertig
    _laufen(qtbot, win, win.undo_last_action)
    assert not any(read_metadata(p).subject for p in pdfs)
