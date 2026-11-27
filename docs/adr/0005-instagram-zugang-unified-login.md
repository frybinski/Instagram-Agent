# 0005 · Instagram-Zugang über Unified Login

Datum: 2026-11-27 · Paket: M2-01, M2-02 · Status: gilt · Entscheidung des Auftraggebers

## Frage
`SPEC.md` Abschnitt 4 nannte als Anmeldeweg „Business Login for Instagram“ mit `instagram_business_*`-Rechten. Metas Dokumentation sagt, dass neu angelegte Apps diesen Weg nicht mehr einrichten können (`docs/api-notes/instagram-lesen.md`, Abschnitt 1). Das Dashboard der neu angelegten App des Auftraggebers bestätigt das: Angeboten werden nur „Unified Login“ und „Facebook Login“. Welcher der beiden gilt?

## Entscheidung
postloop verbindet Instagram-Konten über **Unified Login** (Facebook Login for Business mit einer Konfiguration).

- **Rechte:** `instagram_basic`, `instagram_manage_insights`, ab M4 `instagram_content_publish`. Meta nimmt `instagram_manage_messages` zwingend dazu. Keine Anzeigen-Rechte, kein Werbekonto, keine Kommentar-Rechte.
- **Aufrufe:** Host `graph.facebook.com`, Version in jeder Adresse, Konto-ID in der Adresse (`/me` ist nicht das Konto).
- **Token:** Die Konfiguration in der Meta-App wird mit einem **nicht ablaufenden** Token angelegt. Der tägliche Lauf `refresh_instagram_tokens` erneuert nichts mehr, sondern prüft, ob Token und Konto noch gelten.
- **Ein Konto je Arbeitsbereich:** Gibt der Nutzer bei der Anmeldung mehrere Konten frei, verbindet postloop keines und bittet, mit genau einem neu zu verbinden.
- **Umgebung:** `META_APP_ID` und `META_APP_SECRET` wie geplant (Meta-App-ID und App-Geheimnis), neu `META_CONFIG_ID` (Kennung der Konfiguration, kein Geheimnis).

## Gründe
- Der geplante Weg steht einer neuen App nicht zur Verfügung; Meta empfiehlt Unified Login für neue Anbindungen und liefert neue Funktionen nur dort.
- Facebook Login verlangt je Shop eine Facebook-Seite, die mit dem Instagram-Konto verknüpft ist. Das ist für die Zielgruppe eine zusätzliche Hürde.
- Lesen, Kennzahlen und Veröffentlichen sind laut Dokumentation mit Unified Login möglich.
- Die Token-Verwaltung von Meta (`/<Unternehmens-ID>/system_user_access_tokens`) bräuchte das weitreichende Recht `business_management`. Ein nicht ablaufender Token mit täglicher Prüfung kommt ohne aus.

## Folgen
- **Für Shops:** Sie brauchen ein Unternehmensportfolio bei Meta und wählen es bei der Anmeldung aus. Der Einrichtungsschritt muss das vorab erklären (M2-02, M6-07). Die Anmeldung läuft im Browser; wer sich mit Instagram anmeldet, braucht sein Instagram-Passwort.
- **Recht für Nachrichten:** postloop ruft keine Nachrichten-Endpunkte auf. Dass das Recht trotzdem erteilt wird, gehört in die Datenschutzerklärung und in die Unterlagen für Metas App-Prüfung (M7-04).
- **Ports:** `InstagramClient` bekommt `login_url(state, redirect_uri)`. `TokenBundle.expires_at` darf leer sein. `Account` trägt das Profilbild. Alle Aufrufe ab `list_media` erhalten mit M2-03 zusätzlich die Konto-ID.
- **Aufrufe in der Anfrage:** Der Tausch des Codes und das Lesen des Kontos laufen in der Web-Anfrage und nicht im Worker (`ARCHITEKTUR.md` Abschnitt 1 sieht Instagram-Aufrufe im Worker vor). Der Nutzer kommt gerade von Meta zurück und wartet auf das Ergebnis; es sind höchstens vier kurze Aufrufe mit je 10 Sekunden Zeitgrenze. Die tägliche Prüfung läuft im Worker.
- **Läuft ein Token doch ab** (Konfiguration mit Ablauf), bemerkt das der tägliche Lauf erst am Tag danach und bittet um neue Verbindung. Eine Vorwarnung gibt es nicht.
- **Plan angepasst:** `SPEC.md` Abschnitt 4 und Quellenliste, `ARCHITEKTUR.md` Abschnitte 5, 9 und 13, `M2.md`, `M4.md`, `README.md`.
- **Nur am echten Konto zu klären** (Liste in der API-Notiz, Abschnitt 9): ob für App und eigenes Konto ein einziges Unternehmensportfolio genügt, ob ein Webhook-Endpunkt Pflicht ist, wie `expires_in` bei nicht ablaufenden Tokens aussieht.
