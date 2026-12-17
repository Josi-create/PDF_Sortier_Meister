"""Issue #629: ZIP-Dateien bei den Ordnern, Doppelklick oeffnet sie wie einen Ordner."""
from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

from src.core import zip_ansicht
from src.gui import zip_zeile
from src.gui.zip_zeile import ZipZeileWidget
from tests.test_main_window_gui import fresh_singletons, main_window  # noqa: F401 - Fixtures

PDF = b"%PDF-1.4\n%%EOF\n"


def _scan_mit_zip(tmp_path: Path) -> tuple[Path, Path]:
    scan = tmp_path / "Frisch gescannt"
    (scan / "Banken").mkdir(parents=True)
    z = scan / "iCloud Fotos.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("Brief.pdf", PDF)
        f.writestr("Album/Foto.png", b"png")
        f.writestr("Programm.exe", b"MZ")
    return scan, z


def _hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_zip_steht_unter_den_ordnern_mit_zaehler(main_window, fresh_singletons):
    scan, z = _scan_mit_zip(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)

    assert [t.folder_path.name for t in main_window.folder_tiles if not t.is_parent] == ["Banken"]
    assert len(main_window.zip_zeilen) == 1
    zeile = main_window.zip_zeilen[0]
    assert zeile.folder_path == z
    assert zeile.icon_label.text() == "🗜"
    assert zeile.count_label.text() == "ZIP · 2 Dateien"  # .exe zaehlt nicht
    grid = main_window.folder_rows_layout
    assert grid.indexOf(zeile) >= 0
    assert "1 ZIP" in main_window.pdf_folder_count_label.text()


def test_zip_zeile_nimmt_nichts_an_und_wird_nicht_markiert(qtbot, tmp_path):
    _, z = _scan_mit_zip(tmp_path)
    zeile = ZipZeileWidget(z, zip_ansicht.inhalt_lesen(z))
    qtbot.addWidget(zeile)
    assert not zeile.acceptDrops()
    zeile.markiert = True
    assert zeile.markiert is False
    texte = [a.text() for a in zeile._build_context_menu().actions()]
    assert "Alles entpacken nach „iCloud Fotos“" in texte
    assert not any("verschieben" in t or "löschen" in t for t in texte)


def test_kaputtes_zip_zeigt_hinweis(qtbot, tmp_path):
    z = tmp_path / "kaputt.zip"
    z.write_bytes(b"nichts")
    zeile = ZipZeileWidget(z, zip_zeile.inhalt_oder_none(z))
    qtbot.addWidget(zeile)
    assert zeile.count_label.text() == "ZIP · beschädigt"


def test_doppelklick_oeffnet_zip_wie_einen_ordner(main_window, fresh_singletons):
    scan, z = _scan_mit_zip(fresh_singletons["tmp_path"])
    vorher = _hash(z)
    main_window._navigate_to_folder(scan)
    zeile = main_window.zip_zeilen[0]
    zeile.double_clicked.emit(zeile.folder_path)

    ordner = main_window.file_manager.scan_folder
    assert zip_ansicht.herkunft(ordner) == (z.resolve(), ())
    assert "Brief.pdf" in [w.pdf_path.name for w in main_window.pdf_widgets]
    unter = [t for t in main_window.folder_tiles if not t.is_parent]
    assert [t.folder_path.name for t in unter] == ["Album"]
    eltern = next(t for t in main_window.folder_tiles if t.is_parent)
    assert eltern.folder_path == z.resolve().parent  # ".." fuehrt zurueck zum Ordner des ZIPs
    assert main_window.zip_zeilen == []
    assert "ZIP geöffnet" in main_window.statusbar.currentMessage()

    # Pfadzeile zeigt die ZIP-Datei, nicht den Arbeitsordner im Temp-Verzeichnis
    knoepfe = [main_window.breadcrumb_layout.itemAt(i).widget()
               for i in range(main_window.breadcrumb_layout.count() - 1)]
    texte = [k.text() for k in knoepfe if k is not None and hasattr(k, "isEnabled") and k.text() not in ("›", "…")]
    assert texte[-2:] == ["Frisch gescannt", "iCloud Fotos.zip"]

    # Wegsortieren = die entpackte Datei verschieben; das ZIP bleibt, wie es war
    ziel = fresh_singletons["tmp_path"] / "Ziel"
    ziel.mkdir()
    main_window.file_manager.move_file(ordner / "Brief.pdf", ziel)
    assert (ziel / "Brief.pdf").read_bytes() == PDF
    assert _hash(z) == vorher

    eltern.clicked.emit(eltern.folder_path)  # ".." zurueck
    assert main_window.file_manager.scan_folder == z.resolve().parent


def test_neustart_aus_zip_ansicht_beginnt_im_ordner_des_zips(main_window, fresh_singletons):
    scan, z = _scan_mit_zip(fresh_singletons["tmp_path"])
    ordner = zip_ansicht.ansicht_oeffnen(z).ordner
    fresh_singletons["config"].set_scan_folder(str(ordner / "Album"))

    main_window.initial_load()

    assert fresh_singletons["config"].get_scan_folder() == z.resolve().parent
    assert not zip_ansicht.wurzel().exists()  # Arbeitsordner der letzten Sitzung geloescht


def test_alles_entpacken_legt_ordner_daneben_und_wechselt(main_window, fresh_singletons):
    scan, z = _scan_mit_zip(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    zeile = main_window.zip_zeilen[0]
    zeile.entpacken_requested.emit(zeile.folder_path)
    assert main_window.file_manager.scan_folder == scan / "iCloud Fotos"
    assert (scan / "iCloud Fotos" / "Programm.exe").is_file()
    assert z.is_file()


def test_verschluesseltes_zip_wird_gemeldet(main_window, fresh_singletons, monkeypatch):
    scan = fresh_singletons["tmp_path"] / "s"
    scan.mkdir()
    z = scan / "geheim.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("a.pdf", PDF)
    roh = bytearray(z.read_bytes())
    for kennung, versatz in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        roh[roh.find(kennung) + versatz] |= 0x1
    z.write_bytes(bytes(roh))
    meldungen = []
    monkeypatch.setattr(zip_zeile.QMessageBox, "information", lambda *a, **k: meldungen.append(a[2]))
    main_window._navigate_to_folder(scan)
    assert zip_zeile.zip_oeffnen(main_window, z) is None
    assert meldungen and "Kennwort" in meldungen[0]
    assert main_window.file_manager.scan_folder == scan


def test_beschaedigtes_zip_meldet_fehler(main_window, fresh_singletons, monkeypatch):
    scan = fresh_singletons["tmp_path"] / "s"
    scan.mkdir()
    z = scan / "kaputt.zip"
    z.write_bytes(b"kein zip")
    meldungen = []
    monkeypatch.setattr(zip_zeile.QMessageBox, "warning", lambda *a, **k: meldungen.append(a[2]))
    main_window._navigate_to_folder(scan)
    assert zip_zeile.zip_oeffnen(main_window, z) is None
    assert meldungen and "beschädigt" in meldungen[0]

