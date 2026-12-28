"""Portabler Austausch von Ordnernamen und Stichwörtern ohne Dokumentinhalte."""
import json
from pathlib import Path

KEY = "importierte_zuordnungen"
MAX_BYTES = 2_000_000


def _name(wert):
    if (not isinstance(wert, str) or not wert.strip() or len(wert) > 255
            or wert.strip() in (".", "..") or any(c in wert for c in "/\\:")
            or not wert.isprintable()):
        raise ValueError("Format")
    return wert.strip()


def einlesen(daten):
    if len(daten) > MAX_BYTES:
        raise ValueError("Größe")
    paket = json.loads(daten)
    if not isinstance(paket, dict) or paket.get("format") != "pdfsm-ordner-1":
        raise ValueError("Format")
    regeln = paket.get("ordner")
    if not isinstance(regeln, dict) or not regeln:
        raise ValueError("Format")
    ergebnis = {}
    for ordner, woerter in regeln.items():
        if not isinstance(woerter, list) or not woerter:
            raise ValueError("Format")
        ergebnis[_name(ordner)] = sorted({_name(w).casefold() for w in woerter})
    return ergebnis


def zusammen(*listen):
    erg = {}
    for liste in listen:
        for name, werte in liste.items():
            erg.setdefault(name, set()).update(w.casefold() for w in werte)
    return {k: sorted(v) for k, v in erg.items() if v}


def exportieren(pfad, regeln):
    daten = json.dumps({"format": "pdfsm-ordner-1", "ordner": regeln},
                       ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
    einlesen(daten)
    # Parallele Exporte überschreiben keine fremde Datei.
    with Path(pfad).open("xb") as ziel:
        ziel.write(daten)


def importieren(pfad):
    with Path(pfad).open("rb") as quelle:
        return einlesen(quelle.read(MAX_BYTES + 1))
