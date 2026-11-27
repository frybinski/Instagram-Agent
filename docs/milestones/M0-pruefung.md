# Prüfung Meilenstein 0 (2026-11-27)

Geprüft nach `docs/plan/README.md`, Abschnitt „Prüfung“, in einer frischen Sitzung, die den Code nicht geschrieben hat.
Stand: Commit `fd6f5e9` (Zweig `claude/magical-euler-i739iw`). Am Code wurde nichts geändert.

## Ergebnis

**Nicht bestanden: drei schwere Funde sind offen.** M1 beginnt erst, wenn M0-08, M0-09 und M0-10 fertig sind
und eine kurze Nachprüfung dieser drei Pakete ohne schweren Fund bleibt.

Der Meilenstein ist insgesamt in gutem Zustand: Alle Abnahmepunkte, die sich ohne Docker ausführen lassen, sind erfüllt,
und die Übergaben stimmen bis auf zwei Stellen mit dem Code überein (Sitzungs-Cookie, siehe F5; Stand der CI, siehe F2).
Die schweren Funde sind klein in der Behebung, treffen aber die Grundlage, auf der alle späteren Pakete aufbauen.

| Nr. | Fund | Schwere | Paket |
|---|---|---|---|
| F1 | Änderungen werden erst nach der Antwort gespeichert | schwer | M0-08 |
| F2 | CI ist seit M0-07 rot (kein Browser für Playwright) | schwer | M0-09 |
| F3 | Netzsperre lässt Anfragen über einen lokalen Proxy durch (R3) | schwer | M0-09 |
| F4 | Im Probe-Modus kann sich nach wenigen Anmeldungen niemand mehr anmelden | schwer | M0-10 |
| F5 | Sitzungs-Cookie ohne `Secure`, läuft trotz Nutzung nach 30 Tagen ab | mittel | M0-10 |
| F6 | Einladung ohne Adressprüfung und ohne Begrenzung | mittel | M0-10 |
| F7 | Anmelde-Link steht im Klartext im Zugriffsprotokoll (Regel 5) | mittel | M0-10 |
| F8 | Tests benutzen über `get_engine()` die Entwicklungsdatenbank und lesen `.env` | mittel | M0-09 |
| F9 | Unbekannte Adresse oder unvollständiges Formular zeigt englisches JSON (R11) | mittel | M0-11 |
| F10 | Katalogtest prüft keine Schlüssel aus dem Python-Code | niedrig | M0-09 |
| F11 | CSRF-Schutz hängt an jedem Router einzeln, kein Test über alle Routen | niedrig | M0-11 |

## 1. `make setup && make check` in sauberem Stand

Erfüllt. Frischer Checkout ohne `.venv`, ohne `.bin`, ohne Datenbankrolle. `make setup` legte die Umgebung, die Rolle und
beide Datenbanken an und lud Tailwind; `make check`: ruff, Format, mypy strict, **40 Tests grün**. Dreimal wiederholt, zusätzlich
die Worker-Tests 15-mal einzeln und einmal mit den E2E-Tests zuerst: jedes Mal grün, kein wackelnder Test.

Auf GitHub ist derselbe Stand **rot**, siehe F2.

## 2. Abnahmepunkte, erneut ausgeführt

| Paket | Punkt | Ergebnis | Was ich ausgeführt und gesehen habe |
|---|---|---|---|
| M0-01 | `make setup && make check` ohne Handarbeit | erfüllt | siehe Abschnitt 1 |
| M0-01 | `make dev` zeigt die Startseite, 375 px ohne Scrollen | erfüllt | `make dev` gestartet, `/healthz` nach 6 s grün; im Browser bei 375 × 667: `scrollWidth 375 = innerWidth 375`, Knopf 48 px hoch |
| M0-01 | „API“ im Katalog lässt den Test scheitern | erfüllt | eingefügt → `home.empty: forbidden word 'api'`, danach zurückgesetzt |
| M0-01 | Test gegen echte Adresse scheitert an der Netzsperre | erfüllt, mit Lücke | `test_real_address_is_blocked` grün; über den lokalen Proxy kommt eine Anfrage trotzdem hinaus (F3) |
| M0-02 | `make check` mit Spaltentest, Migration hoch/runter, kein Diff | erfüllt | alle drei in `tests/integration/test_db.py`, grün |
| M0-02 | `/healthz` meldet Fehler ohne Datenbank | erfüllt | App mit `DATABASE_URL` auf einen toten Port gestartet: `503 {"status":"error","details":"OperationalError"}` |
| M0-03 | jede Attrappe besteht ihre Vertrags-Testreihe | erfüllt | 14 Vertragstests grün |
| M0-03 | zwei Prozesse sehen denselben Zustand | erfüllt | über den Test hinaus mit zwei echten Prozessen: Der Web-Prozess verschickte die Mail, ein getrennter Python-Prozess las sie aus `fake_state` |
| M0-03 | `/dev/outbox` mit `FAKE_MODE=0` nicht erreichbar | erfüllt | App mit `FAKE_MODE=0` gestartet: `404` |
| M0-04 | Anmeldung über `make dev` bis zur Übersicht, 375 px | erfüllt | im Browser: Adresse → Link aus `/dev/outbox` → „Anmelden“ → Shop benennen → Übersicht; jede Seite ohne waagerechtes Scrollen, Knöpfe 48 bis 56 px |
| M0-04 | Freigeber auf Inhaber-Seite: verständliche Meldung | erfüllt | als `demo-freigeber@example.com` auf `/team`: 403 mit „Das darf nur der Inhaber.“ in drei Teilen; die Seite hat aber keine Navigation und keinen Weg zurück (F9) |
| M0-05 | Beispielaufgabe läuft, wird bei Fehler wiederholt | erfüllt | aus einem getrennten Prozess eingereiht (`fail_first=1`); der Worker aus `make dev` führte sie aus: `status succeeded, attempts 2` |
| M0-05 | Herzschlag periodisch; `/healthz` rot, wenn der Worker steht | erfüllt | Herzschlag 14:50:49 und 14:52:00 beobachtet. Worker beendet und **in Echtzeit gewartet**: `503 {"details":"worker"}` 5 min 4 s nach dem letzten Herzschlag. Das war in der Übergabe noch offen. |
| M0-05 | Entscheidungsnotiz liegt vor | erfüllt | `docs/adr/0002-warteschlange-procrastinate.md` |
| M0-06 | `docker compose config` gültig | erfüllt | ausgeführt, auch mit Profil `dev` |
| M0-06 | `docker compose up` startet alles gesund, Demo-Anmeldung | **nicht prüfbar** | auch in dieser Sitzung kein Docker-Daemon. Bleibt Aufgabe für den Menschen. |
| M0-07 | `make check` grün einschließlich Playwright | erfüllt lokal, **nicht erfüllt in der CI** | F2 |
| M0-07 | `docs/milestones/M0.md` nennt Gebautes, Abweichungen, Menschenaufgaben | erfüllt, zwei Angaben falsch | „Cookie `Secure` nur bei https“ gilt nur für das CSRF-Cookie (F5); der rote CI-Lauf fehlt |

**Abnahme des Meilensteins:** „Alle Tests sind grün“ gilt lokal, nicht in der CI. „`docker compose up` startet die App mit
Demo-Daten“ ist weiterhin ungeprüft.

## 3. Regeln aus `ARCHITEKTUR.md` Abschnitt 15

| Regel | Test vorhanden? | Prüft er die Regel? |
|---|---|---|
| R3 Netzsperre | `tests/conftest.py`, `test_network_block.py` | Nur zum Teil. Die Sperre erlaubt jede Verbindung nach 127.0.0.1; dort hört in den Cloud-Sitzungen der ausgehende Proxy (F3). |
| R3 Wächter gegen den echten Client | nein | Es gibt noch keinen echten Client; `test_real_adapters_not_built_yet` prüft nur den Platzhalter. Die Tests erzwingen `FAKE_MODE=1`/`DRY_RUN=1` nicht selbst (F8). Der Wächter muss mit M1-05 und M2-02 kommen. |
| R4 Spaltentest | `test_every_table_has_workspace_id` | Ja, liest das echte Schema. Zusätzliche Ausnahmen `alembic_version`, `worker_heartbeat` sind begründbar. Fremdschlüssel und Index prüft er nicht. |
| R4 Zwei-Arbeitsbereiche-Test | `test_workspaces_are_isolated` | Für lesende Seiten ja. Schreibende Routen fehlen: Dass Inhaber A kein Mitglied von B entfernen kann, habe ich von Hand geprüft (klappt, die Mitgliedschaft bleibt), ein Test dafür fehlt (M0-11). |
| R10 Importtest | `test_architecture.py` | Zum Teil. Relative Importe (`from ..db import …`) und `urllib`, `time`, `random` erkennt er nicht. Betrifft erst M2-04/M5-01, dort nachziehen. |
| R11 Katalogtest | `test_texts.py` | Verbotene Wörter: ja, aber Zusammensetzungen wie „Zugriffstoken“ rutschen durch. Fehlende Schlüssel: nur in Templates mit doppelten Anführungszeichen (F10). |
| R11 375 px | `tests/e2e/mobile.py` | Ja, echter Browser, misst Breite und Höhe der Knöpfe. Eine Seite ganz ohne Knopf besteht ebenfalls. |
| R12 Zeit nur über `Clock` | ruff `TID251` und `DTZ` | Ja für `datetime.now/utcnow/today` (Probe: alle gemeldet). `time.time()` ist nicht gesperrt. |

## 4. Tests auf Abschwächung

Keine übersprungenen Tests, kein `xfail`; `-m 'not live'` ist der einzige Filter. Keine Zusicherung ohne Aussage gefunden.
Die Attrappen ersetzen nirgends das Geprüfte selbst. Auffällig, aber kein Mangel:

- `tests/unit/test_healthz.py` prüft die Anmeldeseite, nicht `/healthz` (die echten Tests stehen in `test_db.py` und `test_worker.py`).
- `test_two_processes_share_state` nimmt zwei Verbindungspools statt zweier Prozesse; mit echten Prozessen bestätigt (Abschnitt 2).
- Die Begrenzung je Adresse (20 je Stunde) hat keinen Test, nur die je E-Mail.

## 5. Codedurchsicht: Funde

### F1 · Änderungen werden erst nach der Antwort gespeichert (schwer)

`src/postloop/web/deps.py:31`. `get_db` speichert im Abbau einer `yield`-Abhängigkeit. FastAPI 0.165 führt diesen Abbau
standardmäßig **nach** dem Senden der Antwort aus. Nachgestellt mit einem um 0,7 s verzögerten Commit an einem echten Server:
`POST /login/verify` antwortete nach 0,03 s mit 303, das sofort folgende `GET /` landete auf `/login`, weil die Sitzung
noch nicht gespeichert war; eine Sekunde später ging es. Schlägt das Speichern fehl, hat der Nutzer die Erfolgsmeldung
schon gesehen. Für R1 („gespeicherte Freigabe“) ist das die falsche Grundlage.
Behebung: `Depends(get_db, scope="function")` (in 0.165 vorhanden) oder ausdrücklich vor der Antwort speichern.

### F2 · CI ist seit M0-07 rot (schwer)

`.github/workflows/check.yml:16`. Der Workflow installiert keinen Browser. Lauf 46017619568 auf `fd6f5e9`:
`BrowserType.launch: Executable doesn't exist …`, `39 passed, 1 error`. Die Läufe 1 bis 6 waren grün.
Behebung: Schritt `uv run playwright install --with-deps chromium` vor `make check`.

### F3 · Netzsperre lässt Anfragen über einen lokalen Proxy durch (schwer)

`tests/conftest.py:22`. Erlaubt ist alles nach 127.0.0.1. In den Cloud-Sitzungen steht `HTTPS_PROXY=http://127.0.0.1:…`,
und HTTP-Bibliotheken benutzen ihn von selbst. Probe im Test mit aktiver Sperre: `httpx.get("https://github.com/robots.txt")`
bekam eine HTTP-Antwort (403 von der Gegenseite) statt `network blocked in tests`. Heute folgenlos, weil kein echter
Adapter existiert; ab M1-05 kann ein falsch verdrahteter Test einen echten Dienst erreichen.
Behebung: in der Fixture die Proxy-Variablen entfernen oder Loopback nur für den Datenbank-Port erlauben; dazu ein Test,
der genau diesen Weg versucht.

### F4 · Im Probe-Modus sperrt die Anmeldebegrenzung dauerhaft aus (schwer)

`src/postloop/web/routes/auth.py:85`. Die Zähler fragen nach `login_token`-Zeilen der letzten 15 Minuten bzw. der letzten
Stunde, gerechnet mit `clock.now()`. Die `FakeClock` steht in der laufenden App still, also verfällt nie ein Zähler.
Nachgestellt: Die sechste Anmeldung für dieselbe Adresse verschickt keine Mail mehr; nach insgesamt 20 Mails bekommt
auch eine neue Adresse keine. Die Seite sagt weiter „Schau in dein Postfach“. Der Zustand liegt in der Datenbank und
überlebt Neustarts. Das trifft `make dev` und `docker compose up`, also jede Abnahme durch einen Menschen.
Zusätzlich: Hinter Caddy sieht die App nur die Adresse des Proxys, die Grenze „20 je Adresse und Stunde“ gilt dann für
alle Nutzer zusammen (in der Übergabe M0-04 als Hinweis vermerkt, aber nicht behoben).
Behebung: Die Uhr der Attrappe läuft in der App mit der Zeit mit und bleibt in Tests einstellbar; Client-Adresse aus dem
Proxy-Kopf (`uvicorn --proxy-headers --forwarded-allow-ips`).

### F5 · Sitzungs-Cookie ohne `Secure` und nicht gleitend (mittel)

`src/postloop/web/routes/auth.py:125`. Mit `PUBLIC_BASE_URL=https://…` lautet der Kopf
`session=…; HttpOnly; Max-Age=2592000; Path=/; SameSite=lax`, ohne `Secure`; das CSRF-Cookie hat es. Spätere Anfragen
setzen das Cookie nicht neu: Die Sitzung wird in der Datenbank verlängert, der Browser verwirft sie trotzdem 30 Tage
nach der Anmeldung. `ARCHITEKTUR.md` Abschnitt 12 verlangt beides.

### F6 · Einladung ohne Adressprüfung und ohne Begrenzung (mittel)

`src/postloop/web/routes/team.py:41`. `kein-at-zeichen` wird als Nutzer angelegt; eine Adresse mit 412 Zeichen endet in
einer 500-Seite; einladen, entfernen, wieder einladen verschickte dreimal eine Mail an dieselbe Adresse. Registrieren
kann sich jeder, mit echtem Versand (M3-06) wäre das ein Werkzeug zum Fluten fremder Postfächer. Der Link in der
Einladung gilt 15 Minuten, die Mail sagt das nicht.

### F7 · Anmelde-Link im Zugriffsprotokoll (mittel)

`src/postloop/web/routes/auth.py:91`. Im Protokoll von `make dev`: `GET /login/verify?token=<43 Zeichen> … 200 OK`.
Weil das Öffnen den Link absichtlich nicht verbraucht, steht dort ein noch gültiges Geheimnis. Regel 5 in `CLAUDE.md`:
Geheimnisse erscheinen nie in Logs.

### F8 · Tests benutzen die Entwicklungsdatenbank und lesen `.env` (mittel)

`tests/integration/conftest.py:27`. Die Zeile `os.environ["DATABASE_URL"] = TEST_DB` wirkt nicht: `get_settings()` ist schon
zwischengespeichert, sobald `tests/conftest.py` `postloop.jobs.app` importiert. Probe im Testlauf:
`get_engine()` → Datenbank `postloop`, Testdatenbank ist `postloop_test`. Bisher umgehen alle Tests das von Hand
(`monkeypatch`). Außerdem liest `Settings` die `.env` des Entwicklers; steht dort `FAKE_MODE=0`, laufen Tests anders.
Behebung: `DATABASE_URL`, `FAKE_MODE=1`, `DRY_RUN=1` ganz oben in `tests/conftest.py` setzen, vor jedem Import von `postloop`.

### F9 · Fehlerseiten außerhalb des Katalogs (mittel)

`src/postloop/main.py:51`. `GET /gibt-es-nicht` → `{"detail":"Not Found"}`; `POST /login/verify` ohne Feld →
`{"detail":[{"type":"missing",…,"msg":"Field required"}]}`; falsche Methode → `{"detail":"Method Not Allowed"}`.
Die 403-Seite hat weder Navigation noch einen Weg zurück. Der Text `error.tried.unexpected` behauptet „Wir haben es noch
einmal versucht“, die App versucht nichts erneut.

### F10 · Katalogtest prüft keine Schlüssel aus dem Python-Code (niedrig)

`tests/unit/test_texts.py:31`. Geprüft werden nur `t("…")` in Templates. Schlüssel aus Python
(`UserFacingError("error.what.csrf", …)`, `t("login.mail.subject")`, `error="login.error.email"`) und `t('nav.switch')`
mit einfachen Anführungszeichen nicht. Heute fehlt kein Schlüssel (von Hand abgeglichen). Ein Tippfehler fiele erst auf
der Fehlerseite auf, entgegen M0-01.

### F11 · CSRF-Schutz je Router (niedrig)

`auth.py` und `team.py` hängen `verify_csrf` jeweils selbst an. Ein neuer Router ohne diese Zeile wäre ungeschützt, und
kein Test würde es merken. Behebung: einmal an der App (`FastAPI(dependencies=[…])`) und ein Test, der jede schreibende
Route ohne Token aufruft und 403 erwartet.

## Neue Pakete

Die Beschreibungen gelten als Paketbeschreibung; `docs/plan/M0.md` bleibt unverändert.

### M0-08 · Speichern vor der Antwort (F1)

**Umfang:** `get_db` speichert, bevor die Antwort gesendet wird. Die unbenutzte zweite Abhängigkeit `db/session.py::get_session` entfällt.
**Abnahme:**
- [ ] Ein Test gegen einen echten Server (wie `tests/e2e/conftest.py`) mit künstlich verzögertem Commit: Nach `POST /login/verify` führt das sofort folgende `GET /` nicht nach `/login`.
- [ ] Ein Test: Schlägt das Speichern fehl, bekommt der Nutzer die Fehlerseite, keine Weiterleitung.
- [ ] `make check` grün.

### M0-09 · Testwächter und CI (F2, F3, F8, F10)

**Umfang:** Browser-Installation im Workflow. Netzsperre dicht gegen lokale Proxys. Umgebung der Tests fest gesetzt, bevor `postloop` importiert wird. Katalogtest liest auch Python-Dateien und beide Anführungszeichen.
**Abnahme:**
- [ ] Der GitHub-Actions-Lauf auf dem Paket-Commit ist grün (selbst ansehen, nicht annehmen).
- [ ] Ein Test, der mit gesetztem `HTTPS_PROXY=http://127.0.0.1:…` eine HTTP-Anfrage versucht, scheitert an der Sperre.
- [ ] Im Testlauf zeigt `get_engine()` auf die Testdatenbank; eine `.env` mit `FAKE_MODE=0` ändert nichts am Testlauf.
- [ ] Ein absichtlich falsch geschriebener Schlüssel in `UserFacingError(...)` lässt den Katalogtest scheitern (danach entfernen).
- [ ] `make check` grün.

### M0-10 · Anmeldung härten (F4, F5, F6, F7)

**Lies vorher:** `ARCHITEKTUR.md` Abschnitt 12.
**Umfang:** Uhr der Attrappe läuft in der App mit und bleibt in Tests einstellbar. Client-Adresse hinter Caddy. Sitzungs-Cookie mit `Secure` bei https und bei jeder Verlängerung neu gesetzt. Einladung mit derselben Adressprüfung und Begrenzung wie die Anmeldung; die Mail nennt die Gültigkeit. Das Geheimnis des Links steht in keiner Protokollzeile.
**Abnahme:**
- [ ] Mit `make dev`: sechs Anmeldungen derselben Adresse im Abstand von je 16 Minuten simulierter oder echter Zeit bekommen alle eine Mail; fünf direkt hintereinander die sechste nicht.
- [ ] Test: Bei https trägt das Sitzungs-Cookie `Secure`; eine spätere Anfrage setzt es mit neuer Laufzeit.
- [ ] Test: Einladung ohne gültige Adresse zeigt eine verständliche Meldung; wiederholtes Einladen und Entfernen verschickt höchstens so viele Mails wie die Anmeldung erlaubt.
- [ ] Test: Nach einer Anmeldung enthält keine Protokollzeile das Geheimnis des Links.
- [ ] `make check` grün. Die Angabe zum Cookie in `docs/milestones/M0.md` ist berichtigt.

### M0-11 · Fehlerseiten und CSRF für alle Routen (F9, F11) – mittel, blockiert M1 nicht

**Umfang:** 404, 405 und ungültige Formulare zeigen die dreiteilige Meldung aus dem Katalog. Fehlerseiten haben einen Weg zurück. Der Text `error.tried.unexpected` sagt nur, was stimmt. CSRF-Prüfung einmal an der App. R4-Test für schreibende Routen.
**Abnahme:**
- [ ] `GET /gibt-es-nicht` und `POST /login/verify` ohne Feld zeigen deutsche Meldungen, kein JSON; beide bei 375 px geprüft (`tests/e2e/mobile.py`).
- [ ] Test: Jede schreibende Route der App antwortet ohne Token mit 403.
- [ ] Test: Inhaber A kann kein Mitglied von Arbeitsbereich B entfernen.
- [ ] `make check` grün.

## Aufgaben für den Menschen

1. **`docker compose up --build` ausführen** (unverändert offen). Dabei auf zwei Dinge achten, die ich ohne Docker nicht prüfen
   konnte: Das `Dockerfile` und das `Makefile` laden Tailwind fest als `linux-x64`; auf einem Rechner mit ARM-Prozessor
   (z. B. Mac mit Apple-Chip) scheitert der Bau vermutlich an dieser Stelle. Und wegen F4 gelingt die Demo-Anmeldung
   je Adresse nur fünfmal, solange M0-10 offen ist.
2. **Zweig `main` anlegen.** Es gibt ihn nicht; Standardzweig des Repositorys ist `claude/gifted-cray-sbyk3v` (nur der Plan).
   Der Plan nennt das als Aufgabe „vor M0“. Ohne `main` hat „liegt in `main`“ keine Bedeutung, und ein Pull Request hat kein Ziel.
3. **Planänderung bestätigen.** Commit `97b6887` (während M0 entstanden) ändert `SPEC.md`, `ARCHITEKTUR.md` Abschnitt 6 und 8
   sowie `M4.md`: neuer Wechsel `approved → expired`, strengerer Abgleich gegen Doppelposts. Inhaltlich halte ich beides für
   richtig, es verschärft R1 und R2. Die Spezifikation ist aber deine Quelle der Wahrheit; bitte ausdrücklich bestätigen.

## Hinweise an spätere Pakete (kein Paket)

- **M1-01, M1-03:** Der Speicher der Attrappe liegt in `.fake-storage/` im jeweiligen Container. In Docker sehen `web` und `worker` nicht dieselben Dateien (kein gemeinsames Volume). `signed_url` liefert `/fake-files/…`, diese Route gibt es nicht.
- **M1-04:** Die Web-App öffnet die Warteschlange nie. `task.defer(...)` aus einer Route scheitert heute mit `AppNotOpen` (ausprobiert).
- **M1-05, M2-02:** Die Fehlerseite zeigt `repr(exc)` unter „Technische Einzelheiten“. Fehlermeldungen von HTTP-Bibliotheken enthalten oft die Adresse samt Zugangsdaten; vor dem ersten echten Adapter schwärzen (R5).
- **M2-03:** Die Historie der Instagram-Attrappe hängt an `clock.now()`: Rückt die Uhr vor, wandern die Zeitpunkte derselben Post-IDs mit.
- **M2-04, M5-01:** Lücken des Importtests, siehe Abschnitt 3.
- **M3-01:** `audit_log.created_at` und alle `created_at`/`updated_at` kommen von der Datenbankuhr, nicht vom `Clock`-Port. Vor dem ersten Zustandstest entscheiden, ob das so bleiben soll.
- **M7-05:** `/dev/outbox` ist im Probe-Modus ohne Anmeldung offen, und Compose startet standardmäßig im Probe-Modus auf Port 80. `APP_ENV=production` sollte mit `FAKE_MODE=1` oder dem Standard-`SECRET_KEY` nicht starten.
- **Kleinigkeiten:** `jobs/tasks.py` importiert eine Attrappe und registriert die Beispielaufgabe auch im echten Betrieb; `/healthz` nimmt `get_engine()` statt `app.state.engine`; `worker.py` beachtet `LOG_LEVEL` nicht; `SITE_ADDRESS` und `DB_PASSWORD` fehlen in `.env.example`; Abbilder in Compose ohne feste Version; `docs/api-notes/` existiert nicht (die Dokumentation von Procrastinate wurde nicht gelesen, ADR 0002 sagt das offen); der PostgreSQL-Dienst im Workflow hat keine Bereitschaftsprüfung.

## Nicht geprüft

- `docker compose up`, das Abbild, Caddy, MinIO, Mailpit: kein Docker-Daemon.
- Der Bau auf ARM: nur aus dem Dockerfile gelesen, nicht ausgeführt.
- `make setup` über den Docker-Zweig von `scripts/setup_db.sh`.
- Der Wechsel zwischen mehreren Arbeitsbereichen im Browser (nur über die vorhandenen Tests).

## Nachprüfung M0-08 bis M0-11 (2026-11-27)

Durchgeführt von einer unabhängigen Sitzung in einer eigenen Arbeitskopie (Stand `643f410`), die die Korrekturen nicht geschrieben hat.

**Ergebnis: kein schwerer Fund. Die Prüfung M0 ist damit bestanden.** `make check` grün (52 Tests), jeder Abnahmepunkt der vier Pakete bestätigt; für jeden wurde die Korrektur vorübergehend entfernt und gesehen, dass der zugehörige Test dann scheitert. Keine Tests abgeschwächt, übersprungen oder gelöscht.

| Nr. | Fund der Nachprüfung | Schwere | Stand |
|---|---|---|---|
| N-M1 | Netzsperre: Ein HTTP-Client, der vor dem Test erzeugt wurde oder den Proxy ausdrücklich bekommt, kam weiter über den lokalen Proxy hinaus | mittel | behoben in M0-12 |
| N-M2 | `Depends(get_db)` ohne `scope="function"` speichert wieder nach der Antwort und öffnet eine zweite Transaktion; kein Test merkte es | mittel | behoben in M0-12 |
| N1 | `test_login_limit_resets_with_time` besteht auch mit stehender Uhr; die laufende Uhr bewacht allein `test_fake_clock_follows_real_time_until_set` | niedrig | offen |
| N2 | Die Grenze je Client (20 je Stunde) hatte keinen Test | niedrig | behoben in M0-12 |
| N3 | Textschlüssel der 404-Seite entstanden per f-String, der Katalogtest sah sie nicht | niedrig | behoben in M0-12 |
| N4 | Das Sitzungs-Cookie wird auch erneuert, wenn die Anfrage zurückgerollt wird (z. B. 403-Seite); die Sitzung in der Datenbank bleibt dann unverändert | niedrig | offen |
| N5 | Ist die Begrenzung bei einer Einladung erreicht, entsteht die Mitgliedschaft ohne Mail und ohne Hinweis für den Inhaber | niedrig | offen |
| N6 | 405 ohne `Allow`-Kopf; eine Adresse mit ungültiger Kennung zeigt „Da fehlt noch eine Angabe.“ | niedrig | offen |
| N7 | Mit `--forwarded-allow-ips "*"` nimmt uvicorn den linken Eintrag von `X-Forwarded-For`. Sicher nur, solange Caddy den Kopf überschreibt und Port 8000 nicht veröffentlicht ist; das Verhalten von Caddy ist ungeprüft | niedrig | **vom Menschen zu prüfen** (mit `docker compose up`) |
| N8 | Die Übergabe zu M0-09 kam erst mit dem Commit von M0-10; die ARM-Änderung am `Dockerfile` gehört nicht zum Umfang von M0-09 und ist unausgeführt | niedrig | zur Kenntnis |

Nicht geprüft: alles mit Docker; `make dev` (die Nachprüfung lief neben laufender Arbeit auf einer eigenen Testdatenbank).
