# postloop

Plant Instagram-Posts aus hochgeladenen Bildern, lässt sie von einem Menschen freigeben, veröffentlicht sie und lernt aus den Kennzahlen.
Zielgruppe: kleine Shops ohne IT-Kenntnisse. Was gebaut wird: [`docs/SPEC.md`](docs/SPEC.md). Wie gebaut wird: [`docs/plan/README.md`](docs/plan/README.md). Stand: [`docs/plan/STATUS.md`](docs/plan/STATUS.md).

## Start in drei Schritten

```bash
docker compose up --build
```

1. Öffne <http://localhost> und gib `demo-inhaber@example.com` ein.
2. Den Anmelde-Link zeigt <http://localhost/dev/outbox> (nur im Probe-Modus).
3. Klicke den Link und dann „Anmelden“. Freigeber-Demo: `demo-freigeber@example.com`.

Mit `docker compose --profile dev up` läuft zusätzlich ein lokales Postfach auf <http://localhost:8025>.

Ohne Docker (Python 3.12, `uv`, PostgreSQL 16):

```bash
make setup   # Abhängigkeiten, lokale Datenbank, CSS
make dev     # Web, Worker, CSS-Beobachter mit Demo-Daten auf http://localhost:8000
make check   # Lint, Typen, Tests
```

## Betriebsarten

| Schalter | Standard | Wirkung |
|---|---|---|
| `FAKE_MODE=1` | an | Alle Außendienste sind Attrappen, Demo-Daten werden angelegt, `/dev/outbox` zeigt E-Mails. |
| `DRY_RUN=1` | an | Notbremse: Der echte Veröffentlichungsweg bleibt gesperrt. |

Alle Einstellungen stehen in [`.env.example`](.env.example). In Produktion `SITE_ADDRESS` auf die Domain setzen; Caddy holt dann das HTTPS-Zertifikat selbst.
