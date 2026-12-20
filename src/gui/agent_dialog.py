"""Manuelle Chat-Uebergabe. Beim Start erhaelt der Client keine Chatdaten."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PyQt6.QtCore import QSettings, QStandardPaths
from PyQt6.QtWidgets import QCheckBox, QDialog, QLabel, QPushButton, QVBoxLayout

from src.i18n import tr
from src.utils.platform_paths import get_app_data_dir

CLIENTS = ("Claude", "ChatGPT", "Hermes")


def client_oeffnen(name: str) -> bool:
    """Nur die Desktop-App starten, keine URLs, Prompts oder Shell-Befehle."""
    if name not in CLIENTS:
        return False
    try:
        if sys.platform == "win32":
            from win32com.client import Dispatch

            apps = Dispatch("Shell.Application").NameSpace("shell:AppsFolder")
            for app in apps.Items():
                if app.Name == name:
                    app.InvokeVerb()
                    return True
            return False
        if sys.platform == "darwin":
            befehl = ["/usr/bin/open", "-a", name]
        else:
            ordner = QStandardPaths.StandardLocation.ApplicationsLocation
            pfad = next((p for basis in QStandardPaths.standardLocations(ordner)
                         for p in Path(basis).glob("*.desktop")
                         if p.stem.lower().split(".")[-1] == name.lower()), None)
            if not pfad:
                return False
            befehl = ["gio", "launch", str(pfad)]
        return subprocess.run(befehl, timeout=3, capture_output=True).returncode == 0
    except Exception:  # Auch COM-Fehler: manuelles Einfuegen bleibt moeglich.
        return False


class AgentDialog(QDialog):
    """Die bevorzugte App bleibt aenderbar und startet nur auf Klick."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(tr("Aufgabe fortführen"))
        self.setMinimumWidth(420)
        self.prefs = QSettings(str(get_app_data_dir() / "chat-uebergabe.ini"), QSettings.Format.IniFormat)
        bevorzugt = self.prefs.value("client", "")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)

        def hinweis(text):
            label = QLabel(text)
            label.setWordWrap(True)
            layout.addWidget(label)
            return label

        hinweis(tr("Der Auftrag ist kopiert, einschließlich vorhandener Chatverläufe und Dokumentverweise. "
                   "An die andere KI wurde noch nichts gesendet."))
        taste = "⌘V" if sys.platform == "darwin" else tr("Strg+V")
        anleitung = hinweis(tr("Fügen Sie den Auftrag mit {taste} im neuen Chat ein. Prüfen Sie ihn vor dem Absenden.")
                           .format(taste=taste))
        schrift = anleitung.font()
        schrift.setBold(True)
        anleitung.setFont(schrift)
        hinweis(tr("Ohne eingerichtete PDF-Suche kann die andere KI Ihre lokalen Dokumente nicht über PDFSM lesen."))
        hinweis(tr("Wo möchten Sie fortfahren?")).setFont(schrift)
        self.merken = QCheckBox(tr("Meine Auswahl merken"))
        for name in (*CLIENTS, "andere"):
            text = tr("Anderen KI-Client verwenden") if name == "andere" else tr("{name} öffnen").format(name=name)
            knopf = QPushButton(text)
            knopf.setMinimumHeight(32)
            knopf.setAutoDefault(False)
            knopf.clicked.connect(lambda _, ziel=name: self._auswahl(ziel))
            layout.addWidget(knopf)
            if name == bevorzugt:
                self.merken.setChecked(True)
                knopf.setFont(schrift)
                knopf.setDefault(True)
                knopf.setFocus()
        layout.addWidget(self.merken)
        self.fehler = hinweis("")
        self.fehler.hide()
        schliessen = QPushButton(tr("Schließen"))
        schliessen.setAutoDefault(False)
        schliessen.clicked.connect(self.reject)
        layout.addWidget(schliessen)

    def _auswahl(self, name):
        if name != "andere" and not client_oeffnen(name):
            self.fehler.setText(tr(
                "{name} ließ sich nicht öffnen. Öffnen Sie die App selbst oder wählen Sie eine andere. "
                "Der Auftrag bleibt kopiert.").format(name=name))
            self.fehler.show()
            return
        self.prefs.setValue("client", name if self.merken.isChecked() else "")
        self.accept()
