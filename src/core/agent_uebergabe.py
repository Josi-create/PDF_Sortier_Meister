"""Uebergabe einer Chat-Aufgabe an einen KI-Agenten (Issue #634, Qt-frei).

Die Client-Auswahl und das Oeffnen der App liegen im Uebergabedialog.

* :func:`uebergabe_prompt` baut den Text; Schluessel und Passwoerter, die versehentlich im
  Verlauf stehen, werden unkenntlich gemacht.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from src.i18n import tr

# Schluessel und Passwoerter, die nie in den Uebergabe-Prompt gehoeren
_GEHEIM_MUSTER = (
    re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_\-]{16,}"),            # sk-..., sk-ant-..., sk-or-...
    re.compile(r"\b(?:ghp|gho|github_pat)_[A-Za-z0-9_]{16,}"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),
    re.compile(r"(?i)\b(?:passwort|kennwort|password|api[-_ ]?key|token)\s*[:=]\s*\S+"),
)
GEHEIM_ERSATZ = "[entfernt]"


@dataclass(frozen=True)
class Schritt:
    """Eine Runde des Gespraechs: Bitte des Nutzers und Antwort des Chats."""

    frage: str
    antwort: str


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
        "Bitte bearbeite meine Anfrage aus PDF Sortier Meister. Berücksichtige den bisherigen "
        "Chatverlauf, soweit vorhanden.\n"
        "\n"
        "Falls verfügbar, nutze für meine Dokumente den MCP-Server „pdfsuche“ (Werkzeuge „suche“ "
        "und „dokument_lesen“). Fehlende Angaben wie Anschrift, Kundennummer oder Bankverbindung "
        "suche bitte dort, statt sie zu erfinden, und prüfe, ob die Angaben aus der Antwort "
        "unten noch aktuell sind. Ohne Zugriff frage mich nach fehlenden Angaben.\n"
        "\n"
        "Wichtig: Schicke nichts ab, überweise nichts und lösche nichts. Lege Briefe oder "
        "E-Mails als Entwurf an und sag mir, wo ich sie finde. Abschicken mache ich selbst."
    )]
    if runden:
        teile.append(tr("Meine Bitte:") + "\n" + runden[-1].frage.strip())
        abschnitt = [tr("Bisheriger Chatverlauf:")]
        for index, schritt in enumerate(runden):
            # Die aktuelle Frage steht bereits unter „Meine Bitte“.
            if index < len(runden) - 1 and schritt.frage.strip():
                abschnitt.append(tr("Ich: {text}").format(text=schritt.frage.strip()))
            if schritt.antwort.strip():
                abschnitt.append(tr("Chat: {text}").format(text=schritt.antwort.strip()))
        if len(abschnitt) > 1:
            teile.append("\n\n".join(abschnitt))
    if pfade:
        teile.append(tr("Bezugsdokumente:") + "\n" + "\n".join(f"- {p}" for p in pfade))
    return ohne_geheimnisse("\n\n".join(teile))
