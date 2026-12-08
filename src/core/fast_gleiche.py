"""Fast gleiche PDFs der Ablage aus dem Text des Suchindex finden (Issue #566).

Ein zweiter Scan desselben Blatts ist nie Byte-gleich, die Liste der Doppelten
(#469, Pruefsummen) findet ihn deshalb nicht. Hier wird der Text verglichen, der
im Suchindex schon je Seite liegt; keine Datei wird gelesen oder neu erkannt.

Verglichen werden nur PDFs mit derselben Seitenzahl und genug Text. Mass ist der
Anteil gemeinsamer Wortpaare (Dice-Koeffizient der Mengen aufeinanderfolgender
Wortpaare): Ein Lesefehler der Texterkennung kostet zwei Wortpaare, eine andere
Reihenfolge der Absaetze faellt dagegen auf. Gemeldet wird ab ``SCHWELLE``.

Damit es auch bei zehntausend PDFs schnell bleibt, werden nicht alle Paare
verglichen: Jedes Dokument traegt nur die seltensten seiner Wortpaare in ein
Verzeichnis ein (Praefix-Filter); zwei Dokumente ueber der Schwelle teilen dort
sicher mindestens ein Wortpaar. Nur solche Paare werden genau verglichen.
"""

from __future__ import annotations

import math
import os
import re
import stat as stat_modul
from collections import Counter
from pathlib import Path
from typing import Callable, Iterable, Optional

from src.core.duplikate import _datei_schluessel, stand_text

SCHWELLE = 0.90  # Anteil gleichen Texts, ab dem ein Paar gemeldet wird
MIN_ZEICHEN = 200  # weniger Text sagt nichts (leere Scans, nur Briefkopf)

_WORT = re.compile(r"\w+")


def wortpaare(text: str) -> frozenset[int]:
    """Die Menge aufeinanderfolgender Wortpaare (als Hashwerte), klein geschrieben."""
    woerter = _WORT.findall(text.lower())
    if len(woerter) < 2:
        return frozenset(hash(w) for w in woerter)
    return frozenset(hash(p) for p in zip(woerter, woerter[1:]))


def aehnlichkeit(a: frozenset, b: frozenset) -> float:
    """Anteil gleicher Wortpaare (0 bis 1)."""
    if not a or not b:
        return 0.0
    return 2 * len(a & b) / (len(a) + len(b))


def paare(texte: dict, schwelle: float = SCHWELLE,
          abbrechen: Optional[Callable[[], bool]] = None) -> list[tuple[object, object, float]]:
    """Alle Paare ``(schluessel_a, schluessel_b, aehnlichkeit)`` aus ``texte`` ab ``schwelle``.

    ``texte`` bildet einen beliebigen Schluessel auf den Text ab.
    """
    mengen = {k: wortpaare(t) for k, t in texte.items()}
    mengen = {k: m for k, m in mengen.items() if m}
    if len(mengen) < 2:
        return []
    # Dice >= s  <=>  Jaccard >= s / (2 - s); der Praefix-Filter rechnet mit Jaccard
    jaccard = schwelle / (2 - schwelle)
    haeufigkeit = Counter(w for m in mengen.values() for w in m)
    verzeichnis: dict[int, list] = {}
    gefunden: list[tuple[object, object, float]] = []
    for k, m in sorted(mengen.items(), key=lambda e: len(e[1])):  # kleine zuerst
        if abbrechen is not None and abbrechen():
            break
        n = len(m)
        praefix = sorted(m, key=lambda w: (haeufigkeit[w], w))[: n - math.ceil(jaccard * n - 1e-9) + 1]
        kandidaten: set = set()
        for w in praefix:
            for anderer in verzeichnis.get(w, ()):
                if len(mengen[anderer]) >= jaccard * n:  # sonst kann es nicht reichen
                    kandidaten.add(anderer)
            verzeichnis.setdefault(w, []).append(k)
        for anderer in kandidaten:
            wert = aehnlichkeit(m, mengen[anderer])
            if wert >= schwelle:
                gefunden.append((anderer, k, wert))
    return gefunden


def fast_gleiche_im_index(kandidaten: Iterable[dict], texte_holen: Callable[[list[int]], dict],
                          schwelle: float = SCHWELLE,
                          abbrechen: Optional[Callable[[], bool]] = None,
                          fortschritt: Optional[Callable[[int, int], None]] = None
                          ) -> list[tuple[int, list[Path]]]:
    """Gruppen fast gleicher PDFs aus dem Suchindex: ``[(prozent, [pfade]), ...]``.

    ``kandidaten`` kommen aus ``Suchindex.fast_gleiche_kandidaten`` (``id``, ``pfad``,
    ``seiten``, ``pruefsumme``, ``pruefsumme_stand``), ``texte_holen(ids)`` liefert
    ``{id: text}``. Byte-gleiche Dateien zeigt schon die Liste der Doppelten; von ihnen
    zaehlt hier nur eine. Eine Datei, die es nicht mehr gibt oder die sich seit dem
    Indexlauf geaendert hat, fehlt. Je Gruppe steht die aelteste Datei zuerst;
    ``prozent`` ist die kleinste Aehnlichkeit der Paare, die die Gruppe bilden.
    """
    nach_seiten: dict = {}
    summen: set = set()
    for zeile in kandidaten:
        summe = zeile.get("pruefsumme")
        if summe:
            if summe in summen:
                continue  # Byte-gleich mit einer schon aufgenommenen Datei
            summen.add(summe)
        nach_seiten.setdefault(zeile.get("seiten"), []).append(zeile)
    gruppen_liste = [g for g in nach_seiten.values() if len(g) > 1]
    gesamt = sum(len(g) for g in gruppen_liste)
    erledigt = 0

    zeilen: dict[int, dict] = {}
    kanten: list[tuple[int, int, float]] = []
    for gruppe in gruppen_liste:
        if abbrechen is not None and abbrechen():
            return []
        texte = texte_holen([z["id"] for z in gruppe])
        zeilen.update((z["id"], z) for z in gruppe)
        kanten.extend(paare(texte, schwelle, abbrechen))
        erledigt += len(gruppe)
        if fortschritt is not None:
            fortschritt(erledigt, gesamt)
    if abbrechen is not None and abbrechen():
        return []

    stand: dict[int, Optional[os.stat_result]] = {}

    def gueltig(dok_id: int) -> Optional[os.stat_result]:
        """Stat der Datei, wenn sie noch so auf der Platte liegt wie beim Indexlauf."""
        if dok_id not in stand:
            zeile = zeilen[dok_id]
            try:
                st = os.stat(zeile["pfad"])
            except (OSError, ValueError):
                st = None
            if st is not None and not stat_modul.S_ISREG(st.st_mode):
                st = None
            if (st is not None and zeile.get("pruefsumme_stand")
                    and zeile["pruefsumme_stand"] != stand_text(st.st_size, st.st_mtime_ns)):
                st = None  # seit dem Indexlauf geaendert
            stand[dok_id] = st
        return stand[dok_id]

    eltern: dict[int, int] = {}
    tiefster: dict[int, float] = {}

    def wurzel(i: int) -> int:
        while eltern[i] != i:
            eltern[i] = eltern[eltern[i]]
            i = eltern[i]
        return i

    for a, b, wert in kanten:
        sa, sb = gueltig(a), gueltig(b)
        if sa is None or sb is None:
            continue
        if _datei_schluessel(zeilen[a]["pfad"], sa) == _datei_schluessel(zeilen[b]["pfad"], sb):
            continue  # dieselbe Datei unter zwei Pfaden (Junction)
        for i in (a, b):
            eltern.setdefault(i, i)
        ra, rb = wurzel(a), wurzel(b)
        neu = min(ra, rb)
        tief = min(wert, tiefster.get(ra, 1.0), tiefster.get(rb, 1.0))
        eltern[max(ra, rb)] = neu
        tiefster[neu] = tief

    gruppen: dict[int, list[int]] = {}
    for i in eltern:
        gruppen.setdefault(wurzel(i), []).append(i)
    ergebnis = []
    for r, ids in gruppen.items():
        ids.sort(key=lambda i: (stand[i].st_mtime_ns, str(zeilen[i]["pfad"]).lower()))
        prozent = min(100, math.floor(tiefster[r] * 100 + 1e-9))
        ergebnis.append((prozent, [Path(zeilen[i]["pfad"]) for i in ids]))
    ergebnis.sort(key=lambda e: str(e[1][0]).lower())
    return ergebnis
