"""Issue #459: „in die PDF geschrieben/gespeichert“ heißt an der Oberfläche „am Dokument notiert“.

Die Angaben (Betrag, Kategorie, Notiz …) liegen nur in den Metadaten der Datei; der sichtbare
Inhalt bleibt, wie er ist. Die alten Texte klangen nach geändertem Inhalt.
"""
import pytest
from PyQt6.QtGui import QFontMetrics

from src import i18n
from src.i18n import tr
from tests.conftest import patch_singletons
from tests.test_i18n import markierte_texte

#: Die drei Überschriften der Metadaten-Gruppe (Detailbereich; die ersten zwei auch im
#: Umbenennen-Fenster)
UEBERSCHRIFTEN = (
    "Metadaten (werden am Dokument notiert)",
    "Metadaten (gelernt + am Dokument notiert)",
    "Metadaten (am Dokument notiert, dort gelesen)",
)

#: Die längste Überschrift vor der Umstellung (Maß für die Breite, siehe Test)
BISHER_LAENGSTE = "Metadaten (aus PDF gelesen, werden in PDF " + "gespeichert)"

#: So durften die Angaben nicht mehr beschrieben werden. Die OCR-Textebene („… in die PDF
#: gelegt“) ist nicht gemeint: Dort kommt wirklich etwas in die Datei.
ALT_DEUTSCH = ("in pdf gespeichert", "in die pdf schreiben", "in die pdf geschrieben",
               "von selbst in der pdf")
ALT_ENGLISCH = ("saved in the pdf", "into the pdf", "saved to the pdf")


@pytest.fixture
def sprache():
    yield i18n.set_language
    i18n.set_language("de")


def test_kein_text_der_oberflaeche_sagt_noch_in_die_pdf_geschrieben():
    treffer = {text: orte[0] for text, orte in markierte_texte().items()
               if any(alt in text.lower() for alt in ALT_DEUTSCH)}
    assert not treffer, f"Alte Formulierung (Issue #459): {treffer}"


def test_auch_die_englische_fassung_nicht():
    katalog, _ = i18n.read_po(i18n.LOCALE_DIR / "en.po")
    benutzt = markierte_texte()
    treffer = {text: englisch for text, englisch in katalog.items()
               if text in benutzt and any(alt in englisch.lower() for alt in ALT_ENGLISCH)}
    assert not treffer, f"Alte Formulierung in en.po (Issue #459): {treffer}"


def _panel(qtbot, monkeypatch, tmp_path):
    from src.utils.config import Config
    from src.utils.database import Database
    cfg = Config(config_path=tmp_path / "config.json")
    db = Database(db_path=tmp_path / "panel.db")
    patch_singletons(monkeypatch, {"get_config": lambda: cfg, "get_database": lambda: db})
    from src.gui import detail_panel as dp
    monkeypatch.setattr("src.core.pdf_metadata.read_metadata", lambda p: None)
    monkeypatch.setattr(dp._PdfMetadataReader, "start", lambda self: self.run())
    monkeypatch.setattr(dp.PdfPreviewWidget, "load_pdf", lambda self, path: None)
    panel = dp.DetailPanel()
    qtbot.addWidget(panel)
    return panel


@pytest.mark.parametrize("kuerzel", ["de", "en"])
def test_ueberschriften_sind_schmaler_als_bisher(qtbot, monkeypatch, tmp_path, sprache, kuerzel):
    """Bei 300 px Breite muss die Überschrift ganz zu lesen sein."""
    sprache(kuerzel)
    panel = _panel(qtbot, monkeypatch, tmp_path)
    gruppe = panel.metadata_group
    assert gruppe.title() == tr(UEBERSCHRIFTEN[0])
    assert "PDF" not in gruppe.title()
    # Ohne Bildschirm (offscreen) hat Qt keine echte Schrift, Pixel sagen dort nichts. Verglichen
    # wird deshalb mit der bisher längsten Überschrift in derselben Schrift: Die neuen müssen
    # deutlich schmaler sein (mit Segoe UI 9 pt nachgerechnet: höchstens rund 250 statt 302 px).
    metrik = QFontMetrics(gruppe.font())
    platz = metrik.horizontalAdvance(BISHER_LAENGSTE) * 0.9
    for text in UEBERSCHRIFTEN:
        assert tr(text) != text or kuerzel == "de", f"nicht übersetzt: {text}"
        breite = metrik.horizontalAdvance(tr(text))
        assert breite <= platz, f"{tr(text)!r} ist {breite} breit, erlaubt sind {platz:.0f}"


def test_umbenennen_fenster_und_tooltips_sprechen_von_notieren(qtbot, monkeypatch, tmp_path):
    panel = _panel(qtbot, monkeypatch, tmp_path)
    for knopf in (panel.save_metadata_btn, panel.rename_and_save_btn):
        assert "am Dokument notieren" in knopf.toolTip()
        assert "PDF" not in knopf.toolTip()

    from pathlib import Path
    quelle = (Path(i18n.__file__).resolve().parents[1] / "gui" / "rename_dialog.py").read_text(
        encoding="utf-8")
    assert f'tr("{UEBERSCHRIFTEN[0]}")' in quelle
    assert f'tr("{UEBERSCHRIFTEN[1]}")' in quelle
