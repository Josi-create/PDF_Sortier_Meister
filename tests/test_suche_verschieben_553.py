"""Issue #553: Verschieben im Programm, waehrend ein Indexlauf laeuft.

Nachgestellt: Der Lauf hat eine Datei schon in seiner Liste bzw. liest sie gerade,
da verschiebt das Programm sie und meldet es (``Suchindex.datei_verschoben``).
Bisher fand die Meldung beim ersten Lauf keinen Eintrag und tat nichts; der Lauf
trug die Datei danach unter dem alten Pfad ein (bzw. als Kopie zusaetzlich unter
dem neuen). Bei einem schon gefuellten Index raeumte der Lauf den eben
umgeschriebenen Eintrag sogar weg, weil er ihn noch unter dem alten Pfad kannte.
"""
from __future__ import annotations

import shutil
import sqlite3

from src.search import extract
from src.search.indexer import Indexer
from src.search.meldungen import IndexMeldungen
from src.search.suchindex import Suchindex
from tests import helfer_suche as h


def _lauf(konfig) -> None:
    assert Indexer(konfig, synchron=True).lauf() == 0


def _beim_lesen_verschieben(monkeypatch, konfig, name: str, ziel) -> list:
    """``extract.pdf_text`` liest die Datei und verschiebt sie danach samt Meldung (wie im Programm)."""
    orig = extract.pdf_text
    erledigt = []

    def lesen(pfad, *args, **kw):
        res = orig(pfad, *args, **kw)
        if pfad.endswith(name) and not erledigt:
            erledigt.append(None)       # die Meldung liest die Datei am neuen Ort selbst noch einmal
            neu = str(ziel / name)
            shutil.move(pfad, neu)
            erledigt[0] = Suchindex(konfig).datei_verschoben(pfad, neu)
        return res

    monkeypatch.setattr(extract, "pdf_text", lesen)
    return erledigt


def test_erster_lauf_verschieben_in_schon_durchsuchten_ordner(tmp_path, monkeypatch):
    """Befund aus dem Dreh: die Suche zeigt den alten Pfad, bis ein weiterer Lauf war."""
    ablage = tmp_path / "Ablage"
    steuer = ablage / "A Steuer 2025"      # wird vor dem Eingang durchsucht (alphabetisch)
    eingang = ablage / "Z Eingang"
    steuer.mkdir(parents=True)
    eingang.mkdir()
    alt = h.pdf_mit_text(eingang / "Beleg.pdf", ["Quittung Steuerberater"])
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(ablage)])
    erledigt = _beim_lesen_verschieben(monkeypatch, konfig, "Beleg.pdf", steuer)

    _lauf(konfig)

    # Zur Zeit der Meldung stand die Datei noch nicht im Index; die Meldung nimmt sie am neuen Ort auf
    assert erledigt == [True]
    idx = Suchindex(konfig)
    assert idx.dokument_nach_pfad(str(alt)) is None
    d = idx.dokument_nach_pfad(str(steuer / "Beleg.pdf"))
    assert d is not None and d["textstatus"] == "text" and d["pruefsumme"]
    treffer = idx.suche("Steuerberater")["treffer"]
    assert [t["pfad"] for t in treffer] == [str(steuer / "Beleg.pdf")]


def test_erster_lauf_verschieben_in_spaeter_durchsuchten_ordner(tmp_path, monkeypatch):
    """Vorrang-Ordner zuerst, Zielordner danach: kein zweiter Eintrag unter dem alten Pfad."""
    eingang = tmp_path / "Eingang"
    ablage = tmp_path / "Ablage"
    steuer = ablage / "Steuer 2025"
    eingang.mkdir()
    steuer.mkdir(parents=True)
    alt = h.pdf_mit_text(eingang / "Beleg.pdf", ["Quittung Steuerberater"])
    konfig = h.konfig_fuer(tmp_path, prioritaet=[str(eingang)], wurzeln=[str(ablage)])
    _beim_lesen_verschieben(monkeypatch, konfig, "Beleg.pdf", steuer)

    _lauf(konfig)

    idx = Suchindex(konfig)
    assert idx.dokument_nach_pfad(str(alt)) is None
    treffer = idx.suche("Steuerberater")["treffer"]
    assert [t["pfad"] for t in treffer] == [str(steuer / "Beleg.pdf")]


def test_gefuellter_index_lauf_raeumt_verschobenen_eintrag_nicht_weg(tmp_path, monkeypatch):
    """Der Lauf kannte die Datei noch unter dem alten Pfad und entfernte den umgeschriebenen Eintrag."""
    ablage = tmp_path / "Ablage"
    steuer = ablage / "A Steuer 2025"
    (ablage / "M Mitte").mkdir(parents=True)
    eingang = ablage / "Z Eingang"
    steuer.mkdir()
    eingang.mkdir()
    (ablage / "M Mitte" / "Ausloeser.md").write_text("Notiz", encoding="utf-8")
    alt = h.pdf_mit_text(eingang / "Beleg.pdf", ["Quittung Steuerberater"])
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(ablage)])
    _lauf(konfig)
    idx = Suchindex(konfig)
    assert idx.metadaten_setzen(str(alt), {"kategorie": "Steuer"}, pdf_id="p1")
    dok_id = idx.dokument_nach_pfad(str(alt))["id"]

    orig = Indexer._datei
    erledigt = []

    def datei(self, e, ext, prio):
        if e.name == "Ausloeser.md" and not erledigt:
            # Der Lauf hat "A Steuer 2025" schon hinter sich, "Z Eingang" noch vor sich
            shutil.move(str(alt), str(steuer / "Beleg.pdf"))
            erledigt.append(Suchindex(konfig).datei_verschoben(str(alt), str(steuer / "Beleg.pdf")))
        return orig(self, e, ext, prio)

    monkeypatch.setattr(Indexer, "_datei", datei)
    _lauf(konfig)

    assert erledigt == [True]
    d = idx.dokument_nach_pfad(str(steuer / "Beleg.pdf"))
    assert d is not None and d["id"] == dok_id and d["kategorie"] == "Steuer"
    assert idx.dokument_nach_pfad(str(alt)) is None
    assert idx.suche("Steuerberater")["gesamt"] == 1


def test_meldung_fuer_unbekannte_datei_nimmt_sie_am_neuen_ort_auf(tmp_path):
    """Kennt der Index die Datei noch nicht, wird sie am neuen Ort aufgenommen (unter einer Wurzel)."""
    ablage = tmp_path / "Ablage"
    ablage.mkdir()
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(ablage)])
    _lauf(konfig)
    draussen = h.pdf_mit_text(tmp_path / "Beleg.pdf", ["Quittung Steuerberater"])
    neu = ablage / "Beleg.pdf"
    shutil.move(str(draussen), str(neu))
    idx = Suchindex(konfig)
    assert idx.datei_verschoben(str(draussen), str(neu)) is True
    assert idx.dokument_nach_pfad(str(neu))["textstatus"] == "text"
    # Ausserhalb der Wurzeln bleibt es wie bisher: nichts wird aufgenommen
    weg = tmp_path / "Woanders"
    weg.mkdir()
    shutil.move(str(neu), str(weg / "Beleg.pdf"))
    assert idx.datei_verschoben(str(neu), str(weg / "Beleg.pdf")) is True     # Eintrag wandert mit
    h.pdf_mit_text(tmp_path / "Zweit.pdf", ["Anderes"])
    shutil.move(str(tmp_path / "Zweit.pdf"), str(weg / "Zweit.pdf"))
    assert idx.datei_verschoben(str(tmp_path / "Zweit.pdf"), str(weg / "Zweit.pdf")) is False
    assert idx.dokument_nach_pfad(str(weg / "Zweit.pdf")) is None


class _GesperrterIndex:
    """Index, dessen Datenbank die ersten Male gesperrt ist (Indexlauf haelt das Schreibrecht)."""

    def __init__(self, gesperrt: int) -> None:
        self.gesperrt = gesperrt
        self.aufrufe = []

    def datei_verschoben(self, alt, neu):
        self.aufrufe.append((alt, neu))
        if self.gesperrt:
            self.gesperrt -= 1
            raise sqlite3.OperationalError("database is locked")
        return True


def test_meldung_geht_bei_gesperrtem_index_nicht_verloren(monkeypatch):
    m = IndexMeldungen(quelle=None)
    monkeypatch.setattr(IndexMeldungen, "GESPERRT_WARTEN_S", (0.01, 0.01, 0.01))
    idx = _GesperrterIndex(gesperrt=2)
    assert m.melden("datei_verschoben", "a", "b", index=idx)
    assert m.warten(5)
    assert len(idx.aufrufe) == 3 and m.erledigt == 1 and m.fehler == 0
    # Dauerhaft gesperrt: nach den Wiederholungen ein Fehler im Protokoll, keine Endlosschleife
    idx = _GesperrterIndex(gesperrt=99)
    assert m.melden("datei_verschoben", "a", "b", index=idx)
    assert m.warten(5)
    assert len(idx.aufrufe) == 4 and m.fehler == 1
