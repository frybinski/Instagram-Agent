# 0002 · Warteschlange: Procrastinate

Datum: 2026-11-27 · Paket: M0-05 · Status: gilt

## Frage
Welche Postgres-gestützte Warteschlange führt Hintergrundaufgaben und periodische Läufe aus?

## Entscheidung
Procrastinate 3.12.0 (neue Abhängigkeit). Das Queue-Schema kommt über die Alembic-Migration `0005` in die Datenbank,
nicht über `procrastinate schema --apply`. `jobs/app.py` baut die App, `jobs/tasks.py` enthält die Aufgaben und die Konvention,
`worker.py` ist der Einstieg (`python -m postloop.worker`, Teil von `make dev`).

## Gründe
Geprüft (Paketquelltext der installierten Version; die Online-Dokumentation war aus der Sitzung nicht erreichbar):
- gepflegt: Version 3.12.0 vom 2026-11-19 auf PyPI; Python ≥ 3.11 (wir: 3.12); `psycopg` 3 über `PsycopgConnector`.
- periodische Aufgaben (`@queue.periodic(cron=…, periodic_id=…)`, holt verpasste Läufe nach), Wiederholungen
  (`RetryStrategy`), Aufruf aus synchronem Code (`task.defer(...)` innerhalb `queue.open()`), `InMemoryConnector` für Tests.
- Kein Redis, ein Datenbankdienst weniger. Die Alternative (eigene Tabelle mit `SKIP LOCKED`) hätte Wiederholungen,
  periodische Läufe und Sperren selbst nachgebaut.

Folgen: Bei einem Bibliothekswechsel, der das Schema ändert, braucht es eine neue Migration aus dem
Migrationsordner der Bibliothek (`procrastinate schema --migrations-path`). Alembic ignoriert Tabellen `procrastinate_*`.
Der Herzschlag (`worker_heartbeat`) wird bewusst mit der Datenbankuhr gestempelt und verglichen, nicht über den
`Clock`-Port, damit eine stehende Attrappen-Uhr einen toten Worker nicht verdeckt.
