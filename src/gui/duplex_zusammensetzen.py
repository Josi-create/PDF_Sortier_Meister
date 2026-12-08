"""Vorder- und Rückseiten aus zwei einseitigen Scans zusammensetzen (Issue #492).

Wer beidseitig bedruckte Blätter mit einem Einzug scannt, der nur eine Seite
liest, legt den Stapel zweimal ein: erst alle Vorderseiten, dann den gewendeten
Stapel. Heraus kommen zwei PDFs (Seiten 1, 3, 5 und 6, 4, 2). Sind genau diese
zwei PDFs markiert, bietet das Kontextmenü der Kachel "Vorder- und Rückseiten
zusammensetzen…" an.

Das Fenster zeigt die Seiten in der neuen Reihenfolge als Miniaturen und fragt,
welche Datei die Vorderseiten enthält (vorbelegt: die zuerst gescannte, siehe
``_zuerst_gescannt_zuerst``) und ob die
Rückseiten in umgekehrter Reihenfolge gescannt wurden (vorbelegt: ja). Hat die
Rückseiten-Datei mehr Seiten als die andere, lässt sich nichts zusammensetzen.

Das Ergebnis ist eine neue PDF im selben Ordner (``src.core.pdf_seiten``);
danach kommt dieselbe Rückfrage wie beim Zusammenfügen, ob die beiden
Einzel-PDFs in den Papierkorb sollen (Strg+Z holt sie zurück).

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import logging
import re
import sys
from pathlib import Path

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QIcon, QImage, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QRadioButton,
    QVBoxLayout,
)

from src.core import pdf_seiten
from src.core.pdf_rotate import DrehenNichtMoeglich
from src.gui.farben import qfarbe, stil
from src.i18n import tr

logger = logging.getLogger(f"pdf_sortier_meister.{__name__}")

BILD_BREITE = 150
BILD_HOEHE = 200


def namenszusatz() -> str:
    """Zusatz an den Namen der Vorderseiten-Datei für die neue Datei (übersetzt, Issue #562)."""
    return tr("_beidseitig")


def _nummer_entscheidet(a: Path, b: Path) -> int:
    """-1, wenn ``a`` vor ``b`` gescannt wurde, 1 umgekehrt, 0 wenn der Name nichts sagt.

    Unterscheiden sich die beiden Namen nur in einer Zahl (``scan_0052``, ``scan_0053``),
    kam die kleinere Zahl zuerst aus dem Scanner (Issue #563).
    """
    teile_a = re.split(r"(\d+)", a.stem.casefold())
    teile_b = re.split(r"(\d+)", b.stem.casefold())
    if len(teile_a) != len(teile_b):
        return 0
    verschieden = [i for i, (x, y) in enumerate(zip(teile_a, teile_b)) if x != y]
    if len(verschieden) != 1 or verschieden[0] % 2 == 0:  # gerade Stellen sind Text, ungerade Zahlen
        return 0
    x, y = int(teile_a[verschieden[0]]), int(teile_b[verschieden[0]])
    return (x > y) - (x < y)


def _erstellzeit(pfad: Path) -> float | None:
    """Erstellzeit der Datei, falls das System sie kennt (Windows, macOS); sonst ``None``."""
    try:
        st = pfad.stat()
    except OSError:
        return None
    geburt = getattr(st, "st_birthtime", None)
    if geburt is not None:
        return geburt
    if sys.platform == "win32":  # vor Python 3.12 steht die Erstellzeit unter Windows in st_ctime
        return st.st_ctime
    return None  # Linux: st_ctime ist die Zeit der letzten Statusänderung, keine Erstellzeit


def _aenderungszeit(pfad: Path) -> float:
    try:
        return pfad.stat().st_mtime
    except OSError:
        return 0.0


def _zuerst_gescannt_zuerst(pdfs: list[Path]) -> list[Path]:
    """Die zuerst gescannte Datei nach vorn (Issue #563).

    Reihenfolge der Kriterien: 1. eine Zahl, in der sich sonst gleiche Namen unterscheiden,
    2. die Erstellzeit, 3. die Änderungszeit. Die Änderungszeit allein kippt, sobald das Programm
    eine der Dateien neu speichert (z. B. die Textebene nach der Texterkennung). Bei Gleichstand
    bleibt die Reihenfolge der Auswahl.
    """
    if len(pdfs) != 2:
        return sorted(pdfs, key=_aenderungszeit)
    a, b = pdfs
    entscheid = _nummer_entscheidet(a, b)
    if entscheid == 0:
        zeit_a, zeit_b = _erstellzeit(a), _erstellzeit(b)
        if zeit_a is not None and zeit_b is not None and zeit_a != zeit_b:
            entscheid = -1 if zeit_a < zeit_b else 1
    if entscheid == 0:
        zeit_a, zeit_b = _aenderungszeit(a), _aenderungszeit(b)
        entscheid = (zeit_a > zeit_b) - (zeit_a < zeit_b)
    return [b, a] if entscheid > 0 else [a, b]


class DuplexDialog(QDialog):
    """Fragt Vorderseiten-Datei, Scanrichtung und Namen; ``wahl()`` liefert das Ergebnis."""

    def __init__(self, pdfs: list[Path], parent=None):
        super().__init__(parent)
        self.pdfs = _zuerst_gescannt_zuerst([Path(p) for p in pdfs])
        self._docs: dict[Path, object] = {}
        self._bilder: dict[tuple[Path, int], QPixmap] = {}
        self._offen: list[QListWidgetItem] = []  # Einträge, deren Miniatur noch fehlt
        self._name_von_hand = False

        self.setWindowTitle(tr("Vorder- und Rückseiten zusammensetzen"))
        self.setModal(True)
        self.resize(900, 640)

        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        kopf = QLabel(tr(
            "Für Blätter, die beidseitig bedruckt sind und in zwei Durchgängen gescannt wurden: "
            "erst alle Vorderseiten, dann der gewendete Stapel. Unten siehst du die Seiten in der "
            "neuen Reihenfolge. Die beiden Dateien selbst werden nicht geändert."
        ))
        kopf.setWordWrap(True)
        layout.addWidget(kopf)

        self._oeffnen()
        layout.addWidget(QLabel(tr("Welche Datei enthält die Vorderseiten?")))
        self.wahl_knoepfe: list[QRadioButton] = []
        for pfad in self.pdfs:
            knopf = QRadioButton(tr("{name} ({anzahl} Seite(n))").format(
                name=pfad.name.replace("&", "&&"),  # sonst macht Qt aus "&" ein Tastenkürzel
                anzahl=self._seitenzahl(pfad)))
            knopf.toggled.connect(self._vorderseite_gewechselt)
            self.wahl_knoepfe.append(knopf)
            layout.addWidget(knopf)

        self.umgekehrt = QCheckBox(tr("Rückseiten wurden in umgekehrter Reihenfolge gescannt"))
        self.umgekehrt.setToolTip(tr(
            "Der übliche Fall: Der Stapel wurde gewendet, die Rückseite des letzten Blattes kam zuerst."))
        self.umgekehrt.setChecked(True)
        self.umgekehrt.toggled.connect(lambda _an: self._neu_reihen())
        layout.addWidget(self.umgekehrt)

        self.liste = QListWidget(self)
        self.liste.setViewMode(QListView.ViewMode.IconMode)
        self.liste.setMovement(QListView.Movement.Static)
        self.liste.setResizeMode(QListView.ResizeMode.Adjust)
        self.liste.setWrapping(True)
        self.liste.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.liste.setIconSize(QSize(BILD_BREITE, BILD_HOEHE))
        self.liste.setGridSize(QSize(BILD_BREITE + 24, BILD_HOEHE + 40))
        self.liste.setUniformItemSizes(True)
        self.liste.setWordWrap(True)
        layout.addWidget(self.liste, 1)

        self.stand = QLabel("")
        self.stand.setWordWrap(True)
        layout.addWidget(self.stand)

        zeile = QHBoxLayout()
        zeile.addWidget(QLabel(tr("Name der neuen Datei:")))
        self.name = QLineEdit()
        self.name.textEdited.connect(self._name_getippt)
        self.name.textChanged.connect(lambda _text: self._knopf_zeigen())
        zeile.addWidget(self.name, 1)
        layout.addLayout(zeile)

        self.knoepfe = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.knoepfe.button(QDialogButtonBox.StandardButton.Ok).setText(tr("Zusammensetzen"))
        self.knoepfe.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Abbrechen"))
        self.knoepfe.accepted.connect(self.accept)
        self.knoepfe.rejected.connect(self.reject)
        layout.addWidget(self.knoepfe)

        self._lader = QTimer(self)
        self._lader.setInterval(0)  # Miniaturen nach und nach: das Fenster steht sofort
        self._lader.timeout.connect(self._naechste_laden)

        self._moeglich = False
        self.wahl_knoepfe[0].setChecked(True)  # löst das erste Reihen aus

    # --- Dateien ---

    def _oeffnen(self) -> None:
        import pymupdf

        for pfad in self.pdfs:
            try:
                self._docs[pfad] = pymupdf.open(str(pfad))
            except Exception as e:  # noqa: BLE001 - dann ohne Miniaturen, 0 Seiten
                logger.warning("Zusammensetzen: %s nicht lesbar (%s)", pfad.name, e)

    def _seitenzahl(self, pfad: Path) -> int:
        doc = self._docs.get(pfad)
        return doc.page_count if doc is not None else 0

    def vorder(self) -> Path:
        return self.pdfs[1] if self.wahl_knoepfe[1].isChecked() else self.pdfs[0]

    def rueck(self) -> Path:
        return self.pdfs[0] if self.wahl_knoepfe[1].isChecked() else self.pdfs[1]

    # --- Anzeige ---

    def _vorderseite_gewechselt(self, an: bool) -> None:
        if not an:  # jeder Wechsel meldet sich zweimal (aus und an)
            return
        if not self._name_von_hand:
            self.name.setText(f"{self.vorder().stem}{namenszusatz()}.pdf")
        self._neu_reihen()

    def _name_getippt(self, _text: str) -> None:
        self._name_von_hand = True

    def reihenfolge(self) -> list[tuple[Path, int]]:
        """``(Datei, Seite dort)`` je Seite des neuen Dokuments; leer, wenn es so nicht geht."""
        vorder, rueck = self.vorder(), self.rueck()
        try:
            folge = pdf_seiten.duplex_reihenfolge(
                self._seitenzahl(vorder), self._seitenzahl(rueck), self.umgekehrt.isChecked())
        except ValueError:
            return []
        return [(vorder if quelle == pdf_seiten.VORDER else rueck, nr) for quelle, nr in folge]

    def _neu_reihen(self) -> None:
        if not hasattr(self, "_lader"):
            return  # der Aufbau des Fensters läuft noch
        vorder, rueck = self.vorder(), self.rueck()
        folge = self.reihenfolge()
        self._moeglich = bool(folge)
        self.liste.clear()
        self._offen = []
        for neu, (pfad, nr) in enumerate(folge, start=1):
            ist_vorder = pfad == vorder
            item = QListWidgetItem(
                tr("Seite {nr} – Vorderseite").format(nr=neu) if ist_vorder
                else tr("Seite {nr} – Rückseite").format(nr=neu))
            item.setData(Qt.ItemDataRole.UserRole, (pfad, nr))
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            item.setToolTip(tr("Seite {nr} aus {name}").format(nr=nr, name=pfad.name))
            item.setIcon(QIcon(self._flaeche(self._bilder.get((pfad, nr)))))
            self.liste.addItem(item)
            if (pfad, nr) not in self._bilder:
                self._offen.append(item)
        if self._offen:
            self._lader.start()
        else:
            self._lader.stop()

        anzahl_v, anzahl_r = self._seitenzahl(vorder), self._seitenzahl(rueck)
        if self._moeglich:
            stil(self.stand, "color: $grau_66;")
            text = tr("{anzahl} Seite(n) im neuen Dokument").format(anzahl=len(folge))
            if anzahl_r < anzahl_v:
                text += " · " + tr("{anzahl} Blatt am Ende ohne Rückseite").format(anzahl=anzahl_v - anzahl_r)
            self.stand.setText(text)
        else:
            stil(self.stand, "color: $rot;")
            self.stand.setText(tr(
                "So geht es nicht: {rueck} hat mehr Seiten ({anzahl_r}) als {vorder} ({anzahl_v}). "
                "Die Datei mit den Rückseiten darf höchstens so viele Seiten haben wie die mit den "
                "Vorderseiten. Wähle oben die andere Datei als Vorderseiten."
            ).format(rueck=rueck.name, anzahl_r=anzahl_r, vorder=vorder.name, anzahl_v=anzahl_v))
        self._knopf_zeigen()

    def _knopf_zeigen(self) -> None:
        if hasattr(self, "knoepfe"):
            self.knoepfe.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
                self._moeglich and bool(self.name.text().strip()))

    def _flaeche(self, bild: QPixmap | None) -> QPixmap:
        """Miniatur auf gleich großer Fläche mit Rand (eine weiße Seite wäre sonst nicht zu sehen)."""
        if bild is None or bild.isNull():
            bild = QPixmap(BILD_BREITE, BILD_HOEHE)  # Platzhalter, bis die Seite geladen ist
            bild.fill(qfarbe("weiss"))
        else:
            bild = bild.scaled(BILD_BREITE, BILD_HOEHE, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
        flaeche = QPixmap(BILD_BREITE, BILD_HOEHE)
        flaeche.fill(Qt.GlobalColor.transparent)
        maler = QPainter(flaeche)
        blatt = bild.rect().translated((BILD_BREITE - bild.width()) // 2, (BILD_HOEHE - bild.height()) // 2)
        maler.drawPixmap(blatt.topLeft(), bild)
        maler.setPen(QPen(qfarbe("grau_aa"), 1))
        maler.drawRect(blatt.adjusted(0, 0, -1, -1))
        maler.end()
        return flaeche

    def _seitenbild(self, pfad: Path, nr: int) -> QPixmap | None:
        try:
            import pymupdf

            page = self._docs[pfad][nr - 1]
            faktor = (BILD_HOEHE * 1.5) / max(page.rect.height, page.rect.width, 1)
            pix = page.get_pixmap(matrix=pymupdf.Matrix(faktor, faktor), alpha=False)
            bild = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
            return QPixmap.fromImage(bild.copy())
        except Exception as e:  # noqa: BLE001 - ohne Bild bleibt der Platzhalter
            logger.debug("Zusammensetzen: Seite %s von %s ohne Miniatur (%s)", nr, pfad.name, e)
            return None

    def _naechste_laden(self) -> None:
        if not self._offen:
            self._lader.stop()
            return
        item = self._offen.pop(0)
        pfad, nr = item.data(Qt.ItemDataRole.UserRole)
        bild = self._seitenbild(pfad, nr)
        if bild is not None:
            self._bilder[(pfad, nr)] = bild
            item.setIcon(QIcon(self._flaeche(bild)))
        if not self._offen:
            self._lader.stop()

    def alle_laden(self) -> None:
        """Alle noch fehlenden Miniaturen sofort laden (Tests)."""
        while self._offen:
            self._naechste_laden()

    # --- Ergebnis ---

    def wahl(self) -> tuple[Path, Path, bool, str]:
        """``(Vorderseiten-Datei, Rückseiten-Datei, umgekehrt, Name der neuen Datei)``."""
        return self.vorder(), self.rueck(), self.umgekehrt.isChecked(), self.name.text().strip()

    def done(self, r: int) -> None:  # noqa: D401 - Qt-API
        # Die Dateien freigeben (Windows sperrt geöffnete Dateien; sie sollen danach in den Papierkorb können)
        self._lader.stop()
        self._offen = []
        for doc in self._docs.values():
            try:
                doc.close()
            except Exception:  # noqa: BLE001
                pass
        self._docs = {}
        super().done(r)


# --- Anbindung an das Hauptfenster ---

def _dialog(main, pdfs: list[Path]) -> tuple[Path, Path, bool, str] | None:
    """Zeigt das Fenster; liefert die Wahl oder ``None`` bei Abbruch. Tests ersetzen diese Funktion."""
    dialog = DuplexDialog(pdfs, parent=main)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return dialog.wahl()


def zusammensetzen(main) -> Path | None:
    """Kontextmenü "Vorder- und Rückseiten zusammensetzen…": die zwei markierten PDFs verschränken."""
    titel = tr("Vorder- und Rückseiten zusammensetzen")
    pdfs = [Path(p) for p in main.selected_pdfs if Path(p).suffix.lower() == ".pdf"]
    if len(pdfs) != 2:
        QMessageBox.information(main, titel, tr("Bitte genau 2 PDFs mit Ctrl+Klick auswählen."))
        return None
    from src.gui.nicht_lesbar import melden_falls_nicht_lesbar

    if melden_falls_nicht_lesbar(main, titel, pdfs):
        return None
    for pfad in pdfs:
        try:
            pdf_seiten.seitenzahl(pfad)
        except DrehenNichtMoeglich as e:  # signiert oder verschlüsselt: wie bei "Seiten bearbeiten…"
            QMessageBox.information(main, titel, f"{pfad.name}\n\n{e}")
            return None
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(main, tr("Fehler"), tr("PDF konnte nicht geöffnet werden:\n{e}").format(e=e))
            return None

    main._wait_for_metadata_writes(pdfs)
    wahl = _dialog(main, pdfs)
    if wahl is None:
        return None
    vorder, rueck, umgekehrt, name = wahl
    name = Path(name).name  # nur ein Dateiname: das Ergebnis bleibt im Ordner der Scans
    if not name:
        return None

    main._wait_for_metadata_writes(pdfs)  # während das Fenster offen war, kann einer begonnen haben
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        ziel = main.file_manager.duplex_zusammensetzen(vorder, rueck, vorder.parent, name, umgekehrt)
    except ValueError as e:  # mehr Rückseiten als Vorderseiten: nichts wurde geändert
        QApplication.restoreOverrideCursor()
        QMessageBox.warning(main, titel, str(e))
        return None
    except Exception as e:  # noqa: BLE001
        QApplication.restoreOverrideCursor()
        QMessageBox.critical(main, tr("Fehler"), tr("Zusammensetzen fehlgeschlagen:\n{e}").format(e=e))
        return None
    QApplication.restoreOverrideCursor()

    main.selected_pdfs = []
    entfernt = main.originale_nach_zusammenfuegen([vorder, rueck], ziel)
    main.load_pdfs()
    # Das neue PDF vor allen wartenden auswerten (wie beim Zusammenfügen)
    main.pdf_cache.vorziehen(ziel, mit_ki=bool(main.config.get("llm_precache_enabled", True)))
    # Erst nach dem Neuladen: load_pdfs schreibt selbst in die Statuszeile
    if entfernt:
        main.statusbar.showMessage(
            tr(
                "Zusammengesetzt: {name}, {anzahl} Einzel-PDFs im Papierkorb (Strg+Z "
                "holt sie zurück)"
            ).format(name=ziel.name, anzahl=len(entfernt)), 6000)
    else:
        main.statusbar.showMessage(tr("Zusammengesetzt: {name}").format(name=ziel.name), 4000)
    return ziel
