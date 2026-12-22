from tests.test_bild_drehen_252_gui import bilder, main_window, fresh_singletons  # noqa: F401


def test_werkzeuge_auswahl_und_aktionen(bilder, monkeypatch):
    w = bilder["win"]
    links, rechts, pdf, entzerren = w.datei_werkzeuge.aktionen
    assert all(not a.icon().isNull() for a in w.datei_werkzeuge.aktionen)
    log = []
    monkeypatch.setattr(w, "_rotate_pdfs", lambda *args: log.append(args))
    monkeypatch.setattr(w, "on_office_convert", lambda *args: log.append(args))
    monkeypatch.setattr(w, "on_bild_entzerren", lambda *args: log.append(args))
    w.on_pdf_clicked(bilder["jpg"])
    assert all(a.isEnabled() for a in w.datei_werkzeuge.aktionen)
    pdf.trigger()
    entzerren.trigger()
    assert log == [(bilder["jpg"], False), (bilder["jpg"], "einzeln", "auto")]
    w.on_pdf_ctrl_clicked(bilder["pdf"])
    assert not pdf.isEnabled() and not entzerren.isEnabled()
    assert "2" in links.toolTip()
    links.trigger()
    rechts.trigger()
    assert log[-2:] == [(w.selected_pdfs, -90), (w.selected_pdfs, 90)]
    w.on_pdf_clicked(bilder["tif"])
    assert not links.isEnabled() and pdf.isEnabled() and entzerren.isEnabled()
    w._clear_selection()
    assert not any(a.isEnabled() for a in w.datei_werkzeuge.aktionen)


def test_gemischte_umwandlung(bilder, monkeypatch):
    w = bilder["win"]
    aufrufe = []
    monkeypatch.setattr(w, "_office_umwandeln", lambda pfade, pdfa, danach_bilder:
                        aufrufe.append((pfade, danach_bilder)))
    brief = bilder["scan"] / "Brief.docx"
    w.on_pdf_clicked(bilder["jpg"])
    w.on_pdf_ctrl_clicked(brief)
    w.datei_werkzeuge.aktionen[2].trigger()
    assert aufrufe == [([brief], [bilder["jpg"]])]
