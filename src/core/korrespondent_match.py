"""Bekannte Korrespondenten im Dokumenttext wiederfinden (Issue #109).

Uebernimmt der Nutzer einen Namen aus der Vorschau als Korrespondent, wird
er in der Korrespondenten-Verwaltung angelegt. Bei spaeteren Dokumenten, in
deren Text dieser Name (oder ein Alias) vorkommt, wird er automatisch
vorgeschlagen - die eigene Schreibweise des Nutzers schlaegt dabei den
KI-Vorschlag.

Eine blosse Erwaehnung macht aber noch keinen Korrespondenten:

* Steht der Name nur in einer Zeile mit Bankdaten ("Commerzbank AG · BLZ …
  · IBAN …" im Fuss einer Rechnung), ist das die Hausbank des Absenders und
  zaehlt nicht (:func:`find_known_korrespondent`).
* Nennt die KI einen anderen Absender, der selbst woertlich im Dokument
  steht, bleibt der KI-Vorschlag (:func:`bekannter_statt_ki`). Der bekannte
  Name gewinnt nur, wenn er dieselbe Gegenpartei in der Schreibweise des
  Nutzers ist oder der Name der KI im Dokument gar nicht vorkommt.
"""
from __future__ import annotations

import re
from typing import Iterable, Mapping

MIN_NAME_LENGTH = 3


def _candidates(entry: Mapping) -> list[str]:
    names = [str(entry.get("name") or "")]
    aliases = entry.get("aliases") or []
    if isinstance(aliases, str):
        aliases = [aliases]
    names.extend(str(a) for a in aliases)
    return [n.strip() for n in names if n and len(n.strip()) >= MIN_NAME_LENGTH]


# Zeile mit Bankdaten: dort steht die Hausbank des Absenders, nicht der Absender
_BANK_ZEILE = re.compile(
    r"\b(?:iban|bic|blz|swift|bankleitzahl|bankverbindung|kontonummer|konto-?nr|kto)\b|\bkonto\b[\s.:]*\d"
)


def _pattern(name: str) -> str:
    return r"(?<![\w-])" + re.escape(name.lower()) + r"(?![\w-])"


def _occurs(name: str, text_lower: str) -> bool:
    """Name als ganzes Wort/Phrase im Text (Gross-/Kleinschreibung egal), ausserhalb von Bankdaten-Zeilen."""
    for m in re.finditer(_pattern(name), text_lower):
        start = text_lower.rfind("\n", 0, m.start()) + 1
        end = text_lower.find("\n", m.end())
        zeile = text_lower[start:end if end >= 0 else len(text_lower)]
        if not _BANK_ZEILE.search(zeile):
            return True
    return False


def _find_entry(text: str, entries: Iterable[Mapping]) -> Mapping | None:
    text_lower = (text or "").lower()
    if not text_lower.strip():
        return None
    best: tuple[int, int] | None = None
    best_entry: Mapping | None = None
    for idx, entry in enumerate(entries):
        display = str(entry.get("name") or "").strip()
        if not display:
            continue
        for candidate in _candidates(entry):
            if _occurs(candidate, text_lower):
                key = (-len(candidate), idx)
                if best is None or key < best:
                    best, best_entry = key, entry
                break
    return best_entry


def find_known_korrespondent(text: str, entries: Iterable[Mapping]) -> str | None:
    """Anzeigename des bekannten Korrespondenten, der im Text vorkommt.

    Bei mehreren Treffern gewinnt der laengste passende Name/Alias (der
    spezifischere), bei Gleichstand der zuerst gelistete Eintrag (die Liste
    kommt nach Haeufigkeit sortiert aus der Datenbank). Treffer in Zeilen mit
    Bankdaten (IBAN, BLZ, BIC …) zaehlen nicht.
    """
    entry = _find_entry(text, entries)
    return str(entry.get("name") or "").strip() if entry else None


def _gleiche_gegenpartei(ki_name: str, entry: Mapping) -> bool:
    """Meint der KI-Vorschlag den Eintrag (andere Schreibweise, Rechtsform, Kurzform)?"""
    from src.core.korrespondenten import _aehnlich, _tokens

    ki = _tokens(ki_name)
    if not ki:
        return False
    for candidate in _candidates(entry):
        tokens = _tokens(candidate)
        if tokens and (tokens == ki or _aehnlich(tokens, ki)):
            return True
    return False


def _ki_name_im_text(ki_name: str, text: str) -> bool:
    """Steht der von der KI genannte Name (auch ohne Rechtsform) woertlich im Dokument?"""
    from src.core.korrespondenten import RECHTSFORMEN

    text_lower = re.sub(r"\s+", " ", (text or "").lower())
    woerter = ki_name.split()
    varianten = [" ".join(woerter)]
    if len(woerter) > 1 and re.sub(r"[^\w]", "", woerter[-1].lower()) in RECHTSFORMEN:
        varianten.append(" ".join(woerter[:-1]))
    return any(len(v) >= MIN_NAME_LENGTH and re.search(_pattern(v), text_lower) for v in varianten)


def bekannter_statt_ki(text: str, ki_name: str | None, entries: Iterable[Mapping]) -> str | None:
    """Bekannter Korrespondent, der den KI-Vorschlag ``ki_name`` ersetzen soll, sonst ``None``.

    Ohne KI-Vorschlag gilt der Treffer aus dem Text. Mit KI-Vorschlag gewinnt
    der bekannte Name nur, wenn er dieselbe Gegenpartei meint (Schreibweise
    des Nutzers) oder der Name der KI im Dokument nicht vorkommt. Nennt die
    KI einen anderen Absender, der im Dokument steht, ist der bekannte Name
    dort nur erwaehnt (Bank im Fuss, Hersteller in einer Position …).
    """
    entry = _find_entry(text, entries)
    if entry is None:
        return None
    known = str(entry.get("name") or "").strip()
    ki_name = (ki_name or "").strip()
    if not ki_name or _gleiche_gegenpartei(ki_name, entry):
        return known
    if _ki_name_im_text(ki_name, text):
        return None
    return known
