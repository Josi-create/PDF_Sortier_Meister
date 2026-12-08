#!/bin/bash
# ============================================
# PDF Sortier Meister - Linux-Probebau (Issue #421, Pendant zu build.sh/build.bat)
#
# NUR ZUM TESTEN, kein Release: baut dist/PDF_Sortier_Meister (PyInstaller-Ordner),
# prueft ihn mit den Rauchtests und packt daraus
#   dist/installer/PDF_Sortier_Meister-linux-x86_64.tar.gz
#   dist/installer/PDF_Sortier_Meister-x86_64.AppImage
#
# Voraussetzungen (Ubuntu/Debian), siehe .github/workflows/linux-probebau.yml:
#   sudo apt-get install tesseract-ocr tesseract-ocr-deu libegl1 libgl1 libxkbcommon0 ...
# Tesseract wird NICHT mitgeliefert, sondern aus der Paketverwaltung erwartet.
# appimagetool wird bei Bedarf nach build/ geladen (APPIMAGETOOL setzt einen eigenen Pfad).
# ============================================
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
ARCH="$(uname -m)"
ORDNER="dist/PDF_Sortier_Meister"
TARGZ="dist/installer/PDF_Sortier_Meister-linux-${ARCH}.tar.gz"
APPIMAGE="dist/installer/PDF_Sortier_Meister-${ARCH}.AppImage"

echo "========================================"
echo "PDF Sortier Meister - Linux-Probebau (${ARCH})"
echo "========================================"

if ! "$PYTHON" -c "import PyInstaller" 2>/dev/null; then
    "$PYTHON" -m pip install pyinstaller
fi

rm -rf build dist
"$PYTHON" -m PyInstaller pdf_sortier_meister.spec --clean --noconfirm

if [ ! -x "$ORDNER/PDF_Sortier_Meister" ]; then
    echo "BUILD FEHLGESCHLAGEN - $ORDNER/PDF_Sortier_Meister fehlt." >&2
    exit 1
fi

echo
echo "Rauchtest des Dienstprogramms (pdfsm-dienst)..."
"$PYTHON" scripts/rauchtest_dienst.py "$ORDNER"

echo
echo "Rauchtest der Oberflaeche (Ordner)..."
"$PYTHON" scripts/rauchtest_oberflaeche.py "$ORDNER/PDF_Sortier_Meister"

mkdir -p dist/installer
cp LICENSE "$ORDNER/LICENSE.txt"
tar -C dist -czf "$TARGZ" PDF_Sortier_Meister

echo
echo "Baue AppImage..."
APPDIR="build/AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR"
cp -a "$ORDNER" "$APPDIR/"
install -m 755 packaging/linux/AppRun "$APPDIR/AppRun"
cp packaging/linux/pdf-sortier-meister.desktop "$APPDIR/"
cp icon.png "$APPDIR/pdf-sortier-meister.png"
ln -sf pdf-sortier-meister.png "$APPDIR/.DirIcon"

TOOL="${APPIMAGETOOL:-build/appimagetool-${ARCH}.AppImage}"
if [ ! -x "$TOOL" ]; then
    curl -fsSL -o "$TOOL" \
        "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
    chmod +x "$TOOL"
fi
# Ohne FUSE (CI-Rechner) packt sich appimagetool selbst aus
APPIMAGE_EXTRACT_AND_RUN=1 ARCH="$ARCH" "$TOOL" --no-appstream "$APPDIR" "$APPIMAGE"

echo
echo "Rauchtest der Oberflaeche (AppImage)..."
"$PYTHON" scripts/rauchtest_oberflaeche.py "$APPIMAGE"

echo
echo "========================================"
echo "PROBEBAU FERTIG (kein Release)"
echo "========================================"
echo "Ordner:   $TARGZ"
echo "AppImage: $APPIMAGE"
