"""Zu einer Frage zum Programm die passende Einstellung finden (Issue #336).

Die Oberfläche liefert die Orte des Einstellungsfensters (Reiter, Gruppe, Beschriftungen der
Felder), hier wird nur verglichen: Welche Gruppe oder welches Feld passt am besten zu den
Wörtern der Frage? Ein Ort wird nur genannt, wenn die Frage nach einer Einstellung fragt oder
die Antwort aus dem Handbuch selbst auf diese Stelle der Einstellungen verweist. Ohne KI.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from src.rag.handbuch_frage import _STOPPWOERTER, _stamm, _woerter

# Mindestpunktzahl: ein seltenes Wort in einer kurzen Beschriftung reicht, ein Allerweltswort nicht
MINDEST_PUNKTE = 0.45

# Wortstämme, die nur sagen, DASS nach einer Einstellung gefragt wird, aber nicht nach welcher
_EINSTELL_STAEMME = frozenset(
    "einstell einstellung einstellbar einricht setting option konfigur konfigurier configur "
    "configuration preferenc preference".split()
)
# Tätigkeitswörter unterscheiden die Einstellungen nicht („Löschen“ steht auf vielen Knöpfen)
_OHNE_AUSSAGE = _EINSTELL_STAEMME | frozenset(
    "aender änder ander änd chang change find finde stell umstell schalt switch turn "
    "wähl waehl choos choose select klick click lösch loesch entfern delet delete remov remove "
    "trag eintrag enter aktivier deaktivier enabl enable disabl disable".split()
)
# „Programm“ ist im Handbuch ein Füllwort, in den Einstellungen nicht („Scan program“)
_STOPP = _STOPPWOERTER - {"programm", "program"}
_EINSTELL_WORT = re.compile(r"einstell|settings?\b|preferences", re.IGNORECASE)
# So fragt man nach einer Einstellung, ohne das Wort zu benutzen
_EINSTELL_FRAGE = re.compile(
    r"\bwo\s+(stell|schalt|trag|änder|aender|aktivier|deaktivier|leg|wähl|waehl)\w*\s+(ich|man)\b"
    r"|\b(ein|aus|ab|um)(stellen|schalten|gestellt|geschaltet)\b|\b(de)?aktivier"
    r"|\bwhere\s+(do|can)\s+i\s+(set|change|turn|switch|enable|disable|enter|configure|choose)\b"
    r"|\b(turn|switch)\s+(\w+\s+){0,4}?(on|off)\b|\b(en|dis)able\b",
    re.IGNORECASE,
)


@dataclass
class EinstellungsOrt:
    """Eine Gruppe eines Reiters der Einstellungen (``gruppe`` leer: der Reiter selbst)."""

    reiter: str
    gruppe: str = ""
    texte: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class EinstellungsFund:
    """Wohin gesprungen wird; ``feld`` leer = die ganze Gruppe (oder der Reiter)."""

    reiter: str
    gruppe: str = ""
    feld: str = ""

    @property
    def pfad(self) -> str:
        return " › ".join(teil for teil in (self.reiter, self.gruppe, self.feld) if teil)


def _staemme(text: str) -> set[str]:
    return {_stamm(w) for w in _woerter(text) if w not in _STOPP}


def _suchwoerter(frage: str) -> set[str]:
    return _staemme(frage) - _OHNE_AUSSAGE


def fragt_nach_einstellung(frage: str) -> bool:
    """Ob die Frage selbst nach einer Einstellung fragt („Wo stelle ich … ein?“ zählt dazu)."""
    frage = frage or ""
    return (
        bool(_staemme(frage) & _EINSTELL_STAEMME)
        or bool(_EINSTELL_WORT.search(frage))
        or bool(_EINSTELL_FRAGE.search(frage))
    )


def koennte_einstellung_sein(frage: str, quelle: str = "") -> bool:
    """Schnelle Vorprüfung, bevor die Orte der Einstellungen überhaupt geholt werden."""
    return fragt_nach_einstellung(frage) or (
        bool(_suchwoerter(frage)) and bool(_EINSTELL_WORT.search(quelle or ""))
    )


def _treffer(wort: str, im_text: set[str]) -> float:
    """1 = das Wort steht da, 0,6 = als Teil eines zusammengesetzten Worts, 0 = nicht."""
    if wort in im_text:
        return 1.0
    for anderes in im_text:
        if (len(wort) >= 4 and wort in anderes) or (len(anderes) >= 5 and anderes in wort):
            return 0.6
    return 0.0


def _quelle_nennt(fund: EinstellungsFund, quelle: str) -> bool:
    """Ob der Text aus dem Handbuch (oder die Antwort der KI) auf diesen Ort verweist."""
    if not quelle or not _EINSTELL_WORT.search(quelle):
        return False
    klein = quelle.casefold()
    if any(len(name) >= 6 and name.casefold() in klein for name in (fund.gruppe, fund.feld)):
        return True
    muster = r"(einstellungen|settings)\W{0,8}" + re.escape(fund.reiter.casefold())
    return bool(re.search(muster, klein))


def einstellung_finden(
    frage: str, orte: list[EinstellungsOrt], quelle: str = ""
) -> EinstellungsFund | None:
    """Die Einstellung, die am besten zur Frage passt, oder ``None``.

    ``quelle`` ist der Text, mit dem die Frage beantwortet wurde (Antwort der KI oder die Stelle
    im Handbuch). Fragt die Frage nicht selbst nach einer Einstellung, muss dieser Text den
    gefundenen Ort nennen; sonst bekäme jede Frage, in der zufällig ein Wort aus den
    Einstellungen vorkommt, einen Verweis dorthin.
    """
    if not orte:
        return None
    suchwoerter = _suchwoerter(frage)
    bester = _bester_ort(suchwoerter, orte) if suchwoerter else None
    if bester is None:
        # Die Frage benutzt andere Wörter als die Oberfläche („dunkles Design“): Nennt die
        # Antwort eine Gruppe oder ein Feld beim Namen, gilt dieser Ort
        return _in_quelle_genannt(orte, quelle) if fragt_nach_einstellung(frage) else None
    if not fragt_nach_einstellung(frage) and not _quelle_nennt(bester, quelle):
        return None
    return bester


def _in_quelle_genannt(orte: list[EinstellungsOrt], quelle: str) -> EinstellungsFund | None:
    """Der Ort mit dem längsten Namen, der wörtlich im Text steht (mindestens 8 Zeichen)."""
    if not quelle or not _EINSTELL_WORT.search(quelle):
        return None
    klein = quelle.casefold()
    bester: EinstellungsFund | None = None
    laenge = 7
    for ort in orte:
        for name, feld in [(ort.gruppe, "")] + [(text, text) for text in ort.texte]:
            if len(name) > laenge and name.casefold() in klein:
                bester, laenge = EinstellungsFund(ort.reiter, ort.gruppe, feld), len(name)
    return bester


def _bester_ort(suchwoerter: set[str], orte: list[EinstellungsOrt]) -> EinstellungsFund | None:
    # Jede Beschriftung ist ein Kandidat: (Fund, Wörter der Beschriftung, Wörter der Umgebung)
    kandidaten: list[tuple[EinstellungsFund, set[str], set[str]]] = []
    je_ort: list[set[str]] = []
    for ort in orte:
        titel = _staemme(ort.gruppe or ort.reiter)
        alle = set(titel)
        if titel:
            kandidaten.append((EinstellungsFund(ort.reiter, ort.gruppe), titel, set()))
        for text in ort.texte:
            im_text = _staemme(text)
            if im_text:
                kandidaten.append((EinstellungsFund(ort.reiter, ort.gruppe, text), im_text, titel))
                alle |= im_text
        je_ort.append(alle)

    # Wörter, die in vielen Gruppen stehen („Ordner“), sagen wenig. Steht das Wort selbst
    # irgendwo, zählen nur diese Stellen: „Scanprogramm“ wird nicht häufig, weil „Programm“
    # in vielen Gruppen vorkommt
    vorkommen = {}
    for wort in suchwoerter:
        genau = sum(1 for alle in je_ort if wort in alle)
        vorkommen[wort] = genau or sum(1 for alle in je_ort if _treffer(wort, alle))
    bester: EinstellungsFund | None = None
    beste_punkte = 0.0
    for fund, im_text, umgebung in kandidaten:
        punkte = 0.0
        getroffen = 0
        for wort in suchwoerter:
            gewicht = 1.0 / math.sqrt(max(vorkommen[wort], 1))
            staerke = _treffer(wort, im_text)
            if staerke:
                punkte += staerke * gewicht
                getroffen += 1
            elif _treffer(wort, umgebung):
                # „Sprache der Texterkennung“: das zweite Wort steht in der Überschrift der Gruppe
                punkte += 0.4 * gewicht
        if not getroffen:
            continue
        # Kurze Beschriftungen vor langen Hinweissätzen, die das Wort nur nebenbei enthalten
        punkte *= 0.5 + 0.5 * min(1.0, getroffen / len(im_text))
        if punkte > beste_punkte:
            bester, beste_punkte = fund, punkte
    return bester if beste_punkte >= MINDEST_PUNKTE else None
