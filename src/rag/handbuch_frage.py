"""Fragen zum Programm aus dem Handbuch beantworten (Issue #365, zweiter Teil).

„Hilfe › Frage zum Programm…“ stellt den Chat auf das Handbuch um: Die Antwort stützt sich
auf die Kapitel unter ``docs/handbuch/<sprache>/``, nicht auf die Dokumente des Nutzers, und
nennt Kapitel und Abschnitt als Quelle. Ohne eingerichtete KI (oder wenn sie scheitert) kommt
die passende Stelle des Handbuchs als Text.

Die passende Stelle wird ohne Index gefunden: Das Handbuch ist klein, die Abschnitte werden
nach gemeinsamen Wörtern mit der Frage bewertet.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from src.core import chat_messung as messung
from src.i18n import tr

# Wie viele Abschnitte die KI als Grundlage bekommt bzw. ohne KI genannt werden
STELLEN_FUER_KI = 4
ZEICHEN_JE_STELLE = 2500

SYSTEM_PROMPT = (
    "Du beantwortest Fragen zur Bedienung des Programms „PDF Sortier Meister“. "
    "Grundlage sind ausschließlich die mitgelieferten Abschnitte des Handbuchs, nicht die "
    "Dokumente des Nutzers und nicht dein eigenes Wissen. Antworte kurz und in der Sprache "
    "der Frage, nenne Menüs und Knöpfe so, wie sie im Handbuch stehen, und belege jede "
    "Aussage mit der Nummer des Abschnitts in eckigen Klammern, zum Beispiel [1]. Steht die "
    "Antwort nicht in den Abschnitten, sage das offen und erfinde nichts."
)

_WORT = re.compile(r"[0-9a-zäöüßáàéèêíóúñç]+", re.IGNORECASE)
_MARKER = re.compile(r"\[(\d+)\]")
_STOPPWOERTER = frozenset(
    """
    aber alle als also auch auf aus bei bin bis bitte das dass dem den der des die dies diese
    dieser doch dort durch ein eine einem einen einer eines etwas für geht gibt habe haben hat
    ich ihr ihre immer ist kann kein keine mache machen man mehr mein meine mich mir mit muss
    nach nicht stelle stellen
    noch nur oder ohne sich sie sind soll über und uns unter vom von vor wann warum was welche
    welcher welches wenn wer werden wie wieder will wird wo wohin zum zur zwischen
    about and any are can could does for from have how into not that the then there this was
    what when where which who why will with would you your
    programm program pdf
    """.split()
)


@dataclass
class HandbuchStelle:
    """Ein Abschnitt des Handbuchs (Kapitel-Datei und Überschrift zweiter Ebene)."""

    datei: Path
    kapitel: str
    abschnitt: str  # leer = Einleitung des Kapitels vor der ersten Zwischenüberschrift
    text: str

    @property
    def titel(self) -> str:
        if self.abschnitt:
            return f"{self.kapitel} › {self.abschnitt}"
        return self.kapitel


@dataclass
class HandbuchAntwort:
    """Antwort auf eine Frage zum Programm; die Oberfläche zeigt sie statt einer ``RAGResponse``."""

    answer_text: str = ""
    stellen: list[HandbuchStelle] = field(default_factory=list)
    used_llm: bool = False
    # KI gescheitert: verständlicher Hinweis, die Stelle aus dem Handbuch kommt trotzdem
    ki_hinweis: str = ""
    ki_fehler_roh: str = ""


def _woerter(text: str) -> list[str]:
    return [w for w in (m.group(0).lower() for m in _WORT.finditer(text or "")) if len(w) >= 3]


def _stamm(wort: str) -> str:
    """Grober Wortstamm, damit „Ordner“ auch „Ordnern“ und „folders“ auch „folder“ trifft."""
    for endung in ("ungen", "ung", "ing", "en", "er", "es", "ed", "et", "e", "n", "s", "t"):
        if wort.endswith(endung) and len(wort) - len(endung) >= 4:
            return wort[: -len(endung)]
    return wort


def _im_titel(wort: str, im_titel: set[str]) -> bool:
    """Wort steht im Titel, auch als Teil eines längeren Worts („benenn“ in „umbenenn“)."""
    return wort in im_titel or (len(wort) >= 6 and any(wort in t for t in im_titel))


def abschnitte(ordner: Path) -> list[HandbuchStelle]:
    """Alle Abschnitte eines Handbuch-Ordners, in der Reihenfolge der Kapitel."""
    stellen: list[HandbuchStelle] = []
    if not ordner or not Path(ordner).is_dir():
        return stellen
    for datei in sorted(Path(ordner).glob("*.md")):
        try:
            zeilen = datei.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        kapitel = ""
        abschnitt = ""
        puffer: list[str] = []
        im_code = False

        def ablegen() -> None:
            text = "\n".join(puffer).strip()
            if text:
                stellen.append(HandbuchStelle(datei, kapitel or datei.stem, abschnitt, text))

        for zeile in zeilen:
            if zeile.lstrip().startswith("```"):
                im_code = not im_code
            if not im_code and zeile.startswith("# ") and not kapitel:
                kapitel = zeile[2:].strip()
            elif not im_code and zeile.startswith("## "):
                ablegen()
                abschnitt = zeile[3:].strip()
                puffer = []
            else:
                puffer.append(zeile)
        ablegen()
    return stellen


def passende_stellen(frage: str, ordner: Path, limit: int = STELLEN_FUER_KI) -> list[HandbuchStelle]:
    """Die Abschnitte, die am besten zur Frage passen (beste zuerst); leer, wenn nichts passt."""
    suchwoerter = {_stamm(w) for w in _woerter(frage) if w not in _STOPPWOERTER}
    if not suchwoerter:
        return []
    alle = abschnitte(ordner)
    # Wörter, die in fast jedem Abschnitt stehen, sagen wenig: seltene zählen mehr
    vorkommen: dict[str, int] = {}
    aufbereitet = []
    for stelle in alle:
        # Die Zwischenüberschrift zählt; das Kapitel nur, wenn der Abschnitt keine hat
        im_titel = {_stamm(w) for w in _woerter(stelle.abschnitt or stelle.kapitel)}
        im_kapitel = {_stamm(w) for w in _woerter(stelle.kapitel)}
        im_text = [_stamm(w) for w in _woerter(stelle.text)]
        aufbereitet.append((stelle, im_titel, im_kapitel, im_text))
        for wort in suchwoerter:
            if _im_titel(wort, im_titel) or wort in im_text:
                # (das Kapitel allein macht ein Wort nicht häufig)
                vorkommen[wort] = vorkommen.get(wort, 0) + 1
    bewertet = []
    for platz, (stelle, im_titel, im_kapitel, im_text) in enumerate(aufbereitet):
        punkte = 0.0
        for wort in suchwoerter:
            gewicht = 1.0 / math.sqrt(vorkommen.get(wort, 1))
            if _im_titel(wort, im_titel):
                punkte += 5 * gewicht
            elif wort in im_kapitel:
                punkte += 1 * gewicht
            anzahl = im_text.count(wort)
            if anzahl:
                punkte += (1 + min(anzahl, 3)) * gewicht
        if punkte > 0:
            bewertet.append((-punkte, platz, stelle))
    bewertet.sort(key=lambda eintrag: eintrag[:2])
    return [stelle for _p, _n, stelle in bewertet[:limit]]


class HandbuchController:
    """Beantwortet Fragen zum Programm; gleiche Schnittstelle wie der ``RAGController`` (``ask``)."""

    def __init__(self, llm_provider=None, chat_config=None, ordner: Path | None = None):
        self.llm_provider = llm_provider
        self.chat_config = chat_config
        self._ordner = ordner

    @property
    def ordner(self) -> Path:
        if self._ordner is None:
            from src.gui.handbuch import handbuch_ordner

            return handbuch_ordner()
        return self._ordner

    def reset(self) -> None:
        """Kein Gesprächsverlauf: jede Frage steht für sich."""

    def _llm_verfuegbar(self) -> bool:
        if self.llm_provider is None:
            return False
        try:
            return bool(self.llm_provider.is_available())
        except Exception:  # noqa: BLE001 - defensiv, dann eben ohne KI
            return False

    def ask(self, question: str, abbruch=None, fortschritt=None) -> HandbuchAntwort:
        if fortschritt is not None:
            fortschritt(tr("Handbuch wird durchsucht…"))
        stellen = messung.gemessen("suche", passende_stellen, question, self.ordner)
        if not stellen or not self._llm_verfuegbar():
            return HandbuchAntwort(stellen=stellen)

        if fortschritt is not None:
            fortschritt(tr("KI denkt…"))
        kontext = [
            {
                "index": nummer,
                "filename": stelle.titel,
                "kategorie": "",
                "steuerjahr": "",
                "betrag": "",
                "korrespondent": "",
                "text_snippet": stelle.text[:ZEICHEN_JE_STELLE],
            }
            for nummer, stelle in enumerate(stellen, start=1)
        ]
        max_tokens = getattr(self.chat_config, "max_tokens_answer", 0) or 1000
        try:
            for stelle in stellen:
                messung.dokument(stelle.datei, stelle.text)
            roh = messung.gemessen(
                "ki", self.llm_provider.answer_with_context,
                system_prompt=SYSTEM_PROMPT,
                context_docs=kontext,
                user_question=question,
                max_tokens=max_tokens,
            )
        except Exception as e:  # noqa: BLE001 - die Stelle aus dem Handbuch kommt trotzdem
            return HandbuchAntwort(
                stellen=stellen,
                ki_hinweis=tr("Die KI hat nicht geantwortet. Hier ist die passende Stelle im Handbuch."),
                ki_fehler_roh=str(e),
            )
        roh = (roh or "").strip()
        if not roh:
            return HandbuchAntwort(
                stellen=stellen,
                ki_hinweis=tr("Die KI hat nicht geantwortet. Hier ist die passende Stelle im Handbuch."),
            )
        # Als Quelle gelten die Abschnitte, die die Antwort nennt; nennt sie keinen, alle
        genannt = []
        for m in _MARKER.finditer(roh):
            nummer = int(m.group(1))
            if 1 <= nummer <= len(stellen) and stellen[nummer - 1] not in genannt:
                genannt.append(stellen[nummer - 1])
        if genannt:
            neu = {stellen.index(s) + 1: platz for platz, s in enumerate(genannt, start=1)}
            roh = _MARKER.sub(
                lambda m: f"[{neu[int(m.group(1))]}]" if int(m.group(1)) in neu else "", roh
            )
        return HandbuchAntwort(answer_text=roh, stellen=genannt or stellen, used_llm=True)
