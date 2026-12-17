"""GUI-Tests: .eml-Dateien im Scan-Ordner als Kachel (Issue #630). Alle Angaben erfunden."""
from __future__ import annotations

from src.gui.office_thumbnail import MAIL_FARBE, _typfarbe, kachelbild
from tests.test_bild_gui import _fragen
from tests.test_eml_630 import mail_bytes
from tests.test_office_gui import (  # noqa: F401 - Fixtures
    _ja,
    _prime_cache_on_load,
    _prime_text,
    fresh_singletons,
    main_window,
)


def _scan(tmp_path):
    scan = tmp_path / "Scan"
    scan.mkdir()
    (scan / "a.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    (scan / "Erinnerung Handwerker.eml").write_bytes(mail_bytes())
    return scan


def _kachel(mw, pfad):
    return next(w for w in mw.office_widgets if w.pdf_path == pfad)


def _menue(kachel) -> list[str]:
    return [a.text() for a in kachel._build_context_menu().actions() if not a.isSeparator()]


def test_eml_erscheint_als_kachel_mit_kennzeichen(main_window, fresh_singletons):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    eml = scan / "Erinnerung Handwerker.eml"
    k = _kachel(main_window, eml)
    assert k.typ_label.text() == "✉ E-Mail" and k.typ_label.toolTip() == "E-Mail"
    assert _typfarbe(eml) == MAIL_FARBE
    assert k._BASE_TOOLTIP.startswith("E-Mail (.eml).")
    texte = _menue(k)
    assert texte[0] == "Im Mailprogramm öffnen"
    assert "Ansicht als PDF speichern" in texte and not any("PDF/A" in t for t in texte)


def test_kachelbild_zeigt_kopf_der_mail(qtbot, tmp_path, monkeypatch):
    from src.core import office_vorschau

    p = tmp_path / "m.eml"
    p.write_bytes(mail_bytes())
    # Nie das Symbol des Mailprogramms aus der Windows-Shell
    monkeypatch.setattr(office_vorschau, "shell_bild", lambda *a, **k: (_ for _ in ()).throw(AssertionError))
    bild = kachelbild(p)
    assert bild is not None and not bild.isNull()


def test_doppelklick_oeffnet_im_mailprogramm(main_window, fresh_singletons, monkeypatch):  # noqa: F811
    from src.gui import main_window as mw_mod

    geoeffnet = []
    monkeypatch.setattr(mw_mod, "open_with_default_app", lambda p: geoeffnet.append(p))
    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    eml = scan / "Erinnerung Handwerker.eml"
    k = _kachel(main_window, eml)
    k.double_clicked.emit(eml)
    assert geoeffnet == [eml]


def test_wegsortieren_behaelt_mail_unveraendert(main_window, fresh_singletons, monkeypatch):  # noqa: F811
    tmp = fresh_singletons["tmp_path"]
    scan = _scan(tmp)
    ziel = tmp / "Ziel"
    ziel.mkdir()
    main_window._navigate_to_folder(scan)
    eml = scan / "Erinnerung Handwerker.eml"
    vorher = eml.read_bytes()
    _prime_text(main_window, eml, text="Rückfrage zur Rechnung Max Mustermann")
    main_window.on_pdf_clicked(eml)
    _ja(monkeypatch)
    main_window.detail_panel.name_input.setText("2026-12-16_Rueckfrage_Handwerker")
    main_window.on_suggestion_clicked(ziel)
    neu = ziel / "2026-12-16_Rueckfrage_Handwerker.eml"
    assert neu.exists() and not eml.exists() and not list(ziel.glob("*.pdf"))
    assert neu.read_bytes() == vorher


def test_ansicht_speichern_fragt_nie_nach_dem_original(qtbot, main_window, fresh_singletons, monkeypatch):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    fragen = _fragen(monkeypatch, (True, True))
    _prime_cache_on_load(main_window, monkeypatch)
    eml = scan / "Erinnerung Handwerker.eml"
    main_window.on_office_convert(eml, False)
    qtbot.waitUntil(lambda: main_window._office_worker is None, timeout=20000)
    assert (scan / "Erinnerung Handwerker.pdf").exists() and eml.exists()
    assert fragen == []  # die Ansicht enthaelt die Anhaenge nicht: Mail nie wegraeumen
