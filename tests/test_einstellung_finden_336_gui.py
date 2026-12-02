"""GUI-Tests für #336: Rote Markierung im Einstellungsfenster und Verweis im Programm-Chat."""
from __future__ import annotations

import pytest

from src.gui.settings_dialog import SettingsDialog
from src.rag.einstellung_finden import EinstellungsOrt


@pytest.fixture
def dialog(qtbot, monkeypatch, tmp_path):
    from src.core import pdf_cache as pc_mod
    from src.ml import classifier as cl_mod
    from src.ml import hybrid_classifier as hc_mod
    from src.utils import config as cfg_mod
    from src.utils import database as db_mod
    from tests.conftest import patch_singletons

    fresh = cfg_mod.Config(config_path=tmp_path / "config.json")
    fresh.set("persist_pdf_cache", False)
    monkeypatch.setattr(pc_mod.PDFCache, "_instance", None)
    patch_singletons(monkeypatch, {
        "get_config": lambda: fresh,
        "get_database": lambda: db_mod.Database(db_path=str(tmp_path / "t.db")),
        "get_classifier": cl_mod.PDFClassifier,
        "get_hybrid_classifier": hc_mod.HybridClassifier,
        "get_pdf_cache": pc_mod.PDFCache,
    })
    d = SettingsDialog()
    qtbot.addWidget(d)
    return d


def test_zeige_einstellung_klappt_auf_und_markiert_rot(dialog, qtbot):
    dialog.resize(760, 520)
    dialog.show()
    qtbot.waitExposed(dialog)

    ok = dialog.zeige_einstellung("Erweitert", "Backup-Erinnerung")
    assert ok is True
    qtbot.waitUntil(lambda: dialog.einstellungs_suche.markierung is not None, timeout=3000)

    marke = dialog.einstellungs_suche.markierung
    assert marke.rahmen.isVisible()
    assert marke.hinweis.isVisible()
    assert "Backup-Erinnerung" in marke.hinweis.text()
    assert dialog.tab_widget.tabText(dialog.tab_widget.currentIndex()) == "Erweitert"


def test_zeige_einstellung_unbekannter_reiter_liefert_false(dialog):
    assert dialog.zeige_einstellung("GibtEsNicht", "Gruppe") is False


def test_chat_view_bietet_einstellungslink_und_sendet_signal(qtbot, monkeypatch, tmp_path):
    from src.gui.chat_view import ChatView
    from src.utils.config import ChatConfig
    from src.utils.database import Database

    db = Database(db_path=str(tmp_path / "t.db"))
    view = ChatView(db, None, ChatConfig())
    qtbot.addWidget(view)
    view._handbuch_frage = "Wo stelle ich die Backup-Erinnerung ein?"
    view.einstellungs_orte = lambda: [
        EinstellungsOrt("Erweitert", "Backup-Erinnerung", ["Tage bis zur Erinnerung"]),
    ]

    gesendet = []
    view.einstellung_requested.connect(lambda r, g, f: gesendet.append((r, g, f)))
    view._einstellung_anbieten("Einstellungen > Erweitert")

    links = [b for b in view.findChildren(type(view.chat_history_labels[0]) if hasattr(view, "chat_history_labels") else object) if False]
    _ = links
    from PyQt6.QtWidgets import QLabel

    link_label = next(
        (lbl for lbl in view.findChildren(QLabel) if lbl.property("einstellung_zeigen")),
        None,
    )
    assert link_label is not None
    assert "Erweitert › Backup-Erinnerung" in link_label.text()
    link_label.linkActivated.emit("einstellung:")
    assert gesendet == [("Erweitert", "Backup-Erinnerung", "")]
