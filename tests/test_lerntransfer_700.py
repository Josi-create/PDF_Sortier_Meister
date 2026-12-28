from unittest.mock import Mock
import pytest
from src.core import lerntransfer as lt
from src.ml.classifier import PDFClassifier


def test_austausch_und_erneuter_import(tmp_path):
    pfad = tmp_path / "transfer.json"
    daten = lt.zusammen({"Auto": {"Rechnung", "Versicherung"}})
    lt.exportieren(pfad, daten)
    ziel = lt.zusammen({"Auto": ["kfz"]}, lt.importieren(pfad))
    assert ziel == {"Auto": ["kfz", "rechnung", "versicherung"]}
    assert lt.zusammen(ziel, lt.importieren(pfad)) == ziel
    with pytest.raises(FileExistsError):
        lt.exportieren(pfad, daten)
    assert lt.importieren(pfad) == daten


@pytest.mark.parametrize("name", ["../Test", "a/b", "C:", ".", ""])
def test_keine_pfade(tmp_path, name):
    with pytest.raises(ValueError):
        lt.exportieren(tmp_path / "a.json", {name: ["test"]})


def test_import_macht_lokalen_vorschlag(tmp_path):
    c = Mock()
    c.tfidf_matrix = None
    c._suggest_by_keywords.return_value = []
    c.config.get.return_value = {"Auto": ["kfz"]}
    c._find_folder_by_name.return_value = tmp_path / "Auto"
    erg = PDFClassifier.suggest(c, "", ["KFZ"], 1)
    assert erg[0].folder_path == tmp_path / "Auto"
    assert not erg[0].new_source
