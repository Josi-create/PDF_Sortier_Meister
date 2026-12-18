"""
Suchfeld fuer Ordner mit Trefferliste (Issue #159)

Wiederverwendbar fuer den Zielordner-Baum (Liste unter dem Feld, schiebt den
Baum nach unten) und die Pfadzeile der PDF-Ansicht (Liste schwebt ueber dem
Inhalt, die Zeile bleibt 20 px hoch). Gesucht wird nach ca. 300 ms
Tipp-Pause im Ordner-Index (src/core/ordnersuche.py), der jede Wurzel einmal
im Hintergrund einliest. Solange das laeuft (OneDrive auf dem Mac: Minuten),
zeigt die Liste die bisherigen Treffer und wird alle 500 ms aufgefrischt.

Signale: ``treffer_gewaehlt(Path)`` bei Klick oder Enter, ``beendet`` bei Esc,
Fokusverlust oder nach der Auswahl.

Mit ``pfad_eingabe=True`` (Zielordner-Baum, Issue #258) wird ein getippter
Pfad (Laufwerk oder vollstaendiger Pfad) wie im Explorer behandelt: Die Liste
zeigt den Ordner und seine Unterordner, ein Unterordner springt hinein, die
erste Zeile zeigt den Ordner im Baum oder bietet ihn als neuen Zielordner an
(``hinzufuegen_gewuenscht(Path)``).

Mit ``pfad_oeffnen=True`` (Pfadzeile der PDF-Ansicht, Issue #650) gilt dieselbe
Pfadeingabe, aber die erste Zeile heisst „Ordner öffnen: …“ und meldet jeden
vorhandenen Ordner wie einen Treffer, auch ausserhalb der Wurzeln.

Mit ``ordnerdialog_start`` (Pfadzeile der PDF-Ansicht, Issue #635) steht
rechts im Feld ein Ordner-Symbol: Es oeffnet den Ordnerdialog des Systems
und meldet den gewaehlten Ordner wie einen Treffer. Startordner ist, was
``ordnerdialog_start()`` liefert, sonst der zuletzt im Dialog gewaehlte.

Netzwerkpfade (``\\\\server\\freigabe\\...`` oder ein verbundenes Netzlaufwerk,
Issue #532) prueft das Feld erst nach ca. 1 s Tipp-Pause und in einem
Hintergrund-Thread; derweil steht „Prüfe Netzwerkpfad …“ in der Liste. Ein
schlafendes NAS bekommt bis zu ``NETZ_WARTEN_S``, ein Ergebnis zu altem Text
wird verworfen.

GPL-3.0-or-later - Copyright (c) 2026
"""

import os
import threading
from pathlib import Path
from typing import Callable, Optional

from PyQt6.QtCore import QEvent, QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QFileDialog, QLineEdit, QListWidget, QListWidgetItem, QSizePolicy, QVBoxLayout, QWidget

from src.core.ordnersuche import (
    PfadEingabe, Treffer, anzeigename, indizes_vorwaermen, pfad_eingabe, suche_im_index,
)
from src.gui.farben import melder, stil
from src.gui.lupe import ordner_symbol
from src.i18n import tr
from src.utils import netzpfad

_ROLLE_PFAD = Qt.ItemDataRole.UserRole
_ROLLE_AKTION = Qt.ItemDataRole.UserRole + 1
# Zeilen der Pfadeingabe (#258); Treffer der Namenssuche haben keine Aktion
_ZEIGEN, _HINZUFUEGEN, _HINEIN, _OEFFNEN = "zeigen", "hinzufuegen", "hinein", "oeffnen"


class OrdnerSuchfeld(QWidget):
    """Eingabefeld plus Trefferliste fuer die Ordnersuche."""

    treffer_gewaehlt = pyqtSignal(Path)
    hinzufuegen_gewuenscht = pyqtSignal(Path)  # getippter Pfad liegt unter keiner Wurzel (#258)
    beendet = pyqtSignal()
    _netz_fertig = pyqtSignal(int, str, object)  # (Nummer, Text, PfadEingabe oder None = nicht erreichbar)

    VERZOEGERUNG_MS = 300
    NACHLAUF_MS = 500  # Liste auffrischen, solange der Index noch einliest
    ZEILEN_MAX = 6
    NETZ_VERZOEGERUNG_MS = 1000  # Netzwerkpfad: erst nach dieser Tipp-Pause pruefen (#532)
    NETZ_WARTEN_S = 15.0  # so lange darf eine Freigabe zum Antworten brauchen

    def __init__(
        self,
        wurzeln: Callable[[], list[Path]],
        platzhalter: str = tr("Ordner suchen … (z. B. Zeugn*)"),
        schwebend: bool = False,
        parent=None,
        pfad_eingabe: bool = False,
        ordnerdialog_start: Optional[Callable[[], str]] = None,
        pfad_oeffnen: bool = False,
    ):
        super().__init__(parent)
        self._wurzeln = wurzeln
        self._schwebend = schwebend
        self._pfad_eingabe = pfad_eingabe or pfad_oeffnen
        self._pfad_oeffnen = pfad_oeffnen
        self._treffer: list[Treffer] = []
        self._pfad_zeilen: list[tuple[str, Path]] = []  # (Aktion, Ordner) bei Pfadeingabe
        self.vollstaendig = True  # False: Index liest noch ein, Liste kann wachsen
        self._enter_vorgemerkt = False  # Enter vor dem Ergebnis: ersten Treffer nehmen

        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        self.eingabe = QLineEdit()
        self.eingabe.setPlaceholderText(platzhalter)
        self.eingabe.setClearButtonEnabled(True)
        self.eingabe.installEventFilter(self)
        layout.addWidget(self.eingabe)

        # Ordner-Symbol rechts im Feld: Ordnerdialog des Systems (#635)
        self._dialog_start = ordnerdialog_start
        self._letzter_dialog_ordner = ""
        self.dialog_aktion = None
        if ordnerdialog_start is not None:
            self.dialog_aktion = self.eingabe.addAction(
                ordner_symbol(14), QLineEdit.ActionPosition.TrailingPosition
            )
            self.dialog_aktion.setToolTip(tr("Ordner auswählen …"))
            self.dialog_aktion.triggered.connect(self.ordnerdialog_oeffnen)
            melder.geaendert.connect(self._ordner_einfaerben)

        # Fokus bleibt im Eingabefeld: ein Klick in die Liste nimmt ihn nicht weg
        self.liste = QListWidget(None if schwebend else self)
        self.liste.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        stil(self.liste,
            "QListWidget { font-size: 11px; border: 1px solid $gelb_rand; background: $gelb_flaeche_blass; color: $schwarz; }"
            " QListWidget::item { padding: 2px 4px; }"
            " QListWidget::item:selected { background: $gelb_flaeche; color: $schwarz; }"
        )
        self.liste.itemClicked.connect(self._on_item_geklickt)
        self.liste.setVisible(False)
        if not schwebend:
            layout.addWidget(self.liste)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(self.VERZOEGERUNG_MS)
        self._timer.timeout.connect(self._suchen)
        self._nachlauf = QTimer(self)
        self._nachlauf.setSingleShot(True)
        self._nachlauf.setInterval(self.NACHLAUF_MS)
        self._nachlauf.timeout.connect(self._suchen)
        # Netzwerkpfade (#532): laengere Tipp-Pause, Pruefung im Hintergrund
        self._netz_timer = QTimer(self)
        self._netz_timer.setSingleShot(True)
        self._netz_timer.setInterval(self.NETZ_VERZOEGERUNG_MS)
        self._netz_timer.timeout.connect(self._suchen)
        self._netz_nr = 0  # zaehlt bei jeder Eingabe hoch; aeltere Ergebnisse werden verworfen
        self._netz_laeuft = False
        self._netz_bekannt: Optional[tuple[str, Optional[PfadEingabe]]] = None
        self._netz_fertig.connect(self._on_netz_fertig)
        self.eingabe.textChanged.connect(self._on_text_geaendert)

    # ----------------------------------------------------------------- Suche
    def _ist_netzpfad(self, text: str) -> bool:
        """Netzwerkpfad mit Freigabe (oder Netzlaufwerk) im Feld? Fragt das Netz nicht."""
        return self._pfad_eingabe and netzpfad.netz_wurzel(text.strip().strip('"').strip()) is not None

    def _on_text_geaendert(self, text: str):
        self._abbrechen()
        self._treffer = []  # gehoeren zum alten Text
        self._pfad_zeilen = []
        if not text.strip():
            self._timer.stop()
            self.liste.setVisible(False)
            return
        if self._ist_netzpfad(text):
            self._timer.stop()
            self._zeige_hinweis(tr("Prüfe Netzwerkpfad …"))
            self._netz_timer.start()
            return
        self._zeige_hinweis(tr("Suche …"))
        self._timer.start()

    def _abbrechen(self):
        """Verwirft die laufende Suche (neue Eingabe, Esc)."""
        self._enter_vorgemerkt = False
        self.vollstaendig = True
        self._nachlauf.stop()
        self._netz_timer.stop()
        self._netz_nr += 1  # ein noch laufendes Netz-Ergebnis gilt nicht mehr
        self._netz_laeuft = False

    def _netz_pruefen_starten(self, text: str):
        """Prueft den Netzwerkpfad in einem Hintergrund-Thread; das Ergebnis kommt per Signal."""
        nr = self._netz_nr
        self._netz_laeuft = True
        warten_s = self.NETZ_WARTEN_S

        def pruefen():
            try:
                pfad = text.strip().strip('"').strip()
                if netzpfad.erreichbar(pfad, warten_s=warten_s):
                    ergebnis = pfad_eingabe(text)
                else:
                    ergebnis = None
            except Exception:  # noqa: BLE001 - jede Stoerung heisst: nicht erreichbar
                ergebnis = None
            try:
                self._netz_fertig.emit(nr, text, ergebnis)
            except RuntimeError:  # Feld inzwischen geschlossen
                pass

        threading.Thread(target=pruefen, name="Netzwerkpfad pruefen", daemon=True).start()

    def _on_netz_fertig(self, nr: int, text: str, ergebnis: Optional[PfadEingabe]):
        if nr != self._netz_nr or text != self.eingabe.text():
            return  # inzwischen weiter getippt
        self._netz_laeuft = False
        self._netz_bekannt = (text, ergebnis)
        if ergebnis is None:
            self._treffer = []
            self._pfad_zeilen = []
            self._zeige_hinweis(tr("Netzlaufwerk nicht erreichbar"))
            self._enter_vorgemerkt = False
            return
        self._zeige_pfad(ergebnis)
        if self._enter_vorgemerkt and self._pfad_zeilen:
            self._enter_vorgemerkt = False
            self._pfad_zeile_ausfuehren(*self._pfad_zeilen[0])

    def pfad_eingabe_jetzt(self) -> Optional[PfadEingabe]:
        """Der getippte Pfad wie ``pfad_eingabe``; bei Netzwerkpfaden das schon gepruefte Ergebnis.

        Ist ein Netzwerkpfad noch nicht geprueft, wird wie bisher hoechstens
        ``netzpfad.WARTEN_S`` gewartet.
        """
        text = self.eingabe.text()
        if self._netz_bekannt is not None and self._netz_bekannt[0] == text:
            return self._netz_bekannt[1] or PfadEingabe(None, [])
        return pfad_eingabe(text)

    def _suchen(self):
        """Filtert den Ordner-Index (im Speicher, schnell); liest er noch ein: gleich nochmal."""
        text = self.eingabe.text()
        if not text.strip():
            return
        if self._ist_netzpfad(text):
            if not self._netz_laeuft:
                self._netz_pruefen_starten(text)
            return
        eingabe = pfad_eingabe(text) if self._pfad_eingabe else None
        if eingabe is not None:
            self._zeige_pfad(eingabe)
            return
        treffer, self.vollstaendig, gelesen = suche_im_index(self._wurzeln(), text)
        zeile = max(self.liste.currentRow(), 0) if self._treffer else 0
        self._treffer = treffer
        if not self.vollstaendig:
            self._nachlauf.start()
        if not treffer:
            if self.vollstaendig:
                self._zeige_hinweis(tr("Kein Ordner gefunden"))
            else:
                self._zeige_hinweis(tr("Suche …"))
                self.liste.item(0).setToolTip(tr("Bisher {gelesen} Ordner gelesen").format(gelesen=gelesen))
            return
        self.liste.clear()
        for t in treffer:
            text = t.name if not t.relativ else f"{t.name} — {t.relativ}"
            item = QListWidgetItem(text)
            item.setData(_ROLLE_PFAD, str(t.pfad))
            item.setToolTip(str(t.pfad))
            self.liste.addItem(item)
        if not self.vollstaendig:
            hinweis = QListWidgetItem(tr("… Ordner werden noch eingelesen ({gelesen} bisher)").format(gelesen=gelesen))
            hinweis.setFlags(Qt.ItemFlag.NoItemFlags)
            self.liste.addItem(hinweis)
        self.liste.setCurrentRow(min(zeile, len(treffer) - 1))
        self._liste_zeigen()
        if self._enter_vorgemerkt:
            self._waehlen(treffer[0].pfad)

    def _zeige_pfad(self, eingabe: PfadEingabe):
        """Pfadeingabe (#258): der Ordner selbst, darunter seine Unterordner zum Hineinspringen."""
        self._treffer = []
        self.vollstaendig = True
        zeilen: list[tuple[str, Path, str, str]] = []  # (Aktion, Ordner, Text, Tooltip)
        if eingabe.ordner is not None:
            # nur der Name: der Pfad steht schon im Feld, die Zeile bleibt ohne Rollbalken lesbar
            name = anzeigename(eingabe.ordner)
            if self._pfad_oeffnen:
                # normpath: "F:\Scans\.." oeffnet F:\ (sonst stimmen Pfadzeile und ".." nicht)
                ordner = Path(os.path.normpath(eingabe.ordner))
                zeilen.append((
                    _OEFFNEN, ordner, tr("Ordner öffnen: {name}").format(name=anzeigename(ordner)), str(ordner),
                ))
            elif self._unter_wurzel(eingabe.ordner):
                zeilen.append((
                    _ZEIGEN, eingabe.ordner, f"📁 {name}",
                    tr("Im Ordnerbaum zeigen: {pfad}").format(pfad=eingabe.ordner),
                ))
            else:
                zeilen.append((
                    _HINZUFUEGEN, eingabe.ordner,
                    tr("➕ „{name}“ als Zielordner hinzufügen").format(name=name),
                    tr("Nimmt diesen Ordner in die Zielordner auf: {pfad}").format(pfad=eingabe.ordner),
                ))
        for kind in eingabe.kinder:
            zeilen.append((_HINEIN, kind, f"    ↳ {kind.name}", tr("Hineinspringen: {pfad}").format(pfad=kind)))
        if not zeilen:
            self._zeige_hinweis(tr("Pfad nicht gefunden") if self._pfad_oeffnen else tr("Ordner nicht gefunden"))
            return
        self.liste.clear()
        for aktion, pfad, text, tooltip in zeilen:
            item = QListWidgetItem(text)
            item.setData(_ROLLE_PFAD, str(pfad))
            item.setData(_ROLLE_AKTION, aktion)
            item.setToolTip(tooltip)
            self.liste.addItem(item)
        self._pfad_zeilen = [(aktion, pfad) for aktion, pfad, _text, _tooltip in zeilen]
        self.liste.setCurrentRow(0)
        self._liste_zeigen()

    def _unter_wurzel(self, pfad: Path) -> bool:
        """Liegt der Ordner in einer der Wurzeln (dann kann der Baum ihn zeigen)?"""
        for wurzel in self._wurzeln():
            try:
                pfad.relative_to(wurzel)
                return True
            except ValueError:
                continue
        return False

    def _pfad_zeile_ausfuehren(self, aktion: str, pfad: Path):
        if aktion == _HINEIN:
            text = str(pfad)
            self.eingabe.setText(text if text.endswith(os.sep) else text + os.sep)
            self.eingabe.setFocus()
        elif aktion == _HINZUFUEGEN:
            self.zuruecksetzen()
            self.hinzufuegen_gewuenscht.emit(pfad)
            self.beendet.emit()
        else:
            self._waehlen(pfad)

    def _zeige_hinweis(self, text: str):
        self.liste.clear()
        item = QListWidgetItem(text)
        item.setFlags(Qt.ItemFlag.NoItemFlags)
        self.liste.addItem(item)
        self._liste_zeigen()

    def _liste_zeigen(self):
        zeilen = min(max(self.liste.count(), 1), self.ZEILEN_MAX)
        hoehe = zeilen * self.liste.sizeHintForRow(0) + 2 * self.liste.frameWidth() + 2
        self.liste.setFixedHeight(hoehe)
        if self._schwebend:
            fenster = self.window()
            if self.liste.parent() is not fenster:
                self.liste.setParent(fenster)
            self.liste.setFixedWidth(max(self.width(), 320))
            self.liste.move(self.mapTo(fenster, self.eingabe.rect().bottomLeft()))
            self.liste.raise_()
        self.liste.setVisible(True)

    # -------------------------------------------------------- Ordnerdialog
    def _ordner_einfaerben(self):
        """Ordner-Symbol in der Textfarbe des aktiven Schemas (#635)."""
        if self.dialog_aktion is not None:
            self.dialog_aktion.setIcon(ordner_symbol(14))

    def ordnerdialog_oeffnen(self):
        """Ordnerdialog des Systems; der gewaehlte Ordner gilt als Treffer, Abbrechen aendert nichts (#635)."""
        start = (self._dialog_start() if self._dialog_start else "") or self._letzter_dialog_ordner
        gewaehlt = QFileDialog.getExistingDirectory(self.window(), tr("Ordner auswählen"), start or "")
        if not gewaehlt:
            self.eingabe.setFocus()
            return
        self._letzter_dialog_ordner = gewaehlt
        self._waehlen(Path(gewaehlt))

    # ------------------------------------------------------------- Auswahl
    def _on_item_geklickt(self, item: QListWidgetItem):
        pfad = item.data(_ROLLE_PFAD)
        aktion = item.data(_ROLLE_AKTION)
        if pfad and aktion:
            self._pfad_zeile_ausfuehren(aktion, Path(pfad))
        elif pfad:
            self._waehlen(Path(pfad))

    def _waehlen(self, pfad: Path):
        self.zuruecksetzen()
        self.treffer_gewaehlt.emit(pfad)
        self.beendet.emit()

    def zuruecksetzen(self):
        """Leert Feld und Liste und bricht eine laufende Suche ab."""
        self._abbrechen()
        self._timer.stop()
        self._treffer = []
        self._pfad_zeilen = []
        self.eingabe.clear()
        self.liste.clear()
        self.liste.setVisible(False)

    def fokus_setzen(self):
        indizes_vorwaermen(self._wurzeln())
        self.eingabe.setFocus()
        self.eingabe.selectAll()

    # --------------------------------------------------------- Tastatur/Fokus
    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj is self.eingabe:
            if event.type() == QEvent.Type.FocusIn:
                # Ordner schon einlesen, waehrend getippt wird
                indizes_vorwaermen(self._wurzeln())
            elif event.type() == QEvent.Type.KeyPress:
                taste = event.key()
                if taste == Qt.Key.Key_Escape:
                    self.zuruecksetzen()
                    self.beendet.emit()
                    return True
                if taste in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    self._enter()
                    return True
                anzahl = len(self._treffer) or len(self._pfad_zeilen)
                if taste in (Qt.Key.Key_Down, Qt.Key.Key_Up) and anzahl:
                    zeile = self.liste.currentRow() + (1 if taste == Qt.Key.Key_Down else -1)
                    self.liste.setCurrentRow(max(0, min(zeile, anzahl - 1)))
                    return True
            elif event.type() == QEvent.Type.FocusOut and self._schwebend:
                if event.reason() not in (
                    Qt.FocusReason.ActiveWindowFocusReason,
                    Qt.FocusReason.PopupFocusReason,
                ):
                    self.zuruecksetzen()
                    self.beendet.emit()
        return super().eventFilter(obj, event)

    def _enter(self):
        """Enter: markierter Treffer (sonst der erste); noch kein Ergebnis -> sobald eins da ist."""
        if self._timer.isActive() or self._netz_timer.isActive():
            self._timer.stop()
            self._netz_timer.stop()
            self._suchen()
        if self._netz_laeuft:
            self._enter_vorgemerkt = True  # Netzwerkpfad wird noch geprueft (#532)
        elif self._pfad_zeilen:
            zeile = max(self.liste.currentRow(), 0)
            self._pfad_zeile_ausfuehren(*self._pfad_zeilen[min(zeile, len(self._pfad_zeilen) - 1)])
        elif self._treffer:
            zeile = max(self.liste.currentRow(), 0)
            self._waehlen(self._treffer[min(zeile, len(self._treffer) - 1)].pfad)
        elif not self.vollstaendig:
            self._enter_vorgemerkt = True  # Index liest noch ein: ersten Treffer nehmen
