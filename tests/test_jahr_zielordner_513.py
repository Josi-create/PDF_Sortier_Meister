"""Issue #513: Jahreszahl im Zielordner oder darueber verhindert den Jahreswechsel-Vorschlag nicht."""
from src.core import neuer_ordner
from src.core.similar_documents import jahr_umschreiben, year_adjusted_folder
from src.ml.classifier import PDFClassifier, Suggestion


def _tree(base, *folders):
    for f in folders:
        (base / f).mkdir(parents=True, exist_ok=True)
    return base


def test_jahr_umschreiben_regeln():
    # unterhalb des Zielordners wird umgeschrieben, ein Sammel-Zielordner bleibt
    assert jahr_umschreiben(["Archiv 2015", "Steuer 2025"], 2026) == ["Archiv 2015", "Steuer 2026"]
    # Zielordner mit demselben Jahr wie darunter oder ohne Jahr darunter wechselt mit
    assert jahr_umschreiben(["Steuer 2025", "Werbungskosten 2025"], 2026) == [
        "Steuer 2026", "Werbungskosten 2026"]
    assert jahr_umschreiben(["Steuer 2025", "Werbungskosten"], 2026) == ["Steuer 2026", "Werbungskosten"]
    assert jahr_umschreiben(["Ablage", "Steuer 2025"], 2026) == ["Ablage", "Steuer 2026"]


def test_jahr_ueber_dem_zielordner_bleibt(tmp_path):
    """Ordner oberhalb des Zielordners (Benutzername, Temp-Ordner) mit Jahreszahl."""
    oben = tmp_path / "Nutzer 2031"
    root = _tree(oben / "Ablage", "Steuer 2025", "Steuer 2026")
    out = PDFClassifier._year_variant(root / "Steuer 2025", "Ablage/Steuer 2025", 2026,
                                      root_folders=[root])
    assert out == (root / "Steuer 2026", "Ablage/Steuer 2026")
    assert year_adjusted_folder("Ablage/Steuer 2025", 2026, [root]) == "Ablage/Steuer 2026"


def test_sammel_zielordner_mit_jahr_bleibt(tmp_path):
    """Beispiel aus dem Issue: Zielordner "Archiv 2015", darin "Steuer 2025" und "Steuer 2026"."""
    root = _tree(tmp_path / "Archiv 2015", "Steuer 2025", "Steuer 2026")
    out = PDFClassifier._year_variant(root / "Steuer 2025", "Archiv 2015/Steuer 2025", 2026,
                                      root_folders=[root])
    assert out == (root / "Steuer 2026", "Archiv 2015/Steuer 2026")
    assert year_adjusted_folder("Archiv 2015/Steuer 2025", 2026, [root]) == "Archiv 2015/Steuer 2026"


def test_suggest_with_subfolders_sammel_zielordner(tmp_path):
    root = _tree(tmp_path / "Archiv 2015", "Steuer 2025", "Steuer 2026")
    c = PDFClassifier.__new__(PDFClassifier)
    c.suggest = lambda *a, **k: [Suggestion(root / "Steuer 2025", "Steuer 2025", 0.8, "gelernt")]
    out = c.suggest_with_subfolders("text", None, detected_date="2026-03-14", root_folders=[root])
    assert out[0].relative_path == "Archiv 2015/Steuer 2026"


def test_jahres_zielordner_bestehend_nur_wenn_auch_zielordner(tmp_path):
    alt = _tree(tmp_path / "Steuer 2025", "Werbungskosten 2025")
    neu = _tree(tmp_path / "Steuer 2026", "Werbungskosten 2026")
    ordner = alt / "Werbungskosten 2025"
    rel = "Steuer 2025/Werbungskosten 2025"
    erwartet = (neu / "Werbungskosten 2026", "Steuer 2026/Werbungskosten 2026")
    assert PDFClassifier._year_variant(ordner, rel, 2026, root_folders=[alt, neu]) == erwartet
    assert year_adjusted_folder(rel, 2026, [alt, neu]) == "Steuer 2026/Werbungskosten 2026"
    # "Steuer 2026" ist kein Zielordner: kein Vorschlag aus einem fremden Ordner
    assert PDFClassifier._year_variant(ordner, rel, 2026, root_folders=[alt]) is None


def test_neu_schlaegt_neuen_jahres_zielordner_vor(tmp_path):
    alt = _tree(tmp_path / "Steuer 2025", "Werbungskosten 2025")
    s = Suggestion(alt / "Werbungskosten 2025", "Werbungskosten 2025", 0.8, "gelernt",
                   relative_path="Steuer 2025/Werbungskosten 2025")
    vorschlag = neuer_ordner.jahres_neuer_ordner([s], 2026, [alt])
    assert vorschlag is not None
    assert vorschlag.folder_path == tmp_path / "Steuer 2026" / "Werbungskosten 2026"
    assert vorschlag.relative_path == "Steuer 2026/Werbungskosten 2026"
    assert neuer_ordner.neuer_zielordner(vorschlag.folder_path, [alt]) == tmp_path / "Steuer 2026"


def test_neu_bei_sammel_zielordner_nur_darunter(tmp_path):
    root = _tree(tmp_path / "Archiv 2015", "Steuer 2025")
    s = Suggestion(root / "Steuer 2025", "Steuer 2025", 0.8, "gelernt",
                   relative_path="Archiv 2015/Steuer 2025")
    vorschlag = neuer_ordner.jahres_neuer_ordner([s], 2026, [root])
    assert vorschlag.folder_path == root / "Steuer 2026"
    assert neuer_ordner.neuer_zielordner(vorschlag.folder_path, [root]) is None


def test_neuer_zielordner_nur_fuer_jahresordner(tmp_path):
    alt = tmp_path / "Steuer 2025"
    assert neuer_ordner.neuer_zielordner(tmp_path / "Fremd" / "X", [alt]) is None
    assert neuer_ordner.neuer_zielordner(alt / "X", [alt]) is None
    assert neuer_ordner.neuer_zielordner(tmp_path / "Ablage" / "X", [tmp_path / "Ablage 2"]) is None
