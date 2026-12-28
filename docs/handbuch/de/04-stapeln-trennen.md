# Stapeln, Trennen und Seiten

Markiere die Dateien in „Sortieren“. Je nach Auswahl kannst du sie in der Werkzeugleiste
nach links oder rechts drehen, in PDF umwandeln oder Fotos dabei automatisch entzerren.

Zum Drucken einer PDF in der Vorschau drücke `Strg+P` (Mac `Cmd+P`) oder wähle per
Rechtsklick „Drucken…“. Mehrere markierte Dateien druckst du über das Kachelmenü.
Andere Formate übergibt PDFSM nach Rückfrage an das Betriebssystem.

## PDFs stapeln

Wie in PaperPort: Ziehst du eine PDF auf eine andere, legt PDFSM sie **davor**, wie ein Blatt
auf einen Stapel. Die gezogene PDF wird Seite 1, die Ziel-PDF behält ihren Namen und Ort.
`Strg+Z` macht das Stapeln rückgängig.

Du kannst auch mehrere PDFs markieren und per **Rechtsklick › „PDFs zusammenfügen (…)…“** zu
einer neuen Datei verbinden. Den Namen der neuen Datei fragt PDFSM vorher ab.

### Vorder- und Rückseiten aus zwei Scans

Liest dein Scanner im Einzug nur eine Seite je Blatt, scannst du beidseitig bedruckte Blätter in
zwei Durchgängen: erst alle Vorderseiten, dann den gewendeten Stapel. Das ergibt zwei PDFs, eine
mit den Seiten 1, 3, 5 und eine mit 6, 4, 2. Markiere genau diese zwei PDFs und wähle
**Rechtsklick › „Vorder- und Rückseiten zusammensetzen…“**. Das Fenster zeigt die Seiten in der
neuen Reihenfolge und fragt:

- **Welche Datei enthält die Vorderseiten?** Vorbelegt ist die zuerst gescannte: die mit der
  kleineren Nummer im Namen (`scan_0052` vor `scan_0053`), sonst die zuerst angelegte Datei.
  Stimmt das nicht, wählst du die andere. Als Namen der neuen Datei schlägt das Fenster den
  Namen der Vorderseiten-Datei mit dem Zusatz `_beidseitig` vor.
- **„Rückseiten wurden in umgekehrter Reihenfolge gescannt“:** Der Haken ist gesetzt, das ist der
  übliche Fall beim gewendeten Stapel. Nimm ihn heraus, wenn die Rückseiten in derselben
  Reihenfolge wie die Vorderseiten gescannt wurden.

„Zusammensetzen“ legt eine neue PDF im selben Ordner an; die beiden Scans werden nicht geändert.
Danach fragt PDFSM wie beim Zusammenfügen, ob die zwei einzelnen PDFs in den Papierkorb sollen
(`Strg+Z` holt sie zurück). Hat die Datei mit den Rückseiten weniger Seiten, bleiben die letzten
Blätter ohne Rückseite. Hat sie mehr Seiten als die mit den Vorderseiten, lässt sich nichts
zusammensetzen. Signierte und verschlüsselte PDFs werden nicht verwendet.

## PDF trennen

- **Rechtsklick auf eine Kachel › „PDF trennen...“:** Im Fenster wählst du „Alle … Seiten einzeln
  speichern“ oder „Bestimmte Seiten extrahieren:“ und gibst die Seiten an, mit Komma getrennt
  oder als Bereich, z. B. `1,3,5-7`. Die neuen Dateien entstehen im selben Ordner.
- **Rechtsklick › „KI-unterstütztes Trennen...“:** Die KI zerlegt einen Scan-Stapel mit mehreren
  Schriftstücken an den Dokumentgrenzen. Ein Fenster zeigt den Vorschlag: Jede Zeile wird eine
  eigene PDF, Seiten und Dateiname lassen sich ändern. „Dokument aufteilen …“ teilt eine Zeile,
  „Mit dem Dokument davor zusammenlegen“ nimmt eine Grenze wieder heraus. Getrennt wird erst mit
  „Trennen“.
- Nach dem Trennen fragt PDFSM, ob das Original in den Papierkorb soll, nach dem Zusammenfügen,
  ob die einzelnen PDFs dorthin sollen. Die Antwort lässt sich mit „Nicht mehr fragen“ merken
  und unter **Einstellungen › Allgemein › Original nach dem Umwandeln und Trennen** wieder
  ändern. `Strg+Z` holt ein weggeräumtes Original zurück.
- Hast du nur einzelne Seiten herausgeholt, enthält das Original weiterhin alle Seiten. Dann
  fragt PDFSM jedes Mal, auch wenn „In den Papierkorb verschieben“ gemerkt ist, und diese Frage
  hat kein „Nicht mehr fragen“: Die übrigen Seiten lägen sonst nur noch im Papierkorb. Ist
  „Behalten“ gemerkt, bleibt das Original ohne Frage liegen.
- E-Rechnungen lassen sich nicht trennen, zusammenfügen oder stapeln, und auch ihre Seiten
  lassen sich nicht bearbeiten oder drehen: Ein Hinweis nennt den Grund, die Datei bleibt, wie
  sie ist (siehe [Sortieren und Benennen](03-sortieren.md)).

## Seiten bearbeiten

**Rechtsklick auf eine Kachel › „Seiten bearbeiten…“** zeigt alle Seiten der PDF als kleine
Bilder. Damit löschst, drehst und sortierst du einzelne Seiten:

1. Eine Seite anklicken, mit `Strg` oder `Umschalt` mehrere.
2. „Löschen“ (oder `Entf`) merkt die Seiten zum Löschen vor; ein zweiter Klick nimmt das zurück.
   „90° nach links“ und „90° nach rechts“ drehen sie.
3. Die Reihenfolge änderst du durch Ziehen, mit „Nach vorn“ und „Nach hinten“ oder mit `Strg+←` und
   `Strg+→`.
4. „Leere Seiten markieren“ sucht fast weiße Seiten, z. B. leere Rückseiten, und merkt sie zum
   Löschen vor. Sieh sie dir an, bevor du speicherst.
5. Erst „Speichern“ ändert die Datei.

Vorher legt PDFSM eine Sicherungskopie an; `Strg+Z` holt den alten Stand zurück.

## PDF bearbeiten mit LibreOffice

Text auf einer Seite ändern, etwas schwärzen oder einfügen: Dafür öffnet PDFSM die PDF im
kostenlosen Programm LibreOffice Draw.

1. **Rechtsklick auf eine Kachel › „PDF bearbeiten (LibreOffice)…“**. Ein Hinweis erklärt den
   Ablauf, dann öffnet sich die PDF in LibreOffice Draw.
2. Dort änderst du die Seite.
3. In LibreOffice **„Datei > Exportieren als PDF…“** wählen, Ordner und Namen so lassen, wie sie
   vorgeschlagen werden, und das Überschreiben bestätigen.

PDFSM ersetzt dann die PDF durch die neue Fassung und trägt die Metadaten wieder ein; `Strg+Z`
holt die alte Fassung zurück. LibreOffice arbeitet mit einer Kopie: Bis zum Exportieren bleibt
deine PDF unverändert. Speicherst du unter einem anderen Namen oder in einem anderen Ordner,
entsteht dort eine eigene Datei ohne die Metadaten.

- Gescannte Seiten sind Bilder: Du kannst darüber zeichnen oder schreiben, den gescannten Text
  selbst aber nicht ändern.
- Ist der Text danach nicht mehr durchsuchbar, sagt das die Statusleiste; dann hilft
  **Rechtsklick › „OCR neu durchführen“**.
- Signierte PDFs bleiben unverändert; die bearbeitete Fassung liegt daneben.
- Fehlt LibreOffice, erklärt ein Hinweis, wo es den kostenlosen Download gibt.

## Seiten drehen und gerade ausrichten

- **Rechtsklick auf eine Kachel › „Drehen“** dreht die ganze PDF um 90° nach links, 90° nach
  rechts oder 180°. Sind mehrere PDFs markiert, gilt es für alle. Einzelne Seiten drehst du
  unter „Seiten bearbeiten…“.
- **Rechtsklick › „Drehen“ › „Gerade ausrichten (schief gescannt)“** misst schief eingezogene
  Seiten und dreht sie gerade.
- Beides lässt sich mit `Strg+Z` zurücknehmen.
- Bei neuen Scans geschieht beides auf Wunsch von selbst: Seiten, die auf dem Kopf stehen oder
  quer liegen, werden richtig herum gespeichert, schiefe Seiten gerade gerückt. Das Scanbild
  wird dabei nicht neu berechnet; vorher entsteht eine Sicherungskopie. Ein- und ausschalten
  unter **Einstellungen › Suche › Gescannte PDFs verbessern**.

## Textebene

Gescannte PDFs ohne Text bekommen auf Wunsch den erkannten Text als **unsichtbare Ebene**. Dann
finden auch der Explorer, Acrobat und andere Programme den Text. Das Scanbild bleibt
unverändert, und vorher entsteht eine Sicherungskopie. Signierte, verschlüsselte und
PDF/A-Dateien sowie E-Rechnungen bleiben unberührt.

Eingestellt wird das unter **Einstellungen › Suche › Gescannte PDFs verbessern** bei „Textebene
schreiben:“. Dort zeigt „Geänderte PDFs anzeigen / rückgängig machen…“ alle geänderten PDFs;
einzelne Änderungen lassen sich zurücknehmen.

Auch Text, den die KI aus Handschrift entziffert hat, kann als Textebene in die PDF: Nach
**Rechtsklick › „Handschrift mit KI entziffern (Bilderkennung)“** zeigt das Fenster
„Handschrift entziffert“ das Kästchen „Auch als Textebene in die PDF legen“. Es ist anfangs
gesetzt, und PDFSM merkt sich deine Wahl. Mit „Als Text übernehmen“ wird die Ebene geschrieben,
mit denselben Sicherungen wie oben; `Strg+Z` nimmt sie zurück. Die einzelnen Wörter liegen dabei
nicht genau an ihrer Stelle im Bild: Suchen und Kopieren gehen, punktgenaues Markieren nicht.

## Bilder und Office-Dateien umwandeln

Auch Bilder, Word- und Excel-Dateien und Textdateien erscheinen links als Kacheln. Per
Rechtsklick machst du daraus eine PDF; sie entsteht neben der Datei.

- **„In PDF umwandeln“** bei einem Bild erzeugt eine durchsuchbare PDF (mit Texterkennung). Das
  Bild kommt auf eine Seite im Format DIN A4, hoch oder quer je nach Bild, eingepasst mit 1 cm
  Rand. Das Bild selbst wird dabei nicht verkleinert oder neu berechnet. Ein Scan, der schon A4
  groß ist, und ein entzerrtes Foto eines A4-Briefs bleiben ohne Rand.
- **Fotos von Dokumenten:** „In PDF umwandeln und automatisch entzerren“ erkennt das Blatt im
  Foto, zieht es gerade und gleicht die Tonwerte an; ist die Erkennung unsicher, öffnet sich das
  Entzerren-Fenster. Mit „In PDF umwandeln und von Hand entzerren“ setzt du die vier Ecken des
  Blatts selbst. Die Tonwerte wählst du unter **Einstellungen › Allgemein › Fotos entzerren
  (Rechtsklick auf ein Bild)**.
- **Mehrere Bilder markiert:** „Einzeln in PDFs umwandeln (… Bilder)“ macht aus jedem Bild eine
  eigene PDF, „Zu einem PDF zusammenfügen (… Bilder)“ eine gemeinsame, in der Reihenfolge der
  Ansicht. Das Entzerren steht dann im Untermenü „Fotos entzerren (… Bilder)“.
- **Ergebnis prüfen:** Prüfe bei Buchseiten auch den Falz. PDFSM zeigt die fertige PDF,
  bevor es die Bilder wegräumt. Fehlt die Vorschau, bleiben die Bilder erhalten.
  Nach dem Wegräumen holt `Strg+Z` die Bilder zurück. Ein zweites `Strg+Z` nimmt die
  Umwandlung zurück. Nachträglich bearbeitete PDFs bleiben erhalten.
- **Word, Excel und Textdateien:** „In PDF umwandeln“; bei Word und Excel gibt es außerdem „In
  PDF/A umwandeln (Langzeitarchiv)“.
- Danach fragt PDFSM, ob das Original in den Papierkorb soll. Die Antwort lässt sich merken wie
  beim Trennen.
- **XRechnung als XML-Datei:** Hier heißt der Eintrag „Ansicht als PDF speichern“. Die XML-Datei
  bleibt als Original liegen, ohne Frage (siehe [Sortieren und Benennen](03-sortieren.md)).
- **Mails (`.eml`, `.msg`):** Auch hier heißt der Eintrag „Ansicht als PDF speichern“, und die Mail-Datei
  bleibt ohne Frage liegen (siehe [Scan-Ordner und Zielordner](02-ordner.md)).

Weiter: [Suche, Mails und Chat](05-suche-chat.md)
