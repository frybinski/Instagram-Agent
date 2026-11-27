# Umsetzungsplan postloop

Dieser Plan zerlegt `docs/SPEC.md` in 55 Arbeitspakete, die jeweils ein Agent in einer Sitzung umsetzt.
Er ist für Agenten mit dem Modell Sonnet geschrieben: Jedes Paket ist klein, nennt seine Vorgaben und hat
eine Abnahme, die sich ausführen lässt. Entscheidungen, die mehrere Pakete betreffen, sind vorab getroffen.

| Datei | Inhalt |
|---|---|
| [`../SPEC.md`](../SPEC.md) | Was gebaut wird (fachliche Quelle der Wahrheit) |
| [`ARCHITEKTUR.md`](ARCHITEKTUR.md) | Verbindliche Technikvorgaben, Zustände, Regeln R1–R15 |
| [`LERNLOGIK.md`](LERNLOGIK.md) | Rechenvorschrift für Score, Modell, Planung, Simulation |
| [`M0.md`](M0.md) … [`M7.md`](M7.md) | Arbeitspakete je Meilenstein |
| [`STATUS.md`](STATUS.md) | Stand aller Pakete – wird von jedem Agenten gepflegt |
| `../adr/` | Entscheidungsnotizen |
| `../api-notes/` | Was Agenten in offizieller Dokumentation nachgelesen haben |
| `../milestones/` | Übergaben und Abschlussnotizen je Meilenstein |

## Rollen

- **Umsetzer** (Sonnet): setzt genau ein Paket um.
- **Prüfer** (frische Sitzung, bevorzugt ein stärkeres Modell, oder ein Mensch): prüft am Ende jedes Meilensteins
  und zusätzlich die Risikopakete, siehe [Prüfung](#prüfung).
- **Auftraggeber** (Mensch): trifft Entscheidungen, stellt Konten und Schlüssel bereit, macht die Abnahmen in der echten Welt.

## Einen Agenten starten

Neue Sitzung im Repository öffnen, Modell Sonnet wählen, diesen Auftrag geben:

```text
Setze Arbeitspaket M0-01 um. Lies zuerst CLAUDE.md und docs/plan/README.md und folge dem Abschnitt
„Ablauf eines Arbeitspakets“. Das Paket steht in docs/plan/M0.md.
```

Für eine Prüfung:

```text
Prüfe Meilenstein M0 nach docs/plan/README.md, Abschnitt „Prüfung“. Ändere keinen Code;
schreibe das Ergebnis nach docs/milestones/M0-pruefung.md.
```

## Ablauf eines Arbeitspakets

1. **Stand holen.** Aktuellen Stand von `main` holen. `STATUS.md` lesen: Das Paket ist `offen`, alle Voraussetzungen sind `fertig`.
   Fehlt eine Voraussetzung, nicht anfangen, sondern melden.
2. **Lesen.** Das Paket, die unter „Lies vorher“ genannten Abschnitte, die Übergaben der Voraussetzungs-Pakete in `docs/milestones/`.
   Vorhandenen Code ansehen, bevor du neuen schreibst – Muster übernehmen statt neue erfinden.
3. **Einrichten.** `make setup`, dann `make check`. Ist der Ausgangsstand nicht grün, zuerst das melden.
4. **Markieren.** Paket in `STATUS.md` auf `in Arbeit` setzen.
5. **Bauen.** Nur den Umfang des Pakets. Tests gehören dazu, nicht dahinter. Bei Anbindungen an fremde Dienste zuerst die
   offizielle Dokumentation lesen und in `docs/api-notes/` festhalten.
6. **Nachweisen.** `make check` grün. Jeden Punkt unter „Abnahme“ selbst ausführen und das Ergebnis ansehen.
   Für Seiten: die App starten und die Seite wirklich aufrufen, auch bei 375 px.
7. **Übergeben.** `STATUS.md` auf `fertig` (oder `blockiert` mit Grund). Übergabe an `docs/milestones/Mx.md` anhängen (Vorlage unten).
8. **Sichern.** Committen und pushen. Ein Paket gilt für andere erst als Voraussetzung, wenn es in `main` liegt.

**Zweige:** Arbeite auf dem Zweig, den deine Sitzung vorgibt; sonst `mX-YY-kurzname` von `main`.
Einen Pull Request öffnest du nur, wenn der Auftrag das verlangt.

**Wenn es hakt:**

- Dasselbe Problem zweimal erfolglos angegangen → nicht weiter raten. Anhalten, in der Übergabe beschreiben, was versucht wurde und was die Fehlermeldung sagt.
- Das Paket ist größer als gedacht → an einer Stelle mit grünem Stand aufhören und den Rest als Folgepaket (`M3-05b`) in `STATUS.md` eintragen.
- Etwas außerhalb des Pakets ist kaputt oder unschön → als Hinweis in die Übergabe, nicht in den Diff.
- Eine Vorgabe scheint falsch → anhalten und fragen. Die Gründe für „Anhalten“ stehen in `CLAUDE.md`.

### Vorlage Übergabe

```markdown
## M1-03 · Upload und Bibliotheksseite (fertig, 2026-12-04)

**Gebaut:** zwei bis fünf Sätze, was jetzt da ist und wo es liegt.
**Abnahme:** je Punkt: erfüllt / nicht erfüllt / nicht prüfbar – mit dem, was du ausgeführt und gesehen hast.
**Abweichungen:** was anders ist als im Paket oder in ARCHITEKTUR.md, mit Verweis auf die Entscheidungsnotiz.
**Offen:** was fehlt, was ein Mensch prüfen muss, Hinweise für das nächste Paket.
```

Das Abschlusspaket eines Meilensteins stellt der Datei einen Kopf voran: Stand der Meilenstein-Abnahme, Liste der Abweichungen, Aufgaben für den Menschen.

## Prüfung

Am Ende jedes Meilensteins prüft eine frische Sitzung, die den Code nicht geschrieben hat:

1. `make setup && make check` in sauberem Stand.
2. Jeden Abnahmepunkt jedes Pakets erneut ausführen, nicht der Übergabe glauben.
3. Die bis dahin eingeführten Regeln aus `ARCHITEKTUR.md` Abschnitt 15 einzeln ansehen: Gibt es den Test, und prüft er wirklich die Regel?
4. Tests auf Abschwächung durchsehen: übersprungene Tests, Zusicherungen ohne Aussage, Attrappen, die das Geprüfte selbst ersetzen.
5. Codedurchsicht des Meilensteins (Skill `code-review`).

Funde werden zu Paketen in `STATUS.md` (`M3-08` …). Der nächste Meilenstein beginnt erst, wenn die Prüfung ohne offene schwere Funde ist.

**Risikopakete** bekommen diese Prüfung zusätzlich direkt nach ihrer Umsetzung, am besten mit einem stärkeren Modell:

| Paket | Warum |
|---|---|
| M1-05 | Umgang mit Geheimnissen, Kostenbremse |
| M3-01, M3-05 | Freigabe als Kernversprechen (R1) |
| M4-04 | Doppelposts und ungewollte Posts sind nicht rückholbar (R1, R2) |
| M5-01, M5-02 | Rechenfehler fallen im Betrieb nicht auf, sie machen nur die Vorschläge schlechter |
| M7-03 | Löschung muss vollständig sein und darf keinen fremden Arbeitsbereich treffen |

## Reihenfolge und Parallelität

Die Meilensteine laufen streng nacheinander; innerhalb eines Meilensteins gilt die dort genannte Reihenfolge.
Nach M2 steht der **Haltepunkt**: M3 beginnt erst nach der Entscheidung des Auftraggebers.

Parallel arbeiten ist nur dort sinnvoll, wo es im Meilenstein steht – vor allem bei reiner Fachlogik (`domain/`, `learning/`)
und bei den drei Anbieter-Adaptern in M6-02. Zwei Pakete, die beide eine Migration anlegen, laufen nie parallel.

## Aufgaben für den Menschen

| Wann | Was |
|---|---|
| vor M0 | Zweig `main` aus diesem Plan anlegen; entscheiden, ob Agenten Pull Requests öffnen sollen |
| M0-06 | `docker compose up` einmal selbst ausführen, falls der Agent keinen Docker-Daemon hatte |
| M1-05 | Anthropic-Konto mit Guthaben und Zugangsschlüssel (ADR 0003) |
| vor M2-02 | Meta-App mit Unified Login und Konfiguration (ADR 0005), Unternehmensportfolio, professionelles Instagram-Konto, öffentlich erreichbare HTTPS-Adresse, `META_APP_ID`/`META_APP_SECRET`/`META_CONFIG_ID` |
| M2-06 | **Haltepunkt:** echtes Konto verbinden, Seite „Machbarkeit“ ansehen, über die Fortsetzung entscheiden |
| M3-06 | E-Mail-Dienst für den Versand auswählen (kostenpflichtig → Entscheidung) |
| M3-07 | einen Entwurf am eigenen Handy freigeben, ändern, verwerfen |
| M4-06 | nach geprüftem M4-04: ein echter Post, genau einmal |
| nach M4 | App-Prüfung bei Meta anstoßen (Unterlagen aus M7-04) |
| M6-01 | Entscheidung zum überwachten Ordner |
| M6-04 | Bildschirmfotos für die Schlüssel-Anleitung |
| M6-06 | Google-Cloud-Projekt, `GOOGLE_CLIENT_ID`/`GOOGLE_API_KEY` |
| M6-09 | Nutzertest mit einer Person ohne IT-Kenntnisse |
| M7-01 | Wiederherstellung auf der echten Instanz proben |
| M7-04, M7-05 | rechtliche Texte, Datenschutz und Auftragsverarbeitung fachlich prüfen lassen |

## Annahmen und offene Punkte

Der Planer hat diese Punkte ergänzt, weil die Spezifikation sie offen lässt. Jede Annahme lässt sich ändern;
dann die betroffenen Stellen in `ARCHITEKTUR.md`, `LERNLOGIK.md` und den Paketen anpassen.

| Nr. | Annahme | Betrifft |
|---|---|---|
| A1 | **Karussells entstehen aus Serien:** Der Nutzer markiert beim Hochladen, welche Bilder zusammengehören. Die Planung schlägt Karussells nur aus solchen Serien vor. | M1-01, M1-03, M5-02 |
| A2 | **Zusätzliche Zustandswechsel:** Freigabe zurückziehen (`approved`/`scheduled` → `awaiting_approval`), Vorschläge früh verwerfen und verfallen lassen; `approved` verfällt, wenn der Termin vor dem Einplanen verstreicht. Ohne sie ließe sich ein geplanter Post nicht mehr stoppen. | `ARCHITEKTUR.md` 6, M3-01, M3-05 |
| A3 | **Harte Regelverstöße sperren die Freigabe.** Nur der Inhaber kann die Sperre für einen einzelnen Post bewusst aufheben; das wird protokolliert. | M3-05 |
| A4 | **Kosten in US-Dollar**, Standard-Monatsgrenze 10 USD. Die Anbieter rechnen in Dollar ab. | M1-05, M7-02 |
| A5 | **Fünftes Wort „deutlich schlechter“** in der Auswertung, als Gegenstück zu „deutlich besser“. | `LERNLOGIK.md` 4, M5-05 |
| A6 | **Probelauf ist für neue Arbeitsbereiche an**, bis der Inhaber bewusst umschaltet. | M4-05 |
| A7 | **Überfällige Posts** (mehr als 6 Stunden) werden nicht mehr automatisch veröffentlicht. | M4-04 |
| A8 | **Details der Score-Formel:** Glättung, Mindestfenster von 10 Posts, Begrenzung auf ±4, Umgang mit fehlenden Komponenten. | `LERNLOGIK.md` 2 |
| A9 | **Technik:** durchgehend synchroner Code; Procrastinate als Warteschlange (vom Agenten in M0-05 zu bestätigen); die App liefert Bilder für Meta selbst aus. | `ARCHITEKTUR.md` 1, 8 |
| A10 | **Google Drive ohne gespeicherten Zugang:** je Auswahl ein kurzlebiger Zugriff, sofern die Dokumentation das hergibt. | M6-06 |

Offen aus der Spezifikation und im Plan als Aufgabe verankert: Kennzahlen für Karussells (M2-01, M2-05), überwachter Ordner über Dropbox (M6-01),
Pilot mit fremden Konten über Tester-Rollen (M7-04).

## Offizielle Dokumentation

Zuletzt bekannte Adressen. Sind Seiten umgezogen, über die Suche der jeweiligen Dokumentation finden und hier korrigieren.

| Thema | Adresse |
|---|---|
| Meta: Business Login for Instagram | <https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/business-login> |
| Meta: Unified Login (von Meta für neue Apps empfohlen, siehe `docs/api-notes/instagram-lesen.md`) | <https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login> |
| Meta: Content Publishing | <https://developers.facebook.com/documentation/instagram-platform/content-publishing> |
| Meta: Media Insights | <https://developers.facebook.com/documentation/instagram-platform/reference/instagram-media/insights> |
| Meta: App Review | <https://developers.facebook.com/documentation/instagram-platform/app-review> |
| Meta: Verzeichnis aller Seiten | <https://developers.facebook.com/documentation/instagram-platform/llms.txt> |
| Google: Drive-Scopes | <https://developers.google.com/workspace/drive/api/guides/api-specific-auth> |
| OpenRouter: Entwicklerseite | <https://openrouter.ai/docs> |
| Anthropic: Claude API | <https://platform.claude.com/docs/en/api/overview> |

Die Adressen hat der Planer ergänzt; die Spezifikation nennt nur die Seitentitel. Die API-Angaben in `SPEC.md` haben den Stand 27.11.2026.
