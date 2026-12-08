"""Tests zu Issue #566: fast gleiche PDFs (zweiter Scan) aus dem Text des Suchindex.

Kern (``src.core.fast_gleiche``), Abfrage im Suchindex (``src.search.db``) und der Abschnitt
„Wahrscheinlich doppelt (zweiter Scan)“ im Fenster der Doppelten. GUI-Fixtures wie in
tests/test_doppelte_ablage_469_gui.py (patch_singletons, Papierkorb unter tmp_path).
Alle Texte und Namen sind erfunden.
"""
from __future__ import annotations

import os
import random
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt

from src.core import fast_gleiche
from src.core.duplikate import pruefsumme, stand_text
from src.gui import doppelte_aufraeumen
from src.gui.doppelte_aufraeumen import DoppelteImIndexDialog
from src.search import db
from tests.test_auto_next_after_move_gui import (  # noqa: F401 - Fixtures
    fresh_singletons,
    main_window,
)
from tests.test_doppelte_245_gui import fenster  # noqa: F401 - Fixture

_WOERTER = ("Rechnung Betrag Zahlung Konto Vertrag Frist Anlage Bescheid Datum Kunde Leistung Monat "
            "Abrechnung Versicherung Beitrag Nummer Hinweis Antrag Schreiben Steuer Jahr Nebenkosten").split()


def _brief(saat: int, woerter: int = 220) -> str:
    zufall = random.Random(saat)
    return "Sehr geehrter Herr Max Mustermann, " + " ".join(zufall.choice(_WOERTER) for _ in range(woerter))


def _zweiter_scan(text: str, fehler: int = 4) -> str:
    """Derselbe Text mit ein paar Lesefehlern der Texterkennung."""
    woerter = text.split()
    for i in range(5, 5 + fehler * 40, 40):
        woerter[i] = woerter[i].replace("e", "c")
    return " ".join(woerter)


BRIEF = _brief(1)
SCAN2 = _zweiter_scan(BRIEF)
ANDERER = _brief(2)


# ---------------------------------------------------------------------------- Kern


def test_zweiter_scan_ist_fast_gleich_anderer_brief_nicht():
    a, b, c = (fast_gleiche.wortpaare(t) for t in (BRIEF, SCAN2, ANDERER))
    assert BRIEF != SCAN2
    assert fast_gleiche.aehnlichkeit(a, b) >= fast_gleiche.SCHWELLE
    assert fast_gleiche.aehnlichkeit(a, c) < 0.5


def test_paare_findet_genau_die_aehnlichen():
    texte = {1: BRIEF, 2: ANDERER, 3: SCAN2, 4: _brief(3), 5: ""}
    gefunden = fast_gleiche.paare(texte)
    assert [(min(a, b), max(a, b)) for a, b, _ in gefunden] == [(1, 3)]
    # Praefix-Filter gegen den Vergleich aller Paare: dieselben Paare
    viele = {i: _brief(100 + i) for i in range(40)}
    viele.update({100 + i: _zweiter_scan(viele[i], fehler=i % 4) for i in range(0, 40, 3)})
    schnell = {frozenset((a, b)) for a, b, _ in fast_gleiche.paare(viele)}
    mengen = {k: fast_gleiche.wortpaare(t) for k, t in viele.items()}
    alle = {frozenset((a, b)) for a in viele for b in viele
            if a < b and fast_gleiche.aehnlichkeit(mengen[a], mengen[b]) >= fast_gleiche.SCHWELLE}
    assert schnell == alle and len(alle) == 14


def _datei(pfad: Path, inhalt: bytes, mtime: float) -> Path:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_bytes(inhalt)
    os.utime(pfad, (mtime, mtime))
    return pfad


class _Index:
    """Stellvertreter fuer ``fenster.db.suchindex``: Zeilen und Text wie nach einem Indexlauf."""

    def __init__(self, dateien: dict[Path, tuple[str, int]], exakt=()):
        self.kandidaten, self.texte = [], {}
        for nr, (p, (text, seiten)) in enumerate(dateien.items(), 1):
            st = os.stat(p)
            self.kandidaten.append({"id": nr, "pfad": str(p), "seiten": seiten, "pruefsumme": pruefsumme(p),
                                    "pruefsumme_stand": stand_text(st.st_size, st.st_mtime_ns)})
            self.texte[nr] = text
        self.exakt = list(exakt)

    def doppelte_kandidaten(self):
        return list(self.exakt)

    def fast_gleiche_kandidaten(self):
        return list(self.kandidaten)

    def seitentexte(self, ids):
        return {i: self.texte[i] for i in ids}

    def vorhanden(self):
        return True


@pytest.fixture
def scans(tmp_path):
    d = {
        "erst": _datei(tmp_path / "Haus Müller" / "Brief.pdf", b"%PDF-1.4 erster Scan", 1_700_000_000),
        "zweit": _datei(tmp_path / "Eingang" / "Scan 0002.pdf", b"%PDF-1.4 zweiter Scan", 1_800_000_000),
        "kopie": _datei(tmp_path / "Archiv" / "Brief Kopie.pdf", b"%PDF-1.4 erster Scan", 1_750_000_000),
        "anders": _datei(tmp_path / "Eingang" / "Scan 0003.pdf", b"%PDF-1.4 anderer Brief", 1_800_000_100),
        "mehrseitig": _datei(tmp_path / "Eingang" / "Scan 0004.pdf", b"%PDF-1.4 drei Seiten", 1_800_000_200),
    }
    texte = {d["erst"]: (BRIEF, 1), d["zweit"]: (SCAN2, 1), d["kopie"]: (BRIEF, 1),
             d["anders"]: (ANDERER, 1), d["mehrseitig"]: (SCAN2, 3)}
    return d, _Index(texte)


def test_fast_gleiche_im_index_gruppen(scans):
    d, index = scans
    gruppen = fast_gleiche.fast_gleiche_im_index(index.fast_gleiche_kandidaten(), index.seitentexte)
    # Byte-gleiche Kopie zeigt schon die Liste der Doppelten; andere Seitenzahl wird nicht verglichen
    assert len(gruppen) == 1
    prozent, pfade = gruppen[0]
    assert pfade == [d["erst"], d["zweit"]]  # die aeltere zuerst
    assert 90 <= prozent < 100


def test_geaenderte_oder_fehlende_datei_faellt_heraus(scans):
    d, index = scans
    d["zweit"].write_bytes(b"%PDF-1.4 seit dem Indexlauf neu gespeichert")
    assert fast_gleiche.fast_gleiche_im_index(index.fast_gleiche_kandidaten(), index.seitentexte) == []
    d["zweit"].unlink()
    assert fast_gleiche.fast_gleiche_im_index(index.fast_gleiche_kandidaten(), index.seitentexte) == []


# ---------------------------------------------------------------------------- Suchindex


def test_db_kandidaten_nur_pdfs_mit_genug_text(tmp_path):
    con = db.verbinde(tmp_path / "index.db")
    db.init(con)

    def dok(pfad, typ, fmt, seiten):
        return db.speichere(con, {"pfad": pfad, "datei": pfad, "name": Path(pfad).name, "ordner": "x",
                                  "typ": typ, "format": fmt, "groesse": 1, "mtime_ns": 1, "datum": 0,
                                  "seiten": len(seiten), "textstatus": "text"},
                            [(i, q, t) for i, (q, t) in enumerate(seiten, 1)])

    a = dok("C:/A/brief.pdf", "pdf", "pdf", [("text", BRIEF[:150]), ("ocr", BRIEF[150:])])
    dok("C:/A/kurz.pdf", "pdf", "pdf", [("text", "Nur ein Briefkopf")])
    dok("C:/A/wartet.pdf", "pdf", "pdf", [("ohne_text", BRIEF)])
    dok("C:/A/brief.docx", "office", "docx", [("text", BRIEF)])
    dok("C:/A/mail.eml", "mail", "eml", [("text", BRIEF)])
    con.commit()

    zeilen = db.fast_gleiche_kandidaten(con)
    assert [z["pfad"] for z in zeilen] == ["C:/A/brief.pdf"]
    assert zeilen[0]["seiten"] == 2 and set(zeilen[0]) >= {"id", "pruefsumme", "pruefsumme_stand"}
    assert db.seitentexte(con, [a]) == {a: BRIEF[:150] + "\n" + BRIEF[150:]}
    con.close()


# ---------------------------------------------------------------------------- Fenster


def _dialog(fenster, index, qtbot) -> DoppelteImIndexDialog:  # noqa: F811
    dlg = DoppelteImIndexDialog(fenster, index)
    qtbot.addWidget(dlg)
    qtbot.waitUntil(lambda: not dlg.sucht(), timeout=5000)
    return dlg


def _gui_scans(fenster):  # noqa: F811
    tmp = fenster.tmp
    d = {
        "erst": _datei(tmp / "Haus Müller" / "Brief.pdf", b"%PDF-1.4 erster Scan", 1_700_000_000),
        "zweit": _datei(tmp / "Eingang" / "Scan 0002.pdf", b"%PDF-1.4 zweiter Scan", 1_800_000_000),
        "x1": _datei(tmp / "Archiv" / "Vertrag.pdf", b"%PDF-1.4 Vertrag", 1_600_000_000),
        "x2": _datei(tmp / "Steuer 2026" / "Vertrag.pdf", b"%PDF-1.4 Vertrag", 1_650_000_000),
    }
    exakt = []
    for k in ("x1", "x2"):
        st = os.stat(d[k])
        exakt.append({"pfad": str(d[k]), "pruefsumme": pruefsumme(d[k]),
                      "pruefsumme_stand": stand_text(st.st_size, st.st_mtime_ns),
                      "original_groesse": None, "original_pruefsumme": None})
    return d, _Index({d["erst"]: (BRIEF, 1), d["zweit"]: (SCAN2, 1)}, exakt)


def test_abschnitt_zweiter_scan_im_fenster(fenster, qtbot):  # noqa: F811
    d, index = _gui_scans(fenster)
    dlg = _dialog(fenster, index, qtbot)

    oben = [dlg.liste.topLevelItem(i) for i in range(dlg.liste.topLevelItemCount())]
    assert [k.text(0) for k in oben][1] == "Wahrscheinlich doppelt (zweiter Scan)"
    assert oben[2].text(0).startswith("2 fast gleiche Dateien (") and "% gleicher Text)" in oben[2].text(0)
    gruppen = [[Path(z.data(0, doppelte_aufraeumen.PFAD_ROLLE)) for z in zeilen] for _, zeilen in dlg._zeilen()]
    assert gruppen == [[d["x1"], d["x2"]], [d["erst"], d["zweit"]]]  # Ueberschrift ist keine Gruppe
    assert dlg.status_label.text() == ("Eine Gruppe mit 2 gleichen Dateien gefunden. Wahrscheinlich doppelt: "
                                       "eine Gruppe fast gleicher PDFs (zweiter Scan).")

    # Der Knopf markiert nur bei den gleichen Dateien; fast gleiche markiert man selbst
    dlg.alle_ausser_aeltester_markieren()
    assert dlg.markierte() == [d["x2"]]


def test_fast_gleiche_in_den_papierkorb_und_zurueck(fenster, qtbot, monkeypatch):  # noqa: F811
    d, index = _gui_scans(fenster)
    index.exakt = []
    dlg = _dialog(fenster, index, qtbot)
    assert dlg.status_label.text() == ("Keine Dateien mit genau demselben Inhalt gefunden. Wahrscheinlich "
                                       "doppelt: eine Gruppe fast gleicher PDFs (zweiter Scan).")
    monkeypatch.setattr(dlg, "_rueckfrage", lambda pfade: True)
    _, zeilen = next(iter(dlg._zeilen()))
    zeilen[1].setCheckState(0, Qt.CheckState.Checked)
    assert dlg.papierkorb_knopf.isEnabled()
    dlg.papierkorb_knopf.click()

    assert not d["zweit"].exists() and d["erst"].exists()
    assert dlg.liste.topLevelItemCount() == 0  # Gruppe mit nur noch einer Datei verschwindet
    eintrag = fenster._undo_stack[-1]
    assert eintrag["type"] == "wegraeumen" and len(eintrag["eintraege"]) == 1
    dlg.close()
    fenster.undo_last_action()
    assert d["zweit"].exists()


def test_beide_fast_gleichen_markiert_loescht_nichts(fenster, qtbot, monkeypatch):  # noqa: F811
    from PyQt6.QtWidgets import QMessageBox

    d, index = _gui_scans(fenster)
    index.exakt = []
    dlg = _dialog(fenster, index, qtbot)
    warnungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warnungen.append(a[2]))
    monkeypatch.setattr(dlg, "_rueckfrage", lambda pfade: pytest.fail("keine Rueckfrage erwartet"))
    dlg._alle_setzen(lambda nr: Qt.CheckState.Checked)
    dlg.markierte_in_papierkorb()
    assert len(warnungen) == 1 and "mindestens eine Datei" in warnungen[0]
    assert d["erst"].exists() and d["zweit"].exists()
