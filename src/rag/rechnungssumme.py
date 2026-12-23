"""Direkte Summenfragen zu Rechnungen lokal aus dem Suchindex beantworten."""

from __future__ import annotations

import re
from collections import defaultdict

from src.rag.retrieval import RetrievedDoc

# Nur klar umrissene Fragen. Keine Interpretation von Zeiträumen oder Folgefragen.
_FRAGE = re.compile(
    r"wie viel(?: geld)? habe ich (?:insgesamt |in summe )?"
    r"(?:laut (?:meinen |den )?rechnungen )?(?:insgesamt )?für "
    r"(?P<thema>[a-zäöüß]+(?:[- ‑][a-zäöüß]+){0,4}) "
    r"(?:bezahlt|gezahlt|ausgegeben)\??", re.I,
)
_LABEL = re.compile(r"\b(?:gesamtbetrag|rechnungsbetrag|endbetrag|gesamtbeitrag)\b", re.I)
_EURO = re.compile(
    r"\s*:?\s*(-?)([0-9]{1,3}(?:\.[0-9]{3}){1,3}|[0-9]{1,12}),([0-9]{2})\s*(?:€|EUR\b)", re.I,
)
_NUMMER = re.compile(r"\b(?:Beleg|Rechnungs)(?:nummer|-?Nr\.?)\s*:?\s*((?=[\w/-]*\d)[\w/-]+)", re.I)
_MAX_TREFFER = 200
_MAX_TEXT = 100_000


def summenfrage(frage: str) -> str:
    """Bindestriche trennen Suchwörter, statt eine feste Wortfolge zu verlangen."""
    match = _FRAGE.fullmatch(" ".join(frage.split()))
    if not match:
        return ""
    thema = re.sub(r"[-‑]", " ", match["thema"])
    if re.search(r"\b(und|oder|ohne|außer|im|letztes|dieses|seit|bis|pro|davon)\b", thema, re.I):
        return ""
    return thema


def _cent(text: str) -> int | None:
    labels = list(_LABEL.finditer(text))
    if len(labels) != 1:
        return None
    match = _EURO.match(text, labels[0].end())
    if not match:
        return None
    vorzeichen, euro, cent = match.groups()
    return (-1 if vorzeichen else 1) * (int(euro.replace(".", "")) * 100 + int(cent))


def _geld(cent: int) -> str:
    euro, rest = divmod(abs(cent), 100)
    return ("-" if cent < 0 else "") + f"{euro:,}".replace(",", ".") + f",{rest:02} €"


def rechne(index, thema: str, abbruch=None):
    """Ergebnis und nummerierte Quellen, bei Abbruch None. Alle Beträge in Cent."""
    if abbruch is not None and abbruch.is_set():
        return None
    ergebnis = index.suche(thema, anzahl=_MAX_TREFFER)
    treffer = ergebnis["treffer"]
    gesamt = ergebnis["gesamt"]
    offen = ergebnis.get("mehr") or ergebnis.get("ersatz") or len(treffer) != gesamt
    docs = []
    gruppen = defaultdict(list)
    unklar = []
    for n, d in enumerate(treffer, 1):
        if abbruch is not None and abbruch.is_set():
            return None
        text = index.volltext(d["id"], _MAX_TEXT + 1)
        docs.append(RetrievedDoc(
            index=n, rank=n, dok_id=d["id"], file_path=d["pfad"], filename=d["name"],
            pdf_id=d.get("pdf_id") or "", text_snippet=text[:300],
        ))
        betrag = _cent(text) if len(text) <= _MAX_TEXT else None
        nummern = _NUMMER.findall(text)
        if len(nummern) != 1 or betrag is None:
            unklar.append(n)
            continue
        gruppen[nummern[0]].append((n, " ".join(text.split()), betrag))

    positionen = []
    doppelt = []
    for gruppe in gruppen.values():
        n, text, betrag = gruppe[0]
        if any(t != text for _, t, _ in gruppe):
            unklar.extend(i for i, _, _ in gruppe)
            continue
        positionen.append((n, betrag))
        doppelt.extend(i for i, _, _ in gruppe[1:])

    titel = "Teilsumme" if offen or unklar else "Summe der gefundenen Belege"
    zeilen = [
        f"Lokale Suche nach „{thema}“: {len(docs)} von "
        f"{'mindestens ' if ergebnis.get('mehr') else ''}{gesamt} Treffern geprüft. "
        f"{len(positionen)} Belege gezählt. Keine KI beteiligt.",
        "Rechnungsbeträge belegen keine Zahlung. Außerhalb dieser Treffer können weitere Belege liegen.",
    ]
    if positionen:
        zeilen.insert(0, f"**{titel}: {_geld(sum(b for _, b in positionen))}**")
    if offen:
        zeilen.append("Die Suche war unvollständig oder verwendete Ersatzbegriffe.")
    if unklar:
        zeilen.append("Betrag oder Belegnummer fehlt oder ist mehrdeutig, nicht gezählt: "
                      + " ".join(f"[{i}]" for i in sorted(unklar)))
    if doppelt:
        zeilen.append("Textgleiche Kopien, nicht erneut gezählt: " + " ".join(f"[{i}]" for i in doppelt))
    zeilen.extend(f"[{n}] {_geld(betrag)}" for n, betrag in positionen)
    return "\n\n".join(zeilen), docs
