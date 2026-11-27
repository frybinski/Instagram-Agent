# 0001 · Versionen und Abweichungen M0-01

Datum: 2026-11-27 · Paket: M0-01 · Status: gilt

## Frage
Welche Versionen gelten, und weicht M0-01 von `ARCHITEKTUR.md` ab?

## Entscheidung
Python 3.12 (uv, Lockfile `uv.lock`), FastAPI, Jinja2, pydantic 2, ruff, mypy (strict), pytest, respx.
Tailwind-Standalone-CLI 4.1.11 (Download in `.bin/`, nicht im Repo), HTMX 2.0.4 als Datei (aus dem npm-Paket `htmx.org`).
Datenbank-, Warteschlangen-, Bild- und Speicher-Abhängigkeiten kommen erst mit den Paketen, die sie brauchen.

Abweichungen: keine im Stack. Die Netzsperre ist eine eigene `conftest.py`-Fixture (nur Loopback erlaubt, wegen der
Testdatenbank) statt einer zusätzlichen Bibliothek. R12 läuft über ruff (`TID251`), Ausnahme nur `adapters/system_clock.py`.

## Gründe
Kein neuer Dienst, keine zusätzliche Abhängigkeit. `docs/` ist vom Formatieren ausgeschlossen, weil `ruff format`
sonst Code-Blöcke in den Planungsdokumenten umschreibt.
