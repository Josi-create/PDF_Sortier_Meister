"""Issue #469: Doppelte Dateien in der ganzen Ablage - Liste aus den Pruefsummen des Suchindex.

Der Index entsteht mit einem echten Lauf ueber tmp_path. Namen sind erfunden.
"""

from __future__ import annotations

import os
import shutil
import sqlite3

import pytest

import helfer_suche as h
from src.core import duplikate
from src.core.duplikate import Pruefsummen, bestaetigt_doppelt, doppelte_im_index, pruefsumme, stand_text
from src.core.pdf_metadata import PDFMetadata, write_metadata
from src.search import db
from src.search.indexer import Indexer
from src.search.suchindex import Suchindex


def _alter(pfad, mtime: float):
    os.utime(pfad, (mtime, mtime))
    return pfad


@pytest.fixture
def ablage(tmp_path):
    """Zwei Hauptordner; dieselbe Rechnung liegt in beiden, dazu je eine Einzeldatei."""
    haus = tmp_path / "Haus Müller"
    steuer = tmp_path / "Steuer 2026" / "Handwerker"
    haus.mkdir()
    steuer.mkdir(parents=True)
    rechnung = _alter(h.pdf_mit_text(haus / "Rechnung Dachdecker.pdf", ["Rechnung Max Mustermann"]), 1_700_000_000)
    kopie = steuer / "Dachdecker Rechnung.pdf"
    shutil.copyfile(rechnung, kopie)
    _alter(kopie, 1_750_000_000)
    h.pdf_mit_text(haus / "Brief.pdf", ["Sehr geehrte Frau Musterfrau"])
    h.pdf_mit_text(steuer / "Quittung.pdf", ["Quittung Beispiel GmbH"])
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(haus), str(tmp_path / "Steuer 2026")])
    return {"tmp": tmp_path, "haus": haus, "steuer": steuer, "rechnung": rechnung, "kopie": kopie, "konfig": konfig}


def _index(konfig) -> Suchindex:
    assert Indexer(konfig, synchron=True).lauf() == 0
    return Suchindex(konfig)


def _klein(gruppen):
    return [[str(p).lower() for p in g] for g in gruppen]


def test_gleiche_datei_in_zwei_hauptordnern_kommt_aus_dem_index(ablage):
    index = _index(ablage["konfig"])
    zeilen = index.doppelte_kandidaten()
    assert sorted(z["pfad"].lower() for z in zeilen) == sorted(
        [str(ablage["rechnung"]).lower(), str(ablage["kopie"]).lower()])

    gelesen = duplikate.summen().gerechnet
    gruppen, veraltet = doppelte_im_index(zeilen)
    assert _klein(gruppen) == [[str(ablage["rechnung"]).lower(), str(ablage["kopie"]).lower()]]  # aelteste zuerst
    assert veraltet == 0
    assert duplikate.summen().gerechnet == gelesen  # nichts neu gelesen


def test_ohne_index_und_ohne_doppelte_ist_die_liste_leer(ablage):
    assert Suchindex(ablage["konfig"]).doppelte_kandidaten() == []  # noch keine Datenbank
    ablage["kopie"].unlink()
    index = _index(ablage["konfig"])
    assert index.doppelte_kandidaten() == []
    assert doppelte_im_index([]) == ([], 0)


def test_alte_datenbank_ohne_pruefsummen_liefert_nichts():
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE dokumente (id INTEGER PRIMARY KEY, pfad TEXT, typ TEXT)")
    assert db.doppelte_kandidaten(con) == []


def test_seit_dem_indexlauf_geaendert_oder_entfernt_zaehlt_nicht(ablage):
    dritte = ablage["haus"] / "Rechnung Dachdecker (1).pdf"
    shutil.copyfile(ablage["rechnung"], dritte)
    _alter(dritte, 1_780_000_000)
    index = _index(ablage["konfig"])
    assert len(doppelte_im_index(index.doppelte_kandidaten())[0][0]) == 3

    # Eine Datei aendert sich nach dem Lauf: Der Index ist fuer sie veraltet
    with open(dritte, "ab") as f:
        f.write(b"\n% Nachtrag")
    gruppen, veraltet = doppelte_im_index(index.doppelte_kandidaten())
    assert _klein(gruppen) == [[str(ablage["rechnung"]).lower(), str(ablage["kopie"]).lower()]]
    assert veraltet == 1

    # Eine zweite verschwindet: Es bleibt keine Gruppe
    ablage["kopie"].unlink()
    assert doppelte_im_index(index.doppelte_kandidaten()) == ([], 2)


def test_abgelegte_fassung_und_ihr_original_gelten_als_gleich(ablage):
    """Issue #307: Die abgelegte PDF traegt Metadaten, ihr Original liegt in einem anderen Ordner."""
    abgelegt = ablage["steuer"] / "2026-11-01 Brief Beispiel GmbH.pdf"
    shutil.copyfile(ablage["haus"] / "Brief.pdf", abgelegt)
    assert write_metadata(abgelegt, PDFMetadata(korrespondent="Beispiel GmbH"))
    assert pruefsumme(abgelegt) != pruefsumme(ablage["haus"] / "Brief.pdf")

    gruppen, _ = doppelte_im_index(_index(ablage["konfig"]).doppelte_kandidaten())
    namen = sorted(sorted(p.name for p in g) for g in gruppen)
    assert namen == [["2026-11-01 Brief Beispiel GmbH.pdf", "Brief.pdf"],
                     ["Dachdecker Rechnung.pdf", "Rechnung Dachdecker.pdf"]]


def test_mails_bleiben_aussen_vor(ablage):
    mail = h.mail_roh("Ihre Rechnung")
    (ablage["haus"] / "Mail.eml").write_bytes(mail)
    (ablage["steuer"] / "Mail Kopie.eml").write_bytes(mail)
    index = _index(ablage["konfig"])
    con = db.verbinde(index.db_datei, nur_lesen=True)
    try:
        mails = con.execute("SELECT COUNT(*) FROM dokumente WHERE typ = 'mail' AND pruefsumme IS NOT NULL").fetchone()[0]
    finally:
        con.close()
    assert mails == 2  # sie stehen samt Pruefsumme im Index ...
    assert all(not z["pfad"].lower().endswith(".eml") for z in index.doppelte_kandidaten())  # ... zaehlen aber nicht


def test_dieselbe_datei_ueber_zwei_pfade_ist_nicht_doppelt(tmp_path):
    """Wie eine Junction (#220): zwei Schreibweisen, eine Datei. Ein Loeschen naehme sie ganz weg."""
    datei = tmp_path / "Vertrag.pdf"
    datei.write_bytes(b"%PDF-1.4 Vertrag Max Mustermann")
    zweiter_weg = tmp_path / "Wichtig" / "Vertrag.pdf"
    zweiter_weg.parent.mkdir()
    try:
        os.link(datei, zweiter_weg)
    except OSError:
        pytest.skip("Dateisystem ohne harte Verknuepfungen")
    st = datei.stat()
    zeilen = [{"pfad": str(p), "pruefsumme": pruefsumme(datei), "pruefsumme_stand": stand_text(st.st_size, st.st_mtime_ns)}
              for p in (datei, zweiter_weg)]
    assert doppelte_im_index(zeilen) == ([], 0)

    echte_kopie = tmp_path / "Archiv" / "Vertrag.pdf"
    echte_kopie.parent.mkdir()
    shutil.copy2(datei, echte_kopie)
    st2 = echte_kopie.stat()
    zeilen.append({"pfad": str(echte_kopie), "pruefsumme": pruefsumme(datei),
                   "pruefsumme_stand": stand_text(st2.st_size, st2.st_mtime_ns)})
    gruppen, _ = doppelte_im_index(zeilen)
    assert len(gruppen) == 1 and len(gruppen[0]) == 2 and echte_kopie in gruppen[0]

    # Nachpruefung: Bleibt nur der zweite Weg zur selben Datei, ist nichts bestaetigt
    assert bestaetigt_doppelt([datei], [zweiter_weg], Pruefsummen()) == []
    assert bestaetigt_doppelt([datei], [zweiter_weg, echte_kopie], Pruefsummen()) == [datei]


def test_abbrechen_beendet_die_pruefung(ablage):
    zeilen = _index(ablage["konfig"]).doppelte_kandidaten()
    stand = []
    assert doppelte_im_index(zeilen, abbrechen=lambda: True, fortschritt=lambda a, b: stand.append((a, b))) == ([], 0)
    assert stand == []
    doppelte_im_index(zeilen, fortschritt=lambda a, b: stand.append((a, b)))
    assert stand == [(1, 2), (2, 2)]


def test_nachpruefung_liest_die_dateien_wirklich(tmp_path):
    a = tmp_path / "A" / "Brief.pdf"
    b = tmp_path / "B" / "Brief.pdf"
    c = tmp_path / "C" / "Brief.pdf"
    for p in (a, b, c):
        p.parent.mkdir()
        p.write_bytes(b"%PDF-1.4 Brief an Erika Musterfrau")
    assert bestaetigt_doppelt([b, c], [a], Pruefsummen()) == [b, c]

    c.write_bytes(b"%PDF-1.4 Brief an Erika Musterfrau!")  # inzwischen geaendert
    assert bestaetigt_doppelt([b, c], [a], Pruefsummen()) == [b]

    a.unlink()  # die bleibende Datei gibt es nicht mehr
    assert bestaetigt_doppelt([b], [a], Pruefsummen()) == []
    assert bestaetigt_doppelt([b], [], Pruefsummen()) == []
    assert bestaetigt_doppelt([], [b], Pruefsummen()) == []
