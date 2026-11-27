# Architektur: verbindliche Technikvorgaben

Dieses Dokument legt fest, was sonst jeder Agent anders entscheiden würde. Es ergänzt `docs/SPEC.md`
Abschnitt 4 und 5. Abweichungen sind möglich, brauchen aber eine Entscheidungsnotiz in `docs/adr/`
und – wenn sie den Stack ändern – vorher eine Rückfrage.

Stellen mit **Annahme** hat der Planer ergänzt, weil die Spezifikation sie offen lässt. Sie sind in
[`README.md`](README.md#annahmen-und-offene-punkte) gesammelt und können vom Auftraggeber geändert werden.

## 1. Stack im Detail

| Bereich | Festlegung | Grund |
|---|---|---|
| Sprache, Pakete | Python 3.12, `uv`, `pyproject.toml`, `src/`-Layout, Paketname `postloop` | Ein Werkzeug für Umgebung und Lockfile. |
| Web | FastAPI, Jinja2-Templates, HTMX (als Datei im Repo, kein CDN), Tailwind über die Standalone-CLI | Kein Node-Projekt im Repo, keine Skripte von Dritten. |
| Arbeitsweise | **Synchron:** `def`-Routen, synchrone SQLAlchemy-Sessions, `httpx.Client` | Ein einziges Muster. Langsame Aufrufe (Modelle, Instagram) laufen im Worker, nicht in der Anfrage. |
| Datenbank | PostgreSQL 16, SQLAlchemy 2 (typisierte `Mapped[...]`-Modelle), Treiber `psycopg` 3, Alembic | Vorgabe der Spezifikation. |
| Warteschlange | Postgres-gestützt. Empfehlung: **Procrastinate** (Wiederholungen, periodische Aufgaben, Sperren). Paket M0-05 prüft den aktuellen Stand der Bibliothek und begründet die Wahl in `docs/adr/`. | Kein Redis. |
| Validierung, Konfiguration | pydantic 2, `pydantic-settings` | Auch für die JSON-Schemata der Modellausgaben. |
| Bilder | Pillow, `pillow-heif` | HEIC, EXIF-Drehung, JPEG. |
| Ablage | `boto3` gegen S3-kompatiblen Speicher | Lokal MinIO, in Tests `moto`. |
| Verschlüsselung | `cryptography`, `MultiFernet` | Schlüsselwechsel ohne Datenverlust. |
| Rechnen | `numpy` (nur im Lernmodul) | Lineare Algebra für das Modell. |
| Tests | `pytest`, `respx` (HTTP-Attrappen), `moto` (S3), Playwright für End-to-End und Handybreite | Chromium und Playwright sind in Cloud-Sitzungen vorinstalliert. |
| Qualität | `ruff` (Lint und Format), `mypy` | `make check` fasst alles zusammen. |

Versionen legt Paket M0-01 fest und schreibt sie ins Lockfile.

## 2. Verzeichnisse

```text
src/postloop/
  config.py            Einstellungen aus der Umgebung
  main.py              FastAPI-App (create_app)
  worker.py            Einstieg des Workers
  wiring.py            baut Adapter je nach FAKE_MODE / DRY_RUN
  db/                  Base, Session, Hilfen für Mandantentrennung
  models/              SQLAlchemy-Modelle, eine Datei je fachlichem Bereich
  domain/              reine Fachlogik ohne DB und Netz
    post_state.py        Zustandsmaschine
    rules/               Regelprüfung
    imaging.py           Bildumwandlung
    errors.py            UserFacingError (drei Teile)
  learning/            reines Lernmodul (siehe LERNLOGIK.md)
  ports/               Protokolle: instagram, media_source, model_gateway, storage, mailer, clock
  adapters/
    fake/                Attrappen für alle Ports
    instagram/           echter Instagram-Client
    models/              openrouter, anthropic, openai, google
    storage_s3.py, mailer_smtp.py, google_drive.py
  services/            Anwendungsfälle: media, import_, captions, approval, publishing, measurement, planning, insights, admin
  jobs/                Warteschlangen-Aufgaben: dünne Hüllen um services
  prompts/             versionierte Prompt-Dateien und JSON-Schemata
  web/
    routes/              eine Datei je Bereich
    templates/           Jinja2
    static/              htmx.min.js, gebautes CSS, Icons, Manifest
    texts/de.py          Textkatalog
  seed.py              Demo-Daten
migrations/            Alembic
tests/
  unit/                ohne Datenbank
  integration/         mit Datenbank und Attrappen
  e2e/                 Playwright
  live/                echte Dienste, standardmäßig übersprungen
docs/
  SPEC.md, plan/, adr/, api-notes/, milestones/
```

**Abhängigkeitsrichtung:** `web` und `jobs` → `services` → `domain`, `learning`, `ports`, `models`.
`adapters` implementieren `ports`. `domain` und `learning` importieren nichts aus `db`, `models`, `web`,
`adapters`, `services` und keine Netz- oder Datenbankbibliothek. Ein Test in `tests/unit/test_architecture.py`
prüft das über die Importe.

## 3. Betriebsarten

| Schalter | Wo | Standard | Wirkung |
|---|---|---|---|
| `FAKE_MODE` | Umgebung | `1` in Entwicklung und Tests | Alle Ports sind Attrappen. Die App läuft ohne Zugangsdaten mit Demo-Daten. |
| `DRY_RUN` | Umgebung | `1` in Entwicklung und Tests | Notbremse des Betreibers: Der echte Veröffentlichungsweg ist gesperrt, egal was im Arbeitsbereich steht. |
| Probelauf | Arbeitsbereich (`workspace.dry_run`) | an für neue Arbeitsbereiche | Der Nutzer probiert alles aus. Posts durchlaufen alle Zustände, es erscheint nichts. |

Echt veröffentlicht wird nur, wenn **alle** Bedingungen gelten: `FAKE_MODE=0`, `DRY_RUN=0`, Probelauf des
Arbeitsbereichs aus, `post.is_dry_run = false`, gültige Freigabe (Abschnitt 7). `post.is_dry_run` wird beim
Wechsel nach `scheduled` aus dem Arbeitsbereich kopiert und danach nicht mehr geändert. Ein Probelauf-Post
endet in `published` ohne `ig_media_id`, wird nicht gemessen und geht nicht ins Lernen ein.

Die Attrappen sind deterministisch (Ergebnis aus einem Hash der Eingabe) und teilen ihren Zustand über
Prozesse hinweg in einer Tabelle `fake_state`, damit Web und Worker dasselbe sehen. Für Tests lassen sich
Fehler einspielen (z. B. „Zeitüberschreitung nach dem Veröffentlichen“).

## 4. Datenbank

**Konventionen:** Primärschlüssel `id` als UUID. `created_at`, `updated_at` als `timestamptz` in UTC.
Tabellennamen in der Einzahl wie in der Spezifikation. Aufzählungen als Text mit `CHECK`-Bedingung
(leichter zu migrieren als Postgres-Enums). Geldbeträge als `numeric`.

**Mandantentrennung:** Jede fachliche Tabelle hat `workspace_id` (Fremdschlüssel, indexiert). Services
bekommen die `workspace_id` ausdrücklich übergeben und filtern jede Abfrage danach. Zwei Tests sichern das ab:
(a) jede Tabelle außer einer kurzen Ausnahmeliste hat die Spalte, (b) ein Test mit zwei Arbeitsbereichen ruft
jede Listen- und Detailroute auf und erwartet, dass nichts vom anderen Arbeitsbereich erscheint. Ausnahmen:
`user`, `login_token`, `session`, `model_preset`, `model_price`, `fake_state`, Tabellen der Warteschlange.

**Tabellen über die Spezifikation hinaus** (jeweils im genannten Paket angelegt):

| Tabelle | Zweck | Paket |
|---|---|---|
| `login_token` | Magic Link: Hash des Tokens, Ablauf, verbraucht am | M0-04 |
| `session` | Sitzung zum Cookie, Ablauf | M0-04 |
| `fake_state` | gemeinsamer Zustand der Attrappen | M0-03 |
| `media_series` | Bilder, die zusammen ein Karussell bilden können (**Annahme A1**) | M1-01 |
| `post_feature` | eingefrorene Merkmale eines Posts (Format, Motiv, Einstieg, Zeitfenster, Wochentagstyp), Herkunft, Schema-Version | M2-03 |
| `publish_attempt` | jeder Veröffentlichungsversuch: Nummer, Schritt, Container-IDs, Ergebnis, Fehler | M4-04 |
| `model_price` | Preise je Anbieter und Modell für den Kostenzähler | M1-05 |

**Ergänzte Spalten (Auswahl):**

- `workspace`: `dry_run`, `monthly_budget_usd`, `score_weights` (JSON), `import_weight`, `learn_carousels`, `setup_state` (JSON)
- `post`: `is_dry_run`, `scheduled_at`, `published_at`, `approved_by_user_id`, `approved_at`,
  `approved_caption_version_id`, `approved_content_hash`, `rule_override_by_user_id`, `planned_hook`,
  `user_note`, `pipeline_error` (JSON), `measurement_basis` (`day7` | `lifetime`)
- `metric_snapshot`: `kind` (`day1` | `day3` | `day7` | `lifetime`), `age_days`, alle Kennzahlen **nullable**
- `asset_tag`: eindeutig über (`asset_id`, `feature`, `schema_version`, `origin`). Wirksam ist die Zeile mit
  `origin = 'human'`, sonst die mit `origin = 'model'`. Erneutes Tagging schreibt nur die Modell-Zeile.

## 5. Ports

Die Protokolle liegen in `postloop/ports/`. Signaturen sind Richtwerte; das einführende Paket legt sie
endgültig fest und liefert eine **Vertrags-Testreihe**, die jede Implementierung (Attrappe und echt) besteht.

```python
class Clock(Protocol):
    def now(self) -> datetime: ...                      # immer UTC, zeitzonenbewusst

class Storage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...
    def get(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...
    def signed_url(self, key: str, expires_in: timedelta) -> str: ...

class Mailer(Protocol):
    def send(self, to: str, subject: str, text: str, html: str | None = None) -> None: ...

class MediaSource(Protocol):                            # Upload, Google Drive, später weitere
    def fetch(self, ref: SourceRef) -> SourceFile: ...  # Bytes, Dateiname, Herkunft

class InstagramClient(Protocol):
    def login_url(self, state: str, redirect_uri: str) -> str: ...   # Anmeldeseite von Meta
    def exchange_code(self, code: str, redirect_uri: str) -> TokenBundle: ...
    def refresh_token(self, token: str) -> TokenBundle: ...          # prüft Token und Konto (ADR 0005)
    def get_account(self, token: str) -> Account: ...
    def list_media(self, token: str, after: str | None) -> MediaPage: ...
    def get_insights(self, token: str, media_id: str) -> InsightValues: ...   # fehlende Werte = None
    def create_container(self, token: str, req: ContainerRequest) -> str: ...
    def get_container_status(self, token: str, container_id: str) -> ContainerStatus: ...
    def publish_container(self, token: str, container_id: str) -> str: ...
    def find_recent_media(self, token: str, since: datetime) -> list[MediaSummary]: ...

class ModelGateway(Protocol):
    def tag_image(self, ws: WorkspaceId, req: TagRequest) -> TagResult: ...
    def write_caption(self, ws: WorkspaceId, req: WriteRequest) -> CaptionDraft: ...
    def judge_caption(self, ws: WorkspaceId, req: JudgeRequest) -> JudgeVerdict: ...
    def list_models(self, ws: WorkspaceId, provider: Provider) -> list[ModelInfo]: ...
    def check_key(self, provider: Provider, secret: str) -> KeyCheck: ...
```

Seit ADR 0005 (Unified Login) erhalten alle Aufrufe ab `list_media` zusätzlich die Konto-ID (`account_id`);
die Umstellung der Signaturen erfolgt mit M2-03.

`wiring.py` ist die einzige Stelle, die entscheidet, welche Implementierung gebaut wird. Der echte
Instagram-Client verweigert den Bau, wenn `FAKE_MODE=1` ist; die Veröffentlichungsmethoden verweigern
den Aufruf, wenn `DRY_RUN=1` ist.

## 6. Zustände eines Posts

Bezeichner wie in der Spezifikation: `proposed`, `drafted`, `judged`, `awaiting_approval`, `approved`,
`scheduled`, `publishing`, `published`, `measured`, `rejected`, `expired`, `failed`.

| Von | Nach | Wer | Bedingung |
|---|---|---|---|
| – | `proposed` | Planung oder Mensch | Bild(er), Format, Termin gesetzt |
| `proposed` | `drafted` | System | erste `caption_version` liegt vor |
| `drafted` | `judged` | System | `rule_check` und `judge_review` gespeichert |
| `judged` | `awaiting_approval` | System | nach höchstens einer Überarbeitungsrunde |
| `awaiting_approval` | `approved` | Mensch (Inhaber, Freigeber) | Freigabe bindet den Inhalt (Abschnitt 7) |
| `awaiting_approval` | `rejected` | Mensch | – |
| `awaiting_approval` | `expired` | System | Termin verstrichen |
| `approved` | `scheduled` | System | Freigabefelder gesetzt, Termin in der Zukunft |
| `scheduled` | `publishing` | System | Termin erreicht, Zeile gesperrt |
| `publishing` | `published` | System | `ig_media_id` gesetzt oder Probelauf |
| `publishing` | `failed` | System | drei Versuche erfolglos oder nicht wiederholbarer Fehler |
| `failed` | `scheduled` | Mensch | nur nach Prüfung, dass der Post nicht erschienen ist |
| `published` | `measured` | System | Messung am Tag 7 abgeschlossen (Werte dürfen leer sein) |
| `approved`, `scheduled` | `awaiting_approval` | Mensch | **Annahme A2:** Freigabe zurückziehen oder Inhalt ändern; Freigabefelder werden geleert |
| `proposed`, `drafted`, `judged` | `rejected` | Mensch | **Annahme A2:** Vorschlag verwerfen, bevor er zur Freigabe kommt |
| `proposed`, `drafted`, `judged`, `approved` | `expired` | System | **Annahme A2:** Termin verstrichen. Bei `approved` greift das, wenn der Wechsel nach `scheduled` am Termin scheitert (Freigabe nach dem Termin); Freigabefelder werden geleert |

Die Überarbeitungsrunde ist kein eigener Zustand: Im Zustand `judged` entsteht eine zweite `caption_version`
(Autor `revision`) mit zweitem `rule_check` und `judge_review`, dann folgt `awaiting_approval`.
Eine Änderung durch den Nutzer in `awaiting_approval` erzeugt eine `caption_version` (Autor `human`) und
einen neuen `rule_check`, ohne den Zustand zu wechseln. Importierte Posts werden direkt in `published`
oder `measured` angelegt (Aktion `imported` im `audit_log`).

`domain/post_state.py` enthält die Tabelle der erlaubten Wechsel als Daten und eine reine Funktion, die
einen Wechsel prüft. Ein Service führt den Wechsel aus und schreibt in derselben Transaktion ins `audit_log`.
Kein anderer Code setzt `post.state`.

## 7. Freigabe bindet den Inhalt

Freigegeben wird nicht „der Post“, sondern ein bestimmter Inhalt. Bei der Freigabe speichert die App
`approved_by_user_id`, `approved_at`, `approved_caption_version_id` und `approved_content_hash`
(SHA-256 über Text, Hashtags, Alt-Text und die SHA-256-Werte der Bilder in ihrer Reihenfolge; ab M4-02 die
Werte der Bildfassungen, die tatsächlich veröffentlicht werden).

- Eine Datenbankbedingung stellt sicher: Ein nicht importierter Post in `approved`, `scheduled`, `publishing`,
  `published`, `measured` oder `failed` hat alle Freigabefelder gesetzt.
- Der Veröffentlicher berechnet den Hash unmittelbar vor dem Posten neu. Weicht er ab, wird nicht gepostet;
  der Post geht zurück nach `awaiting_approval`.
- Verletzt die aktuelle Textversion eine harte Regel, ist „Freigeben“ gesperrt. **Annahme A3:** Der Inhaber
  kann die Sperre für diesen einen Post bewusst aufheben („Trotzdem freigeben“); das steht im `audit_log`.

## 8. Veröffentlichung ohne Doppelpost

Instagram kennt keinen Idempotenzschlüssel. Die App schützt sich selbst:

1. **Beanspruchen:** Ein periodischer Lauf wählt fällige Posts mit `SELECT … FOR UPDATE SKIP LOCKED`, setzt
   `publishing` und schreibt einen `publish_attempt` – und **committet, bevor** der erste Aufruf an Instagram geht.
2. **Schritte protokollieren:** Jede Container-ID und jeder Schritt (`container_created`, `container_ready`,
   `publish_called`, `published`) wird sofort gespeichert.
3. **Abgleich vor jedem neuen Versuch:** Ist `ig_media_id` gesetzt, ist der Post fertig. War `publish_called`
   erreicht und das Ergebnis unbekannt, fragt die App den Container-Status ab und sucht in den jüngsten Medien
   des Kontos (seit Beginn des ersten Versuchs) nach einem Post mit gleichem Text. Verglichen wird nach
   Normalisierung (Leerraum, Zeilenenden, Unicode NFC); Instagram darf Text leicht verändern, deshalb zählt auch
   ein Treffer mit gleichem Anfang (erste 80 Zeichen) und Zeitpunkt nach Versuchsbeginn. Findet sie ihn, übernimmt
   sie dessen ID und wechselt nach `published`. **Nur wenn `publish_called` nie erreicht wurde, startet ohne
   Treffer ein neuer Versuch.** War `publish_called` erreicht und es gibt keinen Treffer, wartet die App bis
   10 Minuten nach `publish_called` (die Medienliste kann hinterherhinken) und prüft erneut; danach geht der Post
   nach `failed` mit der Bitte, im Instagram-Konto nachzusehen. Nie blind wiederholen.
4. **Grenzen:** höchstens drei Versuche, dann `failed` und E-Mail. Ein hängender Post (`publishing` länger als
   10 Minuten ohne Fortschritt) wird nie blind wiederholt, sondern über den Abgleich aus Schritt 3 behandelt.
5. **Verpasster Termin:** Ist ein Post mehr als 6 Stunden überfällig (z. B. Worker stand still), wird er nicht
   mehr automatisch gepostet, sondern geht nach `failed` mit der Bitte, einen neuen Termin zu wählen.

**Bild-URL für Meta:** Die App liefert Bilder selbst aus: `GET /public/media/{token}.jpg`. Das Token ist
signiert, gilt 30 Minuten und nur für Bilder eines Posts in `publishing`. Der Speicher muss dafür nicht
öffentlich erreichbar sein. Voraussetzung ist eine öffentlich erreichbare `PUBLIC_BASE_URL`.

## 9. Hintergrundarbeit

**Grundsatz:** Die Wahrheit steht in den Tabellen, nicht in der Warteschlange. Aufgaben sind idempotent.
Periodische Läufe finden fällige Arbeit selbst und holen Verpasstes nach.

| Lauf | Takt | Aufgabe | Paket |
|---|---|---|---|
| `tag_pending_assets` | bei Upload, Nachlauf alle 5 min | Bilder taggen | M1-04 |
| `refresh_instagram_tokens` | täglich | Token und Konto prüfen, bei Fehler Status und E-Mail (ADR 0005) | M2-02 |
| `import_instagram` | bei Verbindung, dann täglich | Historie und neue Posts holen | M2-03 |
| `run_caption_pipeline` | bei neuem Vorschlag, Nachlauf alle 5 min | Schreiber, Regelprüfung, Judge | M3-04 |
| `notify_pending_approvals` | alle 15 min | gesammelte E-Mail über neue Entwürfe | M3-06 |
| `expire_posts` | alle 15 min | verstrichene Termine (auch `approved`) nach `expired` | M4-05 |
| `publish_due_posts` | jede Minute | fällige Posts veröffentlichen | M4-04 |
| `collect_metrics` | stündlich | Kennzahlen nach 1, 3, 7 Tagen | M5-03 |
| `refit_learning` | nach neuer Messung, täglich | Scores und Lernstand neu berechnen | M5-03 |
| `plan_next_week` | wöchentlich, zusätzlich auf Knopfdruck | Wochenplan vorschlagen | M5-04 |

## 10. Modelle

- **Ein Weg:** Nur `ModelGateway` ruft Modelle auf. Vor jedem Aufruf prüft es die Monatsgrenze, nach jedem
  Aufruf schreibt es `usage_log` (Rolle, Anbieter, Modell, Token-Zahlen, Kosten in USD).
- **Adapter:** Anthropic direkt zuerst (M1-05, ADR 0003), OpenAI, Google und OpenRouter später (M6-02).
  Direkte Adapter nutzen das offizielle SDK des Anbieters. Vor dem Anthropic-Adapter die Skill `claude-api` laden.
- **Voreinstellungen:** `model_preset` enthält je Rolle eine geordnete Liste von Kandidaten
  `{provider, model, family}`. Aufgelöst wird der erste Kandidat, für den ein gültiger Schlüssel hinterlegt
  ist, dessen Modell in der zur Laufzeit geholten Modellliste des Anbieters steht und dessen Preis bekannt ist.
  Eine Voreinstellung ist nur möglich, wenn alle drei Rollen auflösbar sind **und** `writer.family ≠ judge.family`.
  Sonst nennt die App den fehlenden Schlüssel.
- **Strukturierte Ausgaben:** Tagger und Judge (und der Schreiber) liefern JSON nach Schema. Der Adapter nutzt
  den strukturierten Ausgabemodus des Anbieters, prüft mit pydantic, wiederholt bei ungültiger Antwort einmal.
- **Prompts** liegen als versionierte Dateien in `postloop/prompts/` (`writer_v1.md`, …). Die Version steht
  im `usage_log` und an `caption_version` bzw. `judge_review`.
- **Kosten:** OpenRouter liefert Kosten bzw. Preise selbst. Für direkte Schlüssel kommen Preise aus
  `model_price`. **Annahme A4:** Anzeige und Grenze in US-Dollar, Standardgrenze 10 USD je Monat.

## 11. Oberfläche

- **Textkatalog:** Alle sichtbaren Texte (Seiten, E-Mails, Fehlermeldungen, Begründungen) stehen in
  `web/texts/de.py` und werden über einen Schlüssel geholt. Templates enthalten keinen deutschen Fließtext.
  Ein Test durchsucht den Katalog nach verbotenen Wörtern (Token, API, Scope, Modell-ID, Prompt, JSON, OAuth,
  Webhook, Container, Endpoint); Einträge unter `details.*` und `advanced.*` sind ausgenommen.
- **Fehler in drei Teilen:** `UserFacingError(what, tried, todo, details)`. `what`, `tried`, `todo` sind
  Katalogschlüssel. Ein einheitliches Template zeigt die drei Teile, `details` (Fehlercode, technische
  Meldung) nur aufklappbar. Unerwartete Fehler bekommen eine allgemeine dreiteilige Meldung.
- **Mobil zuerst:** Layout für 375 px, größere Breiten über Tailwind-Breakpoints. Ein Playwright-Test ruft
  jede Seite bei 375 × 667 auf und prüft: kein waagerechtes Scrollen, Hauptknöpfe sichtbar und mindestens 44 px hoch.
- **HTMX:** Teilbereiche als eigene Templates (`_partial.html`), Formulare funktionieren auch ohne JavaScript.
  Eigenes JavaScript nur, wo es nicht anders geht (Datei-Vorschau, Google-Auswahl).
- **Standard vor Auswahl:** Zusätzliche Optionen liegen in einem zugeklappten Bereich „Erweitert“.
- **Rollen:** Inhaber darf alles. Freigeber sieht Plan und Bibliothek und darf freigeben, ändern, verwerfen;
  Verbindungen, Marke, Einstellungen, Kosten, Export und Löschung sind dem Inhaber vorbehalten.

## 12. Sicherheit

- **Anmeldung:** Magic-Link-Token zufällig (32 Byte), nur als Hash gespeichert, 15 Minuten gültig, einmal
  verwendbar. Sitzungs-Cookie `HttpOnly`, `Secure`, `SameSite=Lax`, serverseitige Sitzung, 30 Tage gleitend.
- **Formulare:** CSRF-Schutz für alle schreibenden Anfragen (auch HTMX).
- **Begrenzung:** Anmeldeversuche je E-Mail und je Adresse begrenzen (Zähler in der Datenbank).
- **Geheimnisse:** `connection.secret_encrypted` mit `MultiFernet`; Schlüssel aus `MASTER_KEY`. Anzeige nur
  als „endet auf …1234“. Ein Log-Filter schwärzt bekannte Geheimnisfelder; ein Test prüft, dass ein
  eingegebener Schlüssel in keiner Log-Zeile auftaucht.
- **Dateien:** Zugriff nur über signierte Links mit kurzer Laufzeit. Uploads: Typ über den Dateiinhalt prüfen,
  Größe begrenzen (25 MB je Bild).
- **Betreiberseiten** (`/operator/…`) nur für Adressen aus `OPERATOR_EMAILS`.

## 13. Umgebungsvariablen

Namen sind festgelegt, damit alle Pakete dieselben verwenden. `.env.example` führt jede mit Beispielwert und Kommentar.

`APP_ENV`, `FAKE_MODE`, `DRY_RUN`, `DATABASE_URL`, `PUBLIC_BASE_URL`, `SECRET_KEY`, `MASTER_KEY`,
`S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `S3_REGION`,
`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`,
`META_APP_ID`, `META_APP_SECRET`, `META_CONFIG_ID`, `GOOGLE_CLIENT_ID`, `GOOGLE_API_KEY`, `OPERATOR_EMAILS`, `LOG_LEVEL`.

## 14. Tests

- **`make check` ist die Definition von grün:** `ruff check`, `ruff format --check`, `mypy`, `pytest`.
- **Kein Netz:** Die Testkonfiguration sperrt ausgehende Verbindungen. HTTP-Adapter werden mit `respx` gegen
  Antworten geprüft, die aus der offiziellen Dokumentation abgeleitet und in `tests/fixtures/` abgelegt sind.
- **Datenbank:** Integrationstests laufen gegen echtes PostgreSQL (`TEST_DATABASE_URL`), jede Testfunktion in
  einer zurückgerollten Transaktion. In Cloud-Sitzungen läuft kein Docker; dort gibt es einen lokalen
  PostgreSQL-16-Cluster (`pg_ctlcluster 16 main start`). `make setup` deckt beide Fälle ab.
- **Zeit:** Tests verwenden eine einstellbare `FakeClock`.
- **Pflichttests laut Spezifikation:** Unit-Tests für Lernmodul, Regelprüfung und Zustandswechsel; ein
  End-to-End-Test vom Upload bis zum Post im Probelauf (Paket M4-06).
- **Live-Tests** (`@pytest.mark.live`) brauchen echte Zugangsdaten, laufen nie automatisch und posten nie.

## 15. Regeln und ihr Nachweis

Jede feste Regel hat einen Test, der sie beweist. Das einführende Paket schreibt ihn; spätere Pakete halten ihn grün.

| Nr. | Regel | Nachweis | Paket |
|---|---|---|---|
| R1 | Kein Post ohne menschliche Freigabe des exakten Inhalts | Zustandstests, Datenbankbedingung, Hash-Prüfung im Veröffentlicher | M3-01, M3-05, M4-04 |
| R2 | Nie doppelt posten | Tests mit eingespielter Zeitüberschreitung und Absturz | M4-04 |
| R3 | Tests ohne Netz und ohne echtes Posten | Netzsperre, Wächter gegen den echten Client | M0-01, M0-03 |
| R4 | Mandantentrennung | Spaltentest, Zwei-Arbeitsbereiche-Test | M0-02, fortlaufend |
| R5 | Geheimnisse verschlüsselt, nie sichtbar, nie im Log | Verschlüsselungs- und Log-Test | M1-05 |
| R6 | Fehlender Messwert bleibt leer | Tests in Import, Messung, Score | M2-04, M5-03 |
| R7 | Harte Regeln prüft Code | Unit-Tests der Regelprüfung | M3-03 |
| R8 | Judge aus anderer Modellfamilie, höchstens eine Überarbeitung | Tests der Auflösung und der Pipeline | M3-04 |
| R9 | Korrektur eines Tags durch den Menschen geht vor | Test „erneutes Tagging“ | M1-04 |
| R10 | Lernmodul ist rein und deterministisch | Importtest, Tests mit festem Zufallsstartwert | M2-04, M5-01 |
| R11 | Oberfläche deutsch, Alltagssprache, 375 px | Katalogtest, Playwright-Test | M0-01, fortlaufend |
| R12 | UTC, Zeit nur über `Clock` | Lint-Regel gegen `datetime.now`/`utcnow` | M0-01 |
| R13 | Jeder Zustandswechsel im `audit_log` | Zustandstests | M3-01 |
| R14 | Kein Bild zweimal in 60 Tagen, nicht dreimal dieselbe Motivkategorie, Obergrenze je Woche | Tests der Planung | M5-04 |
| R15 | Modellaufrufe nur über das Gateway mit Kostenprüfung | Gateway-Tests, Importtest | M1-05 |
