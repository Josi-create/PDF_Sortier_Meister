# Suche, Mails und Chat

Unter Linux übernimmt systemd im Benutzerkonto den Zeitplan. Bei GNOME und KDE wird die Leerlaufzeit abgefragt, unter X11 hilft auch xprintidle. Meldet der Desktop keinen Wert, beginnt der Lauf zur geplanten Zeit. Das AppImage muss am selben Ort bleiben. Ohne systemd bitte manuell indizieren.

## Dokumentensuche einschalten

Im Einrichtungs-Assistenten ist die Volltextsuche beim ersten Einrichten schon eingeschaltet,
für Scan- und Zielordner. Ein- und ausschalten lässt sie sich dort und unter **Einstellungen ›
Suche**. Dort wählst du auch die Ordner und Laufwerke aus, die durchsucht werden.
**Extras › Ordner zum Suchindex hinzufügen...** nimmt weitere Ordner auf.

Durchsucht werden:

- PDFs, auch gescannte. Die Dokumentensuche kann Bildseiten im Hintergrund lesen.
  Bereits erkannten Text verwendet sie weiter, wenn du die Datei verschiebst oder umbenennst.
  Fehlt Text in einem langen Scan? Prüfe die [Einstellungen zur Texterkennung](09-fragen.md).
- Word, Excel und OpenDocument (`doc`, `docx`, `xls`, `xlsx`, `odt`) und Markdown.
- XRechnungen als XML-Datei, sobald du sie mit PDFSM abgelegt oder Angaben dazu gespeichert hast.
  Sie zählen zum Typ „Office“.
- **Mails:** Thunderbird, auf dem Mac auch Apple Mail, dazu gespeicherte `.eml`- und
  `.msg`-Dateien (z. B. aus Outlook).

Mit aktivem Zeitplan wird der Index **einmal täglich im Hintergrund** aufgefrischt. War der Rechner zur eingestellten Zeit aus, holt PDFSM den Lauf später im Leerlauf nach.
Im Reiter „Suche“ liest „Jetzt indizieren“ die Vorrang-Ordner (z. B. frisch gescannte PDFs)
sofort ein, „Kompletten Lauf starten“ alle eingerichteten Ordner, Laufwerke und Postfächer.

## Der Reiter „Suche“

`Strg+Umschalt+F` öffnet den Reiter **„Suche“** neben „Sortieren“. Die Treffer zeigen die
Fundstelle hervorgehoben und mit Seite; die Vorschau springt auf die Trefferseite. Filter gibt es
nach Typ, Ordner, Zeitraum und den PDFSM-Metadaten (Steuerjahr, Kategorie, Korrespondent,
Schlagwort, Betrag). Trägt mindestens ein Dokument einen Ort im Feld „Original“, gibt es auch
den Filter „Original:“, und die Trefferzeile nennt den Ort. Die Auswahl „Sortierung:“ ordnet
nach Relevanz, Datum oder dem Datum im Dateinamen. Ist die Fristen-Erkennung eingeschaltet,
gibt es dazu den Filter „Frist in den nächsten 30 Tagen“ (siehe
[Sortieren und Benennen](03-sortieren.md)).

Suchsyntax:

| Eingabe | findet |
|---|---|
| `Rechnung Stadtwerke` | alle Wörter |
| `"genaue Wortfolge"` | genau diese Wortfolge |
| `Rechnung*` | Wörter, die so beginnen |
| `Strom ODER Gas` | eines der Wörter |
| `(Strom ODER Gas) Abschlag` | Abschlag und eines der Wörter in der Klammer |
| `Rechnung NICHT Mahnung` | das erste ohne das zweite |
| `NEAR(Kündigung Frist, 10)` | beide Wörter, höchstens 10 Wörter auseinander |
| `Heizkosten steuerjahr:2025 kategorie:Nebenkosten` | Heizkosten, nur Steuerjahr 2025 und Kategorie Nebenkosten |

Umlaute sind dabei egal. Auch Dateinamen, Ordner und die Betreffs von Mails werden durchsucht,
bei E-Rechnungen außerdem Rechnungsnummer, Empfänger, IBAN und Positionen aus den
Rechnungsdaten.
Das „?“ neben dem Suchfeld zeigt diese Hilfe im Programm.

**Felder im Suchtext:** Statt die Filter aufzuklappen, lässt sich die Suche gleich beim Tippen
eingrenzen. Es gibt `steuerjahr:`, `kategorie:`, `korrespondent:`, `schlagwort:`, `typ:` (pdf, mail,
office, md), `jahr:2024` und `datum:2024-03` (Jahr, Monat oder Tag der Datei bzw. Mail). Groß- und
Kleinschreibung ist egal, zwei Wörter kommen in Anführungszeichen:
`korrespondent:"Stadtwerke Musterstadt"`. `korrespondent:stadtwerke` findet auch alle Absender, in
deren Namen das Wort vorkommt. Ein Feld im Suchtext geht dem gleichen Filter in der Oberfläche vor;
die Filter-Knöpfe selbst stellen sich dabei nicht um. Ein unbekanntes Feld bleibt normaler
Suchtext. Das gilt überall, wo gesucht wird: im Reiter „Suche“, im Feld oben, in gespeicherten
Suchen, in der Browser-Oberfläche, im Chat und für KI-Assistenten.

**Gespeicherte Suchen:** „Suche speichern…“ merkt den Suchtext und alle Filter unter einem Namen.
Die Auswahl „Gespeicherte Suchen …“ daneben setzt beides wieder und sucht sofort. Über „⋯“ lässt
sich die gewählte Suche umbenennen oder löschen.

**Die Knöpfe über dem Treffer:** Über der Ansicht des gewählten Treffers stehen „Öffnen“, „Im
Ordner anzeigen“, „Im Explorer zeigen“ (auf dem Mac „Im Finder zeigen“) und „Pfad kopieren“.
Dasselbe bietet der Rechtsklick auf einen Treffer. „Im Ordner anzeigen“ öffnet den Ordner des
Treffers links im Programm und wählt die Datei aus. Bei Mails gibt es den Knopf
nicht; bei Dateien, die sich nicht sortieren lassen (z. B. Markdown), ist er grau.

**Mehrere Treffer markieren:** Ein `Strg`-Klick nimmt einen Treffer dazu oder wieder heraus, ein
`Umschalt`-Klick markiert alle vom gezeigten Treffer bis zum angeklickten. Die Ansicht bleibt
beim gezeigten Treffer. Ein einfacher Klick oder die Pfeiltasten heben die Markierung auf. Ein
Rechtsklick in die Markierung bietet „Feld für alle setzen (N)…“: Damit setzt du Steuerjahr,
Kategorie, ein Schlagwort oder den Standort des Originals für alle markierten PDFs (siehe
[Sortieren und Benennen](03-sortieren.md)).

**Das Suchfeld oben:** In der Werkzeugleiste steht das Feld „Suche:“; `Strg+F`
(**Ansicht › Dokumentensuche...**) setzt den Cursor hinein. Wer dort tippt, landet im Reiter
„Suche“ und schreibt oben weiter. Das Feld oben und das große Suchfeld im Reiter zeigen immer
denselben Text.

**Aus der Suche in den Chat:** Neben „Suchen“ steht der Knopf „Im Chat fragen“. Er wechselt in
den Chat und nimmt den Suchtext ins Eingabefeld mit. Sieht der Suchtext nach einer Frage aus
(Fragezeichen am Ende oder ein ganzer Satz mit „Wie“, „Wann“, „Welche“ …), erscheint darunter
„Diese Frage im Chat stellen“: Ein Klick stellt die Frage gleich im Chat. Fragen aus der Suche
gelten der ganzen Sammlung, nicht einer gerade ausgewählten PDF.

**Treffer gemeinsam verschieben.** Wähle unter „Verschieben…“ entweder „Markierte Treffer…“
oder „Alle Treffer der Suche…“. Wähle den Zielordner und prüfe Anzahl und Ziel vor der
Bestätigung. Der Bericht nennt Dateien, die wegen belegter Namen oder Sperren übrig sind.

## Mails und ihre Anhänge

Auch Mails stehen in der Trefferliste des Reiters „Suche“. Eine Mail, die als `.eml`- oder `.msg`-Datei im
Scan-Ordner liegt, zeigt PDFSM dort als Kachel (siehe [Scan-Ordner und Zielordner](02-ordner.md)).

- **„Mail öffnen“** öffnet die Mail im Mailprogramm. Je nach Format speicherst du sie mit
  **„Als .eml speichern…“** oder **„Als .msg speichern…“** bei deinen Belegen.
- Hat eine Mail einen PDF-Anhang, trägt sie in der Trefferliste das Zeichen **„📎 PDF“**.
- Unter der Ansicht der Mail steht eine Zeile mit Anzahl und Namen aller Anhänge.
- **„PDF-Anhänge in den Scan-Ordner legen“:** Hat die Mail PDF-Anhänge, steht dieser Knopf in
  der Knopfzeile über der Mail und neben der Zeile mit den Anhängen, dazu im Rechtsklick-Menü der
  Mail. Er kopiert die PDF-Anhänge in den Scan-Ordner; dort sortierst du sie wie einen neuen
  Scan. Bilder und andere Anhänge bleiben in der Mail.

## Chat über die eigenen Dokumente

Der Reiter **„Chat“** oben neben „Sortieren“ und „Suche“ beantwortet Fragen mit der
eingerichteten KI: links das Gespräch, rechts die Vorschau des Dokuments, um das es geht.
`Strg+J` (**Ansicht › Chat (Reiter „Chat“)**) öffnet ihn von überall und setzt den Cursor ins
Eingabefeld. Kommst du aus „Sortieren“, wird die ausgewählte PDF zum Bezug, aus „Suche“ der
markierte Treffer, wenn er eine PDF ist. Frag in normalen Worten, z. B. „Was habe ich 2025 für
Strom gezahlt?“. Der Chat sucht im selben Index, zitiert mit Seitenangabe, und die Quellen sind
anklickbar: Die Vorschau rechts springt auf die Fundstelle.

- Die gewählte PDF ist der Bezug: Vertrags-, Zähler- und Kundennummern daraus holen verknüpfte
  Unterlagen (Abrechnung, Vertrag, Mails) dazu.
- Oben im Chat steht, welches Dokument die Vorschau gerade zeigt und in welchem Ordner es liegt.
- Belegt eine Antwort einen Zielordner, verschiebt „Nach … verschieben“ die PDF mit einem Klick.
- Modelle mit Werkzeugaufrufen suchen und lesen selbst in der Sammlung und zeigen ihre
  Arbeitsschritte.
- Möchtest du wieder die ganze Sammlung durchsuchen? Klicke neben dem Bezugsdokument auf ✕.
- Prüfe unter der Antwort, auf welche Datei sich ein Vorschlag bezieht. „Umbenennen in …“
  ändert den Dateinamen sofort. Mit „Metadaten übernehmen“ schreibst du die angezeigten
  Angaben in die PDF. Mit Strg+Z kannst du die Umbenennung rückgängig machen.
- **Termine in den Kalender:** Fragst du nach einer Frist, einem Termin oder einer Erinnerung aus
  einem Schreiben, steht unter der Antwort je Termin ein Knopf „📅 In den Kalender: <Datum>
  <Titel>“. Ein Klick öffnet den Termin im Kalenderprogramm des Rechners, mit Erinnerung am
  Vortag, wie beim Knopf „In den Kalender“ bei den Metadaten (siehe [Sortieren und
  Benennen](03-sortieren.md)). Nennt ein Schreiben mehrere Termine, gibt es mehrere Knöpfe. Hat
  die KI den Tag errechnet, statt ihn abzulesen, nennt das Hinweisfeld des Knopfs, woraus
  („Errechnet aus: …“). Rechtsklick auf den Knopf › „Speichern unter…“ legt den Termin als
  `.ics`-Datei an einem Ort deiner Wahl ab. Ohne Klick entsteht kein Termin. Solche Knöpfe gibt
  es nur bei Modellen mit Werkzeugaufrufen.
- Für den Chat lässt sich ein anderes Modell wählen als für die Sortierung.

- Mit `↑` im leeren Eingabefeld holst du die letzte Frage zurück. Unter der Antwort siehst du
  Dauer, KI-Aufrufe und die Zahl der Dokumente mit Auszügen. „Details“ zeigt die einzelnen Zeiten.
- Markiere PDF-Quellen und wähle „PDFs verschieben…“ zur gemeinsamen Ablage. Per Rechtsklick
  in der Vorschau öffnet „In Sortieren anzeigen“ die angezeigte PDF in „Sortieren“.
- Frage etwa „Wie viel habe ich für Strom bezahlt?“ Für einfache deutsche Summenfragen ohne
  Zeitraum kann PDFSM eindeutige Euro-Rechnungsbeträge lokal aus dem Suchindex addieren.
  Prüfe die Quellen und achte auf Teilsummen. Rechnungen belegen keine Zahlungen.

**In einem KI-Assistenten weiterarbeiten.** Für Aufgaben wie das Ausfüllen eines Formulars
kannst du etwa Claude, ChatGPT oder Hermes nutzen. Wähle „Direkt an andere KI …“ für einen
Entwurf oder „Abbrechen und wechseln …“ während einer laufenden Anfrage.
Auch „↗ In anderer KI fortführen …“ unter der Chatantwort kopiert
den Auftrag mit Gesprächsverlauf und Dateipfaden in die Zwischenablage. Prüfe den Inhalt,
bevor du ihn beim Assistenten einfügst und abschickst. PDFSM versendet dabei keine Mail.

## Frage zum Programm

Der Chat beantwortet auch Fragen zur Bedienung, z. B. „Wie trenne ich eine PDF?“. Die Antwort
stützt sich dann auf dieses Handbuch und nicht auf deine Dokumente.

1. **Hilfe › Frage zum Programm…** wählen. Der Chat öffnet sich, und über dem Eingabefeld steht
   „Frage zum Programm: Die Antwort kommt aus dem Handbuch.“
2. Die Frage eintippen und abschicken.
3. Unter der Antwort stehen bei „Im Handbuch:“ Kapitel und Abschnitt, aus denen sie stammt. Ein
   Klick darauf öffnet das Handbuch an dieser Stelle.
4. Das ✕ in der Zeile über dem Eingabefeld beendet das. Danach gelten Fragen wieder deinen
   Dokumenten.

- Ohne eingerichtete KI zeigt der Chat die passende Stelle des Handbuchs als Text.
- Steht im Handbuch nichts dazu, sagt der Chat das und bietet „Handbuch öffnen“ an.
- Fragst du nach einer Einstellung oder verweist die Antwort auf eine, steht darunter „In den
  Einstellungen zeigen: …“. Ein Klick öffnet die Einstellungen am passenden Reiter und rahmt die
  Stelle rot ein.
- Jede Frage steht für sich; der Chat bezieht sich hier nicht auf die Fragen davor.
- Die gewählte PDF spielt dabei keine Rolle. Sie gilt wieder als Bezug, sobald du mit ✕ beendet
  hast.

## Ein Archiv auf mehreren Rechnern durchsuchen

1. Synchronisiere den Archivordner mit Nextcloud auf jeden Rechner. Stelle sicher, dass
   die gewünschten Dateien dort vollständig heruntergeladen sind.
2. Wähle auf jedem Rechner unter **Einstellungen › Suche** den lokalen Archivordner aus.
   Warte den Indexlauf ab und suche nach einem eindeutigen Wort aus einem Dokument.
3. Wenn du Dokumente verschiebst, warte auf die Synchronisierung, bevor du sie am
   anderen Rechner bearbeitest. Die Treffer können bis zum nächsten Indexlauf abweichen.

Jeder Rechner führt seinen eigenen Suchindex. Lass die Datenbank und die Lerndaten auf
dem jeweiligen Rechner. Wenn du den Dokumentordner synchronisierst, bleiben gelernte
Zuordnungen und das Muster für Dateinamen auf jedem Rechner getrennt.

### Auf mehreren Rechnern suchen und lernen

Unter **Einstellungen → Suche → Netzordner…** den vollständigen Pfad zur Freigabe eingeben. Unter Windows geht etwa `\\NAS\Archiv`, unter Linux ein bereits eingebundener Ordner wie `/mnt/Archiv`. Für Nextcloud auf jedem Rechner den lokalen synchronisierten Ordner auswählen und Dateien offline verfügbar machen. Suche einschalten, speichern und **Kompletten Lauf starten**. Eine fehlende Freigabe wird übersprungen. Alte Treffer können noch sichtbar sein. Erst nach erneutem Verbinden und Indizieren sind sie wieder aktuell.

Jeder Rechner führt seinen eigenen lokalen Suchindex. Die Datenbanken und den Profilordner nicht synchronisieren. Unter **Erweitert → Zuordnungen zwischen Rechnern austauschen** auf dem ersten Rechner die Details prüfen und in eine neue JSON-Datei exportieren. Nach vollständiger Synchronisation auf dem zweiten Rechner importieren. Die Vorschau zeigt Ordnernamen und Stichwörter. Keine Dokumenttexte oder Zugangsdaten werden exportiert. Der Import ergänzt sofort die Vorschläge für gleichnamige Zielordner. Ordnernamen eindeutig halten. Für parallele Exporte unterschiedliche Dateinamen wählen. Der Austausch läuft auf Anforderung.

## Browser-Oberfläche

Auf Wunsch gibt es dieselbe Suche im Browser unter `http://localhost:18425`. Sie ist nur auf
diesem Rechner erreichbar und startet auf Wunsch bei der Anmeldung.

## KI-Assistenten (MCP)

Programme wie Claude Code, Claude Desktop oder Hermes Agent können den Suchindex direkt
durchsuchen. Eingerichtet wird das unter **Einstellungen › Suche › KI-Assistenten (MCP)**: Für
Claude Code, Claude Desktop und Hermes Agent steht dort, ob sie installiert und eingerichtet
sind, mit einem Knopf zum Einrichten. Mit „Einrichtungs-Prompt kopieren – ChatGPT und andere KI-Apps“
erhältst du für alle Assistenten denselben Text mit dem lokalen Dienstpfad.
Füge ihn in einen Chat beim gewünschten Assistenten ein und sende ihn ab. Kann der Client
den Dienst nicht selbst einrichten, soll er dir die nächsten Schritte erklären. Prüfe die
Verbindung mit einer Suche und starte den Assistenten bei Bedarf neu. Alle Werkzeuge
lesen nur; keines verschiebt oder ändert etwas. Bei einem Treffer sieht der Assistent auch die
Notiz, die du dem Dokument gegeben hast.

## Ein Haus, viele Ordner

Suche nach `"Lindenstraße 8"` mit Anführungszeichen. So findest du die Wortfolge auch quer durch die indizierten Ordner. In unserer Musterablage liefert die Anfrage 24 Dokumente, darunter drei noch unsortierte Scans. Die Trefferzahl hängt von deiner Ablage ab.

Für einen über MCP angebundenen Assistenten eignet sich diese Frage.

> Suche in PDFSM nach „Lindenstraße 8“. Gruppiere die Treffer nach Jahr und Thema. Nenne zu jedem Eintrag Datei und Seite. Kennzeichne mögliche Dubletten und unklare Zuordnungen. Verschiebe keine Dateien.

Prüfe die Quellen in der Vorschau. Bei Cloud-Assistenten können Treffer und gelesene Texte an den Anbieter gehen.

Weiter: [KI-Anbieter](06-ki.md)
