"""Gemischter Eingang, Dateiendung, Lernvorgang und unveraenderter Mailinhalt."""
from unittest.mock import Mock

from src.core.office_analyse import analysiere
from tests.test_eml_630_gui import _kachel, _menue, _scan
from tests.test_mail_658 import nachricht, outlook
from tests.test_office_gui import _ja, _prime_text, fresh_singletons, main_window  # noqa: F401


def test_msg_im_gemischten_eingang(main_window, fresh_singletons, monkeypatch):
    tmp = fresh_singletons["tmp_path"]
    scan = _scan(tmp)
    ziel = tmp / "Wasser"
    ziel.mkdir()
    msg = outlook(scan / "Post.msg")
    vorher = msg.read_bytes()
    main_window._navigate_to_folder(scan)
    assert {w.pdf_path.suffix for w in main_window.pdf_widgets} == {".pdf", ".eml", ".msg"}
    kachel = _kachel(main_window, msg)
    assert ".msg" in kachel._BASE_TOOLTIP
    assert "Ansicht als PDF speichern" in _menue(kachel)
    text = analysiere(msg)[0]
    _prime_text(main_window, msg, text=text)
    main_window.on_pdf_clicked(msg)
    _ja(monkeypatch)
    lernen = Mock()
    monkeypatch.setattr(main_window.classifier, "learn", lernen)
    with monkeypatch.context() as abbruch:
        abbruch.setattr(main_window, "_doppelte_vor_ablage", lambda *_: [])
        main_window.on_suggestion_clicked(ziel)
        lernen.assert_not_called()
        assert msg.read_bytes() == vorher
    main_window.detail_panel.name_input.setText("Wasserverbrauch")
    main_window.on_suggestion_clicked(ziel)
    assert (ziel / "Wasserverbrauch.msg").read_bytes() == vorher
    assert not msg.exists()
    lernen.assert_called_once()
    assert lernen.call_args.kwargs["target_folder"] == ziel
    assert "Wasserzaehler" in lernen.call_args.kwargs["extracted_text"]


def test_aehnliche_mail_hat_nur_hinweis(main_window, fresh_singletons, qtbot):
    scan = _scan(fresh_singletons["tmp_path"])
    msg = outlook(scan / "Nachricht.msg")
    eml = scan / "Export.eml"
    eml.write_bytes(nachricht().as_bytes())
    main_window._navigate_to_folder(scan)
    pruefung = main_window._doppelte_im_ordner
    pruefung.pruefen()
    qtbot.waitUntil(lambda: msg in pruefung._mailhinweise)
    assert str(eml) in _kachel(main_window, msg).kopie_label.toolTip()
    assert msg not in pruefung._markiert
    assert eml.exists() and msg.exists()
