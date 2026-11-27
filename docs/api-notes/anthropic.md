# Anthropic (Claude API) – gelesen am 2026-11-27 für M1-05

Quellen (offizielle Dokumentation, am Tag des Baus abgerufen):

- <https://platform.claude.com/docs/en/build-with-claude/vision.md>
- <https://platform.claude.com/docs/en/build-with-claude/structured-outputs.md>
- <https://platform.claude.com/docs/en/about-claude/pricing.md>
- <https://platform.claude.com/docs/en/api/errors.md>
- <https://platform.claude.com/docs/en/about-claude/models/overview.md>
- die mit Claude Code gelieferte Referenz `claude-api` (SDK-Aufrufe, Modellkennungen, Fehlerklassen)

Geprüft gegen das installierte SDK `anthropic` 2.14.0 mit nachgestellten Antworten. **Kein Aufruf gegen den echten Dienst** – es lag kein Schlüssel vor.

## Zugang

- Offizielles SDK: Paket `anthropic`, `anthropic.Anthropic(api_key=...)`. Das SDK baut auf `httpx2` auf, nicht auf `httpx`; `respx` greift deshalb nicht. Tests geben dem Client einen eigenen Transport mit: `anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler))`.
- Beobachtet am SDK 2.14.0: Der Schlüssel geht als `Authorization: Bearer <Schlüssel>` hinaus (die Dokumentation nennt für eigene HTTP-Aufrufe `x-api-key`), dazu `anthropic-version: 2026-10-21`.
- Das SDK liest `ANTHROPIC_BASE_URL` und weitere `ANTHROPIC_*`-Variablen aus der Umgebung. postloop setzt die Adresse deshalb fest auf `https://api.anthropic.com`. Auf dem Server dürfen keine `ANTHROPIC_API_KEY`/`ANTHROPIC_AUTH_TOKEN`-Variablen gesetzt sein (für M7-05 vormerken).
- Das SDK wiederholt von selbst bei Verbindungsfehlern, Zeitüberschreitung, 408, 409, 429 und ab 500 (Standard: zwei Wiederholungen).

## Bilder

- Formate: JPEG, PNG, GIF, WebP. Höchstens 8000 × 8000 px, höchstens 10 MB je Bild (base64-kodiert).
- Kosten: `⌈Breite / 28⌉ × ⌈Höhe / 28⌉` Bild-Token. Modelle ab Claude 4.7 verarbeiten bis 2576 px lange Kante (höchstens 4784 Bild-Token); größere Bilder verkleinert der Dienst.
- Die Dokumentation empfiehlt, Bilder vor dem Senden zu verkleinern, um Kosten zu begrenzen. postloop schickt deshalb eine Fassung mit 1024 px langer Kante (höchstens 37 × 37 = 1369 Bild-Token).
- Anfrageform: Inhaltsblock `{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "<base64>"}}`, danach ein Textblock.

## Strukturierte Ausgabe

- `output_config={"format": {"type": "json_schema", "schema": {...}}}` an `client.messages.create(...)`. Der erste Textblock der Antwort enthält dann gültiges JSON.
- Unterstützt: Grundtypen, `enum`, `required`, `additionalProperties: false` (Pflicht bei Objekten). **Nicht unterstützt:** Zahlengrenzen (`minimum`, `maximum`), Längengrenzen. Der Wertebereich von `confidence` wird deshalb im Code geprüft.
- Bei `stop_reason: "refusal"` oder `"max_tokens"` kann die Ausgabe vom Schema abweichen: `stop_reason` vor dem Lesen prüfen.

## Modelle und Preise (Stand der Preisseite am 2026-11-27, je Million Token, Eingabe / Ausgabe)

| Modellkennung | Eingabe | Ausgabe |
|---|---|---|
| `claude-opus-5-5` | 4,00 $ | 20,00 $ |
| `claude-sonnet-5-5` | 2,00 $ | 10,00 $ |
| `claude-haiku-5-5` (Anfragen bis 100 000 Token) | 0,10 $ | 0,50 $ |

- Kennungen ohne Datumsanhang verwenden. Modellliste zur Laufzeit: `client.models.list()` (`GET /v1/models`), kostet nichts und dient auch als Schlüsselprüfung.
- `claude-opus-5-5`: Denken lässt sich nicht abschalten; die Tiefe steuert `output_config.effort` (Standard `medium`). Für das Einordnen eines Fotos setzt postloop `low`. Die Denk-Token zählen zur Ausgabe.
- Token-Zahlen stehen in `response.usage.input_tokens` und `response.usage.output_tokens`; das tatsächlich antwortende Modell in `response.model`.

## Fehler

| Status | Typ | Bedeutung für postloop |
|---|---|---|
| 401 | `authentication_error` | Schlüssel ungültig |
| 403 | `permission_error` | Schlüssel darf das nicht |
| 402 | `billing_error` | Zahlungsproblem beim Anbieter |
| 429 | `rate_limit_error` | zu viele Anfragen **oder** Ausgabengrenze erreicht (dann mit `details.error_code: "enforced_spend_limit_reached"`, SDK-Klasse `EnforcedSpendLimitReachedError`, ohne `retry-after`) |
| 400 | `invalid_request_error` | Anfrage abgelehnt; laut Dokumentation auch, wenn eine selbst gesetzte Ausgabengrenze erreicht ist |
| 404 | `not_found_error` | Modell unbekannt oder für das Konto nicht verfügbar |
| 413 | `request_too_large` | Anfrage zu groß |
| 500, 529 | `api_error`, `overloaded_error` | Dienst gestört oder überlastet |

Fehlerantworten sind JSON mit `error.type`, `error.message` und `request_id`.

## Nicht übernommen

- **Ausweichmodell bei Ablehnung** (`fallbacks`, Beta `server-side-fallback-2026-07-01`): Die Referenz empfiehlt es für `claude-opus-5-5`. postloop schaltet es nicht ein, weil die Kostenrechnung (R15) dann ein Modell abrechnen müsste, dessen Preis sie nicht kennt. Eine Ablehnung wird als Fehler gemeldet; der Nutzer wählt das Motiv dann selbst.
