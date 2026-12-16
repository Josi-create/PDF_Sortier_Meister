"""„Was ist neu“ nach einem Update (Issue #585): Hinweis in der Statusleiste und Anzeigefenster.

Kein Fenster öffnet sich von selbst. Der Hinweis erscheint nur beim ersten Start nach einem
Update und ist mit einem Klick oder dem Kreuz daneben weg; *Hilfe › Was ist neu* bleibt.
Die Änderungsliste gibt es nur auf Deutsch, in jeder anderen Sprache der Oberfläche führen
Hinweis und Menü auf die Release-Seite.
"""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextCursor, QTextDocument
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QToolButton, QVBoxLayout

from src.core.was_ist_neu import SEIT, VersionsAbschnitt, abschnitte_seit
from src.gui.farben import stil
from src.i18n import current_language, tr
from src.utils.platform_paths import adresse_oeffnen
from src.utils.update_check import GITHUB_REPO

# Übersicht aller Versionen: nennt auch die übersprungenen, anders als ``releases/latest``
RELEASES_LISTE_URL = f"https://github.com/{GITHUB_REPO}/releases"


def liste_auf_deutsch() -> bool:
    return current_language() == "de"


def als_markdown(abschnitte: list[VersionsAbschnitt]) -> str:
    teile = []
    for abschnitt in abschnitte:
        teile.append(f"## Version {abschnitt.version}")
        teile.append(abschnitt.text or tr("Diese Version behebt nur Fehler."))
    return "\n\n".join(teile)


class WasIstNeuDialog(QDialog):
    """Zeigt „Neu“ und „Geändert“ der übergebenen Versionen."""

    def __init__(self, abschnitte: list[VersionsAbschnitt], parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Was ist neu"))
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.resize(800, 600)
        layout = QVBoxLayout(self)
        self.text = QTextBrowser()
        self.text.setOpenExternalLinks(True)
        if abschnitte:
            merkmale = QTextDocument.MarkdownFeature
            self.text.document().setMarkdown(
                als_markdown(abschnitte), merkmale.MarkdownDialectGitHub | merkmale.MarkdownNoHTML
            )
            # Der Cursor steht nach dem Füllen am Ende, das Fenster begänne sonst ganz unten
            self.text.moveCursor(QTextCursor.MoveOperation.Start)
        else:
            self.text.setPlainText(tr("Die Liste der Änderungen wurde nicht gefunden."))
        layout.addWidget(self.text, 1)
        knoepfe = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        knoepfe.rejected.connect(self.reject)
        layout.addWidget(knoepfe)


class WasIstNeuMixin:
    """Teil des Hauptfensters: Hinweis in der Statusleiste und Menüpunkt unter „Hilfe“."""

    def was_ist_neu_einrichten(self) -> None:
        """Legt den Hinweis unsichtbar in die Statusleiste (aus ``setup_statusbar``)."""
        self.neu_hinweis = QToolButton()
        self.neu_hinweis.setAutoRaise(True)
        self.neu_hinweis.setCursor(Qt.CursorShape.PointingHandCursor)
        stil(self.neu_hinweis, "color: $blau_text; font-weight: bold;")
        self.neu_hinweis.clicked.connect(self.show_was_ist_neu)
        self.neu_hinweis_zu = QToolButton()
        self.neu_hinweis_zu.setAutoRaise(True)
        self.neu_hinweis_zu.setText("✕")
        self.neu_hinweis_zu.setToolTip(tr("Hinweis schließen"))
        self.neu_hinweis_zu.clicked.connect(self.neu_hinweis_schliessen)
        for teil in (self.neu_hinweis, self.neu_hinweis_zu):
            teil.setVisible(False)
            self.statusbar.addPermanentWidget(teil)

    def neu_hinweis_zeigen(self, version: str) -> None:
        """Erster Start nach einem Update (aus ``main``)."""
        self.neu_hinweis.setText(tr("Neu in v{version}").format(version=version))
        self.neu_hinweis.setToolTip(
            tr("Zeigt, was seit der zuvor benutzten Version dazugekommen ist")
            if liste_auf_deutsch()
            else tr("Öffnet die Release-Seite im Browser")
        )
        self.neu_hinweis.setVisible(True)
        self.neu_hinweis_zu.setVisible(True)

    def neu_hinweis_schliessen(self) -> None:
        self.neu_hinweis.setVisible(False)
        self.neu_hinweis_zu.setVisible(False)

    def show_was_ist_neu(self) -> None:
        """Hinweis angeklickt oder *Hilfe › Was ist neu*."""
        self.neu_hinweis_schliessen()
        if not liste_auf_deutsch():
            adresse_oeffnen(RELEASES_LISTE_URL)
            return
        dialog = getattr(self, "_was_ist_neu_dialog", None)
        if dialog is None:
            from src.main import __version__

            dialog = WasIstNeuDialog(abschnitte_seit(self.config.get(SEIT, ""), __version__), self)
            self._was_ist_neu_dialog = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
