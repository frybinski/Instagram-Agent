# postloop

Web-App, die Instagram-Posts aus hochgeladenen Bildern plant, von einem Menschen freigeben lässt,
veröffentlicht und aus den Kennzahlen lernt. Zielgruppe: kleine Shops ohne IT-Kenntnisse.

- **Was gebaut wird:** `docs/SPEC.md` (fachliche Quelle der Wahrheit)
- **Wie gebaut wird:** `docs/plan/README.md` (Ablauf), `docs/plan/ARCHITEKTUR.md` (verbindliche Technikvorgaben),
  `docs/plan/LERNLOGIK.md` (Rechenvorschriften), `docs/plan/M0.md` … `M7.md` (Arbeitspakete)
- **Wo wir stehen:** `docs/plan/STATUS.md`

## So arbeitest du

Du setzt pro Sitzung **genau ein Arbeitspaket** um (z. B. `M1-03`). Der Ablauf steht in
`docs/plan/README.md`, Abschnitt „Ablauf eines Arbeitspakets“. Kurzfassung:

1. `docs/plan/STATUS.md` lesen: Ist das Paket offen, sind seine Voraussetzungen fertig?
2. Paketbeschreibung und die dort genannten Abschnitte lesen. Nicht mehr bauen, als das Paket verlangt.
3. Bauen, Tests schreiben, `make check` grün bekommen.
4. `STATUS.md` und die Meilenstein-Notiz aktualisieren, committen, pushen.

Fertig heißt: Jeder Punkt unter „Abnahme“ ist erfüllt und du hast ihn selbst ausgeführt und gesehen.
Was du nicht prüfen konntest, schreibst du ausdrücklich in die Übergabe.

## Befehle

Ab Paket M0-01 vorhanden:

```bash
make setup     # Abhängigkeiten, lokale Datenbank, CSS
make check     # Lint, Typen, Tests – das ist „grün“
make test      # nur Tests (pytest-Argumente über ARGS="...")
make dev       # Web, Worker, CSS-Watcher mit FAKE_MODE=1
make seed      # Demo-Daten
```

## Regeln, die immer gelten

Jede Regel hat einen Grund. Wenn eine Regel eine Aufgabe unmöglich macht, halte an und frage, statt sie zu umgehen.

1. **Kein Post ohne menschliche Freigabe.** Das ist das Versprechen des Produkts. Der Weg nach `scheduled`
   führt nur über eine gespeicherte Freigabe genau des Inhalts, der veröffentlicht wird.
2. **Nie doppelt posten.** Ein doppelter Post ist für einen Shop peinlich und nicht rückholbar.
   Vor jedem erneuten Versuch wird geprüft, ob der Post schon erschienen ist.
3. **Tests posten nie echt und brauchen kein Netz.** `FAKE_MODE=1` und `DRY_RUN=1` sind die Standardwerte.
   Tests laufen gegen Attrappen. Echte Aufrufe gibt es nur in Tests mit der Markierung `live`, die standardmäßig übersprungen werden.
4. **Mandanten sind getrennt.** Jede fachliche Tabelle trägt `workspace_id`, jede Abfrage filtert danach.
5. **Geheimnisse** liegen verschlüsselt in der Datenbank, erscheinen nie im Klartext in der Oberfläche,
   nie in Logs und nie im Repository. `.env.example` bleibt aktuell.
6. **Ein fehlender Messwert bleibt leer** (`None`/`NULL`) und wird nie zu 0. Sonst lernt das System aus erfundenen Daten.
7. **Harte Markenregeln prüft Code**, nicht ein Sprachmodell.
8. **Modellaufrufe laufen nur über das `ModelGateway`**, mit Kostenprüfung und Eintrag im `usage_log`.
   Schreiber und Judge kommen aus verschiedenen Modellfamilien. Höchstens eine Überarbeitungsrunde.
9. **Das Lernmodul ist reines Python:** kein Datenbankzugriff, kein Netz, keine Uhr, Zufall nur über einen übergebenen Generator.
10. **Oberfläche:** deutsch, Alltagssprache, alle Texte im Textkatalog, bei 375 px Breite bedienbar.
    Wörter wie Token, API, Scope oder Modell-ID kommen in sichtbaren Texten nicht vor.
11. **Zeit:** Speicherung in UTC, Anzeige in der Zeitzone des Arbeitsbereichs. Die aktuelle Zeit kommt vom `Clock`-Port, nie von `datetime.now()`.
12. **Schema:** jede Änderung als Alembic-Migration. Jeder Zustandswechsel eines Posts steht im `audit_log`.

## Konventionen

- Code, Bezeichner, Kommentare, Commit-Nachrichten: Englisch. Dokumente in `docs/` und Oberfläche: Deutsch.
- Neue Abhängigkeit oder Abweichung von `ARCHITEKTUR.md`: nur mit kurzer Entscheidungsnotiz in `docs/adr/`.
- API-Angaben nicht aus dem Gedächtnis: Vor jeder Anbindung die offizielle Dokumentation lesen und das
  Ergebnis in `docs/api-notes/` festhalten.
- Tests werden nicht abgeschwächt, übersprungen oder gelöscht, um grün zu werden. Scheitert ein Test,
  ist entweder der Code falsch oder die Vorgabe – im zweiten Fall anhalten und fragen.
- Bleib im Umfang des Pakets. Was dir außerhalb auffällt, kommt als Hinweis in die Übergabe, nicht in den Diff.

## Anhalten und nachfragen

Halte an, bevor du weiterbaust, wenn

- eine der vier Entscheidungen aus `docs/SPEC.md` Abschnitt 2 berührt ist (Betrieb, Instagram-Zugang, Bilderquelle, Modellzugang),
- der Stack gewechselt oder ein kostenpflichtiger Dienst nötig würde,
- die offizielle Dokumentation dem Plan widerspricht,
- eine Abnahme nur durch Abschwächen einer Regel oder eines Tests erreichbar wäre,
- ein Schritt ein echtes Konto, einen echten Schlüssel oder einen Menschen braucht (in den Paketen als „Mensch“ markiert).

„Jev“, Reels, weitere Plattformen, Gruppenmodell und Abrechnung sind spätere Ausbaustufen und werden nicht gebaut.
