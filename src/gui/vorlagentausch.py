"""Austausch einer einzelnen Dateinamenvorlage (#700)."""
import json
from pathlib import Path
import unicodedata

from PyQt6.QtCore import QIODevice, QSaveFile, Qt
from PyQt6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from src.core.filename_placeholders import (
    PLACEHOLDER_BY_KEY, PRESETS, preset_display_name, render_example, split_pattern,
)
from src.i18n import tr


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def _valid(text):
    return (isinstance(text, str) and 0 < len(text) <= 512 and text.strip() == text
            and text.isprintable() and all(unicodedata.category(c) != "Cs" for c in text))


def validate(name, pattern):
    if not _valid(name) or not _valid(pattern):
        raise ValueError
    for kind, value in split_pattern(pattern):
        if kind == "key" and value not in PLACEHOLDER_BY_KEY:
            raise ValueError
        if kind == "text" and any(c in value for c in '{}<>:"/\\|?*'):
            raise ValueError


def read_template(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(16385)
    if len(raw) > 16384:
        raise ValueError
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
    if not isinstance(data, dict) or set(data) != {"version", "name", "pattern"}:
        raise ValueError
    if type(data["version"]) is not int or data["version"] != 1:
        raise ValueError
    validate(data["name"], data["pattern"])
    return data["name"], data["pattern"]


def _confirm(parent, title, detail, action):
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setTextFormat(Qt.TextFormat.PlainText)
    box.setText(detail)
    accept = box.addButton(action, QMessageBox.ButtonRole.AcceptRole)
    cancel = box.addButton(QMessageBox.StandardButton.Cancel)
    box.setDefaultButton(cancel)
    box.exec()
    return box.clickedButton() is accept


def _preview(name, pattern):
    return tr("Name: {name}\nMuster: {pattern}\nBeispiel: {example}").format(
        name=name, pattern=pattern, example=render_example(pattern))


def export_template(parent, selected):
    if not selected:
        return
    title = tr("Vorlage exportieren")
    name, pattern = selected
    try:
        validate(name, pattern)
    except ValueError:
        QMessageBox.warning(parent, title, tr("Bitte kurze Namen und gültige Bausteine verwenden."))
        return
    text = _preview(name, pattern) + "\n\n" + tr("Name und Muster werden geteilt. Bitte auf persönliche Angaben prüfen.")
    if not _confirm(parent, title, text, tr("Speicherort wählen…")):
        return
    path, _ = QFileDialog.getSaveFileName(parent, title, "PDFSM.json", "JSON (*.json)")
    if not path:
        return
    raw = json.dumps({"version": 1, "name": name, "pattern": pattern}, ensure_ascii=False).encode()
    file = QSaveFile(path)
    if not file.open(QIODevice.OpenModeFlag.WriteOnly) or file.write(raw) != len(raw) or not file.commit():
        QMessageBox.warning(parent, title, tr("Die Vorlagendatei konnte nicht gespeichert werden."))


def import_template(parent, existing):
    title = tr("Vorlage importieren")
    path, _ = QFileDialog.getOpenFileName(parent, title, "", "JSON (*.json)")
    if not path:
        return None
    try:
        name, pattern = read_template(path)
    except (ValueError, RecursionError, OSError):
        QMessageBox.warning(parent, title, tr("Vorlage nicht lesbar. Bitte Format, Version und Bausteine prüfen."))
        return None
    if any(p == pattern for _, p in existing + PRESETS):
        QMessageBox.information(parent, title, tr("Dieses Muster ist bereits vorhanden."))
        return None
    reserved = {s.casefold() for n, _ in PRESETS for s in (n, preset_display_name(n))}
    by_name = {n.casefold(): p for n, p in existing}
    while True:
        old = by_name.get(name.casefold())
        if _valid(name) and name.casefold() not in reserved:
            detail = _preview(name, pattern)
            if not old:
                if not _confirm(parent, title, detail, tr("Als Vorlage hinzufügen")):
                    return None
                return existing + [(name, pattern)]
            detail += "\n\n" + tr("Lokales Muster: {old}").format(old=old)
            box = QMessageBox(parent)
            box.setWindowTitle(title)
            box.setTextFormat(Qt.TextFormat.PlainText)
            box.setText(detail)
            rename = box.addButton(tr("Anderen Namen wählen…"), QMessageBox.ButtonRole.ActionRole)
            replace = box.addButton(tr("Lokale Vorlage ersetzen"), QMessageBox.ButtonRole.DestructiveRole)
            box.setDefaultButton(box.addButton(QMessageBox.StandardButton.Cancel))
            box.exec()
            if box.clickedButton() is replace:
                return [(n, pattern if n.casefold() == name.casefold() else p) for n, p in existing]
            if box.clickedButton() is not rename:
                return None
        name, ok = QInputDialog.getText(parent, title, tr("Neuer, freier Vorlagenname:"), text=name)
        if not ok:
            return None
        name = name.strip()
