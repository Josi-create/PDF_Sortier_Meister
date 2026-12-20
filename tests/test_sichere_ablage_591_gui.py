"""Issue #591: "Sichere Vorschläge ablegen (N)" - alle eindeutigen Ordnervorschlaege auf einmal ablegen.

Der Knopf zaehlt die Kacheln, deren bester Ordnervorschlag die Schwelle des Regenbogen-Rahmens
erreicht und eindeutig ist; vorher kommt eine Uebersicht mit abwaehlbaren Zeilen, danach holt
ein einziger Schritt "Rueckgaengig" alle zurueck. Was liegen bleibt, ist gelb umrandet.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.gui import stapel_rueckfrage
from src.gui.sichere_ablage import sicherer_vorschlag
from src.ml.classifier import Suggestion
from tests.test_auto_next_after_move_gui import (  # noqa: F401 - Fixtures
    fresh_singletons,
    main_window,
)
from tests.test_stapel_ablage_218_gui import stapel  # noqa: F401 - Fixture


def _v(ordner: Path, konfidenz: float, neu: str = "") -> Suggestion:
    return Suggestion(folder_path=ordner, folder_name=ordner.name, confidence=konfidenz,
                      reason="Test", relative_path=ordner.name, new_source=neu)


# --- Was gilt als sicher ---------------------------------------------------------------------

def test_sicher_nur_ueber_der_schwelle_und_eindeutig(tmp_path):
    a, b = tmp_path / "A", tmp_path / "B"
    a.mkdir()
    b.mkdir()
    assert sicherer_vorschlag([_v(a, 0.95), _v(b, 0.40)]).folder_path == a
    assert sicherer_vorschlag([_v(b, 0.40), _v(a, 0.95)]).folder_path == a  # Reihenfolge egal
    assert sicherer_vorschlag([_v(a, 0.80)]) is None  # unter der Schwelle
    assert sicherer_vorschlag([_v(a, 0.95), _v(b, 0.90)]) is None  # zweiter fast gleichauf
    assert sicherer_vorschlag([]) is None


def test_nicht_sicher_bei_neuem_oder_fehlendem_ordner(tmp_path):
    a = tmp_path / "A"
    a.mkdir()
    assert sicherer_vorschlag([_v(a, 0.95), _v(tmp_path / "A 2027", 0.6, neu="jahr")]) is None
    assert sicherer_vorschlag([_v(tmp_path / "gibt es nicht", 0.95)]) is None
    umlaut = tmp_path / "Ärzte und Übersicht"
    umlaut.mkdir()
    assert sicherer_vorschlag([_v(umlaut, 0.9)]).folder_path == umlaut


# --- Im Hauptfenster -------------------------------------------------------------------------

@pytest.fixture
def sicher(stapel, monkeypatch):
    """a und b haben einen sicheren Vorschlag nach "Ziel", c nur einen unsicheren."""
    win, ziel = stapel["win"], stapel["ziel"]
    konfidenz = {"a": 0.95, "b": 0.92, "c": 0.50}

    def vorschlaege(text, keywords, detected_date, root_folders, max_suggestions):
        stamm = text.rsplit(" ", 1)[-1]  # "Schreiben von X zur a" -> "a"
        return [_v(ziel, konfidenz[stamm])]

    monkeypatch.setattr(win.classifier, "suggest_with_subfolders", vorschlaege)
    monkeypatch.setattr(win, "_with_ki_folder", lambda pfad, s, d=None: list(s))
    return stapel


def test_knopf_zaehlt_die_sicheren_vorschlaege(sicher):
    win = sicher["win"]
    assert win._sicher_zaehlen() == 2
    assert win.sicher_action.text().endswith("(2)")
    assert win.sicher_action.isEnabled()


def test_alle_ablegen_und_ein_schritt_rueckgaengig(sicher, monkeypatch):
    win, ziel, a, b, c = sicher["win"], sicher["ziel"], sicher["a"], sicher["b"], sicher["c"]
    zeilen_gesehen = []
    monkeypatch.setattr(stapel_rueckfrage, "auswahl",
                        lambda parent, titel, text, zeilen, ja_text: zeilen_gesehen.extend(zeilen)
                        or list(range(len(zeilen))))
    stapel_vorher = len(win._undo_stack)

    win.sichere_vorschlaege_ablegen()

    # Uebersicht: Datei, neuer Name, Zielordner - nur a und b
    assert sorted(z[0] for z in zeilen_gesehen) == [a.name, b.name]
    assert all(z[1] and z[1] != z[0] for z in zeilen_gesehen)
    assert all(z[2] == win.folder_tree.get_relative_path(ziel) for z in zeilen_gesehen)
    assert not a.exists() and not b.exists() and c.exists()
    assert sorted(p.name for p in ziel.iterdir()) == sorted(z[1] for z in zeilen_gesehen)
    # c bleibt liegen und ist hervorgehoben
    (rest,) = win.pdf_widgets
    assert rest.pdf_path == c and rest.selbst_entscheiden
    # genau ein Rueckgaengig-Schritt fuer beide
    assert len(win._undo_stack) == stapel_vorher + 1
    win.undo_last_action()
    assert a.exists() and b.exists() and not any(ziel.iterdir())


def test_abgewaehlte_zeile_bleibt_liegen(sicher, monkeypatch):
    win, ziel, a, b = sicher["win"], sicher["ziel"], sicher["a"], sicher["b"]
    monkeypatch.setattr(stapel_rueckfrage, "auswahl",  # nur b anhaken
                        lambda parent, titel, text, zeilen, ja_text: [[z[0] for z in zeilen].index(b.name)])

    win.sichere_vorschlaege_ablegen()

    assert a.exists() and not b.exists()
    assert len(list(ziel.iterdir())) == 1
    liegen = {w.pdf_path: w.selbst_entscheiden for w in win.pdf_widgets}
    assert liegen == {a: True, sicher["c"]: True}


def test_abbrechen_legt_nichts_ab(sicher, monkeypatch):
    win, ziel, a = sicher["win"], sicher["ziel"], sicher["a"]
    monkeypatch.setattr(stapel_rueckfrage, "auswahl", lambda *args, **kwargs: None)
    stapel_vorher = len(win._undo_stack)

    win.sichere_vorschlaege_ablegen()

    assert a.exists() and not any(ziel.iterdir())
    assert len(win._undo_stack) == stapel_vorher
    assert not any(w.selbst_entscheiden for w in win.pdf_widgets)


def test_ohne_sichere_vorschlaege_kein_dialog(sicher, monkeypatch):
    win = sicher["win"]
    monkeypatch.setattr(win.classifier, "suggest_with_subfolders", lambda **kw: [])
    monkeypatch.setattr(stapel_rueckfrage, "auswahl",
                        lambda *a, **k: pytest.fail("Übersicht ohne sichere Vorschläge"))

    win.sichere_vorschlaege_ablegen()

    assert win.sicher_action.text().endswith("(0)") and not win.sicher_action.isEnabled()


def test_uebersicht_dialog_abwaehlen(qtbot):
    from PyQt6.QtCore import Qt
    dialog = stapel_rueckfrage.AuswahlDialog(
        "T", "Text", [("a.pdf", "2026-01-01_Max_Mustermann.pdf", "Ziel"), ("b.pdf", None, "Ärzte")], "Ablegen")
    qtbot.addWidget(dialog)
    assert dialog.angehakt() == [0, 1]
    dialog.liste.topLevelItem(0).setCheckState(0, Qt.CheckState.Unchecked)
    assert dialog.angehakt() == [1] and dialog.ja_knopf.isEnabled()
    dialog.liste.topLevelItem(1).setCheckState(0, Qt.CheckState.Unchecked)
    assert not dialog.ja_knopf.isEnabled()
    dialog.ja_knopf.setEnabled(True)
    dialog.ja_knopf.click()
    assert dialog.gewaehlt == []


def test_zaehlen_gibt_zwischen_kacheln_die_oberflaeche_frei(sicher, monkeypatch):
    from types import SimpleNamespace
    from src.gui import sichere_ablage

    win = sicher["win"]
    zeit = iter(range(20))
    monkeypatch.setattr(sichere_ablage, "time", SimpleNamespace(monotonic=lambda: next(zeit)))
    win._sicher_zaehlen_spaeter()
    win._sicher_timer.stop()
    win._sicher_start()
    assert win._sicher_portion_timer.isActive()
    assert win._sicher_summe <= 1
    for _ in range(3):
        win._sicher_portion_timer.stop()
        win._sicher_portion()
    assert win.sicher_action.text().endswith("(2)")
    win._sicher_start()
    win._sicher_abbrechen()
    assert not win._sicher_portion_timer.isActive()
    assert list(win._sicher_rest) == []
