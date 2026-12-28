# Erste Schritte

PDF Sortier Meister (kurz PDFSM) sortiert gescannte PDFs in deine eigenen Ordner, benennt sie
sinnvoll um und findet sie später wieder. Deine PDFs bleiben in normalen Ordnern, auch in OneDrive.
Wenn du eine Cloud-KI nutzt, können Textauszüge an den Anbieter gehen. Was übertragen wird,
erfährst du im [Kapitel zur KI](06-ki.md).

## Installation

- **Windows:** `PDF_Sortier_Meister_Setup.exe` von der Release-Seite auf GitHub laden und starten.
  Windows warnt beim ersten Start („Der Computer wurde durch Windows geschützt“), weil das Programm
  noch nicht signiert ist: auf „Weitere Informationen“ und dann „Trotzdem ausführen“ klicken.
  Wer nichts installieren möchte, nimmt das portable ZIP. Der erste Start kann bis zu einer
  Minute dauern (siehe [Häufige Fragen](09-fragen.md)).
- **macOS:** Die passende DMG laden (Apple Silicon oder Intel), öffnen und „PDF Sortier Meister“
  auf „Applications“ ziehen.
- **Linux (x86-64, noch wenig erprobt):** Lade `PDF_Sortier_Meister-x86_64.AppImage` herunter.
  Erlaube in den Dateieigenschaften das Ausführen als Programm und starte die Datei.
  Für die Texterkennung installierst du Tesseract und die Sprachpakete deiner Dokumente über
  die Paketverwaltung. Unter Windows und macOS ist Tesseract bereits enthalten.
- **Update:** Die neue Version einfach über die alte installieren. Einstellungen und Lerndaten
  bleiben erhalten. **Hilfe › Nach Updates suchen...** prüft, ob es eine neuere Version gibt.
- **Was ist neu:** Beim ersten Start nach einem Update steht unten in der Statusleiste einmal
  „Neu in v…“ mit der neuen Versionsnummer. Ein Klick darauf zeigt, was seit der zuvor
  benutzten Version dazugekommen ist oder sich geändert hat, auch über übersprungene Versionen
  hinweg und ohne Internet. Das ✕ daneben blendet den Hinweis aus. Dieselbe Liste zeigt
  jederzeit **Hilfe › Was ist neu**. In der englischen Oberfläche öffnen Hinweis und Menüpunkt
  stattdessen die Release-Seite im Browser.

## Der Einrichtungs-Assistent

Beim ersten Start führt ein Assistent durch die Einrichtung:

1. **Scan-Ordner:** der Ordner, in dem neue Scans landen.
2. **Zielordner:** die Ordner, in die du sortierst (z. B. `Steuer 2026`, `Versicherungen`).
3. **KI-Assistent (freiwillig):** Der Assistent prüft die Grafikkarte und empfiehlt ein lokales
   Modell oder einen Cloud-Anbieter. Ohne KI funktioniert das Sortieren trotzdem.
4. Je nach Anbieter: **Ollama einrichten**, bei LM Studio ein Modell wählen oder den
   **API-Key** eingeben. LM Studio steht nur zur Wahl, wenn es auf dem Rechner schon läuft.
5. **Dokumentensuche:** Beim ersten Einrichten ist „Dokumentensuche einschalten“ schon gesetzt,
   und nur Scan- und Zielordner haben einen Haken. Weitere Ordner und Laufwerke stehen ohne Haken
   darunter. Wer keine Suche möchte, nimmt den Haken heraus.

Den Assistenten kannst du jederzeit über **Extras › Einrichtungs-Assistent...** erneut aufrufen.

Bei einem Cloud-Anbieter fragt der Assistent nach deiner Einwilligung. Mit „Link kopieren“
kannst du die Adresse des Anbieters in einem Browser deiner Wahl öffnen.

## Das Hauptfenster

Oben stehen drei Reiter: **„Sortieren“**, **„Suche“** (die Volltextsuche) und **„Chat“**
(Fragen an die KI; beide siehe [Suche, Mails und Chat](05-suche-chat.md)). Der Reiter
„Sortieren“ hat drei Spalten:

- **Links** die Dateien des Scan-Ordners als Kacheln. Darüber die Reiter **„PDFs“** und
  **„Korrespondenten“**.
- **In der Mitte** die gewählte PDF: oben ihr Name und der Ordner, in dem sie liegt, dazu der
  vorgeschlagene Dateiname, die Metadaten und die Vorschau.
- **Rechts** die Zielordner: oben „Vorgeschlagene Ziele“ als Kacheln, darunter der
  Ordnerbaum.

**Hilfe › Erste Schritte** zeigt die Kurzanleitung zu diesem Ablauf noch einmal. **Hilfe ›
Handbuch** (`F1`) öffnet dieses Handbuch. Mit **Hilfe › Frage zum Programm…** beantwortet der Chat
Fragen zur Bedienung aus dem Handbuch (siehe [Suche, Mails und Chat](05-suche-chat.md)).
**Hilfe › Über PDF Sortier Meister** zeigt auch das Vorschaubild des Musikvideos „Sort It,
Meister“; ein Klick darauf öffnet das Video bei YouTube im Browser.

## Der Ablauf in drei Schritten

1. Links eine PDF anklicken. Die Mitte zeigt die Vorschau und schlägt einen Dateinamen vor.
2. Den Namen bei Bedarf anpassen.
3. Rechts auf den Zielordner klicken und die Rückfrage bestätigen. Die PDF wird verschoben und
   umbenannt, und die Metadaten werden am Dokument notiert, alles in einem Schritt. `Strg+Z`
   macht es rückgängig.

Tipp für den Anfang: Erst mit einer Kopie eines Scan-Ordners üben. Das Programm verschiebt und
benennt Dateien wirklich um.

Weiter: [Scan-Ordner und Zielordner](02-ordner.md)
