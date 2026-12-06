"""Issue #531: Fehlende Pruefsummen im Suchindex nachtragen (nur Dateien gleicher Groesse).

Ein aelterer Index hat fast keine Pruefsummen, weil der Lauf sie nur beim Neulesen
schrieb. Hier wird so ein Index nachgebaut (Pruefsummen geloescht) und geprueft,
dass der naechste volle Lauf sie fuer Dateien gleicher Groesse nachtraegt. Namen
sind erfunden.
"""
from __future__ import annotations

import os
import shutil

import helfer_suche as h
from src.core.duplikate import doppelte_im_index
from src.search import db, plattform
from src.search.indexer import Indexer
from src.search.suchindex import Suchindex


def _lauf(konfig, **kw) -> dict:
    ix = Indexer(konfig, synchron=True)
    assert ix.lauf(**kw) == 0
    return ix.stat


def _alter_index(konfig) -> None:
    """Wie ein gewachsener Index: keine Pruefsummen."""
    con = db.verbinde(konfig.db_datei)
    con.execute("UPDATE dokumente SET pruefsumme = NULL, pruefsumme_stand = NULL")
    con.commit()
    con.close()


def _summen(konfig) -> dict[str, str | None]:
    con = db.verbinde(konfig.db_datei, nur_lesen=True)
    try:
        return {os.path.basename(r[0]): r[1] for r in con.execute("SELECT pfad, pruefsumme FROM dokumente")}
    finally:
        con.close()


def _ablage(tmp_path):
    haus = tmp_path / "Haus"
    steuer = tmp_path / "Steuer"
    haus.mkdir()
    steuer.mkdir()
    rechnung = h.pdf_mit_text(haus / "Rechnung Dachdecker.pdf", ["Rechnung Max Mustermann"])
    os.utime(rechnung, (1_700_000_000, 1_700_000_000))
    kopie = steuer / "Dachdecker.pdf"
    shutil.copyfile(rechnung, kopie)
    os.utime(kopie, (1_750_000_000, 1_750_000_000))
    h.pdf_mit_text(haus / "Brief.pdf", ["Sehr geehrte Frau Musterfrau, ein ganz anderer und laengerer Text"])
    (steuer / "Notiz.md").write_text("Einzelstueck", encoding="utf-8")
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(haus), str(steuer)])
    return konfig, rechnung, kopie


def test_alter_index_bekommt_pruefsummen_und_die_liste_zeigt_doppelte_pdfs(tmp_path):
    konfig, rechnung, kopie = _ablage(tmp_path)
    _lauf(konfig)
    _alter_index(konfig)
    idx = Suchindex(konfig)
    assert idx.doppelte_kandidaten() == []          # vorher: die doppelten PDFs fehlen in der Liste

    stat = _lauf(konfig)

    assert stat["pruefsumme_nachgetragen"] == 2 and stat["gelesen"] == 0
    summen = _summen(konfig)
    # Nur die beiden gleich grossen Dateien; Einzelstuecke bleiben ohne (keine Zweitdatei ihrer Groesse)
    assert summen["Rechnung Dachdecker.pdf"] and summen["Rechnung Dachdecker.pdf"] == summen["Dachdecker.pdf"]
    assert summen["Brief.pdf"] is None and summen["Notiz.md"] is None
    gruppen, veraltet = doppelte_im_index(idx.doppelte_kandidaten())
    assert [[str(p) for p in g] for g in gruppen] == [[str(rechnung), str(kopie)]]
    assert veraltet == 0
    # Beim naechsten Lauf ist nichts mehr offen
    assert _lauf(konfig)["pruefsumme_nachgetragen"] == 0


def test_nur_online_vorhandene_dateien_werden_nicht_gelesen(tmp_path, monkeypatch):
    konfig, rechnung, kopie = _ablage(tmp_path)
    _lauf(konfig)
    _alter_index(konfig)
    gelesen = []
    from src.core import duplikate

    orig = duplikate.pruefsumme
    monkeypatch.setattr(duplikate, "pruefsumme", lambda p: gelesen.append(str(p)) or orig(p))
    # Die Kopie liegt nur noch als Platzhalter in der Cloud; Groesse/Aenderungszeit bleiben gleich
    monkeypatch.setattr(plattform, "nur_cloud", lambda st: st.st_mtime_ns == os.stat(kopie).st_mtime_ns)

    stat = _lauf(konfig)

    assert str(kopie) not in gelesen and str(rechnung) in gelesen
    assert stat["pruefsumme_nachgetragen"] == 1 and stat["pruefsumme_uebersprungen"] == 1
    assert _summen(konfig)["Dachdecker.pdf"] is None


def test_nachtragen_ist_unterbrechbar_und_setzt_beim_naechsten_lauf_fort(tmp_path, monkeypatch):
    konfig, rechnung, kopie = _ablage(tmp_path)
    _lauf(konfig)
    _alter_index(konfig)
    from src.search import indexer

    zaehler = {"n": 0}
    orig = Indexer._zeit_pruefen

    def zeit_pruefen(self):
        if self.phase == "Prüfsummen ergänzen":
            zaehler["n"] += 1
            if zaehler["n"] == 2:
                raise indexer.Abbruch("angehalten")
        return orig(self)

    monkeypatch.setattr(Indexer, "_zeit_pruefen", zeit_pruefen)
    assert Indexer(konfig, synchron=True).lauf() == 1
    assert sum(1 for v in _summen(konfig).values() if v) == 1      # eine geschafft, die bleibt
    monkeypatch.setattr(Indexer, "_zeit_pruefen", orig)
    assert _lauf(konfig)["pruefsumme_nachgetragen"] == 1


def test_vorranglauf_traegt_nichts_nach(tmp_path):
    konfig, _rechnung, _kopie = _ablage(tmp_path)
    konfig.prioritaet = [str(tmp_path / "Haus")]
    _lauf(konfig)
    _alter_index(konfig)
    assert _lauf(konfig, nur_prioritaet=True)["pruefsumme_nachgetragen"] == 0
    assert not any(_summen(konfig).values())
