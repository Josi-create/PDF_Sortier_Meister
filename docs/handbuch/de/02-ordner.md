# Scan-Ordner und Zielordner

## Scan-Ordner

Der Scan-Ordner ist der Eingang: Hier legt der Scanner neue PDFs ab. PDFSM zeigt ihn links wie
einen Dateimanager.

- **Scan-Ordner wechseln:** **Datei › Scan-Ordner öffnen...** (`Strg+O`) oder der Knopf
  „Scan-Ordner“ in der Werkzeugleiste.
- **Unterordner** erscheinen als Kacheln; Doppelklick öffnet sie. Über die Pfadzeile geht es
  zurück, ebenso mit `Alt+↑` (übergeordneter Ordner) und `Alt+←` (zurück).
- **Kachelgröße:** Klein, Mittel oder Groß wie im Explorer. Kleine und mittlere Kacheln zeigen
  beim Überfahren eine große Vorschau.
- **Neue Scans** erscheinen von selbst als Kachel. `F5` aktualisiert die Ansicht von Hand.
- **Aus dem Explorer starten (Windows):** Rechtsklick auf einen Ordner oder eine PDF ›
  „PDF Sortier Meister von hier oeffnen“.

## Jetzt scannen

Der Knopf **„Jetzt scannen“** in der Werkzeugleiste startet dein Scanprogramm. Es wird unter
**Einstellungen › Allgemein › Scannen** hinterlegt; der Knopf „Vorschläge“ zeigt die
Scanprogramme, die auf dem Rechner gefunden wurden. Im Feld „Neue Scans landen in:“ steht der
Ordner, in den das Scanprogramm speichert. Erscheint danach der neue Scan, wird er gleich
ausgewählt und angezeigt.

Gescannt wird im Scanprogramm selbst. Jedes Programm, das PDFs in einen Ordner speichert, geht.

## Zielordner

Zielordner sind die Ordner, in die du einsortierst. Sie stehen rechts im Ordnerbaum. Ein Klick
auf einen Ordner verschiebt die gewählte PDF dorthin.

- **Hinzufügen:** **Datei › Zielordner hinzufügen...**, der Knopf „+ Zielordner“ in der
  Werkzeugleiste oder „+ Hinzufügen“ über dem Ordnerbaum.
- **Vorschläge:** PDFSM liest den Inhalt der PDF und zeigt passende Ordner über dem Ordnerbaum
  unter „Vorgeschlagene Ziele“ als grüne Kacheln. Ein Klick auf eine Kachel verschiebt die PDF
  dorthin. PDFSM lernt aus jeder deiner Entscheidungen. Erkennt es ein Jahr im Dokument, bietet
  es neben z. B. `Steuer 2025/Belege` auch `Steuer 2026/Belege` an.
- **Unterordner eines Vorschlags:** Rechtsklick auf eine Vorschlagskachel › „Unterordner“ zeigt
  die Unterordner dieses Ziels. Ein Klick auf einen davon verschiebt die gewählte Datei direkt
  dorthin. Ganz unten legt „Neuer Unterordner…“ einen Ordner an und legt die gewählte Datei
  hinein. Ist links nichts ausgewählt, sind die Unterordner ausgegraut; anlegen geht trotzdem.
- **Vorschlag im Ordnerbaum zeigen:** Rechtsklick auf eine Vorschlagskachel › „Im Baum zeigen“.
  Der Ordnerbaum springt zu diesem Ordner und klappt ihn auf, auch wenn er tief verschachtelt
  ist. So siehst du seine Unterordner und kannst die PDF hineinziehen.
- **Trennlinien:** Die Linie zwischen den Vorschlägen und dem Ordnerbaum lässt sich ziehen. Beim
  Loslassen rastet sie auf eine ganze Reihe von Kacheln ein. Die Linie zwischen der linken Spalte
  und der Mitte rastet so ein, dass links ganze Kachelspalten Platz haben.

## Zuletzt verschoben nach

Nach dem Verschieben steht unten in der Statusleiste **„Zuletzt verschoben nach: …“** mit dem
Zielordner und dem Ordner darüber, z. B. „Steuer 2025 › Quittungen“. Der Hinweis leuchtet kurz
gelb auf, wenn er sich ändert.

- **Ein Klick** auf den Hinweis öffnet den Ordner links und markiert die verschobenen Dateien.
- **Frühere Ziele** zeigt ein Rechtsklick auf den Hinweis oder **Ansicht › Zuletzt verschoben
  nach**.
- Der Hinweis merkt sich auch Kopien und ganze Ordner, die du verschoben oder kopiert hast.
- Die Liste gilt, bis du das Programm beendest.

## Dateien verwalten

- **Mehrfachauswahl** mit `Umschalt`- oder `Strg`-Klick, alles markieren mit `Strg+A`,
  Auswahl aufheben mit `Esc`.
- **Ziehen und Ablegen:** PDFs lassen sich auf einen Zielordner ziehen.
- **Löschen:** `Entf` legt die markierten Dateien in den Papierkorb.
- **Rückgängig:** `Strg+Z` nimmt die letzte Aktion zurück, z. B. Verschieben, Umbenennen oder
  Stapeln.

## Doppelte Dateien

PDFSM erkennt Dateien mit genau demselben Inhalt, auch wenn sie anders heißen.

- **Zweimal im selben Ordner:** Die Kacheln tragen den Streifen „Doppelt: wie …“.
- **Schon in einem anderen Ordner:** Die Kachel trägt oben links ein gelbes Zeichen aus zwei
  versetzten Blättern. Zeigst du mit der Maus auf die Kachel, nennt das Hinweisfeld den Ort. So
  siehst du es, bevor du Ziel und Namen prüfst. Das Zeichen erscheint kurz nach dem Öffnen des
  Ordners. Es setzt die Dokumentensuche voraus (siehe [Suche, Mails und
  Chat](05-suche-chat.md)); ohne Suchindex gibt es das Zeichen nicht.
- **Beim Ablegen:** Gibt es den Inhalt schon in einem anderen Ordner, fragt das Fenster „Datei
  schon vorhanden“ vorher nach. „Trotzdem ablegen“ legt die Datei ab, „Neue Datei in den
  Papierkorb“ wirft sie weg; die vorhandene Datei bleibt, wo sie ist.
- **Aufräumen:** **Extras › Doppelte Dateien suchen …** findet gleiche Dateien im geöffneten
  Ordner und seinen Unterordnern.
- **Abschalten:** Unter **Einstellungen › Allgemein › Darstellung** schaltet „Hinweis bei
  doppelten Dateien“ den Streifen, das Zeichen und die Rückfrage ab.

Weiter: [Sortieren und Benennen](03-sortieren.md)
