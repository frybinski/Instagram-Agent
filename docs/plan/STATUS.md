# Stand der Arbeitspakete

Status: `offen` · `in Arbeit` · `fertig` · `blockiert` (mit Grund in der Notiz).
Jeder Agent ändert nur die Zeile seines Pakets. Neue Pakete (Folgepakete, Funde aus Prüfungen) werden im passenden Meilenstein angehängt.

## M0 · Gerüst

| Paket | Titel | Voraussetzung | Status | Notiz |
|---|---|---|---|---|
| M0-01 | Projektgerüst und Werkzeuge | – | fertig | |
| M0-02 | Datenbank-Grundlage | M0-01 | fertig | |
| M0-03 | Ports und Attrappen | M0-02 | fertig | |
| M0-04 | Anmeldung und Arbeitsbereiche | M0-03 | fertig | |
| M0-05 | Worker und Warteschlange | M0-02 | fertig | |
| M0-06 | Docker Compose und Demo-Daten | M0-03, M0-04, M0-05 | fertig | `docker compose up` vom Menschen zu prüfen (kein Daemon in der Sitzung) |
| M0-07 | Abschluss Meilenstein 0 | M0-01 bis M0-06 | fertig | |
| M0-08 | Speichern vor der Antwort | M0-07 | fertig | Fund F1 aus `docs/milestones/M0-pruefung.md` |
| M0-09 | Testwächter und CI | M0-07 | fertig | Funde F2, F3, F8, F10 aus `docs/milestones/M0-pruefung.md` |
| M0-10 | Anmeldung härten | M0-08 | fertig | Funde F4 bis F7; Client-Adresse hinter Caddy vom Menschen zu prüfen |
| M0-11 | Fehlerseiten und CSRF für alle Routen | M0-08 | fertig | Funde F9, F11 aus `docs/milestones/M0-pruefung.md` |
| M0-12 | Funde der Nachprüfung | M0-08 bis M0-11 | fertig | N-M1, N-M2, N2, N3 aus `docs/milestones/M0-pruefung.md` |
| – | Prüfung M0 | M0-07, M0-08 bis M0-12 | fertig | bestanden am 2026-11-27 nach unabhängiger Nachprüfung; `docker compose up` bleibt vom Menschen zu prüfen |

## M1 · Medienbibliothek

| Paket | Titel | Voraussetzung | Status | Notiz |
|---|---|---|---|---|
| M1-01 | Datenmodell Medien und echter Speicher | Prüfung M0 | fertig |  |
| M1-02 | Bildumwandlung | Prüfung M0 | fertig | parallel zu M1-01 möglich |
| M1-03 | Upload und Bibliotheksseite | M1-01, M1-02 | fertig | Löschprüfung gegen Posts folgt mit M3-01 |
| M1-04 | Tagging und Korrektur | M1-03, M0-05 | fertig | |
| M1-05 | Erster echter Modellzugang (Anthropic direkt) | M1-04 | fertig | Risikopaket; ADR 0003; **echter Test mit Schlüssel offen (Mensch)** |
| M1-06 | Abschluss Meilenstein 1 | M1-01 bis M1-05 | fertig | |
| M1-07 | Funde der Prüfung M1-05 | M1-05 | fertig | Befunde 1 bis 5, 8, 10, 11 aus `docs/milestones/M1-05-pruefung.md` |
| M1-08 | Funde der Prüfung M1 | M1-06 | fertig | schwerer Fund F1 und F2 bis F8, F10 bis F12, F15, F22 aus `docs/milestones/M1-pruefung.md` |
| M1-09 | Funde der Nachprüfung M1-08 | M1-08 | fertig | N1 bis N4, N6, N7, N11 aus `docs/milestones/M1-pruefung.md`; nicht mehr unabhängig nachgeprüft |
| – | Prüfung M1 | M1-06, M1-08, M1-09 | fertig | geprüft am 2026-11-27: ein schwerer Fund (F1), behoben und unabhängig nachgeprüft; kein schwerer Fund offen. Vom Menschen offen: echter Modellaufruf, `docker compose up` |

## M2 · Instagram lesen

| Paket | Titel | Voraussetzung | Status | Notiz |
|---|---|---|---|---|
| M2-01 | Dokumentation gegenlesen | Prüfung M1 | fertig | Notiz `docs/api-notes/instagram-lesen.md`. Widerspruch beim Anmeldeweg entschieden: Unified Login (ADR 0005) |
| M2-02 | Instagram-Verbindung | M2-01, M1-05 | fertig | Unified Login (ADR 0005); im Probe-Modus geprüft, **gegen Meta kein einziger Aufruf** (Mensch: Konfiguration in der Meta-App, öffentliche Adresse) |
| M2-03 | Import der Historie | M2-02, M1-04 | offen | |
| M2-04 | Score | Prüfung M1 (Modul), M2-03 (Service) | in Arbeit | reiner Teil fertig (`learning/config.py`, `learning/scoring.py`, Tests); Migration `post_score` und Service folgen nach M2-03 |
| M2-05 | Seite „Machbarkeit“ | M2-03, M2-04 | offen | |
| M2-06 | Abschluss und Haltepunkt | M2-01 bis M2-05, M2-07 | offen | |
| M2-07 | Betrieb ohne Attrappen für den Haltepunkt | M2-03 | offen | Fund aus M2-02: mit `FAKE_MODE=0` startet die App noch nicht (kein E-Mail-Versand, Speicher und echter Instagram-Client nicht verdrahtet); ohne das lässt sich kein echtes Konto verbinden |
| – | Prüfung M2 | M2-06 | offen | |
| – | **Haltepunkt: Entscheidung des Auftraggebers** | Prüfung M2 | offen | |

## M3 · Texte und Freigabe

| Paket | Titel | Voraussetzung | Status | Notiz |
|---|---|---|---|---|
| M3-01 | Zustandsmaschine | Haltepunkt | offen | Risikopaket |
| M3-02 | Markenprofil | Haltepunkt | offen | |
| M3-03 | Regelprüfung | Haltepunkt | offen | |
| M3-04 | Schreiber, Judge und Ablauf | M3-01, M3-02, M3-03, M1-05 | offen | |
| M3-05 | Freigabeseite | M3-04 | offen | Risikopaket |
| M3-06 | E-Mail-Benachrichtigung | M3-05 | offen | |
| M3-07 | Abschluss Meilenstein 3 | M3-01 bis M3-06 | offen | |
| – | Prüfung M3 | M3-07 | offen | |

## M4 · Veröffentlichen

| Paket | Titel | Voraussetzung | Status | Notiz |
|---|---|---|---|---|
| M4-01 | Dokumentation gegenlesen | Prüfung M3 | offen | |
| M4-02 | Bildauslieferung für Meta | M4-01, M1-02 | offen | |
| M4-03 | Instagram-Client: Veröffentlichen | M4-01, M2-02 | offen | |
| M4-04 | Veröffentlicher | M4-02, M4-03, M3-05 | offen | Risikopaket |
| M4-05 | Termine und Probelauf in der Oberfläche | M4-04 | offen | |
| M4-06 | Ende-zu-Ende-Test und Abschluss | M4-01 bis M4-05 | offen | |
| – | Prüfung M4 | M4-06 | offen | |

## M5 · Lernen

| Paket | Titel | Voraussetzung | Status | Notiz |
|---|---|---|---|---|
| M5-01 | Modell | Prüfung M4 | offen | Risikopaket |
| M5-02 | Planung und Simulation | M5-01 | offen | Risikopaket |
| M5-03 | Messung und Lernstand | Prüfung M4, M2-04 | offen | |
| M5-04 | Planung im Betrieb | M5-02, M5-03 | offen | |
| M5-05 | Wochenplan und „Was funktioniert“ | M5-04 | offen | |
| M5-06 | Abschluss Meilenstein 5 | M5-01 bis M5-05 | offen | |
| – | Prüfung M5 | M5-06 | offen | |

## M6 · Einrichtung für Nicht-ITler

| Paket | Titel | Voraussetzung | Status | Notiz |
|---|---|---|---|---|
| M6-01 | Recherche: überwachter Ordner | Prüfung M5 | offen | kein Code |
| M6-02a | Direkter Anbieter: Anthropic | Prüfung M5 | offen | Rolle `tagger` schon in M1-05 gebaut (ADR 0003); hier Schreiber und Judge |
| M6-02b | Direkter Anbieter: OpenAI | Prüfung M5 | offen | parallel möglich |
| M6-02c | Direkter Anbieter: Google | Prüfung M5 | offen | ohne OpenRouter vor M3-04 nötig (zweite Modellfamilie, ADR 0003) |
| M6-02d | Gateway-Anbieter: OpenRouter | Prüfung M5 | offen | aus M1-05 hierher verschoben (ADR 0003); braucht OpenRouter-Konto |
| M6-03 | Voreinstellungen der KI | M6-02a bis M6-02c | offen | |
| M6-04 | Zugangsschlüssel mit bebilderter Anleitung | M6-03 | offen | |
| M6-05 | Verbindungsseite | Prüfung M5 | offen | |
| M6-06 | Bilder aus Google Drive | Prüfung M5 | offen | braucht Google-Projekt |
| M6-07 | Markenprofil-Vorschlag und Einrichtungsassistent | M6-04, M6-05, M3-02 | offen | |
| M6-08 | App fürs Handy und Sprachprüfung | M6-07 | offen | |
| M6-09 | Abschluss und Nutzertest | M6-01 bis M6-08 | offen | |
| – | Prüfung M6 | M6-09 | offen | |

## M7 · Betriebsreife

| Paket | Titel | Voraussetzung | Status | Notiz |
|---|---|---|---|---|
| M7-01 | Backup und Wiederherstellung | Prüfung M6 | offen | |
| M7-02 | Kosten | Prüfung M6 | offen | |
| M7-03 | Export und Löschung | Prüfung M6 | offen | Risikopaket |
| M7-04 | Unterlagen für Metas App-Prüfung | Prüfung M4 | offen | darf vorgezogen werden |
| M7-05 | Härtung für den Betrieb | M7-01 bis M7-03 | offen | |
| M7-06 | Abschluss | M7-01 bis M7-05 | offen | |
| – | Prüfung M7 | M7-06 | offen | |
