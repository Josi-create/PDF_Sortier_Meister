"""GUI-Tests: PDF-Anhaenge einer .eml-Kachel herauslegen (Issue #642). Alle Angaben erfunden."""
from __future__ import annotations

from src.core import eml_ansicht
from tests.test_eml_630 import mail_bytes
from tests.test_office_gui import (  # noqa: F401 - Fixtures
    _prime_cache_on_load,
    _prime_text,
    fresh_singletons,
    main_window,
)

AKTION = "PDF-Anhänge in den Scan-Ordner legen"


def _scan(tmp_path, anhang=True):
    scan = tmp_path / "Scan"
    scan.mkdir()
    (scan / "Erinnerung Handwerker.eml").write_bytes(mail_bytes(anhang=anhang))
    return scan


def _kachel(mw, pfad):
    return next(w for w in mw.office_widgets if w.pdf_path == pfad)


def _aktion(kachel):
    return next((a for a in kachel._build_context_menu().actions() if a.text() == AKTION), None)


def test_rechtsklick_legt_pdf_als_neue_kachel_ab(main_window, fresh_singletons):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    eml = scan / "Erinnerung Handwerker.eml"
    vorher = eml.read_bytes()
    aktion = _aktion(_kachel(main_window, eml))
    assert aktion is not None
    aktion.trigger()
    neu = scan / "Rechnung März.pdf"
    assert neu.read_bytes() == b"%PDF-1.4\n%%EOF\n"
    assert eml.read_bytes() == vorher
    assert main_window._pdf_widget_for(neu) is not None
    assert main_window._pdf_widget_for(eml) is not None  # die Mail-Kachel bleibt
    assert "Rechnung März.pdf" in main_window.statusbar.currentMessage()


def test_zweimal_herauslegen_ueberschreibt_nicht(main_window, fresh_singletons):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    eml = scan / "Erinnerung Handwerker.eml"
    main_window.on_mail_anhaenge_herauslegen(eml)
    main_window.on_mail_anhaenge_herauslegen(eml)
    assert sorted(p.name for p in scan.glob("*.pdf")) == ["Rechnung März (2).pdf", "Rechnung März.pdf"]


def test_mail_ohne_pdf_anhang_hat_keinen_menuepunkt(main_window, fresh_singletons):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"], anhang=False)
    main_window._navigate_to_folder(scan)
    assert _aktion(_kachel(main_window, scan / "Erinnerung Handwerker.eml")) is None


def test_knopf_in_der_ansicht_nur_bei_pdf_anhang(qtbot, main_window, fresh_singletons):  # noqa: F811
    tmp = fresh_singletons["tmp_path"]
    scan = _scan(tmp)
    (scan / "ohne.eml").write_bytes(mail_bytes(anhang=False))
    (scan / "a.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    main_window._navigate_to_folder(scan)
    panel = main_window.detail_panel
    eml = scan / "Erinnerung Handwerker.eml"
    for pfad in (eml, scan / "ohne.eml", scan / "a.pdf"):
        _prime_text(main_window, pfad, text="Rückfrage zur Rechnung")
    main_window.on_pdf_clicked(eml)
    qtbot.waitUntil(lambda: not panel.mail_anhaenge_widget.isHidden())
    assert panel.mail_anhaenge_label.text() == "📎 1 PDF-Anhang"
    main_window.on_pdf_clicked(scan / "ohne.eml")
    assert panel.mail_anhaenge_widget.isHidden()
    main_window.on_pdf_clicked(scan / "a.pdf")
    assert panel.mail_anhaenge_widget.isHidden()
    main_window.on_pdf_clicked(eml)
    qtbot.waitUntil(lambda: not panel.mail_anhaenge_widget.isHidden())
    panel.mail_anhaenge_btn.click()
    neu = scan / "Rechnung März.pdf"
    assert neu.exists()
    assert main_window.selected_pdf == neu  # die neue Kachel ist ausgewaehlt


def test_fehler_wird_gemeldet(main_window, fresh_singletons, monkeypatch):  # noqa: F811
    from src.gui import main_window as mw_mod

    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    meldungen = []
    monkeypatch.setattr(mw_mod.QMessageBox, "warning", lambda *a, **k: meldungen.append(a[2]))

    def schreibschutz(_pfad):
        raise PermissionError("Zugriff verweigert")

    monkeypatch.setattr(eml_ansicht, "pdf_anhaenge_herauslegen", schreibschutz)
    main_window.on_mail_anhaenge_herauslegen(scan / "Erinnerung Handwerker.eml")
    assert meldungen and "Zugriff verweigert" in meldungen[0]
