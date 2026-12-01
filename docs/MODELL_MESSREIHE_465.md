# Messreihe zur Modell-Empfehlung für Ollama (Issue #465)

Stand: 01.12.2026. Die Messreihe prüft die Tabelle `MODEL_TIERS` in `src/utils/hardware.py` mit eigenen
Messungen, statt Herstellerangaben zu übernehmen.

## Ergebnis in Kürze

| Stufe | Bisher | Jetzt | Sicherheit |
|---|---|---|---|
| ohne Grafikkarte, ab 16 GB Arbeitsspeicher | gemma3:1b | **gemma4:e2b-it-qat** | klar |
| 4 bis unter 10 GB Grafikspeicher | gemma3:4b | **gemma4:e2b-it-qat** | klar |
| 10 bis unter 15 GB | gemma4:12b | bleibt | klar |
| ab 15 GB | gpt-oss:20b | bleibt | im Chat klar besser als gemma4:12b |
| ab 24 GB | keine eigene Stufe | offen, nicht gemessen | – |

- `gemma4:e2b-it-qat` schlägt `gemma3:4b` in jeder Spalte, ist gleich schnell und braucht weniger Grafikspeicher.
  Ohne Grafikkarte braucht es rund 19 s je Dokument; `gemma3:1b` war dort kaum schneller und lieferte keinen
  einzigen Dateinamen.
- `gemma4:12b` ist das einzige Modell ohne einen einzigen Fehler. Kein Kandidat für 8 oder 12 GB war besser.
- `gpt-oss:20b` ist beim Sortieren nicht treffsicherer als `gemma4:12b`, nur schneller. Im Chat beantwortet es
  schwere Fragen aber deutlich besser (14 von 14 gegen 8 von 14). Qwen3.8-27B IQ3_S ist gleich gut, aber dreimal
  so langsam.
- Nebenbefund: Mit Ollamas Standardkontext (4096) funktioniert der Chat nicht richtig, weil das Programm keine
  Kontextgröße setzt (siehe „Chat-Messung“).
- Karten ab 24 GB wurden nicht gemessen: Der Messrechner hat 16 GB.

## Wie gemessen wurde

- Rechner: Ryzen 7 5800X3D (8 Kerne), 32 GB Arbeitsspeicher, NVIDIA GeForce RTX 5080 mit 16 GB Grafikspeicher,
  davon rund 2,3 GB schon durch den Desktop belegt. Ollama 0.40.19.
- 18 erfundene deutsche Dokumente (Rechnung, Stromabrechnung, Versicherung, Steuerbescheid, Arztbrief, Kontoauszug,
  Entgeltabrechnung, Mahnung, Mietvertrag und weitere), 15 mit Textebene, 3 nur als Bild über die OCR des Programms.
  Jedes hat eine Solllösung (`tools/messreihe_465/dokumente.py`). Keine echten Dokumente.
- Weg wie im Programm: Text über `PDFAnalyzer`, dann `OllamaProvider.suggest_filename` mit dessen Prompt, den
  Vorgaben aus `Config.DEFAULTS` (Temperatur 0,3, höchstens 2000 Token, 1500 Zeichen Text) und der Denkstufe des
  Programms (`think: false`, bei gpt-oss `low`).
- Zwei Durchgänge je Modell, also 36 Messungen je Modell. Ladezeit und erster Aufruf nach dem Laden stehen getrennt.
- Eigener Ollama-Server mit Ollamas Standardwerten (**Kontext 4096**) und ein eigenes, leeres Profil. So zeigt die
  Messung, was ein neuer Nutzer bekommt.
- Für die Stufe „ohne Grafikkarte“ lief derselbe Ablauf mit versteckter Grafikkarte (`--nur-prozessor`); Ollama
  meldete dabei 0 GB auf der Karte.

## Messung mit Grafikkarte

Treffer über beide Durchgänge. „Betrag“ zählt nur bei den 12 Dokumenten, bei denen der Prompt eine eindeutige
Antwort verlangt. „Dateiname“ heißt: Form nach den Regeln des Prompts und das richtige Datum vorn. „Grafikspeicher“
ist der Zuwachs laut `nvidia-smi` beim geladenen Modell. Alle 648 Messungen liefen ohne Fehler.

| Stufe | Modell | Kategorie | Datum | Betrag | Absender | Dateiname | s je Dok. | Token/s | Laden s | 1. Aufruf s | Grafikspeicher GB | ganz auf Karte | Datei GB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 16 | **gpt-oss:20b** (bisher und jetzt) | 34/36 | 33/36 | 22/24 | 34/36 | 33/36 | 1,9 | 178 | 49 | 44 | 12,4 | ja | 13 |
| 10 | **gemma4:12b** (bisher und jetzt) | 36/36 | 36/36 | 24/24 | 36/36 | 36/36 | 3,4 | 93 | 34 | 51 | 8,3 | ja | 7,6 |
| 4 | **gemma3:4b** (bisher) | 28/36 | 34/36 | 20/24 | 16/36 | 27/36 | 1,2 | 213 | 3 | 1 | 3,9 | ja | 3,4 |
| ohne | **gemma3:1b** (bisher) | 23/36 | 35/36 | 6/24 | 7/36 | 0/36 | 0,6 | 412 | 9 | 31 | 1,1 | ja | 0,8 |
| 4 | qwen3.5:4b | 36/36 | 34/36 | 21/24 | 35/36 | 29/36 | 1,7 | 189 | 6 | 3 | 3,9 | ja | 3,3 |
| 4 | ministral-3:3b | 34/36 | 36/36 | 19/24 | 30/36 | 12/36 | 1,4 | 254 | 10 | 2 | 3,7 | ja | 3,0 |
| 4 | **gemma4:e2b-it-qat** (jetzt) | 36/36 | 36/36 | 22/24 | 35/36 | 34/36 | 1,1 | 287 | 4 | 12 | 2,9 | ja | 4,3 |
| 4 | llama3.2:latest | 21/36 | 36/36 | 12/24 | 23/36 | 36/36 | 1,0 | 284 | 3 | 5 | 2,7 | ja | 2,0 |
| 8 | qwen3.5:9b | 36/36 | 34/36 | 22/24 | 34/36 | 30/36 | 2,5 | 128 | 4 | 3 | 6,5 | ja | 6,6 |
| 8 | ministral-3:8b | 34/36 | 36/36 | 13/24 | 34/36 | 28/36 | 2,9 | 135 | 3 | 3 | 6,5 | ja | 6,0 |
| 8 | qwen3:8b | 34/36 | 36/36 | 24/24 | 30/36 | 36/36 | 2,4 | 141 | 5 | 3 | 5,7 | ja | 5,2 |
| 10 | gemma3:12b | 36/36 | 35/36 | 24/24 | 33/36 | 35/36 | 3,4 | 94 | 8 | 4 | 9,0 | ja | 8,1 |
| 10 | gemma4:e4b | 36/36 | 36/36 | 24/24 | 28/36 | 36/36 | 1,9 | 176 | 11 | 2 | 4,4 | ja | 9,6 |
| 12 | qwen3:14b-q4_K_M | 35/36 | 34/36 | 24/24 | 27/36 | 34/36 | 3,9 | 87 | 7 | 4 | 9,5 | ja | 9,3 |
| 12 | ministral-3:14b | 36/36 | 35/36 | 23/24 | 36/36 | 28/36 | 4,3 | 92 | 4 | 4 | 9,4 | ja | 9,1 |
| 12 | phi4:14b | 35/36 | 36/36 | 24/24 | 27/36 | 36/36 | 3,8 | 88 | 3 | 18 | 9,6 | ja | 9,1 |
| 16 | Qwen3.8-27B IQ3_S (hf.co/ISTA-DASLab) | 36/36 | 36/36 | 24/24 | 35/36 | 30/36 | 5,9 | 61 | 10 | 79 | 13,0 | ja | 12 |
| 16 | gemma4:26b-a4b-it-qat | 34/36 | 36/36 | 24/24 | 34/36 | 34/36 | 3,0 | 108 | 18 | 4 | 13,4 | nein | 15 |

## Messung nur auf dem Prozessor

Dieselben 18 Dokumente, zwei Durchgänge, Grafikkarte versteckt (0 GB auf der Karte), 8 Kerne. Kein Fehler, keine
Zeitüberschreitung.

| Modell | Kategorie | Datum | Betrag | Absender | Dateiname | s je Dok. | längste s | Token/s | Arbeitsspeicher GB |
|---|---|---|---|---|---|---|---|---|---|
| **gemma4:e2b-it-qat** (jetzt) | 36/36 | 36/36 | 23/24 | 36/36 | 34/36 | 18,7 | 21 | 20 | 3,6 |
| qwen3.5:4b | 36/36 | 34/36 | 20/24 | 34/36 | 30/36 | 43,2 | 47 | 10 | 3,1 |
| gemma3:4b | 31/36 | 35/36 | 20/24 | 16/36 | 25/36 | 32,7 | 36 | 12 | 2,9 |
| **gemma3:1b** (bisher) | 21/36 | 34/36 | 8/24 | 7/36 | 0/36 | 12,5 | 14 | 39 | 0,9 |

`gemma4:e2b-it-qat` ist ohne Grafikkarte das schnellste der drei brauchbaren Modelle. `gemma3:1b` ist nur ein
Drittel schneller und für die Aufgabe unbrauchbar. Auf einem langsameren Prozessor dauert ein Dokument
entsprechend länger; das Programm bricht einen Aufruf erst nach 120 s ab.

## Wie belastbar das ist

- **18 Dokumente sind wenig.** Die zwei Durchgänge sind kaum unabhängig: Bei niedriger Temperatur antwortet ein
  Modell meist zweimal gleich (0 bis 10 abweichende Wertungen von 90 je Modell). Ein Unterschied von zwei bis vier
  Treffern von 36 ist deshalb ein bis zwei Dokumente und zählt als Rauschen.
- **„Absender“ ist die weichste Spalte.** Bei zwei Dokumenten ist die Solllösung streitbar: Arztbrief an einen
  anderen Arzt (viele Modelle nennen den Empfänger) und Mietvertrag (viele nennen den Mieter). Beim Elternbrief
  zählt auch die unterschreibende Lehrerin als richtig. Die 27/36 und 28/36 bei phi4, qwen3:14b und gemma4:e4b
  kommen fast nur daher.
- **„Dateiname“ misst nur die Form,** nicht, ob der Name gut ist. `llama3.2` hat 36/36 und ist trotzdem schlecht.
- Diese Messung prüft nur den Aufruf für Dateiname und Metadaten. **Nicht gemessen:** die Ordnerwahl mit Ordnerliste,
  lange Dokumente (alle Texte liegen unter 1500 Zeichen), englische Dokumente, macOS, eine echte 4-GB-Karte (die
  2,9 GB stammen von einer 16-GB-Karte) und langsame Prozessoren.
- Alles lief mit Kontext 4096. Der Prompt braucht rund 2000 Token; mit größerem Kontext steigt der Speicherbedarf.

## Auffälligkeiten

- **`gemma3:1b`** hat in keinem einzigen Fall einen Dateinamen vorgeschlagen, sondern den alten Namen zurückgegeben.
  Es schreibt Beispielwerte aus dem Prompt ab („123.45“ als Betrag, „Karin_Huber“ als Absender).
- **`gemma3:4b`** trifft den Absender nur in 16 von 36 Fällen, meist nennt es den Empfänger statt der Gegenpartei,
  und scheitert an allen drei OCR-Dokumenten beim Dateinamen (0/6; einmal kam gar keine Kategorie).
- **`ministral-3:3b`** setzt das Datum oft ans Ende des Namens (12/36). **`ministral-3:8b`** lässt bei Rechnungen
  den Betrag häufig weg (13/24).
- **`llama3.2`** rät bei der Kategorie (21/36) und nennt bei jeder zweiten Rechnung keinen Betrag.
- **`gpt-oss:20b`**: zweimal „Rechnung“ statt „Versicherung“ bei der Kfz-Beitragsrechnung (vertretbar), beim
  Mietvertrag der Mietbeginn statt des Vertragsdatums, bei der Einladung der Termin statt des Briefdatums.
- **OCR-Dokumente:** `gemma4:12b`, `gemma4:e2b-it-qat`, `qwen3:14b`, `gemma3:12b`, `gemma4:e4b` und `phi4`
  kommen damit so gut zurecht wie mit Textebene. `qwen3.5:4b`, `qwen3.5:9b` und `gpt-oss:20b` nehmen bei der
  Einladung zur Eigentümerversammlung den Versammlungstermin als Datum (je 4/6).
- **Erster Aufruf:** Bei `gpt-oss:20b` (44 s), `gemma4:12b` (51 s), `gemma3:1b` (31 s) und Qwen3.8-27B (79 s)
  dauerte der erste Aufruf sehr lange, obwohl das Modell schon geladen war. Die Ursache ist nicht untersucht.
  Das Programm bricht einen Aufruf nach 120 s ab; 79 s liegen noch darunter.
- **`gemma4:26b-a4b-it-qat`** passt nicht ganz auf die 16-GB-Karte (13,4 von 15,9 GB), läuft trotzdem mit 3,0 s je
  Dokument. Besser als `gemma4:12b` ist es nicht.
- Bei `gemma4:e2b-it-qat` und `gemma4:e4b` meldet Ollama selbst nur 1,7 und 3,3 GB; `nvidia-smi` zeigt 2,9 und
  4,4 GB. Die Tabelle nennt den Wert von `nvidia-smi`.

## Begründung je Stufe

**Ohne Grafikkarte.** `gemma3:1b` liefert keinen Dateinamen und falsche Beträge. `gemma4:e2b-it-qat` hat auch auf
dem Prozessor volle Treffer und braucht 19 s je Dokument und 3,6 GB Arbeitsspeicher. Die Schwelle von 16 GB
Arbeitsspeicher bleibt.

**4 GB.** `gemma4:e2b-it-qat` schlägt `gemma3:4b` in jeder Spalte: Kategorie 36 statt 28, Absender 35 statt 16,
Dateiname 34 statt 27, OCR-Dateinamen 6/6 statt 0/6. Es ist gleich schnell (1,1 s) und braucht weniger
Grafikspeicher (2,9 statt 3,9 GB). `gemma3:4b` sitzt mit 3,9 GB auf einer 4-GB-Karte an der Grenze. Der Download
ist 0,9 GB größer. `qwen3.5:4b` ist ebenfalls deutlich besser als `gemma3:4b`, braucht aber 3,9 GB. Gemessen ist
der Tag `e2b-it-qat`; der Tag `gemma4:e2b` ist eine andere, größere Datei und nicht gemessen.

**8 GB.** Eine 8-GB-Karte bekommt das 4-GB-Modell. `gemma4:12b` passt mit 8,3 GB nicht. Die Kandidaten
`gemma4:e4b`, `qwen3:8b` und `qwen3.5:9b` sind nicht messbar besser als `gemma4:e2b-it-qat`. Eine eigene Stufe
lohnt sich nach diesen Zahlen nicht.

**10 und 12 GB.** `gemma4:12b` hat als einziges Modell 36/36 in allen Spalten, in beiden Durchgängen gleich. Die
drei 14b-Kandidaten sind langsamer und nicht besser. Eine eigene 12-GB-Stufe ist nicht nötig. Die Schwelle 10000 MB
passt zu den gemessenen 8,3 GB.

**16 GB.** `gpt-oss:20b` ist schneller als `gemma4:12b` (1,9 statt 3,4 s), macht aber ein paar Fehler mehr (34, 33,
22, 34, 33 gegen durchweg volle Treffer). Das sind zwei bis drei Dokumente, also am Rand der Messunsicherheit. Für
das Sortieren allein gäbe es keinen Grund für das größere Modell. `MODEL_TIERS` gilt aber auch für den Chat; die
Chat-Messung unten zeigt, dass es dort deutlich besser ist als `gemma4:12b`; die Stufe bleibt. Qwen3.8-27B in der kleinen Variante IQ3_S ist beim
Sortieren so treffsicher wie `gemma4:12b`, aber dreimal so langsam wie `gpt-oss:20b` und kein offizieller
Ollama-Tag.

**24 GB.** Nicht gemessen. Modelle mit 17 bis 20 GB (`gemma4:31b`, `qwen3.8:27b`, `gemma3:27b`) passen nicht ganz
auf die Karte des Messrechners.

## Chat-Messung

Die Messung oben prüft nur das Sortieren. `MODEL_TIERS` gilt aber auch für den Chat. Deshalb die zweite Messung:
Fragen an ein erfundenes Archiv über den Chat des Programms, als Gegenprobe für die 16-GB-Stufe
(`gpt-oss:20b` gegen Qwen3.8-27B in der Variante IQ3_S, dazu `gemma4:12b` als Bezug).

### Aufbau

- **Archiv:** 51 erfundene Dokumente einer Familie (die 18 von oben plus 33 weitere: Handwerkerrechnungen,
  Strom-Jahresabrechnungen dreier Jahre, Verträge, Versicherungsscheine, Arzt- und Apothekenbelege, Steuerbescheide,
  monatliche Telefonrechnungen und Kontoauszüge als Füllmaterial), einsortiert in Ordner, mit den Metadaten, die
  das Programm nach dem Sortieren kennt. Alle als PDF mit Textebene.
- **Weg wie im Programm:** der Suchindex des Programms, `RAGController.ask` mit der Werkzeug-Schleife (Suche,
  Dokument lesen), Prompt und Denkstufe des Programms, Standardwerte der Chat-Einstellungen, Bedeutungssuche aus
  (Standard). Fragen zum Programm über den `HandbuchController`. Jede Frage in einem frischen Gespräch, nur die
  Folgefrage bleibt im Gespräch ihrer Vorfrage.
- **Fragen:** 20 mit Solllösung in drei Stufen. Einfach (7): eine Tatsache aus einem Dokument. Mittel (6):
  Auflistung, Zeitraum, Kennung, zwei Fragen, deren Antwort nicht in den Dokumenten steht. Schwer (7): mehrere
  Dokumente verknüpfen und rechnen (Summe aller Rechnungen eines Absenders im Jahr, Vergleich zweier Verträge,
  Kündigungstermin aus Laufzeit und Frist, Verbrauch über drei Jahre, welcher Beleg fehlt), dazu eine Folgefrage.
  Außerdem 2 Fragen zum Programm. Zwei Durchgänge, also 40 Antworten zu den Dokumenten je Modell und Kontext.
- **Wertung** (Regeln vor der Messung festgelegt, `tools/messreihe_465/chat_dokumente.py`): „richtig“ = alle
  geforderten Angaben stehen in der Antwort, „teilweise“ = mindestens eine, „falsch“ = keine oder eine als falsch
  festgelegte Angabe. Bei Fragen ohne Antwort in den Dokumenten ist „richtig“, wenn das Modell das sagt und nichts
  erfindet. „Quelle“ = eines der Zieldokumente ist als Quelle zitiert. Alle Antworten stehen im Wortlaut in
  `docs/messreihe_465/chat-ergebnisse.jsonl`.
- **Nach dem Lauf berichtigt** (nur die Wertung, die Antworten sind dieselben): Tausender mit Leerzeichen
  („2 980 kWh“) zählen, „nicht aufgeführt / erwähnt / genannt“ zählt als „steht nicht in den Dokumenten“, bei der
  Januar-Frage darf die Augenarztrechnung vom September erwähnt werden, wenn die Antwort sie ausdrücklich nicht
  zum Januar zählt, und die Handbuch-Frage zum Zusammenlegen ist nur richtig, wenn die Antwort das Ziehen nennt.
- **Kontextgröße:** Das Programm setzt für Ollama keine. Es gilt die Einstellung des Ollama-Servers. Gemessen ist
  mit Ollamas Standard (4096) und zum Vergleich mit 16384 und 32768.

### Ergebnis

Antworten zu den Dokumenten, je Zelle richtig/teilweise/falsch. „KI-Fehler“ = das Programm zeigte den Hinweis,
dass die KI gescheitert ist, und antwortete ohne eigene Suche.

| Kontext | Modell | einfach (14) | mittel (12) | schwer (14) | richtig von 40 | Quelle | KI-Fehler | Werkzeuge je Frage | s je Frage | längste s | 1. Frage s | Token/s | Grafikspeicher GB | ganz auf Karte |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 16384 | gpt-oss:20b | 14/0/0 | 10/2/0 | 14/0/0 | **38** | 36/36 | 0 | 0,9 | 3,1 | 9 | 45 | 173 | 12,8 | ja |
| 16384 | Qwen3.8-27B IQ3_S | 14/0/0 | 11/1/0 | 14/0/0 | **39** | 34/36 | 0 | 2,2 | 9,3 | 28 | 103 | 59 | 13,0 | ja |
| 16384 | gemma4:12b | 14/0/0 | 10/2/0 | 8/1/5 | **32** | 36/36 | 0 | 0,4 | 4,0 | 51 | 28 | 91 | 8,4 | ja |
| 32768 | gpt-oss:20b | 14/0/0 | 9/2/1 | 14/0/0 | **37** | 36/36 | 0 | 0,8 | 4,0 | 28 | 3 | 175 | 12,8 | ja |
| 32768 | Qwen3.8-27B IQ3_S | 14/0/0 | 10/2/0 | 14/0/0 | **38** | 34/36 | 0 | 1,6 | 13,2 | 39 | 9 | 37 | 13,8 von 14,6 | nein |
| 32768 | gemma4:12b | 14/0/0 | 10/2/0 | 7/2/5 | **31** | 36/36 | 0 | 0,2 | 4,0 | 56 | 2 | 91 | 8,4 | ja |
| 4096 (Standard) | gpt-oss:20b | 12/0/2 | 6/4/2 | 5/3/6 | **23** | 18/36 | 2 | 0,4 | 3,2 | 15 | 2 | 178 | 12,7 | ja |
| 4096 (Standard) | Qwen3.8-27B IQ3_S | 13/1/0 | 7/0/5 | 4/2/8 | **24** | 22/36 | 35 | 0,1 | 10,9 | 26 | 6 | 60 | 12,2 | ja |
| 4096 (Standard) | gemma4:12b | 7/0/7 | 1/0/11 | 0/1/13 | **8** | 9/36 | 32 | 0,1 | 10,8 | 34 | 8 | 93 | 8,1 | ja |

Die zwei Fragen zum Programm (4 Antworten je Zeile) waren bei allen Modellen 2- bis 4-mal richtig; einzelne
Antworten lauteten „dazu steht nichts im Handbuch“, obwohl der Abschnitt vorlag. Zwei Fragen reichen dafür nicht
für ein Urteil.

### Was auffiel

- **Mit Ollamas Standardkontext funktioniert der Chat nicht richtig.** Der Prompt der Werkzeug-Schleife hat mit
  acht vorab gefundenen Dokumenten 4300 bis 6600 Token. Bei 4096 lehnt Ollama die Anfrage für `gemma4:12b` und
  Qwen ab (HTTP 400, „exceeds the available context size“), das Programm fällt auf die Antwort ohne Suche zurück,
  und bei `gemma4:12b` bleibt die Antwort meist leer (8 von 40 richtig). Bei `gpt-oss:20b` schneidet Ollama den
  Prompt stattdessen still ab (2050 von rund 4800 Token kamen an): Das Modell antwortet flüssig, aber oft falsch,
  zum Beispiel „119,00 EUR“ für den Stellplatz (richtig: 55,00) oder „1 463,70 EUR“ als Summe (richtig: 865,13).
  Das betrifft jeden, der Ollama mit Standardwerten betreibt, und ist unabhängig von der Modellwahl.
- **`gpt-oss:20b` und Qwen3.8-27B liegen im Chat gleichauf** (38 und 39 von 40 bei 16384, 37 und 38 bei 32768).
  Der Unterschied ist eine einzige Frage, bei der `gpt-oss:20b` die Apothekenquittung nicht als Rechnung zählt.
  Qwen sucht gründlicher (2,2 statt 0,9 Werkzeugaufrufe je Frage) und braucht dreimal so lange (9,3 statt 3,1 s).
  Die erste Frage nach dem Laden dauerte bei Qwen 103 s; das Programm bricht einen Aufruf nach 120 s ab.
- **Qwen passt bei Kontext 32768 nicht mehr ganz auf die 16-GB-Karte** (13,8 von 14,6 GB) und wird langsamer
  (37 statt 59 Token/s). `gpt-oss:20b` liegt auch dann ganz auf der Karte.
- **`gemma4:12b` fällt bei den schweren Fragen ab** (8 von 14 richtig gegen 14 von 14). Es sucht kaum selbst
  (0,4 Werkzeugaufrufe je Frage), verrechnet sich („387,90“ statt 487,90), nennt einen falschen Kündigungstermin
  (11.01.2027 statt 14.01.2027) und erfand in einem Durchgang zwei Beiträge samt Quellen, die es nicht gibt. Bei
  einfachen und mittleren Fragen ist es so gut wie die großen Modelle.
- Keines der drei Modelle hat bei den zwei Fragen ohne Antwort in den Dokumenten (Kfz-Steuer, Reisepass) etwas
  erfunden, solange der Kontext reichte.
- Denken: `gpt-oss:20b` läuft in der Werkzeug-Schleife mit der Denkstufe `medium` (so setzt es das Programm) und
  schreibt im Schnitt rund 1000 Zeichen Denktext je Frage. Qwen und `gemma4:12b` denken mit `think: false` nicht.

### Einschätzung für die 16-GB-Stufe

- **`gpt-oss:20b` sollte bleiben.** Beim Sortieren ist es nicht besser als `gemma4:12b`, im Chat bei schweren
  Fragen aber deutlich (14 von 14 gegen 8 von 14, bei beiden großen Kontexten gleich). Das rechtfertigt auf einer
  16-GB-Karte das größere Modell.
- **Qwen3.8-27B IQ3_S ist gleich gut, aber kein Gewinn.** Sortieren: etwas mehr Treffer bei Kategorie und Datum
  (36 und 36 gegen 34 und 33 von 36), dafür 5,9 statt 1,9 s je Dokument. Chat: 39 gegen 38 von 40, dafür 9,3 statt
  3,1 s je Frage. Dazu kommen der lange erste Aufruf (79 bis 103 s), der knappere Grafikspeicher und dass es kein
  offizieller Ollama-Tag ist (Quantisierung eines Dritten über hf.co). Ein Grund zum Wechseln ergibt sich aus den
  Zahlen nicht.
- **Messunsicherheit:** 20 Fragen, zwei kaum unabhängige Durchgänge. Ein bis zwei Fragen Unterschied sind
  Rauschen; das gilt für `gpt-oss:20b` gegen Qwen. Der Abstand von `gemma4:12b` bei den schweren Fragen (sechs
  von 14) zeigt sich bei beiden Kontextgrößen und ist damit belastbar. Nicht gemessen: ein großes Archiv, Fragen
  mit Bezugsdokument, die Bedeutungssuche, englische Fragen.

## Dateien

- `tools/messreihe_465/dokumente.py`: die 18 Dokumente mit Solllösung
- `tools/messreihe_465/messen.py`: die Messung (`--nur-prozessor` für den Lauf ohne Grafikkarte)
- `docs/messreihe_465/zusammenfassung-grafikkarte.csv`, `zusammenfassung-prozessor.csv`: eine Zeile je Modell
- `docs/messreihe_465/ergebnisse-grafikkarte.jsonl`, `ergebnisse-prozessor.jsonl`: jede Messung mit Antwort
  des Modells und Wertung
- `tools/messreihe_465/chat_dokumente.py`: Archiv, Fragen und Wertungsregeln der Chat-Messung
- `tools/messreihe_465/chat_messen.py`: die Chat-Messung
- `docs/messreihe_465/chat-zusammenfassung.csv`, `chat-ergebnisse.jsonl`: Ergebnis je Modell und Kontext und
  jede Antwort im Wortlaut
