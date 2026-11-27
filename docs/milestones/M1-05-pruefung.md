# Prüfung Risikopaket M1-05 (2026-11-27)

Durchgeführt von einer unabhängigen Sitzung in einer eigenen Arbeitskopie (Commit `b3ed31c`), die den Code nicht geschrieben hat.
Grundlage: `docs/plan/README.md`, Abschnitt „Prüfung“ (Risikopakete).

## Ergebnis

**Kein schwerer Fund.** `make check` grün (123 Tests, ein Live-Test abgewählt). Alle vier Abnahmepunkte bestätigt; für jeden wurde der Schutz vorübergehend entfernt und gesehen, dass der zugehörige Test dann scheitert. Keine bestehenden Tests abgeschwächt, übersprungen oder gelöscht.

Der echte Gateway ist in der laufenden App noch nicht verdrahtet (`FAKE_MODE=0` baut keine vollständige App). Die Befunde zu Geld und Fehlern betreffen deshalb den Zustand, sobald er verdrahtet wird; der Prüfer hat ihn dafür in Wegwerf-Tests selbst eingesetzt.

## Befunde und ihr Stand

| Nr. | Befund | Schwere | Stand |
|---|---|---|---|
| 1 | Bei einer Zeitüberschreitung gingen bis zu drei bezahlbare Anfragen hinaus (Wiederholungen des SDK), gebucht mit erfundenen 0 $; die Monatsgrenze griff dann nie | mittel | behoben in M1-07: eine Anfrage je Prüfung, Zeitlimit 60 s, unbekannte Kosten bleiben leer und zählen bei der Grenze als teuerster Ausgang |
| 2 | Nach „Monatsgrenze“ oder „kein Schlüssel“ ging nichts von selbst weiter, der Text versprach es aber | mittel | behoben in M1-07: der Nachlauf versucht diese Fälle weiter (kostet nichts, weil keine Anfrage hinausgeht) |
| 3 | Vorübergehende Fehler gaben nie auf; dauerhafte Ausgabengrenzen des Anbieters galten als vorübergehend; ein hängender Aufruf konnte den Worker lange blockieren | mittel | behoben in M1-07: nach sechs Fehlversuchen in Folge steht die Meldung am Bild; alle Ausgabengrenzen-Fehler des Anbieters gelten als endgültig; Zeitlimit |
| 4 | Ohne eigene Einstellungen wurde mit einem aus dem öffentlich bekannten Standard-`SECRET_KEY` abgeleiteten Schlüssel verschlüsselt, ohne Warnung | mittel | behoben in M1-07: kein eingebauter Schlüssel mehr; ohne `MASTER_KEY` wird nichts gespeichert; `make setup` erzeugt eigene Schlüssel in `.env` |
| 5 | Der Architekturtest (R15) ließ `from postloop.adapters import models` durch | mittel | behoben in M1-07. Nicht erkennbar bleiben `importlib` und ein selbst gebauter HTTP-Aufruf |
| 6 | Zwei gleichzeitige Aufrufe können die Grenze um einen Aufruf überschreiten (keine Sperre) | niedrig | offen; heute läuft ein Worker mit einem Job. `shortcut:` in `gateway.py` |
| 7 | Die Schwärzung im Protokoll erkannte nur wenige Muster und veränderte uvicorns Startzeilen | niedrig | verbessert in M1-07 (Kopfzeilen, Wörterbuch- und JSON-Schreibweisen, weitere Schlüsselformen; Startzeilen unverändert). Tracebacks und `extra`-Felder laufen weiter nicht durch sie |
| 8 | `ANTHROPIC_CUSTOM_HEADERS` in der Umgebung ersetzt den Schlüssel des Nutzers | niedrig | behoben in M1-07: der Adapter verweigert dann den Start |
| 9 | Ein 400 bei selbst gesetzter Ausgabengrenze wird als „Anfrage abgelehnt“ gemeldet; „kein Schlüssel hinterlegt“ erschien auch bei ungültigem Schlüssel oder nicht verfügbarem Modell | niedrig | zweiter Teil behoben in M1-07 (drei verschiedene Meldungen). Der erste bleibt: Die Dokumentation rät davon ab, den Meldungstext auszuwerten |
| 10 | Nach einem Schlüsselwechsel galt die alte Modellliste bis zu einer Stunde | niedrig | behoben in M1-07. Die kostenlose Listenabfrage kann weiterhin vor der Grenzprüfung hinausgehen |
| 11 | `usage_log` nahm negative Kosten und beliebige Rollen an | niedrig | behoben in M1-07 (CHECK-Bedingungen, Migration `0009`) |

## Vom Prüfer ohne Befund geprüft

- Kein Weg des Schlüssels im Klartext in Datenbank, Seite, Audit-Log, `usage_log` oder Fehlerdetails.
- Mandantentrennung: Ein fremder Arbeitsbereich bekommt „kein Schlüssel“, es geht keine Anfrage hinaus, gebucht wird auf den aufrufenden Bereich.
- Rechnen durchgehend mit `Decimal`; die Wiederholung nach unbrauchbarer Antwort wird erneut gegen die Grenze geprüft; Preise stimmen mit der Preisseite des Anbieters.
- Migration `0008` auf und ab, auch mit Daten.

## Nicht geprüft

- Der echte Dienst: ob das Modell die Anfrage so annimmt, echte Token-Zahlen gegenüber den angenommenen Obergrenzen, echte Fehlerantworten.
- Docker, zwei echte Worker-Prozesse (nur mit Threads nachgestellt).
