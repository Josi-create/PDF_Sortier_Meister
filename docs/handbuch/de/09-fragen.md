# Häufige Fragen und Fehler

## Windows warnt beim Installieren

Das Programm ist noch nicht signiert. Im blauen Fenster „Der Computer wurde durch Windows
geschützt“ auf „Weitere Informationen“ und dann „Trotzdem ausführen“ klicken.

## Der erste Start dauert lange

Beim ersten Start prüft Windows oft jede Programmdatei; das kann bis zu einer Minute dauern. Steht
das Startbild nach etwa 5 Sekunden noch, erscheint darin unten links „Erster Start: Windows
prüft das Programm, das kann bis zu einer Minute dauern.“ Warte dann einfach; die nächsten
Starts gehen schneller. Den Hinweis gibt es nur unter Windows.

## Ein Scan hat keinen Text

Beim Anklicken eines Scans liest PDFSM bis zu fünf Seiten, auf denen noch Text fehlt.
Die Dokumentensuche kann die übrigen Bildseiten im Hintergrund lesen. Prüfe dafür in den
Einstellungen, ob die Texterkennung eingeschaltet ist und welcher Wert bei „Höchstens
Bildseiten je PDF:“ steht. Sind noch mehr Bildseiten offen, überspringt die automatische
Texterkennung das Dokument. Die Voreinstellung ist 1.000, mit 0 entfällt die Grenze.

Die Texterkennung beim Anklicken hat eine Zeitgrenze von drei Minuten je Datei. Dauert sie
länger, arbeitet PDFSM mit dem bis dahin erkannten Text weiter, und in der Mitte steht z. B.
„Texterkennung dauerte zu lange, Vorschläge ohne Seiten 3 bis 5“. Die Wartezeit auf die Antwort
der KI zählt nicht zu dieser Grenze.

## Die erste Analyse mit Ollama dauert lange

Beim ersten Aufruf nach dem Start lädt Ollama das Modell in den Speicher. Das dauert ein bis zwei
Minuten, danach geht es schneller. Nach fünf Minuten ohne Anfrage nimmt Ollama das Modell wieder
aus dem Speicher; der nächste Aufruf dauert dann noch einmal so lange. Ohne passende
Grafikkarte braucht jedes Dokument eine halbe bis mehrere Minuten; ein gelbes Band oben sagt das
beim ersten Analysieren. Siehe [KI-Anbieter](06-ki.md).

## Das Modell fehlt oder Ollama läuft nicht

Ein Doppelklick auf die KI-Anzeige rechts unten in der Statusleiste („LLM: …“) öffnet das Fenster
„Hintergrund-Analyse“. Dort steht, was fehlt, mit einem Knopf zum Beheben („Ollama starten“ oder
ein installiertes Modell übernehmen).

Zeigt die Modellauswahl nicht alle installierten Modelle und hast du den Modellordner von Ollama
verlegt, hilft die Umgebungsvariable `OLLAMA_MODELS`; siehe [KI-Anbieter](06-ki.md).

## Etwas versehentlich verschoben oder umbenannt

`Strg+Z` macht es rückgängig. Gelöschte Dateien liegen im Papierkorb. Wo es keinen Papierkorb
gibt (z. B. auf manchen Netzlaufwerken), fragt PDFSM vorher, ob endgültig gelöscht werden soll.

## PaperPort-Dateien (.max)

PDF Sortier Meister zeigt die alten PaperPort-Dateien mit der Endung `.max` nicht an. Wer noch
welche hat, wandelt sie vorher in PaperPort nach PDF um.

Die Unterstützung für `.max` wird nicht von sich aus gebaut, weil vermutlich kaum jemand diese
Dateien noch hat. Wer sie braucht, legt auf GitHub ein Issue an: Auf Wunsch (und für einen
Kaffee) baut der Entwickler das gern ein.

## Wo liegen meine Daten?

Konfiguration, Lernhistorie, Suchindex und Protokolle liegen unter Windows in
`%APPDATA%\PDF_Sortier_Meister`, unter macOS in
`~/Library/Application Support/PDF_Sortier_Meister`. Unter Linux ist es standardmäßig
`~/.local/share/PDF_Sortier_Meister`. Ist `XDG_DATA_HOME` gesetzt, liegt der Ordner
`PDF_Sortier_Meister` dort. Beim Deinstallieren bleiben sie absichtlich
erhalten; wer alles entfernen möchte, löscht danach diesen Ordner.

## Einen Fehler melden

Fehler und Wünsche bitte als Issue auf GitHub melden:
<https://github.com/Josi-create/PDF_Sortier_Meister/issues>

Sehr hilfreich ist die Protokolldatei `logs\pdf_sortier_meister.log` im Datenordner (siehe „Wo
liegen meine Daten?“). Den vollen Pfad zeigt auch das Fenster „Hintergrund-Analyse“ in der Zeile
„Log-Datei:“; es öffnet sich mit einem Doppelklick auf die KI-Anzeige rechts unten in der
Statusleiste. Meist reichen die letzten 30 bis 50 Zeilen. Die Datei enthält Dateinamen; sieh die
Zeilen deshalb kurz durch, bevor du sie öffentlich einstellst. Teile von API-Schlüsseln, die mit
`sk-` beginnen (OpenAI, OpenRouter, Anthropic), schreibt PDFSM nur als `sk-***` hinein.

Dauert der Programmstart lange, steht im Protokoll bei jedem Start, nach wie vielen Sekunden
die Programmteile geladen, das Hauptfenster gebaut und sichtbar war (Zeilen „Start: …“).

Reagiert das Fenster länger als 10 Sekunden nicht („Keine Rückmeldung“), schreibt PDFSM von
selbst ins Protokoll, an welcher Stelle im Programm es gerade steht, und danach, wie lange der
Stillstand gedauert hat. Wurde das Programm währenddessen beendet, steht der Eintrag nach dem
nächsten Start im Protokoll. Bei einem Hänger hilft die Protokolldatei deshalb besonders.

## Unterstützen

PDF Sortier Meister ist freie Software (GPL-3.0). **Hilfe › Unterstützen ...** zeigt, wie du die
Arbeit mit einem Kaffee unterstützen kannst. Dadurch wird nichts freigeschaltet.
