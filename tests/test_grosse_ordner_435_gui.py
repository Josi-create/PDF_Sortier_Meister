"""Issue #435: Ordner mit Hunderten PDFs ohne Stillstand oeffnen.

- Kachelbilder laden ueber eine Warteschlange (wenige gleichzeitig, sichtbare zuerst).
- Beim Ordnerwechsel entstehen in einem grossen Ordner nur die ersten Kacheln sofort,
  die uebrigen in Portionen.

Zeiten misst ``tools/messung_ordner_435.py``; hier wird das Verhalten geprueft.
"""
from __future__ import annotations

import threading
from pathlib import Path

import pytest
from PyQt6.QtCore import QThread

from src.gui.kachelbild_warteschlange import KachelbildWarteschlange
from tests.test_office_gui import fresh_singletons, main_window  # noqa: F401 - Fixtures


# --- Warteschlange -----------------------------------------------------------


class _Lader(QThread):
    """Lader, der laeuft, bis der Test ihn freigibt."""

    def __init__(self, protokoll: list, name: str):
        super().__init__()
        self.name = name
        self.protokoll = protokoll
        self.frei = threading.Event()

    def run(self):
        self.protokoll.append(self.name)
        self.frei.wait(10)


@pytest.fixture
def schlange(qtbot):
    s = KachelbildWarteschlange()
    lader: list[_Lader] = []
    yield s, lader
    for einer in lader:
        einer.frei.set()
    for einer in lader:
        einer.wait(5000)


def test_nur_wenige_lader_gleichzeitig_und_alle_kommen_dran(qtbot, schlange):
    s, lader = schlange
    protokoll: list[str] = []
    for i in range(10):
        lader.append(_Lader(protokoll, f"l{i}"))
        s.einreihen(lader[-1])

    qtbot.waitUntil(lambda: len(protokoll) == s.GLEICHZEITIG, timeout=5000)
    assert s.laufend() == s.GLEICHZEITIG
    assert s.wartend() == 10 - s.GLEICHZEITIG
    assert sum(1 for einer in lader if einer.isRunning()) == s.GLEICHZEITIG

    lader[0].frei.set()  # ein Platz wird frei -> genau einer rueckt nach
    qtbot.waitUntil(lambda: len(protokoll) == s.GLEICHZEITIG + 1, timeout=5000)
    assert sum(1 for einer in lader if einer.isRunning()) <= s.GLEICHZEITIG

    for einer in lader:
        einer.frei.set()
    qtbot.waitUntil(lambda: len(protokoll) == 10 and s.wartend() == 0, timeout=5000)
    assert sorted(protokoll[:s.GLEICHZEITIG]) == [f"l{i}" for i in range(s.GLEICHZEITIG)]  # die aeltesten zuerst


def test_sichtbare_kacheln_zuerst_und_entfernen(qtbot, schlange):
    s, lader = schlange
    protokoll: list[str] = []
    sperren = [_Lader(protokoll, f"s{i}") for i in range(s.GLEICHZEITIG)]
    for einer in sperren:  # alle Plaetze belegen
        lader.append(einer)
        s.einreihen(einer)
    qtbot.waitUntil(lambda: len(protokoll) == s.GLEICHZEITIG, timeout=5000)

    unsichtbar = _Lader(protokoll, "unsichtbar")
    entfernt = _Lader(protokoll, "entfernt")
    sichtbar = _Lader(protokoll, "sichtbar")
    lader += [unsichtbar, entfernt, sichtbar]
    s.einreihen(unsichtbar, lambda: False)
    s.einreihen(entfernt, lambda: True)
    s.einreihen(sichtbar, lambda: True)
    assert s.wartet(entfernt)
    assert s.entfernen(entfernt) is True
    assert not s.wartet(entfernt)
    assert s.entfernen(entfernt) is False  # schon heraus

    sperren[0].frei.set()
    qtbot.waitUntil(lambda: len(protokoll) == s.GLEICHZEITIG + 1, timeout=5000)
    assert protokoll[-1] == "sichtbar"  # vor dem frueher eingereihten, aber nicht sichtbaren

    sperren[1].frei.set()
    qtbot.waitUntil(lambda: len(protokoll) == s.GLEICHZEITIG + 2, timeout=5000)
    assert protokoll[-1] == "unsichtbar"
    assert "entfernt" not in protokoll and not entfernt.isRunning()


def test_lader_der_nicht_anlaeuft_blockiert_keinen_platz(qtbot, monkeypatch):
    """Viele GUI-Tests ersetzen ``start`` durch nichts: Solche Lader duerfen die Schlange nicht fuellen."""
    s = KachelbildWarteschlange()
    monkeypatch.setattr(_Lader, "start", lambda self: None)
    protokoll: list[str] = []
    for i in range(3 * s.GLEICHZEITIG):
        s.einreihen(_Lader(protokoll, f"l{i}"))
    assert s.wartend() == 0 and s.laufend() == 0


# --- Kacheln -----------------------------------------------------------------


def _pdf(pfad: Path, text: str = "Rechnung") -> Path:
    import fitz

    doc = fitz.open()
    doc.new_page().insert_text((72, 90), text, fontsize=14)
    doc.save(str(pfad))
    doc.close()
    return pfad


def test_alle_kachelbilder_erscheinen_ueber_die_schlange(qtbot, tmp_path, fresh_singletons, monkeypatch):
    """24 Kacheln: nie laufen mehr als GLEICHZEITIG Lader, und jede Kachel bekommt ihr Bild."""
    from src.gui import pdf_thumbnail as th
    from src.gui.kachelbild_warteschlange import kachelbild_warteschlange

    sperre = threading.Lock()
    stand = {"jetzt": 0, "hoechstens": 0}
    echt = th.ThumbnailLoaderThread.run

    def run(self):
        with sperre:
            stand["jetzt"] += 1
            stand["hoechstens"] = max(stand["hoechstens"], stand["jetzt"])
        try:
            echt(self)
        finally:
            with sperre:
                stand["jetzt"] -= 1

    monkeypatch.setattr(th.ThumbnailLoaderThread, "run", run)
    schlange = kachelbild_warteschlange()
    qtbot.waitUntil(lambda: schlange.laufend() == 0 and schlange.wartend() == 0, timeout=10000)

    kacheln = [th.PDFThumbnailWidget(_pdf(tmp_path / f"Rechnung {i:02d}.pdf")) for i in range(24)]
    for kachel in kacheln:
        qtbot.addWidget(kachel)
    try:
        qtbot.waitUntil(lambda: all(k._original_pixmap is not None for k in kacheln), timeout=30000)
    finally:
        for kachel in kacheln:
            kachel.cleanup()
    assert 1 <= stand["hoechstens"] <= schlange.GLEICHZEITIG


def test_cleanup_nimmt_wartenden_lader_aus_der_schlange(qtbot, tmp_path, fresh_singletons, monkeypatch):
    from src.gui import pdf_thumbnail as th
    from src.gui.kachelbild_warteschlange import kachelbild_warteschlange

    schlange = kachelbild_warteschlange()
    monkeypatch.setattr(schlange, "_weiter", lambda: None)  # nichts starten: alles bleibt wartend
    kachel = th.PDFThumbnailWidget(tmp_path / "a.pdf")
    qtbot.addWidget(kachel)
    erster = kachel._loader_thread
    assert schlange.wartet(erster)
    kachel.load_thumbnail()  # neu angefordert: der alte, noch wartende Lader ist ueberholt
    assert not schlange.wartet(erster) and schlange.wartet(kachel._loader_thread)
    kachel.cleanup()
    assert not schlange.wartet(kachel._loader_thread)


# --- Ordnerwechsel in Portionen ------------------------------------------------


def _ordner(tmp_path: Path, anzahl: int) -> Path:
    ordner = tmp_path / "Archiv" / "Rechnungen"
    ordner.mkdir(parents=True)
    for i in range(anzahl):
        (ordner / f"Rechnung {i:03d}.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    (ordner / "Tabelle.xlsx").write_bytes(b"PK")
    return ordner


def test_grosser_ordner_entsteht_in_portionen(main_window, qtbot, tmp_path, monkeypatch):
    win = main_window
    monkeypatch.setattr(type(win), "KACHELN_SOFORT", 5)
    win.set_sortierung("name_auf")
    ordner = _ordner(tmp_path, 40)

    win._navigate_to_folder(ordner)

    # Sofort stehen nur die ersten Kacheln - in der Reihenfolge der Anzeige -, der Rest folgt
    assert [w.pdf_path.name for w in win.pdf_widgets] == [f"Rechnung {i:03d}.pdf" for i in range(5)]
    assert win.kacheln_im_aufbau()
    assert win.pdf_count_label.text() == "PDFs: 40"  # die Zahl gilt schon fuer den ganzen Ordner

    qtbot.waitUntil(lambda: not win.kacheln_im_aufbau(), timeout=20000)
    namen = [w.pdf_path.name for w in win.pdf_widgets]
    assert sorted(namen[:40]) == [f"Rechnung {i:03d}.pdf" for i in range(40)]
    assert namen.count("Tabelle.xlsx") == 1 and len(namen) == 41
    # Jede Kachel hat ihren Platz im Raster, keine doppelt
    plaetze = {win.pdf_layout.getItemPosition(win.pdf_layout.indexOf(w))[:2] for w in win.pdf_widgets}
    assert len(plaetze) == 41


def test_kleiner_ordner_und_f5_bleiben_sofort_vollstaendig(main_window, tmp_path, monkeypatch):
    win = main_window
    monkeypatch.setattr(type(win), "KACHELN_SOFORT", 5)
    ordner = _ordner(tmp_path, 12)

    # Aufrufer, die danach selbst eine Datei auswaehlen, bekommen alle Kacheln sofort
    win._navigate_to_folder(ordner, auswaehlen=False)
    assert len(win.pdf_widgets) == 13 and not win.kacheln_im_aufbau()

    win._navigate_to_folder(ordner.parent)
    win._navigate_to_folder(ordner)
    assert win.kacheln_im_aufbau()
    win.load_pdfs()  # F5 oder eine eigene Aktion mitten im Aufbau: einmal ganz, nichts doppelt
    assert not win.kacheln_im_aufbau()
    assert len(win.pdf_widgets) == 13
    assert len({w.pdf_path for w in win.pdf_widgets}) == 13

    monkeypatch.setattr(type(win), "KACHELN_SOFORT", 30)
    win._navigate_to_folder(ordner.parent)
    win._navigate_to_folder(ordner)  # 12 PDFs sind kein grosser Ordner
    assert len(win.pdf_widgets) == 13 and not win.kacheln_im_aufbau()


def test_ordnerwechsel_mitten_im_aufbau_bricht_ihn_ab(main_window, qtbot, tmp_path, monkeypatch):
    win = main_window
    monkeypatch.setattr(type(win), "KACHELN_SOFORT", 5)
    ordner = _ordner(tmp_path, 40)
    anderer = tmp_path / "Archiv" / "Eingang"
    anderer.mkdir()
    (anderer / "Brief.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")

    win._navigate_to_folder(ordner)
    assert win.kacheln_im_aufbau()
    win._navigate_to_folder(anderer)
    assert not win.kacheln_im_aufbau()
    qtbot.wait(100)  # ein verspaeteter Timer darf nichts mehr anlegen
    assert [w.pdf_path.name for w in win.pdf_widgets] == ["Brief.pdf"]


def test_gemerkte_datei_wird_nach_dem_aufbau_ausgewaehlt(main_window, qtbot, tmp_path, monkeypatch):
    """Issue #340 gilt weiter: Die zuletzt ausgewaehlte Datei des Ordners ist wieder ausgewaehlt,
    auch wenn ihre Kachel erst in einer spaeteren Portion entsteht."""
    from src.gui import main_window as mw_mod

    win = main_window
    monkeypatch.setattr(mw_mod, "AUSWAHL_NACH_ORDNERWECHSEL", True)
    monkeypatch.setattr(type(win), "KACHELN_SOFORT", 5)
    win.set_sortierung("name_auf")
    ordner = _ordner(tmp_path, 40)
    spaet = ordner / "Rechnung 033.pdf"

    win._navigate_to_folder(ordner)  # nichts gemerkt: gleich die erste Kachel
    assert win.selected_pdf == ordner / "Rechnung 000.pdf"
    qtbot.waitUntil(lambda: not win.kacheln_im_aufbau(), timeout=20000)
    win.on_pdf_clicked(spaet)

    win._navigate_to_folder(ordner.parent)
    win._navigate_to_folder(ordner)
    assert win.kacheln_im_aufbau()
    assert win.selected_pdf is None  # die gemerkte Kachel gibt es noch nicht
    qtbot.waitUntil(lambda: not win.kacheln_im_aufbau(), timeout=20000)
    assert win.selected_pdf == spaet

    # Waehlt der Nutzer waehrend des Aufbaus selbst etwas aus, bleibt es dabei
    win._navigate_to_folder(ordner.parent)
    win._navigate_to_folder(ordner)
    frueh = win.pdf_widgets[2].pdf_path
    win.on_pdf_clicked(frueh)
    qtbot.waitUntil(lambda: not win.kacheln_im_aufbau(), timeout=20000)
    assert win.selected_pdf == frueh


def test_beobachtung_meldet_fehlende_kacheln_nicht_als_neue_dateien(main_window, qtbot, tmp_path, monkeypatch):
    win = main_window
    monkeypatch.setattr(type(win), "KACHELN_SOFORT", 5)
    ordner = _ordner(tmp_path, 40)
    b = win._ordner_beobachtung

    win._navigate_to_folder(ordner)
    assert win.kacheln_im_aufbau()
    b.takten()  # mitten im Aufbau: kein Lauf, der die fehlenden 35 fuer neu hielte
    assert b._lauf is None or b._lauf.ordner != ordner

    qtbot.waitUntil(lambda: not win.kacheln_im_aufbau(), timeout=20000)
    lauf = b.lauf_sichern()
    assert lauf is not None and lauf.ordner == ordner
    aenderung = b.lesen(lauf)
    assert aenderung is not None and not aenderung.neu and not aenderung.weg


def test_pdf_liste_ohne_abfrage_je_datei(tmp_path):
    """``get_pdf_files``: neueste zuerst, ohne Zwischendateien, Ordner und fremde Endungen."""
    import os

    from src.core.file_manager import FileManager, FolderManager

    ordner = tmp_path / "Scan"
    ordner.mkdir()
    for i, name in enumerate(["alt.pdf", "mittel.PDF", "neu.pdf"]):
        (ordner / name).write_bytes(b"%PDF-1.4\n%%EOF\n")
        os.utime(ordner / name, (1_700_000_000 + 100 * i, 1_700_000_000 + 100 * i))
    (ordner / "notiz.txt").write_text("x", encoding="utf-8")
    (ordner / "Unterordner.pdf").mkdir()
    (ordner / "Müller Straße.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    os.utime(ordner / "Müller Straße.pdf", (1_600_000_000, 1_600_000_000))

    fm = FileManager()
    fm.set_scan_folder(ordner)
    assert [p.name for p in fm.get_pdf_files()] == ["neu.pdf", "mittel.PDF", "alt.pdf", "Müller Straße.pdf"]
    assert all(p.parent == ordner for p in fm.get_pdf_files())
    (ordner / ".versteckt").mkdir()
    assert [p.name for p in FolderManager().get_subfolders(ordner)] == ["Unterordner.pdf"]


def test_aktualisieren_zaehlt_auch_noch_ausstehende_dateien(main_window, qtbot, tmp_path, monkeypatch):
    win = main_window
    monkeypatch.setattr(type(win), "KACHELN_SOFORT", 5)
    win.file_manager.set_scan_folder(_ordner(tmp_path, 40))
    win.refresh_view()
    assert win.kacheln_im_aufbau()
    win.remove_pdf_widget(win.pdf_widgets[0].pdf_path)
    assert win.pdf_folder_count_label.text() == "40 Dateien"
    assert win.pdf_count_label.text() == "PDFs: 39"
    qtbot.waitUntil(lambda: not win.kacheln_im_aufbau(), timeout=20000)
    assert len(win.pdf_widgets) == 40
