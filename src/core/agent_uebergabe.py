"""Uebergabe einer Chat-Aufgabe an einen KI-Agenten (Issue #634, Qt-frei).

Der Chat darf nichts abschicken, keine Dateien ausserhalb seiner Quellen anfassen und keine
Programme bedienen. Bittet der Nutzer um so etwas (Brief an die Kasse schicken, Formular
ausfuellen) oder sagt die Antwort selbst, dass sie es nicht kann, bietet der Chat unter der
Antwort „Weiter in Claude“ / „Weiter in Hermes“ an. Der Knopf legt einen fertigen
Uebergabe-Prompt in die Zwischenablage: Bitte, Antwort des Chats, Pfade der Bezugsdokumente
und der Hinweis auf die PDF-Suche (MCP-Server ``pdfsuche``).

* :func:`braucht_agent` erkennt solche Faelle an Woertern in der Frage oder an Saetzen der
  Antwort (beides deutsch und englisch).
* :func:`agenten` nennt die eingerichteten Agenten (nur ``shutil.which`` und Dateipruefung,
  kein Programmstart).
* :func:`uebergabe_prompt` baut den Text; Schluessel und Passwoerter, die versehentlich im
  Verlauf stehen, werden unkenntlich gemacht.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from src.i18n import tr

# Bitten, die ein Agent erledigen muss: abschicken, einreichen, ausfuellen, ueberweisen, mailen
# Ganze Woerter (Grundform, Imperativ, 1. Person); „geschickt“ in „wann habe ich ... geschickt“
# zaehlt nicht.
_FRAGE_MUSTER = re.compile(
    r"\b(?:"
    r"(?:ab|ver|zu|weiter)?schick(?:e|en)?|"
    r"(?:ab|ver|zu)?send(?:e|en)|"
    r"einreich(?:e|en)|"
    r"ausfüll(?:e|en)|füll(?:e|en)?\s+(?:\w+\s+){0,3}aus|"
    r"überweis(?:e|en)|"
    r"mail(?:e|en)|"
    r"send|submit|fill\s+(?:in|out)|mail\s+it|e-?mail\s+(?:it|to)"
    r")\b",
    re.IGNORECASE,
)

# Datei und Aktion muessen im selben Satz stehen. „Was steht in der Tabelle?“
# oder „Erstelle eine Zusammenfassung“ allein sind Aufgaben fuer den Chat.
_DATEI = r"(?:\w*datei(?:en)?|\w*tabellen?|ordner|excel|word|pdf|xlsx|docx|file|spreadsheet|folder|table)\b"
_ZWISCHEN = r"[^.!?;\n]{0,120}?"
_DATEI_FRAGE = re.compile(
    r"\b(?:"
    rf"(?:(?:erstell|bearbeit|erzeug|exportier)(?:e|en)?|(?:speicher|änder)[en]?|create|save|edit|export)\b"
    rf"(?!\s+(?:(?:eine|a|an)\s+)?(?:zusammenfassung|summary)\b){_ZWISCHEN}\b{_DATEI}|"
    rf"leg(?:e)?\b{_ZWISCHEN}\b{_DATEI}{_ZWISCHEN}\ban\b|"
    rf"{_DATEI}{_ZWISCHEN}\b(?:anlegen|erstellen|speichern|bearbeiten|ändern|erzeugen)\b|"
    r"(?:als|as)\s+\.?(?:excel|xlsx|word|docx|pdf)\b|in\s+eine\s+Datei\b)",
    re.IGNORECASE,
)

# Saetze, mit denen das Modell selbst sagt, dass es die Aufgabe nicht zu Ende bringen kann
_ANTWORT_MUSTER = re.compile(
    r"(?:"
    r"(?:abschicken|absenden|versenden|einreichen|senden|verschicken|ausfüllen|überweisen)"
    r"\s+kann\s+ich\s+(?:es|das|ihn|sie|den\s+\w+|die\s+\w+|das\s+\w+)?\s*(?:leider\s+)?nicht|"
    r"kann\s+ich\s+(?:es|das|ihn|sie)?\s*(?:leider\s+)?nicht\s+"
    r"(?:selbst\s+|für\s+dich\s+|für\s+sie\s+)?"
    r"(?:abschicken|absenden|versenden|einreichen|senden|verschicken|ausfüllen|überweisen)|"
    r"\b(?:ich\s+kann|kann\s+ich)\s+(?:leider\s+)?(?:kein(?:e[nmrs]?)?|nicht)\b"
    rf"{_ZWISCHEN}\b(?:anlegen|erstellen|speichern|erzeugen|öffnen|bearbeiten|herunterladen|drucken)\b|"
    r"(?:über|außerhalb)\s+meine(?:r)?\s+möglichkeiten|"
    r"i\s+(?:can(?:no|['’])t|am\s+(?:not\s+able|unable)\s+to)\s+"
    r"(?:send|submit|mail|file|fill\s+(?:in|out)|transfer|create|save|open|edit|download|print|generate)\b|"
    r"beyond\s+(?:my|what\s+i\s+can)"
    r")",
    re.IGNORECASE,
)

# Schluessel und Passwoerter, die nie in den Uebergabe-Prompt gehoeren
_GEHEIM_MUSTER = (
    re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_\-]{16,}"),            # sk-..., sk-ant-..., sk-or-...
    re.compile(r"\b(?:ghp|gho|github_pat)_[A-Za-z0-9_]{16,}"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),
    re.compile(r"(?i)\b(?:passwort|kennwort|password|api[-_ ]?key|token)\s*[:=]\s*\S+"),
)
GEHEIM_ERSATZ = "[entfernt]"

CLAUDE = "claude"
HERMES = "hermes"


@dataclass(frozen=True)
class Schritt:
    """Eine Runde des Gespraechs: Bitte des Nutzers und Antwort des Chats."""

    frage: str
    antwort: str


def braucht_agent(frage: str, antwort: str = "") -> bool:
    """True, wenn die Bitte ueber den Chat hinausgeht (abschicken, ausfuellen, ...) oder die
    Antwort selbst sagt, dass der Chat es nicht kann."""
    return bool(
        _FRAGE_MUSTER.search(frage or "")
        or _DATEI_FRAGE.search(frage or "")
        or _ANTWORT_MUSTER.search(antwort or "")
    )


def agenten() -> list[str]:
    """Eingerichtete Agenten in fester Reihenfolge: ``claude`` (Claude Code oder Claude Desktop
    gefunden), ``hermes`` (Befehl ``hermes`` gefunden). Startet kein Programm."""
    from src.search import mcp_einrichtung

    gefunden: list[str] = []
    try:
        if mcp_einrichtung.claude_programm() or mcp_einrichtung.claude_desktop_konfig():
            gefunden.append(CLAUDE)
    except Exception:  # noqa: BLE001 - nur ein Hinweis fuer die Knoepfe
        pass
    try:
        if mcp_einrichtung.hermes_programm():
            gefunden.append(HERMES)
    except Exception:  # noqa: BLE001
        pass
    return gefunden


def agent_name(agent: str) -> str:
    """Anzeigename eines Agenten."""
    return {CLAUDE: "Claude", HERMES: "Hermes"}.get(agent, agent)


def ohne_geheimnisse(text: str) -> str:
    """Macht Schluessel, Tokens und Passwoerter im Text unkenntlich."""
    for muster in _GEHEIM_MUSTER:
        text = muster.sub(GEHEIM_ERSATZ, text)
    return text


def uebergabe_prompt(verlauf: Iterable[Schritt], dokumente: Iterable[str] = ()) -> str:
    """Fertiger Prompt fuer einen Agenten: Auftrag, bisheriger Verlauf, Bezugsdokumente.

    ``verlauf``: die Runden des Gespraechs, aelteste zuerst; die letzte Bitte ist der Auftrag.
    ``dokumente``: Pfade der Bezugsdokumente (doppelte und leere fallen weg).
    Die Sprache folgt der Oberflaeche.
    """
    runden = [s for s in verlauf if (s.frage or "").strip() or (s.antwort or "").strip()]
    pfade: list[str] = []
    for pfad in dokumente:
        pfad = str(pfad or "").strip()
        if pfad and pfad not in pfade:
            pfade.append(pfad)

    teile = [tr(
        "Ich habe im Chat von PDF Sortier Meister um etwas gebeten, das der Chat nicht selbst "
        "erledigen kann. Bitte bring die Aufgabe zu Ende.\n"
        "\n"
        "Meine Dokumente kannst du mit dem MCP-Server „pdfsuche“ durchsuchen (Werkzeuge „suche“ "
        "und „dokument_lesen“). Fehlende Angaben wie Anschrift, Kundennummer oder Bankverbindung "
        "suche bitte dort, statt sie zu erfinden, und prüfe, ob die Angaben aus der Antwort "
        "unten noch aktuell sind.\n"
        "\n"
        "Wichtig: Schicke nichts ab, überweise nichts und lösche nichts. Lege Briefe oder "
        "E-Mails als Entwurf an und sag mir, wo ich sie finde. Abschicken mache ich selbst."
    )]
    if runden:
        teile.append(tr("Meine Bitte:") + "\n" + runden[-1].frage.strip())
        abschnitt = [tr("Bisheriger Chatverlauf:")]
        for schritt in runden:
            if schritt.frage.strip():
                abschnitt.append(tr("Ich: {text}").format(text=schritt.frage.strip()))
            if schritt.antwort.strip():
                abschnitt.append(tr("Chat: {text}").format(text=schritt.antwort.strip()))
        teile.append("\n\n".join(abschnitt))
    if pfade:
        teile.append(tr("Bezugsdokumente:") + "\n" + "\n".join(f"- {p}" for p in pfade))
    return ohne_geheimnisse("\n\n".join(teile))
