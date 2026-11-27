# 0004 · Bilder werden in der Anfrage umgewandelt; die Speicher-Attrappe liefert ohne signierte Links aus

Datum: 2026-11-27 · Pakete: M1-03, M1-08 · Status: gilt

## Frage
`ARCHITEKTUR.md` sieht langsame Arbeit im Worker vor (Abschnitt 1) und Dateizugriff nur über signierte Links mit kurzer Laufzeit (Abschnitt 12). M1-03 weicht in beidem ab; die Prüfung M1 hat die fehlende Notiz bemängelt.

## Entscheidung
1. **Umwandlung in der Anfrage.** Jede hochgeladene Datei wird sofort in der Anfrage zu JPEG und Vorschaubild umgewandelt und gespeichert. Das Bild steht danach auf `ready`.
2. **Auslieferung der Attrappe über eine angemeldete Route.** Im Probe-Modus zeigen die Links der Speicher-Attrappe auf `/fake-files/<Schlüssel>`. Die Route verlangt eine Anmeldung und liefert nur Dateien unter `ws/<eigener Arbeitsbereich>/`; Schlüssel mit `..` lehnt die Attrappe ab. Signierte Links mit Laufzeit erzeugt nur der S3-Adapter.

## Gründe
1. Die Umwandlung dauert je Bild deutlich unter einer Sekunde; die Antwort je Datei (Dublette, Fehler, fertig) kann der Nutzer so sofort sehen. Begrenzt ist sie durch 25 MB und 50 Megapixel je Bild.
2. Die Attrappe kennt weder Geheimnis noch Uhr; eine Prüfung von Anmeldung und Arbeitsbereich ist strenger als ein unterschriebener Link und braucht beides nicht.

## Folgen
- Mehrere sehr große Bilder gleichzeitig belasten den Web-Prozess (gemessen bis rund 0,8 GB für ein Bild mit 50 Megapixeln beim Auspacken). Eine Grenze für die Größe der ganzen Anfrage fehlt noch (M7-05). Wird das zum Problem, wandert die Umwandlung in den Worker; `processing` und `failed` am Bild sind dafür vorgesehen.
- Für den Betrieb mit `FAKE_MODE=0` muss der Speicher für den Browser erreichbar sein oder die App liefert die Dateien selbst aus; das ist vor dem ersten echten Betrieb zu entscheiden.
