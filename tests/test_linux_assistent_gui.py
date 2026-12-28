from src.gui import setup_wizard as wiz
from src.utils import platform_paths as paths


def test_browser_umgebung(monkeypatch):
    monkeypatch.setattr(paths.sys, "platform", "linux")
    monkeypatch.setattr(paths.sys, "_MEIPASS", "/bundle", raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", "/bundle")
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/system")
    monkeypatch.setenv("QT_PLUGIN_PATH", "/bundle/plugins")
    calls = []
    monkeypatch.setattr(paths.subprocess, "Popen", lambda args, **kw: calls.append((args, kw)))
    assert paths.adresse_oeffnen("https://example.org")
    args, kw = calls[0]
    assert args == ["xdg-open", "https://example.org"]
    assert kw["env"]["LD_LIBRARY_PATH"] == "/system"
    assert "QT_PLUGIN_PATH" not in kw["env"]


def test_nur_link_kopieren(qtbot, monkeypatch):
    from PyQt6.QtWidgets import QApplication
    page = wiz.ApiKeyPage()
    qtbot.addWidget(page)
    page._provider_id = "openai"
    page.key_edit.setText("nicht kopieren")
    urls = []
    monkeypatch.setattr(QApplication.clipboard(), "setText", urls.append)
    page._copy_link.click()
    assert urls == ["https://platform.openai.com/api-keys"]
