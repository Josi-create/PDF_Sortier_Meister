"""Issue #384: Die Knopfzeile ueber dem Treffer bricht um, statt die rechte Seite breit zu druecken."""
from __future__ import annotations

from PyQt6.QtCore import QRect
from PyQt6.QtWidgets import QPushButton, QWidget

from src.gui.umbruch_layout import UmbruchLayout


def test_umbruch_statt_mindestbreite(qtbot):
    w = QWidget()
    qtbot.addWidget(w)
    lay = UmbruchLayout(w)
    knoepfe = [QPushButton(t, w) for t in ("Mail öffnen", "Pfad kopieren", "PDF-Anhänge in den Scan-Ordner legen")]
    for k in knoepfe:
        lay.addWidget(k)
    breiten = [k.sizeHint().width() for k in knoepfe]
    alle = sum(breiten) + 2 * lay.spacing()

    assert lay.count() == 3 and lay.indexOf(knoepfe[1]) == 1
    assert lay.minimumSize().width() == max(breiten)          # nicht die Summe
    assert lay.zeilen(alle) == 1 and lay.zeilen(alle - 1) == 2
    assert lay.zeilen(max(breiten)) == 2                      # die zwei kurzen passen nebeneinander
    assert lay.zeilen(breiten[1]) == 3
    assert lay.heightForWidth(alle - 1) > lay.heightForWidth(alle)

    lay.setGeometry(QRect(0, 0, alle - 1, 200))
    assert knoepfe[0].y() == knoepfe[1].y() < knoepfe[2].y() and knoepfe[2].x() == 0

    # verborgene Knoepfe nehmen keinen Platz ein
    knoepfe[2].setVisible(False)
    assert lay.zeilen(alle - 1) == 1
    assert lay.minimumSize().width() == max(breiten[:2])
