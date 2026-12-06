"""Issue #387: Reiter „Suche“ - Knopf „Im Ordner anzeigen“ in der Knopfzeile ueber dem Treffer.

Die Knopfzeile hat dieselben Eintraege wie das Rechtsklick-Menue, in derselben
Reihenfolge: Oeffnen, Im Ordner anzeigen, Im Explorer zeigen, Pfad kopieren.
Fixtures aus tests/test_search_view_gui.py (Index und Config in ``tmp_path``).
"""
from __future__ import annotations

from pathlib import Path

from tests.test_search_view_gui import _karte, _suchen, index_konfig, view  # noqa: F401 - Fixtures


def _knopfzeile(view):
    lay = view.open_button.parentWidget().layout().itemAt(2).layout()
    return [lay.itemAt(i).widget() for i in range(lay.count()) if lay.itemAt(i).widget() is not None]


def test_knopf_steht_hinter_oeffnen(view):
    knoepfe = _knopfzeile(view)
    assert knoepfe[:4] == [view.open_button, view.folder_button, view.show_button, view.copy_button]
    assert view.folder_button.text() == "Im Ordner anzeigen"
    assert not view.folder_button.isEnabled()          # noch kein Treffer gewaehlt


def test_knopf_meldet_die_datei_ans_hauptfenster(qtbot, view):
    _suchen(qtbot, view, "Mietvertrag")
    pdf = _karte(view, "pdf")
    view._auswaehlen(pdf)
    assert view.folder_button.isEnabled() and view.folder_button.isVisibleTo(view)

    gemeldet = []
    view.im_ordner_anzeigen_requested.connect(gemeldet.append)
    view.folder_button.click()
    assert gemeldet == [Path(pdf.dok["datei"])]

    # Datei inzwischen weg: Meldung statt Signal
    Path(pdf.dok["datei"]).unlink()
    view.folder_button.click()
    assert len(gemeldet) == 1 and "existiert nicht mehr" in view.meldung_label.text()


def test_knopf_je_typ_wie_im_menue(qtbot, view):
    _suchen(qtbot, view, "Mietvertrag")
    # Markdown ist nicht sortierbar: Knopf ausgegraut (das Menue hat den Eintrag dort nicht)
    view._auswaehlen(_karte(view, "md"))
    assert view.folder_button.isVisibleTo(view) and not view.folder_button.isEnabled()
    # Mail: kein Ordner im Programm, der Knopf faellt weg
    view._auswaehlen(_karte(view, "mail"))
    assert not view.folder_button.isVisibleTo(view)
    # zurueck auf die PDF: wieder da und bedienbar
    view._auswaehlen(_karte(view, "pdf"))
    assert view.folder_button.isVisibleTo(view) and view.folder_button.isEnabled()
    # Suche geleert: sichtbar, aber ausgegraut
    view._vorschau_leeren()
    assert not view.folder_button.isHidden() and not view.folder_button.isEnabled()
