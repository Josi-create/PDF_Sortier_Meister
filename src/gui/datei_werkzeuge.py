"""Auswahlabhängige Werkzeuge für die Hauptleiste (#668)."""
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QToolButton

from src.core.bild_convert import ist_bild_datei
from src.core.bild_drehen import ist_drehbares_bild
from src.core.office_convert import sortierbare_endungen
from src.i18n import tr


def werkzeug_symbol(pfad, farbe):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24">'
           f'<path fill="none" stroke="{farbe}" stroke-width="1.8" stroke-linecap="round" '
           f'stroke-linejoin="round" d="{pfad}"/></svg>')
    bild = QPixmap()
    bild.loadFromData(svg.encode(), "SVG")
    return QIcon(bild)


class DateiWerkzeuge:
    def __init__(self, fenster, leiste):
        self.fenster = fenster
        self.aktionen = []
        self.symbole = (
            "M3 4v6h6 M3 10a9 9 0 1 1 2 9",
            "M21 4v6h-6 M21 10a9 9 0 1 0-2 9",
            "M5 2h9l5 5v15H5z M14 2v5h5 M12 10v8m-3-3 3 3 3-3",
            "M2 7V2h5 M17 2h5v5 M22 17v5h-5 M7 22H2v-5 M8 6l9-1 1 13-12 1z",
        )
        for i, titel in enumerate((tr("90° nach links"), tr("90° nach rechts"),
                                   tr("In PDF umwandeln"), tr("In PDF umwandeln und automatisch entzerren"))):
            aktion = leiste.addAction(titel)
            aktion.triggered.connect(lambda checked=False, index=i: self.ausfuehren(index))
            self.aktionen.append(aktion)
            knopf = leiste.widgetForAction(aktion)
            if isinstance(knopf, QToolButton):
                knopf.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        fenster.left_tabs.currentChanged.connect(self.aktualisieren)
        self.aktualisieren()

    def aktualisieren(self):
        w = self.fenster
        pfade = list(w.selected_pdfs) or ([w.selected_pdf] if w.selected_pdf else [])
        if w.left_tabs.currentWidget() is w.korrespondenten_view and not w._korr_aktiv:
            pfade = []
        drehen = all(p.suffix.lower() == ".pdf" or ist_drehbares_bild(p) for p in pfade)
        endungen = sortierbare_endungen()
        konvertieren = all(p.suffix.lower() in endungen for p in pfade)
        bilder = all(ist_bild_datei(p) for p in pfade)
        farbe = w.palette().buttonText().color().name()
        if farbe != getattr(self, "_farbe", None):
            self._farbe = farbe
            for aktion, symbol in zip(self.aktionen, self.symbole):
                aktion.setIcon(werkzeug_symbol(symbol, farbe))
        for aktion, erlaubt in zip(self.aktionen, (drehen, drehen, konvertieren, bilder)):
            aktion.setEnabled(bool(pfade) and erlaubt)
            if not pfade:
                hinweis = tr("Bitte zuerst eine Datei auswählen.")
            elif not erlaubt:
                hinweis = tr("Für diese Auswahl nicht verfügbar.")
            else:
                hinweis = tr("{aktion} ({anzahl})").format(aktion=aktion.text(), anzahl=len(pfade))
            aktion.setToolTip(hinweis)
        return pfade

    def ausfuehren(self, index):
        pfade = self.aktualisieren()
        if not self.aktionen[index].isEnabled():
            return
        w = self.fenster
        if index < 2:
            w._rotate_pdfs(pfade, (-90, 90)[index])
        elif index == 3:
            w.on_bild_entzerren(pfade[0], "einzeln", "auto")
        elif len(pfade) == 1:
            w.on_office_convert(pfade[0], False)
        else:
            w.on_mehrere_umwandeln(pfade, False)
