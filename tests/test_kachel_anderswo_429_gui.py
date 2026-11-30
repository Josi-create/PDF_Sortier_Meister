"""GUI-Tests zu Issue #429: Die Kachel zeigt, dass es das Dokument schon in einem anderen Ordner gibt.

Fixtures und Helfer aus tests/test_doppelte_245_gui.py (tmp-Pfade, nie die echte Konfiguration).
Der Suchindex ist eine Attrappe: Er nennt nur die Dateien, die der Test ihm mitgibt.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from src.gui import doppelte
from tests.test_auto_next_after_move_gui import (  # noqa: F401 - Fixtures
    fresh_singletons,
    main_window,
)
from tests.test_doppelte_245_gui import FOTO, PDF, _geprueft, _scan, fenster  # noqa: F401

GLEICH_GROSS = bytes(reversed(FOTO))  # so gross wie FOTO, anderer Inhalt


def _index(fenster, monkeypatch, dateien: list[Path]):  # noqa: F811
    """Suchindex-Attrappe: kennt ``dateien`` (ohne gespeicherte Pruefsumme, es wird gelesen)."""
    def gleiche_groesse(groesse: int) -> list[dict]:
        return [{"pfad": str(p), "pruefsumme": None, "pruefsumme_stand": None}
                for p in dateien if p.stat().st_size == groesse]

    monkeypatch.setattr(fenster.db, "suchindex", SimpleNamespace(gleiche_groesse=gleiche_groesse),
                        raising=False)


def test_kachel_traegt_zeichen_und_tooltip_nennt_den_ort(fenster, qtbot, monkeypatch):  # noqa: F811
    archiv = fenster.tmp / "Ablage Müller" / "Verträge 2026"
    archiv.mkdir(parents=True)
    abgelegt = archiv / "Vertrag Mustermann.pdf"
    abgelegt.write_bytes(PDF)
    (archiv / "Anderes.jpg").write_bytes(GLEICH_GROSS)
    _index(fenster, monkeypatch, [abgelegt, archiv / "Anderes.jpg"])

    scan = _scan(fenster, {"Scan_0001.pdf": PDF, "IMG-0002.jpg": FOTO})
    _geprueft(fenster, qtbot)

    kachel = fenster._pdf_widget_for(scan / "Scan_0001.pdf")
    assert kachel.anderswo == [abgelegt]
    assert not kachel._kopie_symbol.isHidden()
    assert "Gibt es schon in einem anderen Ordner" in kachel.toolTip()
    assert str(abgelegt) in kachel.toolTip()
    # gleich gross, aber anderer Inhalt: kein Zeichen
    andere = fenster._pdf_widget_for(scan / "IMG-0002.jpg")
    assert andere.anderswo == [] and andere._kopie_symbol.isHidden()
    assert "anderen Ordner" not in andere.toolTip()


def test_zwilling_im_selben_ordner_zaehlt_nicht_als_anderer_ordner(fenster, qtbot, monkeypatch):  # noqa: F811
    scan_ordner = fenster.tmp / "Scan"
    _index(fenster, monkeypatch, [scan_ordner / "a.jpg", scan_ordner / "b.jpg"])
    scan = _scan(fenster, {"a.jpg": FOTO, "b.jpg": FOTO})
    _geprueft(fenster, qtbot)

    for name in ("a.jpg", "b.jpg"):
        kachel = fenster._pdf_widget_for(scan / name)
        assert kachel._kopie_text.startswith("Doppelt: wie ")  # Streifen aus #245 bleibt
        assert kachel.anderswo == [] and kachel._kopie_symbol.isHidden()


def test_ohne_suchindex_und_nach_abschalten_kein_zeichen(fenster, qtbot, monkeypatch):  # noqa: F811
    archiv = fenster.tmp / "Archiv"
    archiv.mkdir()
    (archiv / "schon da.pdf").write_bytes(PDF)

    # ohne Suchindex: kein Zeichen, kein Fehler
    monkeypatch.setattr(fenster.db, "suchindex", None, raising=False)
    scan = _scan(fenster, {"Scan_0001.pdf": PDF})
    _geprueft(fenster, qtbot)
    kachel = fenster._pdf_widget_for(scan / "Scan_0001.pdf")
    assert kachel.anderswo == []

    # mit Suchindex erscheint es nach der naechsten Pruefung ...
    _index(fenster, monkeypatch, [archiv / "schon da.pdf"])
    fenster._doppelte_im_ordner.pruefen()
    _geprueft(fenster, qtbot)
    assert kachel.anderswo == [archiv / "schon da.pdf"]

    # ... und verschwindet, wenn der Hinweis in den Einstellungen abgeschaltet wird (#306)
    fenster.config.set(doppelte.KONFIG_SCHLUESSEL, False)
    fenster._doppelte_im_ordner.einstellung_geaendert()
    assert kachel.anderswo == [] and kachel._kopie_symbol.isHidden()
    assert "anderen Ordner" not in kachel.toolTip()


def test_langsamer_suchindex_haelt_weder_den_streifen_noch_den_ordnerwechsel_auf(fenster, qtbot, monkeypatch):  # noqa: F811
    """Die Suche in anderen Ordnern laeuft nach der Pruefung im Ordner; ein Ordnerwechsel verwirft sie."""
    import threading

    archiv = fenster.tmp / "Archiv"
    archiv.mkdir()
    (archiv / "schon da.jpg").write_bytes(FOTO)
    frei = threading.Event()

    def gleiche_groesse(groesse: int) -> list[dict]:
        frei.wait(10)
        return [{"pfad": str(archiv / "schon da.jpg"), "pruefsumme": None, "pruefsumme_stand": None}]

    monkeypatch.setattr(fenster.db, "suchindex", SimpleNamespace(gleiche_groesse=gleiche_groesse),
                        raising=False)
    try:
        scan = _scan(fenster, {"a.jpg": FOTO, "b.jpg": FOTO})
        d = fenster._doppelte_im_ordner
        d._start.stop()
        d.pruefen()
        qtbot.waitUntil(lambda: fenster._pdf_widget_for(scan / "a.jpg")._kopie_text != "", timeout=5000)
        # der Streifen steht schon, die Suche laeuft noch
        assert d._lauf is not None and fenster._pdf_widget_for(scan / "a.jpg").anderswo == []

        anderer = _scan(fenster, {"c.jpg": FOTO}, name="Anderer Ordner")  # Ordnerwechsel wartet nicht
        assert fenster._pdf_widget_for(anderer / "c.jpg") is not None
    finally:
        frei.set()
    _geprueft(fenster, qtbot)
    assert fenster._pdf_widget_for(anderer / "c.jpg").anderswo == [archiv / "schon da.jpg"]
