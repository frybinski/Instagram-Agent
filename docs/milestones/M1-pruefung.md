# Prüfung Meilenstein 1 (2026-11-27)

Geprüft nach `docs/plan/README.md`, Abschnitt „Prüfung“, von einer unabhängigen Sitzung in einer eigenen Arbeitskopie, die den Code nicht geschrieben hat. Stand: Commit `34ff9e8`, Umfang `643f410..34ff9e8` (M1-01 bis M1-07).

## Ergebnis

**Ein schwerer Fund (F1), behoben in M1-08 und unabhängig nachgeprüft: geschlossen.** Dazu sechs mittlere und sechzehn niedrige Funde. Die Nachprüfung von M1-08 (Abschnitt 6) fand nichts Schweres, aber drei neue mittlere Fehler in den Korrekturen; sie sind in M1-09 behoben. **Damit ist kein schwerer Fund offen.** M1-09 selbst ist nicht mehr unabhängig nachgeprüft.

## 1. `make check`

Grün: 141 Tests, ein Live-Test abgewählt; am Anfang und nach dem Aufräumen der Proben.

## 2. Abnahmepunkte

| Punkt | Ergebnis laut Prüfer |
|---|---|
| Meilenstein: 20 Testbilder getaggt | erfüllt (Seed zweimal gegen eine eigene Datenbank, im Browser bei 375 px angesehen) |
| Meilenstein: Korrektur bleibt nach erneutem Tagging | erfüllt (Tests und eigene Probe mit drei Reihenfolgen) |
| M1-01: Vertrags-Testreihe gegen Attrappe und S3 | erfüllt |
| M1-01: gleicher SHA-256 nur je Arbeitsbereich abgelehnt | erfüllt |
| M1-02: Modul importiert weder Datenbank noch Web | erfüllt |
| M1-02: hochkant-HEIC aufrecht als JPEG | erfüllt (auch mit Bildtransformation plus EXIF-Drehung wie beim iPhone, keine doppelte Drehung) |
| M1-03: 20 Bilder in einem Rutsch, eine Dublette | erfüllt (ohne Skript im Test, mit Skript im Browser) |
| M1-03: fremder Arbeitsbereich weder sichtbar noch abrufbar | **zum Zeitpunkt der Prüfung nicht erfüllt für die Dateiroute** (F1); Seiten, Löschen und Serien waren dicht |
| M1-04: Korrektur, „Neu erkennen“, Korrektur bleibt (R9) | erfüllt |
| M1-04: kurz darauf getaggt, ohne Neuladen | erfüllt (im Browser, Warteschlange im Speicher) |
| M1-05: Schlüssel verschlüsselt, nicht im Log (R5) | erfüllt |
| M1-05: Monatsgrenze → kein Aufruf, dreiteilige Meldung | erfüllt |
| M1-05: kein Aufruf am Gateway vorbei (R15) | erfüllt |
| M1-05: echter Aufruf | nicht prüfbar (kein Schlüssel) |
| M1-06: nach `make seed` 20 getaggte Bilder | erfüllt |

## 3. Regeln aus `ARCHITEKTUR.md` Abschnitt 15

Der Prüfer hat je Regel den Schutz entfernt und die Tests laufen lassen (53 Veränderungen, 45 bemerkt).

| Regel | Befund |
|---|---|
| R3 | Test vorhanden und beweisend. |
| R4 | Spaltentest und Zwei-Arbeitsbereiche-Test bemerken fehlende Filter in den meisten Diensten. Nicht bemerkt wurden `dissolve_series` und die Dublettensuche ohne Filter (Code richtig, Test fehlte; Tests ergänzt in M1-08). Die Regel selbst war an der Dateiroute verletzt (F1). |
| R5 | beweisend. |
| R9 | beweisend, auch in den Reihenfolgen „Korrektur vor dem ersten Tag“ und „zweimal Neu erkennen bei wartender Aufgabe“. |
| R10 | beweisend für Importe. |
| R11 | Katalogtest und 375-px-Prüfung greifen. Lücken: Deutscher Text direkt im Template bemerkt kein Test; die 375-px-Prüfung sieht nur Knöpfe und Navigation. |
| R12 | beweisend. |
| R15 | beweisend. |

## 4. Tests

Nichts übersprungen oder gelöscht. Schwachstellen, alle in M1-08 behoben: eine Zusicherung zur Dateiroute ohne Aussage (der Testclient kürzte `..` weg), der Audit-Eintrag beim Löschen wurde nicht benannt geprüft, der Test zur Metadaten-Entfernung bestand auch ohne das Leeren der Bildangaben, kein Test für die Pixelgrenze, ein veralteter Kommentar. Offen: kein Test für die Farbraum-Umwandlung.

## 5. Funde der Codedurchsicht

| Nr. | Fund | Schwere | Stand |
|---|---|---|---|
| F1 | Dateiroute `/fake-files/…` ließ sich mit `ws/<eigener>/../<fremder>/…` am Arbeitsbereichs-Schutz vorbei benutzen: als Nutzer von B kam das Bild von A zurück (R4). Nötig waren beide zufälligen Kennungen. | **schwer** | behoben in M1-08: Die Attrappe lehnt `..` ab wie der S3-Adapter; Vertrags-Testreihe und Zwei-Arbeitsbereiche-Test prüfen genau diesen Pfad |
| F2 | Eine Datei von 669 KB belegte bis zu 2 GB Arbeitsspeicher im Web-Prozess (13000 × 13000 Bildpunkte) | mittel | behoben in M1-08: Ablehnung über 50 Megapixel vor dem Auspacken. Eine Grenze für die ganze Anfrage fehlt weiter (M7-05) |
| F3 | Beschädigte Drehangaben führten zu einem unerwarteten Fehler statt „beschädigt“ | mittel | behoben in M1-08 |
| F4 | Nach einem anderen als einem erwarteten Fehler stand ein Bild für immer auf „Wird gerade erkannt …“ | mittel | behoben in M1-08: jeder Fehler wird gezählt, nach sechs steht eine Meldung am Bild |
| F5 | Der Nachlauf konnte Bilder anderer Arbeitsbereiche dauerhaft verdrängen (neu durch M1-07) | mittel | behoben in M1-08: zufällige Auswahl statt fester Reihenfolge |
| F6 | Anfragen ohne Antwort verbrauchen die Monatsgrenze, die Einstellungsseite zeigte es nicht (neu durch M1-07) | mittel | Anzeige behoben in M1-08. Die Zählweise bleibt gewollt; die Grenze lässt sich erst mit M7-02 ändern |
| F7 | Das Nachfragen alle 2 s setzte die Auswahl auf der Detailseite und die Kästchen im Raster zurück | mittel | behoben in M1-08 |
| F8 | 16-Bit-Graustufen-PNG wurde rein weiß | niedrig | behoben in M1-08 |
| F9 | Farbprofil bei Paletten-PNG wird ignoriert | niedrig | offen |
| F10 | Langer Dateiname sprengte beim Hochladen die Breite bei 375 px | niedrig | behoben in M1-08 |
| F11 | Endete die Sitzung während des Uploads, landete die Anmeldeseite in der Ergebnisliste | niedrig | behoben in M1-08 |
| F12 | Texte, die nicht stimmten: „mehrmals versucht“ nach einer Anfrage; „bis 25 MB“ bei zu vielen Bildpunkten; „Das ist kein Bild“ für GIF, BMP, TIFF | niedrig | behoben in M1-08 |
| F13 | `make seed` stellt fehlende Dateien nicht wieder her | niedrig | offen |
| F14 | Serien mit einem oder keinem Bild bleiben als Zeilen stehen | niedrig | offen |
| F15 | Mehrfaches „Neu erkennen“ stellte jedes Mal eine bezahlte Aufgabe ein | niedrig | behoben in M1-08 |
| F16 | Nach „Schlüssel ungültig“ oder sechs Fehlversuchen muss jedes Bild einzeln neu angestoßen werden | niedrig | gemildert in M1-08: Ein neu gespeicherter Schlüssel setzt alle Bilder des Arbeitsbereichs zurück |
| F17 | Löschen entfernt die Dateien vor dem Commit; scheitert er, bleibt eine Zeile ohne Dateien. Scheitert der Speicher mitten im Stapel, bleiben Dateien ohne Zeile | niedrig | offen |
| F18 | Bedienflächen unter 44 px: Kästchen im Raster (24 px), Link „Bild ansehen“ (20 px) | niedrig | offen |
| F19 | Der Freigeber darf Bilder hochladen und endgültig löschen; `ARCHITEKTUR.md` Abschnitt 11 nennt für ihn nur „sieht … Bibliothek“ | niedrig | **Entscheidung des Auftraggebers** |
| F20 | Die Datenbank lässt Verweise über Arbeitsbereiche hinweg zu (Tag von B an Bild von A); die Dienste verhindern es | niedrig | offen |
| F21 | Migration `0009` abwärts macht unbekannte Kosten zu 0 | niedrig | offen (liegt an der alten Spalte) |
| F22 | Zwei Abweichungen ohne Entscheidungsnotiz | niedrig | behoben in M1-08 (ADR 0004) |
| F23 | Kein Test für die Farbraum-Umwandlung | niedrig | offen |

**Ohne Fund geprüft:** Entfernung aller Metadaten (EXIF mit Ort, XMP, Kommentar, PNG-Textfelder, IPTC, Farbprofil) aus JPEG, PNG, WebP und HEIF; CMYK, Transparenz, animierte Dateien, abgeschnittene Dateien; Dateinamen mit HTML sind überall maskiert; zwei gleichzeitige Uploads derselben Datei; Löschen während des Taggings; Bedienung ohne JavaScript; Migrationen `0006` bis `0009` auf und ab mit Daten; das Merkmalsschema gegen `LERNLOGIK.md`; keine verbotenen Wörter in den neuen Texten; die Korrekturen aus M1-07.

## Nicht geprüft

- `make setup`, `make dev`, `make seed` wörtlich; ein echter Worker-Prozess mit der Postgres-Warteschlange; zwei Worker zugleich.
- Docker, das Volume `fake-files`, S3 gegen MinIO.
- Der echte Modellaufruf; die hinterlegten Preise gegen die Quelle.
- Ein echtes iPhone-Foto, fremde Farbräume, ein echtes Handy.

## 6. Nachprüfung M1-08 (2026-11-27)

Eine weitere unabhängige Sitzung hat die Korrekturen aus M1-08 geprüft (Commits `34ff9e8..c6239f6`). `make check` grün (152 Tests). Keine Tests abgeschwächt, übersprungen oder gelöscht.

**F1 ist geschlossen.** Auf einem echten Server mit rohen Anfragezeilen, als angemeldeter Nutzer von B, 58 Schreibweisen (rohes `..`, `%2e%2e`, doppelt kodiert, `..%2f`, Backslash, führender Slash, absolute Pfade, leere Segmente, Nullbytes, überlange Zeichen, 100 000 Zeichen): überall 404, nie der Inhalt von A. Ohne die Korrektur scheitern beide Tests dazu. Schlüssel entstehen nur aus Arbeitsbereichs- und Bildkennung; kein anderer Weg nimmt einen Schlüssel vom Nutzer. Einziger Rest: ein Symlink im Speicherordner würde befolgt; den kann nur anlegen, wer ohnehin Dateizugriff hat.

**Neue und verbleibende Funde:**

| Nr. | Fund | Schwere | Stand |
|---|---|---|---|
| N1 | Neu durch M1-08: Nach „Schlüssel speichern“ standen aufgegebene Bilder für immer auf „Wird gerade erkannt“. Das Zurücksetzen schrieb den JSON-Wert `null` statt eines leeren Felds, der Nachlauf fand die Bilder nie | mittel | behoben in M1-09 |
| N2 | Neu durch M1-08: Eine abgeschnittene oder im Kopf beschädigte Datei brach den ganzen Upload mit Fehler 500 ab | mittel | behoben in M1-09 |
| N3 | Neu durch M1-08: Das Auswahlfeld zeigte nach dem Eintreffen des Tags das erste Motiv statt des erkannten; „Ändern“ ohne Auswahl hätte es als Korrektur gespeichert | mittel | behoben in M1-09 |
| N4 | Seit M1-07, gleiche Ursache wie N1: „Neu erkennen“ nach einer Meldung konnte für immer hängen, wenn die Aufgabe verloren ging | mittel | behoben in M1-09 |
| N5 | Fehlende Tests zu F6, F10, F11, F12, F16 und zur Wiederholung durch die Warteschlange | niedrig | Tests zu F6, F16 und zur Warteschlange in M1-09 ergänzt; F10 und F11 (Upload-Skript) bleiben ohne Test |
| N6 | Dateiroute antwortete für einen Ordner oder einen überlangen Namen mit 500 statt 404 | niedrig | behoben in M1-09 |
| N7 | Die Abfrage des Nachlaufs wurde ab etwa 250 000 getaggten Bildern sehr langsam | niedrig | behoben in M1-09 (`NOT EXISTS`); in der Größe nicht nachgemessen |
| N8 | Ein zugelassenes Bild mit 50 Megapixeln belegt gemessen bis 770 MB; Kommentar und ADR nannten weniger | niedrig | Angaben berichtigt in M1-09. Der Verbrauch selbst bleibt |
| N9 | Abgelehnt werden 64- und 108-Megapixel-Modi und iPhone-Panoramen (bis rund 63 Megapixel) | niedrig | offen; die Meldung sagt, was zu tun ist |
| N10 | Nach abgelaufener Sitzung sagt der Upload nicht, dass man sich neu anmelden muss, und das Raster verschwindet | niedrig | offen |
| N11 | „Dazu kommen 1 Anfragen“; Verweis auf diesen Abschnitt, bevor es ihn gab | niedrig | behoben in M1-09 |

**Nicht geprüft:** der Wettlauf „Aufgabe startet, bevor die Anfrage gespeichert ist“ (nur gelesen), ein echter Dauer-Worker und zwei Worker zugleich, S3 gegen MinIO, Docker, der echte Modellaufruf, andere Browser als Chromium.
