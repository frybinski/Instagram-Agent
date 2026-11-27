# 0003 · Erster echter Modellzugang: Anthropic direkt statt OpenRouter

Datum: 2026-11-27 · Paket: M1-05 · Status: gilt · Entscheidung des Auftraggebers

## Frage
`SPEC.md` Abschnitt 2 empfiehlt als einfachen Weg ein Gateway-Konto bei OpenRouter und nennt direkte Schlüssel der Anbieter als Alternative. Der Plan baute OpenRouter zuerst (M1-05) und die direkten Anbieter in M6-02. Der Auftraggeber hat kein OpenRouter-Konto, aber Schlüssel für Anthropic und Google.

## Entscheidung
M1-05 baut den ersten echten Modellzugang mit **Anthropic direkt** (zieht M6-02a für die Rolle `tagger` vor). OpenRouter wird ein eigenes späteres Paket (M6-02d). Die Empfehlung in `SPEC.md` für Endnutzer bleibt unberührt; geändert ist nur die Reihenfolge des Baus.

## Gründe
- Mit einem vorhandenen Schlüssel lässt sich das Risikopaket echt prüfen; eine OpenRouter-Anbindung bliebe ohne Konto ungeprüft.
- Für M1 genügt ein Anbieter (nur Tagging). Für Schreiber und Judge aus zwei Modellfamilien (M3-04, R8) reichen Anthropic und Google zusammen; der Google-Adapter muss dann vor M3-04 stehen.
- Die offizielle Anthropic-Dokumentation war aus der Sitzung erreichbar, die von Google und OpenRouter nicht.

## Folgen
- Neue Abhängigkeit `anthropic` (offizielles SDK, in `ARCHITEKTUR.md` Abschnitt 10 für direkte Adapter vorgesehen) und `cryptography` (Abschnitt 1).
- Kosten kommen nicht vom Anbieter, sondern aus `model_price`. Die Preise sind Startdaten der Migration und müssen bei Preisänderungen gepflegt werden (Betreiberseite in M6-03).
- Tests der Anbindung nutzen einen nachgestellten `httpx2`-Transport statt `respx`: Das SDK baut auf `httpx2` auf, `respx` greift dort nicht.
- Das Ausweichmodell bei Ablehnung ist nicht eingeschaltet (Kostenrechnung), siehe `docs/api-notes/anthropic.md`.
- Voreinstellung für das Tagging ist `claude-opus-5-5` (Standardempfehlung des Anbieters). Ein günstigeres Modell (`claude-haiku-5-5`, Preis hinterlegt) ist eine Zeile in `model_preset`; das entscheidet der Auftraggeber.
