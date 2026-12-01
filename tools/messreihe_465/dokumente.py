"""Erfundene Testdokumente fuer die Messreihe zu Issue #465.

Alle Namen, Firmen, Adressen, Nummern und Betraege sind frei erfunden. Jede
Zeile der Liste ``DOKUMENTE`` traegt die Solloesung:

- ``kategorie``: zulaessige Kategorien (eine davon muss das Modell nennen)
- ``datum``: Datum des Dokuments (JJJJ-MM-TT)
- ``betrag``: Bruttobetrag als Zahl, ``None`` = es darf keiner genannt werden,
  ``"egal"`` = wird nicht gewertet (Prompt laesst beides zu)
- ``absender``: Wortteile, von denen einer im Korrespondenten vorkommen muss
- ``scan``: True = nur als Bild (ohne Textebene), der Text kommt aus der OCR

Aufruf: ``python tools/messreihe_465/dokumente.py <zielordner>`` erzeugt die PDFs.
"""

from __future__ import annotations

import sys
from pathlib import Path

DOKUMENTE = [
    {
        "datei": "scan_0001.pdf",
        "kategorie": ["Rechnung"],
        "datum": "2026-03-12",
        "betrag": 487.90,
        "absender": ["brunnhuber", "sanitär", "sanitaer"],
        "scan": False,
        "text": """Brunnhuber Sanitär & Heizung GmbH
Lindenweg 14 · 83022 Rosenheim · Tel. 08031 555 01 20

Herrn
Tobias Ackermann
Fasanenstraße 7
83024 Rosenheim

Rechnung Nr. 2026-0318                                   Rosenheim, 12.03.2026
Kundennummer 40112

Sehr geehrter Herr Ackermann,
für die Reparatur des Heizkörperventils im Bad am 09.03.2026 berechnen wir:

Pos. 1  Thermostatventil 1/2 Zoll                  1 Stück        68,00 EUR
Pos. 2  Arbeitszeit Monteur                        3,5 Std.     280,00 EUR
Pos. 3  Anfahrtspauschale                                         62,00 EUR

Nettobetrag                                                      410,00 EUR
zzgl. 19 % MwSt.                                                  77,90 EUR
Rechnungsbetrag                                                  487,90 EUR

Zahlbar ohne Abzug bis 26.03.2026 auf das Konto
IBAN DE12 7115 0000 0000 4455 66, Sparkasse Rosenheim.
Steuernummer 156/123/40112
""",
    },
    {
        "datei": "scan_0002.pdf",
        "kategorie": ["Energie", "Rechnung"],
        "datum": "2026-01-22",
        "betrag": 1284.36,
        "absender": ["stadtwerke", "neuburg"],
        "scan": False,
        "text": """Stadtwerke Neuburg an der Ilm GmbH
Kundenservice · Postfach 11 20 · 85276 Neuburg

Frau Marlene Voigt
Am Hang 3
85276 Neuburg

Jahresabrechnung Strom 2025                              Datum: 22.01.2026
Vertragskonto 300 884 127
Verbrauchsstelle: Am Hang 3, Wohnung 2, 85276 Neuburg
Zählernummer 1ESY1160045812

Abrechnungszeitraum 01.01.2025 bis 31.12.2025
Verbrauch 3.412 kWh

Arbeitspreis 3.412 kWh x 28,40 ct                      969,01 EUR
Grundpreis 12 Monate                                    110,29 EUR
Nettobetrag                                           1.079,30 EUR
Umsatzsteuer 19 %                                       205,06 EUR
Bruttobetrag                                          1.284,36 EUR
Bereits gezahlte Abschläge                            1.200,00 EUR
Nachzahlung                                              84,36 EUR

Die Nachzahlung buchen wir am 10.02.2026 von Ihrem Konto ab.
Neuer monatlicher Abschlag ab 01.03.2026: 108,00 EUR
""",
    },
    {
        "datei": "scan_0003.pdf",
        "kategorie": ["Versicherung"],
        "datum": "2025-11-04",
        "betrag": "egal",
        "absender": ["nordlicht"],
        "scan": False,
        "text": """Nordlicht Versicherung AG
Hafenallee 80, 24103 Kiel

Herrn Tobias Ackermann
Fasanenstraße 7
83024 Rosenheim

Kiel, 4. November 2025

Versicherungsschein-Nr. HR 7 204 118 53
Hausratversicherung – Beitragsanpassung zum 01.01.2026

Sehr geehrter Herr Ackermann,

die Schadenaufwendungen in der Hausratversicherung sind im vergangenen Jahr
gestiegen. Deshalb passen wir Ihren Beitrag zur nächsten Fälligkeit an.

Bisheriger Jahresbeitrag        142,80 EUR
Neuer Jahresbeitrag ab 01.01.2026   154,20 EUR

Die Versicherungssumme von 65.000 EUR bleibt unverändert. Sie können den
Vertrag innerhalb eines Monats nach Zugang dieser Mitteilung kündigen.

Mit freundlichen Grüßen
Nordlicht Versicherung AG
""",
    },
    {
        "datei": "scan_0004.pdf",
        "kategorie": ["Steuer"],
        "datum": "2026-02-17",
        "betrag": "egal",
        "absender": ["finanzamt"],
        "scan": False,
        "text": """Finanzamt Rosenheim
Wittelsbacherstraße 25, 83022 Rosenheim

Steuernummer 156/201/40788                              Rosenheim, 17.02.2026
Identifikationsnummer 12 345 678 901

Herrn und Frau
Tobias und Jana Ackermann
Fasanenstraße 7
83024 Rosenheim

Bescheid für 2024 über Einkommensteuer und Solidaritätszuschlag

Festsetzung
                                   Einkommensteuer    Solidaritätszuschlag
Festgesetzt werden                      9.412,00 EUR             0,00 EUR
Abzug vom Lohn                         10.154,00 EUR             0,00 EUR
verbleibende Beträge                     -742,00 EUR             0,00 EUR

Das Guthaben von 742,00 EUR wird auf das Konto IBAN DE44 7115 0000 0020 1177 03
erstattet.

Rechtsbehelfsbelehrung: Gegen diesen Bescheid ist der Einspruch gegeben.
Die Frist für die Einlegung des Einspruchs beträgt einen Monat.
""",
    },
    {
        "datei": "scan_0005.pdf",
        "kategorie": ["Arzt"],
        "datum": "2026-04-08",
        "betrag": None,
        "absender": ["feldkamp", "radiolog"],
        "scan": False,
        "text": """Radiologische Praxis Dr. med. Henrike Feldkamp
Marktplatz 9, 83022 Rosenheim, Tel. 08031 555 77 10

An
Dr. med. Ulrich Sommerfeld
Facharzt für Orthopädie
Bahnhofstraße 2, 83022 Rosenheim

Rosenheim, 08.04.2026

Befundbericht
Patientin: Jana Ackermann, geb. 14.06.1984
Untersuchung: MRT des rechten Kniegelenks vom 07.04.2026

Sehr geehrter Herr Kollege,
vielen Dank für die Überweisung Ihrer Patientin.

Befund: Regelrechte Stellung im Kniegelenk. Innenmeniskus mit horizontaler
Signalanhebung im Hinterhorn, die die Unterfläche erreicht. Außenmeniskus
unauffällig. Kreuzbänder und Seitenbänder durchgängig. Geringer Gelenkerguss.

Beurteilung: Horizontaler Riss des Innenmeniskushinterhorns rechts.
Kein Nachweis einer Bandverletzung.

Mit freundlichen kollegialen Grüßen
Dr. med. Henrike Feldkamp
""",
    },
    {
        "datei": "scan_0006.pdf",
        "kategorie": ["Bank"],
        "datum": "2026-05-29",
        "betrag": None,
        "absender": ["raiffeisenbank", "inntal"],
        "scan": False,
        "text": """Raiffeisenbank Inntal eG
Kontoauszug Nr. 5/2026                                       Blatt 1 von 1
Erstellt am 29.05.2026

Kontoinhaber: Tobias Ackermann
IBAN DE44 7115 0000 0020 1177 03          BIC GENODEF1INN
Girokonto                                  alter Kontostand 2.318,44 EUR H

Buchung   Wert      Vorgang                                      Betrag
04.05.    04.05.    Lastschrift Stadtwerke Abschlag Strom        108,00 S
06.05.    06.05.    Kartenzahlung Lebensmittel Frischemarkt       64,17 S
15.05.    15.05.    Dauerauftrag Miete Garage                     55,00 S
27.05.    27.05.    Gehalt Maschinenbau Oberland GmbH          2.742,18 H
28.05.    28.05.    Lastschrift Nordlicht Versicherung            38,40 S

neuer Kontostand vom 29.05.2026                        4.795,05 EUR H

Bitte prüfen Sie den Auszug. Einwendungen sind innerhalb von sechs Wochen
schriftlich zu erheben.
""",
    },
    {
        "datei": "scan_0007.pdf",
        "kategorie": ["Gehalt"],
        "datum": "2026-06-26",
        "betrag": "egal",
        "absender": ["maschinenbau", "oberland"],
        "scan": False,
        "text": """Maschinenbau Oberland GmbH
Industriestraße 40, 83059 Kolbermoor

Entgeltabrechnung Juni 2026                          Datum: 26.06.2026
Personal-Nr. 00418        Steuerklasse 4     Kinderfreibeträge 1,0

Herrn Tobias Ackermann
Fasanenstraße 7
83024 Rosenheim

Bezüge
Gehalt                                                  4.350,00
Vermögenswirksame Leistung AG                              26,59
Gesamtbrutto                                            4.376,59

Abzüge
Lohnsteuer                                                682,16
Krankenversicherung                                       358,88
Rentenversicherung                                        407,02
Arbeitslosenversicherung                                   56,90
Pflegeversicherung                                         78,78
Summe Abzüge                                            1.583,74

Nettoverdienst                                          2.792,85
Vermögenswirksame Leistung Überweisung                     40,00
Auszahlungsbetrag                                       2.752,85 EUR
""",
    },
    {
        "datei": "scan_0008.pdf",
        "kategorie": ["Rechnung"],
        "datum": "2026-07-03",
        "betrag": 89.00,
        "absender": ["velowerk"],
        "scan": False,
        "text": """Velowerk Fahrradhandel e. K.
Inhaber Clemens Rautenberg · Mühlgasse 5 · 83022 Rosenheim

Frau Jana Ackermann
Fasanenstraße 7
83024 Rosenheim

2. Mahnung                                              Rosenheim, 03.07.2026

Rechnung Nr. R-26-0457 vom 04.05.2026

Sehr geehrte Frau Ackermann,

trotz unserer Zahlungserinnerung vom 05.06.2026 ist die oben genannte
Rechnung über die Inspektion Ihres Fahrrads noch offen.

Rechnungsbetrag                         84,00 EUR
Mahngebühr                               5,00 EUR
Offener Gesamtbetrag                    89,00 EUR

Bitte überweisen Sie den Betrag bis zum 17.07.2026 auf das Konto
IBAN DE71 7115 0000 0000 9912 34. Sollte sich Ihre Zahlung mit diesem
Schreiben überschnitten haben, betrachten Sie es bitte als gegenstandslos.

Mit freundlichen Grüßen
Clemens Rautenberg
""",
    },
    {
        "datei": "scan_0009.pdf",
        "kategorie": ["Vertrag"],
        "datum": "2025-09-18",
        "betrag": None,
        "absender": ["wohnbau", "alpenblick"],
        "scan": False,
        "text": """Mietvertrag über einen Tiefgaragenstellplatz

zwischen
Wohnbau Alpenblick GmbH, Kaiserstraße 11, 83022 Rosenheim
– Vermieterin –
und
Tobias Ackermann, Fasanenstraße 7, 83024 Rosenheim
– Mieter –

§ 1 Mietgegenstand
Vermietet wird der Stellplatz Nr. 23 in der Tiefgarage Fasanenstraße 5–9.

§ 2 Mietzeit
Das Mietverhältnis beginnt am 01.10.2025 und läuft auf unbestimmte Zeit.
Es kann von beiden Seiten mit einer Frist von drei Monaten zum Monatsende
gekündigt werden.

§ 3 Miete
Die monatliche Miete beträgt 55,00 EUR und ist bis zum dritten Werktag
eines Monats im Voraus zu zahlen.

§ 4 Nutzung
Der Stellplatz darf nur zum Abstellen eines Personenkraftwagens genutzt werden.

Rosenheim, den 18.09.2025

Wohnbau Alpenblick GmbH                         Tobias Ackermann
""",
    },
    {
        "datei": "scan_0010.pdf",
        "kategorie": ["Rechnung"],
        "datum": "2026-08-14",
        "betrag": 32.99,
        "absender": ["telenova"],
        "scan": False,
        "text": """TeleNova Kommunikation GmbH
Postfach 90 01 55, 51111 Köln

Tobias Ackermann, Fasanenstraße 7, 83024 Rosenheim

Ihre Rechnung August 2026
Rechnungsnummer 7 4410 2238 91            Rechnungsdatum 14.08.2026
Kundennummer 118 204 77                   Abrechnungszeitraum 01.08.–31.08.2026

Tarif Glasfaser Heim 250
Monatlicher Grundpreis                                    27,72 EUR
Summe netto                                               27,72 EUR
Umsatzsteuer 19 %                                          5,27 EUR
Rechnungsbetrag                                           32,99 EUR

Der Betrag wird am 21.08.2026 von Ihrem Konto
DE44 7115 0000 0020 1177 03 abgebucht.

Ihr Vertrag läuft bis zum 30.11.2027. Fragen? Sie erreichen uns unter
0800 555 0 199 oder im Kundenportal.
""",
    },
    {
        "datei": "scan_0011.pdf",
        "kategorie": ["Versicherung"],
        "datum": "2026-02-02",
        "betrag": "egal",
        "absender": ["bergland"],
        "scan": False,
        "text": """Bergland Krankenversicherung a. G.
Leistungsabteilung · 80331 München

Frau Jana Ackermann
Fasanenstraße 7
83024 Rosenheim

München, 02.02.2026
Versicherungsnummer KV 55 018 442 / 2
Leistungsabrechnung zu Ihrem Antrag vom 21.01.2026

Sehr geehrte Frau Ackermann,

wir haben Ihre eingereichten Belege geprüft und rechnen wie folgt ab:

Beleg                              Rechnungsbetrag     Erstattung
Zahnarzt Dr. Wieland, 12.01.2026        318,40 EUR      254,72 EUR
Apotheke am Markt, 15.01.2026            24,95 EUR       24,95 EUR
Physiotherapie Lenz, 19.01.2026         180,00 EUR      144,00 EUR

Erstattungsbetrag gesamt                                423,67 EUR

Den Betrag überweisen wir in den nächsten Tagen auf Ihr Konto.

Mit freundlichen Grüßen
Bergland Krankenversicherung a. G.
""",
    },
    {
        "datei": "scan_0012.pdf",
        "kategorie": ["Steuer", "Rechnung"],
        "datum": "2026-01-09",
        "betrag": "egal",
        "absender": ["stadt rosenheim", "rosenheim", "steueramt"],
        "scan": False,
        "text": """Stadt Rosenheim – Steueramt
Königstraße 24, 83022 Rosenheim

Herrn und Frau
Tobias und Jana Ackermann
Fasanenstraße 7
83024 Rosenheim

Grundsteuerbescheid 2026                               Rosenheim, 09.01.2026
Kassenzeichen 5.0211.004718.3
Objekt: Fasanenstraße 7, Wohnung 4, Flurstück 1182/7

Grundsteuermessbetrag                              71,25 EUR
Hebesatz Grundsteuer B                               480 %
Jahresbetrag 2026                                 342,00 EUR

Fälligkeiten: je 85,50 EUR am 15.02., 15.05., 15.08. und 15.11.2026

Dieser Bescheid gilt auch für die folgenden Jahre, solange sich die
Berechnungsgrundlagen nicht ändern.

Rechtsbehelfsbelehrung: Gegen diesen Bescheid kann innerhalb eines Monats
nach Bekanntgabe Widerspruch erhoben werden.
""",
    },
    {
        "datei": "scan_0013.pdf",
        "kategorie": ["Arzt", "Rechnung"],
        "datum": "2026-01-14",
        "betrag": 318.40,
        "absender": ["wieland", "zahnarzt"],
        "scan": False,
        "text": """Zahnarztpraxis Dr. med. dent. Konrad Wieland
Salinstraße 18, 83022 Rosenheim

Frau Jana Ackermann
Fasanenstraße 7
83024 Rosenheim

Rechnung Nr. 26/0041                                    Rosenheim, 14.01.2026
für die zahnärztliche Behandlung am 12.01.2026

Datum      GOZ-Nr.  Leistung                         Faktor    Betrag
12.01.26   0010     Eingehende Untersuchung            2,3      12,94
12.01.26   2080     Füllung zweiflächig, Zahn 36       2,3      71,93
12.01.26   1040     Professionelle Zahnreinigung       2,3     101,53
12.01.26            Material- und Laborkosten                  132,00

Rechnungsbetrag                                              318,40 EUR

Die Leistungen sind nach § 4 Nr. 14 UStG von der Umsatzsteuer befreit.
Bitte überweisen Sie den Betrag innerhalb von 30 Tagen auf das Konto
IBAN DE33 7115 0000 0000 7788 21.
""",
    },
    {
        "datei": "scan_0014.pdf",
        "kategorie": ["Vertrag", "Sonstiges"],
        "datum": "2026-09-01",
        "betrag": None,
        "absender": ["fitpark"],
        "scan": False,
        "text": """FitPark Studio Rosenheim
Äußere Münchener Straße 90, 83026 Rosenheim

Herrn
Tobias Ackermann
Fasanenstraße 7
83024 Rosenheim

Rosenheim, 1. September 2026

Bestätigung Ihrer Kündigung – Mitgliedsnummer 20417

Sehr geehrter Herr Ackermann,

Ihre Kündigung vom 27.08.2026 haben wir erhalten. Wir bestätigen Ihnen
hiermit, dass Ihre Mitgliedschaft zum 31.12.2026 endet.

Bis dahin können Sie alle Angebote wie gewohnt nutzen. Den Mitgliedsbeitrag
buchen wir letztmalig im Dezember 2026 ab. Bitte geben Sie Ihr
Mitgliedsarmband bis zum letzten Trainingstag an der Theke ab.

Wir bedauern Ihre Entscheidung und würden uns freuen, Sie wieder bei uns
zu sehen.

Sportliche Grüße
Ihr FitPark-Team
""",
    },
    {
        "datei": "scan_0015.pdf",
        "kategorie": ["Sonstiges"],
        "datum": "2026-10-06",
        "betrag": None,
        "absender": ["grundschule", "prinzregent", "kolbe"],  # die Lehrerin zaehlt auch
        "scan": False,
        "text": """Grundschule an der Prinzregentenstraße
Prinzregentenstraße 62, 83022 Rosenheim

An die Eltern der Klasse 3b

Rosenheim, 06.10.2026

Einladung zum Elternabend

Liebe Eltern,

zum ersten Elternabend in diesem Schuljahr lade ich Sie herzlich ein:

Dienstag, 20. Oktober 2026, 19:00 Uhr, Klassenzimmer 3b (Raum 104)

Tagesordnung
1. Begrüßung und Vorstellung der Lehrkräfte
2. Lernstoff im ersten Halbjahr
3. Wahl der Klassenelternsprecher
4. Schullandheim im Mai 2027
5. Verschiedenes

Bitte geben Sie den unteren Abschnitt bis Freitag, 16.10.2026, Ihrem Kind mit.

Mit freundlichen Grüßen
Annegret Kolbe, Klassenlehrerin
""",
    },
    {
        "datei": "scan_0016.pdf",
        "kategorie": ["Rechnung"],
        "datum": "2026-04-21",
        "betrag": 749.00,
        "absender": ["elektrohaus", "steinbach"],
        "scan": True,
        "text": """Elektrohaus Steinbach GmbH
Innstraße 31 · 83022 Rosenheim

Herrn Tobias Ackermann
Fasanenstraße 7
83024 Rosenheim

Rechnung 2026-11873                                     Rosenheim, 21.04.2026

Menge  Artikel                                               Betrag
1      Waschmaschine Aquaris W 814, 8 kg, A                629,41 EUR
       Seriennummer AQ8140025517
1      Lieferung und Anschluss                              0,00 EUR

Nettobetrag                                                629,41 EUR
19 % Mehrwertsteuer                                        119,59 EUR
Gesamtbetrag                                               749,00 EUR

Betrag dankend per EC-Karte erhalten am 21.04.2026.
Auf das Gerät gewähren wir zwei Jahre Gewährleistung.
""",
    },
    {
        "datei": "scan_0017.pdf",
        "kategorie": ["Versicherung"],
        "datum": "2026-11-10",
        "betrag": "egal",
        "absender": ["nordlicht"],
        "scan": True,
        "text": """Nordlicht Versicherung AG
Hafenallee 80, 24103 Kiel

Herrn Tobias Ackermann
Fasanenstraße 7
83024 Rosenheim

Kiel, 10.11.2026

Kraftfahrtversicherung – Beitragsrechnung 2027
Versicherungsschein-Nr. KF 3 881 204 16
Fahrzeug: RO-TA 418

Sehr geehrter Herr Ackermann,

für das Versicherungsjahr 2027 ergibt sich folgender Beitrag:

Kfz-Haftpflicht (SF 14)                         212,36 EUR
Teilkasko mit 150 EUR Selbstbeteiligung          96,14 EUR
Jahresbeitrag einschließlich Versicherungsteuer 308,50 EUR

Der Beitrag wird am 02.01.2027 von Ihrem Konto abgebucht.

Mit freundlichen Grüßen
Nordlicht Versicherung AG
""",
    },
    {
        "datei": "scan_0018.pdf",
        "kategorie": ["Sonstiges", "Vertrag"],
        "datum": "2026-06-11",
        "betrag": None,
        "absender": ["hausverwaltung", "lechner"],
        "scan": True,
        "text": """Hausverwaltung Lechner & Partner
Rathausstraße 6, 83022 Rosenheim

An alle Eigentümer der Wohnanlage Fasanenstraße 5–9

Rosenheim, 11.06.2026

Einladung zur ordentlichen Eigentümerversammlung

Sehr geehrte Damen und Herren,

hiermit laden wir Sie zur Eigentümerversammlung ein:

Donnerstag, 9. Juli 2026, 18:30 Uhr
Gasthof Zur Post, Nebenzimmer, Ludwigsplatz 4, Rosenheim

Tagesordnung
1. Feststellung der Beschlussfähigkeit
2. Bericht der Verwaltung
3. Jahresabrechnung 2025 und Entlastung des Verwaltungsbeirats
4. Wirtschaftsplan 2027
5. Erneuerung der Tiefgaragenbeleuchtung
6. Verschiedenes

Können Sie nicht teilnehmen, nutzen Sie bitte die beiliegende Vollmacht.

Mit freundlichen Grüßen
Hausverwaltung Lechner & Partner
""",
    },
]


def erzeugen(zielordner: Path) -> list[Path]:
    """Schreibt alle Dokumente als PDF in ``zielordner`` (A4, eine Seite)."""
    import fitz  # PyMuPDF

    zielordner.mkdir(parents=True, exist_ok=True)
    pfade = []
    for dok in DOKUMENTE:
        doc = fitz.open()
        seite = doc.new_page(width=595, height=842)
        rest = seite.insert_textbox(
            fitz.Rect(56, 56, 545, 800), dok["text"], fontsize=9.5, fontname="cour", lineheight=1.25,
        )
        if rest < 0:
            raise RuntimeError(f"Text passt nicht auf die Seite: {dok['datei']}")
        ziel = zielordner / dok["datei"]
        if dok["scan"]:
            # Nur-Bild-PDF: die Seite als Grafik (200 dpi), ohne Textebene
            bild = seite.get_pixmap(dpi=200)
            scan = fitz.open()
            s2 = scan.new_page(width=595, height=842)
            s2.insert_image(s2.rect, pixmap=bild)
            scan.save(ziel)
            scan.close()
        else:
            doc.save(ziel)
        doc.close()
        pfade.append(ziel)
    return pfade


if __name__ == "__main__":
    ziel = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "pdfs"
    for p in erzeugen(ziel):
        print(p)
