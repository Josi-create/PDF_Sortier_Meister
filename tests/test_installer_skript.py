"""Das Setup beendet die Dienstprogramme der Dokumentensuche selbst (Issue #229).

Das Inno-Setup-Skript laesst sich in der Testumgebung nicht ausfuehren; geprueft wird,
dass die noetigen Bausteine im Skript stehen und zu den gebauten Programmnamen passen.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROH = (ROOT / "installer.iss").read_bytes()
SKRIPT = ROH.decode("utf-8-sig")
CODE = SKRIPT.split("[Code]", 1)[1]


def _rumpf(kopf: str) -> str:
    """Text einer Routine ab ihrer Kopfzeile bis zum abschliessenden ``end;`` am Zeilenanfang."""
    start = CODE.index(kopf)
    return CODE[start:CODE.index("\nend;", start)]


def test_skript_hat_bom_wegen_der_umlaute():
    # Ohne BOM liest Inno Setup die Datei je nach Version als ANSI: Umlaute im Hinweis waeren zerstoert
    assert ROH.startswith(b"\xef\xbb\xbf")
    assert "für" in SKRIPT


def test_dienstnamen_passen_zum_build():
    spec = (ROOT / "pdf_sortier_meister.spec").read_text(encoding="utf-8")
    for name in ("pdfsm-dienst", "pdfsm-dienstw"):
        assert f'name="{name}"' in spec
        assert f"'{name}.exe'" in CODE


def test_vor_dem_kopieren_und_vor_der_deinstallation_werden_dienste_beendet():
    for kopf in ("function PrepareToInstall(", "procedure CurUninstallStepChanged("):
        assert "DienstprozesseBeenden(ExpandConstant('{app}'))" in _rumpf(kopf)


def test_nur_prozesse_aus_dem_installationsordner():
    rumpf = _rumpf("function DienstnameAus(")
    assert "CompareText(ExtractFilePath(Pfad), AddBackslash(Ordner))" in rumpf
    # kein pauschales Beenden nach Namen
    assert "taskkill" not in SKRIPT.lower()


def test_hinweis_zum_neustart_des_ki_assistenten_in_beiden_sprachen():
    sprachen = set(re.findall(r'^Name: "(\w+)"; MessagesFile', SKRIPT, re.MULTILINE))
    assert sprachen == {"german", "english"}
    for sprache in sprachen:
        assert re.search(rf"^{sprache}\.KiAssistentNeuStarten=\S", SKRIPT, re.MULTILINE)
    assert "CustomMessage('KiAssistentNeuStarten')" in _rumpf("procedure CurPageChanged(")


# --- Startbild je Setup-Sprache (Issue #359) --------------------------------

def _dateizeilen() -> list[str]:
    dateien = SKRIPT.split("[Files]", 1)[1].split("\n[", 1)[0]
    return [z for z in dateien.splitlines() if z.startswith("Source:")]


def test_setup_installiert_das_hauptprogramm_je_sprache_genau_einmal():
    zeilen = _dateizeilen()
    exe = '{#MyAppExeName}'
    # der Ordner ohne das Hauptprogramm, nur oben im Ordner ausgenommen
    ordner = [z for z in zeilen if 'dist\\PDF_Sortier_Meister\\*"' in z]
    assert len(ordner) == 1 and f'Excludes: "\\{exe}"' in ordner[0]
    deutsch = [z for z in zeilen if "Languages: german" in z]
    englisch = [z for z in zeilen if "Languages: english" in z]
    assert len(deutsch) == 1 and len(englisch) == 1
    assert f'Source: "dist\\PDF_Sortier_Meister\\{exe}"' in deutsch[0]
    assert 'Source: "dist\\startbild\\PDF_Sortier_Meister_en.exe"' in englisch[0]
    # beide landen unter demselben Namen: Verknuepfungen und Explorer-Eintrag bleiben gleich
    assert f'DestName: "{exe}"' in englisch[0]
    assert '#define MyAppExeName "PDF_Sortier_Meister.exe"' in SKRIPT
    # direkt hintereinander, damit die Kompression den gleichen Inhalt nur einmal speichert
    assert zeilen.index(englisch[0]) == zeilen.index(deutsch[0]) + 1
    # jede Setup-Sprache bekommt ein Hauptprogramm
    sprachen = set(re.findall(r'^Name: "(\w+)"; MessagesFile', SKRIPT, re.MULTILINE))
    assert sprachen == {"german", "english"}


def test_build_erzeugt_das_hauptprogramm_mit_englischem_startbild():
    spec = (ROOT / "pdf_sortier_meister.spec").read_text(encoding="utf-8")
    assert (ROOT / "SplashScreen3_en.png").is_file()
    assert 'name=f"PDF_Sortier_Meister_{_kuerzel}"' in spec
    assert 'Path(DISTPATH) / "startbild"' in spec
    # gleiches Manifest wie das deutsche Hauptprogramm (DPI), Version im Bild
    block = spec[spec.index("_splash_sprache = Splash("):spec.index("coll = COLLECT(")]
    assert "manifest=DPI_MANIFEST" in block
    assert 'f"splash_mit_version_{_kuerzel}.png"' in spec
    # nicht im Programmordner: das portable Zip und der Platzbedarf bleiben wie bisher
    assert "_exe_sprache," not in spec[spec.index("coll = COLLECT("):]

def test_setup_speichert_die_zwei_hauptprogramme_nicht_doppelt():
    # Woerterbuch groesser als eine .exe (rund 33 MB), sonst waechst das Setup um deren Groesse
    groesse = int(re.search(r"^LZMADictionarySize=(\d+)", SKRIPT, re.MULTILINE).group(1))
    assert groesse >= 65536
    assert re.search(r"^SolidCompression=yes", SKRIPT, re.MULTILINE)
