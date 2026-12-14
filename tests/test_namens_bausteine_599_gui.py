"""Issue #599: farbige Bausteine der Namensvorlage (Zerlegen, Entfernen, Umsortieren, Farben)."""
import pytest

from src.gui.namens_bausteine import (
    KEY,
    TRENNER,
    WORT,
    BausteinZeile,
    baustein_farbe,
    ohne,
    verschoben,
    zerlegen,
    zusammensetzen,
)


@pytest.mark.parametrize("muster", [
    "", "{datum}_{kontakt}_{betreff}", "{initialen} {ordnernummern}-{datum_kompakt}-{betreff}",
    "Akte {datum}. Für Müller_{lieferant}", "{datum", "__{datum}--", "{ Datum }",
])
def test_zerlegen_und_zusammensetzen_ergibt_wieder_das_muster(muster):
    teile = zerlegen(muster)
    # Schluessel werden klein und ohne Leerzeichen geschrieben, sonst bleibt alles
    assert zusammensetzen(teile) == muster.replace("{ Datum }", "{datum}")


def test_zerlegen_trennt_bausteine_woerter_und_trennzeichen():
    assert zerlegen("Akte {datum}_-{kontakt}") == [
        (WORT, "Akte"), (TRENNER, " "), (KEY, "datum"), (TRENNER, "_-"), (KEY, "kontakt"),
    ]


@pytest.mark.parametrize("muster, index, erwartet", [
    ("{datum}_{kontakt}_{betreff}", 2, "{datum}_{betreff}"),   # Mitte: Trenner davor geht mit
    ("{datum}_{kontakt}_{betreff}", 0, "{kontakt}_{betreff}"),  # Anfang: Trenner dahinter
    ("{datum}_{kontakt}_{betreff}", 4, "{datum}_{kontakt}"),    # Ende
    ("{datum}_{kontakt}", 1, "{datum}{kontakt}"),               # nur das Trennzeichen
    ("{datum}", 0, ""),
    ("{datum}", 7, "{datum}"),                                  # Index daneben: nichts
])
def test_ohne_entfernt_baustein_samt_einem_trennzeichen(muster, index, erwartet):
    assert zusammensetzen(ohne(zerlegen(muster), index)) == erwartet


@pytest.mark.parametrize("von, nach, erwartet", [
    (4, 0, "{betreff}_{datum}-{kontakt}"),
    (0, 4, "{kontakt}_{betreff}-{datum}"),
    (0, 2, "{kontakt}_{datum}-{betreff}"),
    (2, 2, "{datum}_{kontakt}-{betreff}"),
    (1, 0, "{datum}_{kontakt}-{betreff}"),   # ein Trennzeichen wandert nicht
])
def test_verschoben_tauscht_bausteine_trennzeichen_bleiben(von, nach, erwartet):
    assert zusammensetzen(verschoben(zerlegen("{datum}_{kontakt}-{betreff}"), von, nach)) == erwartet


def _leuchtdichte(hexwert: str) -> float:
    def kanal(c: int) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hexwert[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * kanal(r) + 0.7152 * kanal(g) + 0.0722 * kanal(b)


def test_weisse_schrift_ist_auf_jeder_bausteinfarbe_lesbar():
    """Kontrast mindestens 4,5:1 (WCAG AA) gegen Weiss, im hellen und im dunklen Schema."""
    from src.gui.farben import FARBEN
    namen = [n for n in FARBEN if n.startswith("baustein_")]
    assert len(namen) >= 10
    for name in namen:
        for wert in FARBEN[name]:
            kontrast = 1.05 / (_leuchtdichte(wert) + 0.05)
            assert kontrast >= 4.5, f"{name} {wert}: {kontrast:.2f}"


def test_jeder_baustein_hat_farbe_und_klartext_namen():
    from src.core.filename_placeholders import ALL_PLACEHOLDERS, placeholder_name
    from src.gui.farben import FARBEN
    for ph in ALL_PLACEHOLDERS:
        assert baustein_farbe(ph.key) in FARBEN
        assert placeholder_name(ph.key) and "{" not in placeholder_name(ph.key)
    assert baustein_farbe("ordnernummern") == baustein_farbe("ordnerpfad") == "baustein_ordner"
    assert baustein_farbe("lieferant") == "baustein_eigen"
    assert placeholder_name("lieferant") == "Lieferant"
    # verschiedene Felder, verschiedene Farben (Datum blau, Korrespondent lila ...)
    assert len({baustein_farbe(k) for k in ("datum", "kontakt", "kategorie", "betreff", "betrag")}) == 5


def test_zeile_meldet_aenderung_nur_bei_bedienung(qtbot):
    zeile = BausteinZeile()
    qtbot.addWidget(zeile)
    gemeldet = []
    zeile.muster_geaendert.connect(gemeldet.append)
    zeile.set_muster("{datum}_{kontakt}")
    assert gemeldet == [] and len(zeile.chips()) == 3
    zeile.verschieben(0, 2)
    assert gemeldet == ["{kontakt}_{datum}"]
    zeile.entfernen(0)
    assert gemeldet[-1] == "{datum}" and zeile.muster() == "{datum}"
    zeile.set_muster("")
    assert zeile.chips() == [] and len(gemeldet) == 2


def test_chips_tragen_die_farbe_ihres_bausteins(qtbot):
    from src.gui.farben import farbe
    zeile = BausteinZeile()
    qtbot.addWidget(zeile)
    zeile.set_muster("{betrag} Akte")
    betrag, _trenner, wort = zeile.chips()
    assert farbe("baustein_betrag") in betrag.styleSheet()
    assert farbe("baustein_betrag") not in wort.styleSheet()
    assert not _trenner.ziehbar and wort.ziehbar and betrag.ziehbar
