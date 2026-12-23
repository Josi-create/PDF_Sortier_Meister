"""#697 – nur markierte PDFs in ihre jeweiligen Ziele legen."""
import pytest
from PyQt6.QtCore import Qt

from src.gui import stapel_rueckfrage
from tests.test_auto_next_after_move_gui import fresh_singletons, main_window  # noqa: F401
from tests.test_sichere_ablage_591_gui import _v
from tests.test_stapel_ablage_218_gui import _analyse, _markieren, stapel  # noqa: F401


@pytest.fixture
def auswahl(stapel, monkeypatch):
    win = stapel["win"]
    a, b, c = [stapel[k] for k in "abc"]
    ziel = stapel["ziel"]
    zweit = ziel.parent / "Ärzte"
    zweit.mkdir()
    for p in (a, b, c):
        p.write_bytes(b"%PDF-1.4" + p.name.encode())
        win.pdf_cache._cache[p] = _analyse(p)
    _markieren(win, a, b)
    monkeypatch.setattr(win, "_stapel_ziele", lambda p, r: [_v(ziel if p == a else zweit, 0.96)])
    return win, a, b, c, ziel, zweit


def test_vorschau_index_und_rueckgaengig(auswahl, monkeypatch):
    win, a, b, c, ziel, zweit = auswahl
    gesehen = []
    index = []
    monkeypatch.setattr("src.core.file_manager.index_melden", lambda *args: index.append(args))
    monkeypatch.setattr(stapel_rueckfrage, "auswahl",
                        lambda w, t, s, zeilen, j, **kw: gesehen.extend(zeilen) or [0, 1])
    win.auswahl_nach_vorschlag_ablegen()
    assert {z[0] for z in gesehen} == {a.name, b.name}
    for alt, neu, ordner in gesehen:
        assert alt != neu and ordner == str(ziel if alt == a.name else zweit)
        assert ("datei_verschoben", str(a.parent / alt), str(ziel.parent / ordner / neu)) in index
    assert not a.exists() and not b.exists() and c.exists()
    assert len(list(ziel.iterdir())) == len(list(zweit.iterdir())) == 1
    win.undo_last_action()
    assert a.exists() and b.exists()


def test_unsicher_nur_mit_haken_und_abbruch(auswahl, monkeypatch, qtbot):
    win, a, b, c, ziel, zweit = auswahl
    monkeypatch.setattr(win, "_stapel_ziele", lambda p, r: [_v(ziel, 0.4)] if p == a else [])

    def pruefen(w, t, s, zeilen, j, **kw):
        dialog = stapel_rueckfrage.AuswahlDialog(t, s, zeilen, j, **kw)
        qtbot.addWidget(dialog)
        assert not dialog.angehakt() and not dialog.ja_knopf.isEnabled()
        i = [z[0] for z in zeilen].index(a.name)
        assert kw["gesperrt"] == {1 - i}
        dialog.liste.topLevelItem(i).setCheckState(0, Qt.CheckState.Checked)
        assert dialog.angehakt() == [i]
        return None

    monkeypatch.setattr(stapel_rueckfrage, "auswahl", pruefen)
    win.auswahl_nach_vorschlag_ablegen()
    assert a.exists() and b.exists() and c.exists() and not any(ziel.iterdir())


@pytest.mark.parametrize("fall", ["stapel", "archiv", "name"])
def test_konflikt_bleibt_liegen(auswahl, monkeypatch, fall):
    win, a, b, c, ziel, zweit = auswahl
    if fall == "stapel":
        b.write_bytes(a.read_bytes())
        win.pdf_cache._cache[b] = _analyse(b)
    elif fall == "archiv":
        (ziel / "anders.pdf").write_bytes(a.read_bytes())
    else:
        eintrag, = win._stapel_eintraege([a], ziel, ziel.name)
        (ziel / eintrag.namen.new_name).write_bytes(b"belegt")
    gesehen = []
    monkeypatch.setattr(stapel_rueckfrage, "auswahl",
                        lambda w, t, s, zeilen, j, **kw:
                        gesehen.extend(zeilen[i][0] for i in kw["gesperrt"]) or [0, 1])
    win.auswahl_nach_vorschlag_ablegen()
    assert set(gesehen) == ({a.name, b.name} if fall == "stapel" else {a.name})
    assert a.exists() and c.exists() and b.exists() == (fall == "stapel")
