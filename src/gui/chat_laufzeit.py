"""Kompakte Laufzeit und ausklappbare Details unter einer Chatantwort."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from src.gui.farben import stil
from src.i18n import current_language, tr


def dauer(sekunden):
    if sekunden < 0.1:
        return tr("{ms} ms").format(ms=round(sekunden * 1000))
    wert = f"{sekunden:.1f}".removesuffix(".0")
    return tr("{s} s").format(s=wert.replace(".", ",") if current_language() == "de" else wert)


class LaufzeitZeile(QWidget):
    def __init__(self, werte, status=""):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 0, 2, 2)
        kopf = QHBoxLayout()
        layout.addLayout(kopf)
        teile = [status]
        if werte["cache"]:
            teile.append(tr("Aus dem Zwischenspeicher"))
        teile.append(tr("KI-Aufrufe: {ki} · Dokumente: {docs} · {zeit}").format(
            ki=werte["aufrufe"], docs=werte["dokumente"], zeit=dauer(werte["gesamt"])))
        self.kurz = QLabel(" · ".join(filter(None, teile)))
        self.kurz.setWordWrap(True)
        stil(self.kurz, "color: $grau_55;")
        kopf.addWidget(self.kurz, 1)
        self.knopf = QToolButton()
        self.knopf.setText(tr("Details"))
        self.knopf.setAutoRaise(True)
        self.knopf.setCheckable(True)
        self.knopf.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        kopf.addWidget(self.knopf)
        zeiten = tr("Lokale Suche: {suche} · Werkzeuge: {tools} · KI: {ki}").format(
            suche=dauer(werte["suche"]), tools=dauer(werte["werkzeuge"]), ki=dauer(werte["ki"]))
        versuche = tr("Wiederholungen: {neu} · Wechsel zur Antwort ohne Werkzeuge: {wechsel}").format(
            neu=werte["wiederholt"], wechsel=werte["rueckfall"])
        text = tr("Jede Datei mit bereitgestelltem Text oder Auszug zählt einmal. Reine Treffer zählen nicht. "
                  "Die Gesamtzeit umfasst auch Vorbereitung und Anzeige.")
        self.details = QLabel("\n".join((zeiten, versuche, text)))
        self.details.setWordWrap(True)
        layout.addWidget(self.details)
        self.knopf.toggled.connect(self._anzeigen)
        self._anzeigen(False)

    def _anzeigen(self, offen):
        self.knopf.setArrowType(Qt.ArrowType.DownArrow if offen else Qt.ArrowType.RightArrow)
        self.details.setVisible(offen)
