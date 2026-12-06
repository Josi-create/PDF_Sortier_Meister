"""Issue #540: Termine aus Schreiben im Chat als Knopf „In den Kalender“ statt ICS-Text.

Werkzeug ``vorschlag_termin``: geprueft, nichts ausgefuehrt, mehrere Termine je Dokument
(nur derselbe Tag ersetzt den frueheren). Die Termin-Angaben nennen Dokument, Ordner und,
falls errechnet, woraus. Der Prompt verbietet ICS-Text.
"""
from __future__ import annotations

from src.core import fristen
from src.rag.prompts import build_system_prompt_werkzeuge
from src.rag.werkzeug_kern import Vorschlag, vorschlag_aufnehmen
from tests.test_rag_vorschlaege import _aufruf, _dateien, welt  # noqa: F401 - Fixture


def _termine(kasten) -> list[Vorschlag]:
    return [v for v in kasten.vorschlaege if v.art == "termin"]


def test_werkzeug_ist_beschrieben_und_im_prompt():
    from src.rag.werkzeuge import Werkzeugkasten
    from src.utils.config import ChatConfig

    termin = next(w for w in Werkzeugkasten(None, ChatConfig()).definitionen() if w.name == "vorschlag_termin")
    assert {"dokument", "datum", "titel", "errechnet_aus", "begruendung"} <= set(termin.parameter["properties"])
    assert set(termin.parameter["required"]) == {"datum", "titel", "begruendung"}
    assert "nichts aus" in termin.beschreibung and "ICS" in termin.beschreibung
    prompt = build_system_prompt_werkzeuge(6)
    assert "vorschlag_termin" in prompt and "nie ICS" in prompt


def test_zwei_termine_zum_selben_dokument_bleiben_beide(welt):
    kasten = welt["kasten"]
    vorher = _dateien(welt["tmp"])

    erg1 = _aufruf(kasten, "vorschlag_termin", datum="2026-12-31", titel="Stadtwerke: Vertrag endet",
                   begruendung="Zählerstand melden, Kundennummer 4711")
    erg2 = _aufruf(kasten, "vorschlag_termin", datum="2027-02-11", titel="Stadtwerke: Schlussrechnung fällig",
                   errechnet_aus="sechs Wochen nach Vertragsende 31.12.2026",
                   begruendung="Schlussrechnung muss da sein")

    assert erg1.startswith("Vorschlag notiert") and erg2.startswith("Vorschlag notiert")
    assert "31.12.2026" in erg1
    termine = _termine(kasten)
    assert [t.datum for t in termine] == ["2026-12-31", "2027-02-11"]
    assert termine[0].quelle == str(welt["neu"]) and termine[1].errechnet.startswith("sechs Wochen")
    assert _dateien(welt["tmp"]) == vorher  # nichts ausgefuehrt


def test_gleicher_tag_ersetzt_den_frueheren(welt):
    kasten = welt["kasten"]
    _aufruf(kasten, "vorschlag_termin", datum="31.12.2026", titel="Alt", begruendung="x")
    _aufruf(kasten, "vorschlag_termin", datum="2026-12-31", titel="Neu", begruendung="y")
    assert [(t.datum, t.titel) for t in _termine(kasten)] == [("2026-12-31", "Neu")]


def test_termin_auch_fuer_dokumente_ausserhalb_der_zielordner(welt):
    """Ein Termin aendert nichts an der Datei - anders als Verschieben auch fuer fremde Ordner."""
    kasten = welt["kasten"]
    erg = _aufruf(kasten, "kalender", dokument="D3", datum="2027-01-15", titel="Frist", begruendung="z")
    assert erg.startswith("Vorschlag notiert"), erg
    assert _termine(kasten)[0].quelle == str(welt["fremd"])


def test_ungueltige_termine_sind_fehler(welt):
    kasten = welt["kasten"]
    assert _aufruf(kasten, "vorschlag_termin", datum="2026-02-30", titel="X", begruendung="y").startswith("Fehler")
    assert _aufruf(kasten, "vorschlag_termin", datum="morgen", titel="X", begruendung="y").startswith("Fehler")
    assert _aufruf(kasten, "vorschlag_termin", datum="2026-12-31", titel="  ", begruendung="y").startswith("Fehler")
    assert _aufruf(kasten, "vorschlag_termin", titel="X", begruendung="y").startswith("Fehler")
    assert _termine(kasten) == []


def test_langer_titel_wird_gekuerzt(welt):
    kasten = welt["kasten"]
    _aufruf(kasten, "vorschlag_termin", datum="2026-12-31", titel="A" * 300, begruendung="y")
    assert len(_termine(kasten)[0].titel) == 100


def test_vorschlag_aufnehmen_trennt_termine_nach_tag():
    liste: list[Vorschlag] = []
    vorschlag_aufnehmen(liste, Vorschlag("termin", "/x/a.pdf", datum="2026-12-31", titel="A"))
    vorschlag_aufnehmen(liste, Vorschlag("termin", "/x/a.pdf", datum="2027-02-11", titel="B"))
    vorschlag_aufnehmen(liste, Vorschlag("metadaten", "/x/a.pdf", felder={"steuerjahr": "2026"}))
    vorschlag_aufnehmen(liste, Vorschlag("termin", "/x/a.pdf", datum="2026-12-31", titel="C"))
    assert [(v.art, v.titel) for v in liste] == [("termin", "C"), ("termin", "B"), ("metadaten", "")]


def test_chat_termin_beschreibung_und_ics(tmp_path):
    pdf = tmp_path / "Ablage" / "Kündigung.pdf"
    termin = fristen.chat_termin("2027-02-11", "Schlussrechnung fällig", str(pdf), "Rechnung muss da sein",
                                 "sechs Wochen nach Vertragsende 31.12.2026")
    assert termin["frist"] == "2027-02-11" and termin["titel"] == "Schlussrechnung fällig"
    assert termin["beschreibung"].splitlines() == [
        "Rechnung muss da sein",
        "Errechnet aus: sechs Wochen nach Vertragsende 31.12.2026",
        "Dokument: Kündigung.pdf",
        f"Ordner: {pdf.parent}",
    ]
    ics = fristen.ics_inhalt(termin["frist"], termin["titel"], termin["beschreibung"], termin["kennung"])
    assert "DTSTART;VALUE=DATE:20270211" in ics and "TRIGGER:-PT15H" in ics
    # zwei Termine am selben Tag zum selben Dokument bekommen verschiedene UIDs
    andere = fristen.chat_termin("2027-02-11", "Anderes", str(pdf))
    uid = [z for z in ics.splitlines() if z.startswith("UID:")]
    uid2 = [z for z in fristen.ics_inhalt(andere["frist"], andere["titel"], kennung=andere["kennung"]).splitlines()
            if z.startswith("UID:")]
    assert uid != uid2
