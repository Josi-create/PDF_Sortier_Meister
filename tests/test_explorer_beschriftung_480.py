"""Issue #480: Der Explorer-Eintrag bestehender Installationen wird beim Start neu beschriftet.

Die Tests arbeiten mit einer Registry-Attrappe; die echte Registry wird nie berührt.
"""
from __future__ import annotations

from contextlib import contextmanager

import pytest

from src.utils import explorer_integration as ei


class _Registry:
    """Kleinster Ersatz für ``winreg``: Schlüsselpfad -> Standardwert."""

    HKEY_CURRENT_USER = "HKCU"
    KEY_QUERY_VALUE = 1
    KEY_SET_VALUE = 2
    REG_SZ = 1

    def __init__(self, werte: dict[str, str | None]):
        self.werte = dict(werte)
        self.geschrieben: list[str] = []

    @contextmanager
    def OpenKey(self, wurzel, pfad, reserviert=0, zugriff=0):
        assert wurzel == self.HKEY_CURRENT_USER
        if pfad not in self.werte:
            raise FileNotFoundError(pfad)
        yield pfad

    def QueryValueEx(self, schluessel, name):
        wert = self.werte[schluessel]
        if wert is None:
            raise FileNotFoundError(name)
        return wert, self.REG_SZ

    def SetValueEx(self, schluessel, name, reserviert, typ, wert):
        assert name is None and typ == self.REG_SZ
        self.werte[schluessel] = wert
        self.geschrieben.append(schluessel)

    def CreateKey(self, *args):  # pragma: no cover - darf hier nie laufen
        raise AssertionError("Die Auffrischung darf keinen Schlüssel anlegen")


def _pfade() -> list[str]:
    return [vorlage.format(name=ei.REGISTRY_KEY_NAME) for vorlage, _arg in ei._REGISTRY_PATHS]


@pytest.fixture
def registry(monkeypatch):
    def einsetzen(werte):
        attrappe = _Registry(werte)
        monkeypatch.setattr(ei, "_ensure_winreg", lambda: attrappe)
        return attrappe
    return einsetzen


def test_beschriftung_schreibt_umlaut():
    assert ei.CONTEXT_MENU_LABEL == "PDF Sortier Meister von hier öffnen"


def test_alter_eintrag_wird_neu_beschriftet(registry):
    alt = "PDF Sortier Meister von hier oeffnen"
    reg = registry({pfad: alt for pfad in _pfade()})

    assert ei.refresh_context_menu_label() is True
    assert set(reg.werte.values()) == {ei.CONTEXT_MENU_LABEL}
    assert sorted(reg.geschrieben) == sorted(_pfade())

    # zweiter Start: nichts mehr zu tun
    reg.geschrieben.clear()
    assert ei.refresh_context_menu_label() is False
    assert reg.geschrieben == []


def test_ausgeschaltete_integration_bleibt_aus(registry):
    reg = registry({})

    assert ei.refresh_context_menu_label() is False
    assert reg.werte == {} and reg.geschrieben == []


def test_nur_vorhandene_eintraege_werden_angefasst(registry):
    erster = _pfade()[0]
    reg = registry({erster: None})  # Schlüssel da, Beschriftung fehlt

    assert ei.refresh_context_menu_label() is True
    assert reg.werte == {erster: ei.CONTEXT_MENU_LABEL}


def test_ohne_windows_passiert_nichts(monkeypatch):
    def kein_windows():
        raise RuntimeError("nur Windows")
    monkeypatch.setattr(ei, "_ensure_winreg", kein_windows)

    assert ei.refresh_context_menu_label() is False
