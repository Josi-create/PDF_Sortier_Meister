"""Issue #488: Eine Freigabe, die nicht antwortet, haelt das Fenster nicht an."""
from __future__ import annotations

from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication

from tests.netz_attrappe import TOTE_FREIGABE, NetzAttrappe
from tests.test_office_gui import fresh_singletons, main_window  # noqa: F401 - Fixtures


@pytest.fixture
def attrappe(monkeypatch):
    return NetzAttrappe(monkeypatch)


def test_start_mit_toter_freigabe(attrappe, fresh_singletons, tmp_path, request, qtbot):
    cfg = fresh_singletons["config"]
    lokal = tmp_path / "Ziel"
    lokal.mkdir()
    cfg.set_scan_folder(TOTE_FREIGABE + "/Eingang")
    cfg.set("target_folders", [str(lokal), TOTE_FREIGABE + "/Ablage"])
    win = request.getfixturevalue("main_window")
    for _ in range(20):
        QApplication.processEvents()
        qtbot.wait(20)
    print("\n".join(sorted(set(attrappe.zugriffe))))
    print("HG", attrappe.im_hintergrund)
    assert attrappe.zugriffe == []
