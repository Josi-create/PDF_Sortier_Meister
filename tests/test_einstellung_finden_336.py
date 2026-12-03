"""Tests für #336: Passende Einstellung zur Frage im Programm-Chat finden."""
from __future__ import annotations

from src.rag.einstellung_finden import (
    EinstellungsFund,
    EinstellungsOrt,
    einstellung_finden,
    fragt_nach_einstellung,
    koennte_einstellung_sein,
)


def _orte() -> list[EinstellungsOrt]:
    return [
        EinstellungsOrt(
            "Allgemein",
            "Darstellung",
            ["Sprache der Oberfläche", "Farbschema (Hell / Dunkel)", "Sprache der KI-Vorschläge"],
        ),
        EinstellungsOrt(
            "Allgemein",
            "Scannen",
            ["Scan-Programm (Pfad)", "Nach dem Scannen automatisch in den Scan-Ordner wechseln"],
        ),
        EinstellungsOrt(
            "Erweitert",
            "Backup-Erinnerung",
            ["Alle wie viele Tage an ein Backup erinnern"],
        ),
        EinstellungsOrt(
            "Suche",
            "KI-Assistenten (MCP)",
            ["SQL-Abfragen auf der Suchdatenbank erlauben (nur lesend)"],
        ),
    ]


def test_fragt_nach_einstellung_erkennt_deutsche_und_englische_fragen():
    assert fragt_nach_einstellung("Wo stelle ich das Farbschema ein?")
    assert fragt_nach_einstellung("Where can I change the backup reminder?")
    assert not fragt_nach_einstellung("Wie scanne ich eine Rechnung?")


def test_einstellung_finden_liefert_gruppe_und_feld():
    # Frage nach dem Namen der Gruppe liefert die Gruppe selbst
    fund_gruppe = einstellung_finden("Wo kann ich eine Backup-Erinnerung einstellen?", _orte())
    assert fund_gruppe == EinstellungsFund("Erweitert", "Backup-Erinnerung", "")
    assert fund_gruppe.pfad == "Erweitert › Backup-Erinnerung"

    # Frage nach einem konkreten Feld liefert das Feld
    fund_feld = einstellung_finden("Wo aktiviere ich SQL-Abfragen?", _orte())
    assert fund_feld == EinstellungsFund(
        "Suche",
        "KI-Assistenten (MCP)",
        "SQL-Abfragen auf der Suchdatenbank erlauben (nur lesend)",
    )


def test_einstellung_finden_braucht_bezug_in_frage_oder_quelle():
    # Frage ohne Einstellungsbezug und ohne Hinweis im Handbuchtext: kein Verweis
    assert einstellung_finden("Welche Farben haben PDFs?", _orte(), "PDFs werden angezeigt.") is None
    # Frage mit anderen Wörtern („dunkles Design“): Quelle nennt „Darstellung“ unter Einstellungen
    fund = einstellung_finden(
        "Wo aktiviere ich das dunkle Design?",
        _orte(),
        "Unter Einstellungen › Allgemein › Darstellung lässt sich das Farbschema wählen.",
    )
    assert fund is not None
    assert fund.reiter == "Allgemein"
    assert fund.gruppe == "Darstellung"


def test_koennte_einstellung_sein_vorpruefung():
    assert koennte_einstellung_sein("Wo aktiviere ich SQL?", "")
    assert not koennte_einstellung_sein("Was macht der Button Speichern?", "Speichert das Dokument.")


def test_zusammengesetztes_wort_wird_nicht_durch_seine_teile_haeufig():
    # „Programm“ steht in vielen Gruppen; das Feld „Scanprogramm“ muss trotzdem gewinnen
    orte = [
        EinstellungsOrt("Allgemein", "Scannen", ["Scanprogramm", "Neue Scans landen in"]),
        EinstellungsOrt("Allgemein", "PDF öffnen", ["Programm"]),
        EinstellungsOrt("Allgemein", "Sprache", ["Gilt nach dem Neustart des Programms"]),
        EinstellungsOrt("Erweitert", "Unterstützen", ["Das Programm unterstützen"]),
        EinstellungsOrt("Erweitert", "Debug", ["Programm zurücksetzen"]),
        EinstellungsOrt("Erweitert", "Updates", ["Beim Programmstart auf neue Versionen prüfen"]),
        EinstellungsOrt("Erweitert", "Cache", ["Cache über Programmende hinaus speichern"]),
        EinstellungsOrt("Suche", "Speicherort", ["Daten des früheren Programms übernehmen"]),
        EinstellungsOrt("Suche", "Mails", ["Outlook und andere Mailprogramme…"]),
    ]
    fund = einstellung_finden("Wo stelle ich das Scanprogramm ein?", orte)
    assert fund == EinstellungsFund("Allgemein", "Scannen", "Scanprogramm")
