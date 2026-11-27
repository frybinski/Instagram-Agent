# Lernendes Posting-System für Instagram: Produktplan

Stand: 27.11.2026 · Autor: Fabian

> Dieses Dokument ist die fachliche Quelle der Wahrheit. Es beschreibt, **was** gebaut wird.
> **Wie** und in welcher Reihenfolge gebaut wird, steht in [`docs/plan/`](plan/README.md).
> Bei einem Widerspruch zwischen beiden gilt dieses Dokument, und der Agent hält an und fragt nach.

## 1. Ziel und Rahmen

Die App plant Instagram-Posts aus hochgeladenen Bildern, lässt sie von einem Menschen freigeben, veröffentlicht sie und lernt aus den Kennzahlen, welche Art Post als Nächstes kommt.

- **Zielgruppe:** kleine Shops ohne IT-Kenntnisse. Die Einrichtung läuft vollständig im Browser, ohne Kommandozeile. Die Schlüssel für die KI-Modelle stammen aus den eigenen Konten des Nutzers, die App führt durch die Eingabe.
- **Erster Stand:** ein Instagram-Konto je Arbeitsbereich, Einzelbilder und Karussells, deutsche Oberfläche, Bedienung auch am Handy.
- **Nicht im ersten Stand:** Reels, weitere Plattformen, Gruppenmodell, Jev, Abrechnung.
- **Fester Grundsatz:** Kein Post erscheint ohne Freigabe durch einen Menschen.
- **Arbeitstitel im Code:** `postloop`. Der Name ist frei änderbar.

## 2. Entscheidungen vor dem Start

Vier Entscheidungen prägen den Bau. Der Agent arbeitet mit den Empfehlungen, solange nichts anderes festgelegt ist.

| Entscheidung | Empfehlung | Grund und Folge |
|---|---|---|
| **Betrieb** | Eine gehostete Instanz, mandantenfähig gebaut. Selbsthosting bleibt über Docker Compose möglich. | Nicht-ITler melden sich nur an. Der Betreiber trägt Meta-Prüfung und Datenschutz. Die Modellkosten trägt jeder Nutzer über seine eigenen Konten. |
| **Instagram-Zugang** | Start mit dem eigenen Konto. Für fremde Konten nach Meilenstein 4 die App-Prüfung bei Meta beantragen. | Das eigene Konto braucht keine Prüfung. Eine App für mehrere Unternehmen braucht Advanced Access mit App Review (Meta: App Review). |
| **Bilderquelle** | Upload in der App als Standard. Google Drive als Zusatz über eine Dateiauswahl. Keine Ordnerüberwachung im ersten Stand. | Lesezugriff auf ganze Drive-Ordner verlangt einen eingeschränkten Scope mit aufwendiger Prüfung. Der freie Scope `drive.file` gibt nur einzeln ausgewählte Dateien frei (Google: Drive-Scopes). |
| **Modellzugang** | Jeder Nutzer hinterlegt Schlüssel aus seinen eigenen Konten. Der einfache Weg ist ein eigenes Gateway-Konto bei OpenRouter mit einem Schlüssel für alle Modellfamilien. Alternativ gehen direkte Schlüssel der Anbieter. Nutzer wählen eine Voreinstellung statt einzelner Modelle. | Kosten und Daten bleiben beim Nutzer. Mit einem Gateway-Schlüssel kommen Schreiber und Judge aus verschiedenen Modellfamilien, ohne dass Nutzer mehrere Konten anlegen (OpenRouter). |

Die Bilderquelle weicht vom Wunsch nach einem Drive-Ordner ab, in den man nur noch Bilder legt. Ein überwachter Ordner ist mit Google Drive für eine öffentliche App nur nach Googles Sicherheitsprüfung möglich. Der Upload-Eingang der App erfüllt denselben Zweck. Ob ein App-Ordner bei Dropbox den überwachten Ordner ohne solche Prüfung erlaubt, ist offen und wird vor Meilenstein 6 geklärt.

Beim Instagram-Zugang ist ein Pilot mit wenigen fremden Konten denkbar, die eine Tester-Rolle in der Meta-App erhalten. Ob Metas Bedingungen das für fremde Konten zulassen, ist vor dem Pilot zu prüfen.

## 3. Nutzerführung für Nicht-ITler

Ziel ist eine Einrichtung in unter 15 Minuten bei vorhandenen Konten, ohne technische Begriffe und ohne Hilfe von außen.

Die Einrichtung läuft in sechs Schritten:

1. **Anmelden:** E-Mail-Adresse eingeben, Link in der E-Mail anklicken, Arbeitsbereich benennen.
2. **Instagram verbinden:** ein Knopf, Anmeldung bei Instagram, zurück zur App. Ist das Konto kein professionelles Konto, erklärt die App die Umstellung in drei Sätzen.
3. **KI verbinden:** Zugangsschlüssel aus dem eigenen Konto einfügen. Die App zeigt mit Bildern, wo der Schlüssel zu finden ist, prüft ihn sofort mit einem Testaufruf und zeigt, welche Voreinstellungen damit möglich sind.
4. **Bilder hinzufügen:** hochladen, vom Handy teilen oder aus Google Drive auswählen. Fünf Bilder reichen zum Start.
5. **Marke beschreiben:** Tonfall, Pflichtangaben, verbotene Aussagen, feste Begriffe. Die App leitet einen Vorschlag aus den bisherigen Posts ab, der Nutzer bestätigt oder ändert ihn.
6. **Arbeitsweise wählen:** Posts pro Woche, bevorzugte Tage, Voreinstellung für die KI.

Danach importiert die App die bisherigen Posts und zeigt den ersten Wochenplan.

Für die gesamte Oberfläche gelten diese Grundsätze:

- **Alltagssprache:** keine Wörter wie Token, API, Scope oder Modell-ID. Der API-Schlüssel heißt in der Oberfläche Zugangsschlüssel.
- **Standard vor Auswahl:** Jede Einstellung hat einen sinnvollen Standardwert. Weitere Optionen liegen hinter „Erweitert“.
- **KI-Auswahl über Voreinstellungen:** „Ausgewogen“, „Sparsam“ und „Beste Qualität“. Modellnamen erscheinen nur unter „Erweitert“. Die App stellt sicher, dass Schreiber und Judge aus verschiedenen Modellfamilien kommen. Reichen die hinterlegten Schlüssel dafür nicht, sagt sie, welcher Schlüssel fehlt.
- **Verbindungen auf einer Seite:** je Verbindung eine Ampel und die Knöpfe „Prüfen“ und „Neu verbinden“. Läuft eine Verbindung ab, kommt eine E-Mail mit einem Knopf.
- **Fehlermeldungen in drei Teilen:** was passiert ist, was die App schon versucht hat, was der Nutzer tun kann. Fehlercodes stehen nur unter „Details“.
- **Freigabe am Handy:** Vorschau wie auf Instagram, Kritik des Judge in zwei bis drei Sätzen, Knöpfe „Freigeben“, „Ändern“ und „Verwerfen“.
- **Begründung zu jedem Vorschlag:** ein Satz „Warum dieser Post“.
- **Probelauf:** ein Modus ohne Veröffentlichung, in dem sich alles gefahrlos ausprobieren lässt.

## 4. Architektur und Technik

Die App besteht aus einer Web-Anwendung und einem Hintergrund-Worker. Alle Außendienste hängen hinter Schnittstellen, für die es Attrappen gibt.

| Baustein | Wahl | Hinweis |
|---|---|---|
| Backend | Python 3.12, FastAPI | Lernlogik und Web-App bleiben in einer Sprache. |
| Oberfläche | Servergerenderte Seiten mit HTMX und Tailwind, mobil zuerst, als PWA installierbar | Kein getrenntes Frontend-Projekt. |
| Datenbank | PostgreSQL, SQLAlchemy 2, Alembic | Jede fachliche Tabelle trägt `workspace_id`. |
| Hintergrundarbeit | Ein Worker mit Postgres-gestützter Warteschlange | Kein Redis. Die Bibliothek wählt der Agent und begründet die Wahl. |
| Dateiablage | S3-kompatibler Speicher, lokal MinIO | Zugriff nur über kurzlebige signierte Links. |
| Anmeldung | Magic Link per E-Mail, Sitzungs-Cookie | Rollen: Inhaber und Freigeber. |
| Geheimnisse | Tokens und Schlüssel verschlüsselt in der Datenbank | Der Hauptschlüssel kommt aus der Umgebung. |
| Auslieferung | Docker Compose mit `web`, `worker`, `db`, `storage` und Caddy | HTTPS, Health-Endpunkt, nächtliches Backup. |

Vier Schnittstellen kapseln die Außenwelt:

- **InstagramClient:** verbinden, Historie lesen, Kennzahlen lesen, veröffentlichen.
- **MediaSource:** Upload und Google-Drive-Auswahl, später weitere Quellen.
- **ModelGateway:** die Rollen `tagger`, `writer` und `judge` mit einem Adapter je Anbieter.
- **Storage, Mailer und Clock** für Ablage, E-Mail und Zeit.

Für Instagram gelten diese Vorgaben, geprüft am 27.11.2026 in der Dokumentation zu Content Publishing und Media Insights:

- **Anmeldung:** Unified Login (Facebook Login for Business) mit den Rechten `instagram_basic`, `instagram_content_publish` und `instagram_manage_insights`; Meta nimmt `instagram_manage_messages` zwingend dazu. Geändert am 27.11.2026 (`docs/adr/0005-instagram-zugang-unified-login.md`): Den zuvor genannten Weg „Business Login for Instagram“ bietet Meta neuen Apps nicht mehr an.
- **Öffentliche URL:** Meta ruft jedes Bild selbst ab. Die App stellt dafür einen signierten Link mit kurzer Laufzeit bereit.
- **Nur JPEG:** Die App wandelt jedes Bild beim Import um, auch HEIC vom iPhone, und wendet die EXIF-Drehung an.
- **Ablauf:** Container anlegen, bei Karussells je Bild ein Container und ein Sammelcontainer mit höchstens 10 Elementen, dann veröffentlichen und den Status abfragen.
- **Alt-Text:** Bildposts erhalten den Parameter `alt_text`.
- **Verzögerung:** Kennzahlen können bis zu 48 Stunden nachlaufen.
- **Token:** Der Token läuft in der gewählten Konfiguration nicht ab, kann aber ungültig werden. Ein täglicher Job prüft ihn und meldet sich, wenn neu verbunden werden muss.

Für die Modelle gilt:

- Jeder Arbeitsbereich nutzt eigene Schlüssel des Nutzers: einen Gateway-Schlüssel oder direkte Schlüssel von Anthropic, OpenAI und Google.
- Schlüssel werden verschlüsselt gespeichert, nie im Klartext angezeigt und nach der Eingabe sofort mit einem Testaufruf geprüft.
- Die Modellliste kommt zur Laufzeit vom jeweiligen Anbieter, nicht aus dem Code.
- Voreinstellungen sind Daten in der Tabelle `model_preset` und lassen sich ohne neue Auslieferung ändern. Die App bietet nur Voreinstellungen an, die mit den hinterlegten Schlüsseln möglich sind.
- Tagger und Judge liefern strukturierte Ausgaben nach festem JSON-Schema.
- Ein Kostenzähler je Arbeitsbereich zeigt die Ausgaben und stoppt die Modellaufrufe an einer Monatsgrenze, die der Nutzer setzt.

## 5. Datenmodell und Zustände

Der Post ist das zentrale Objekt. Er verbindet Bilder, Textversionen, Prüfungen und Kennzahlen.

| Tabelle | Zweck | Wichtige Felder |
|---|---|---|
| `workspace` | Arbeitsbereich eines Shops | Name, Zeitzone, Posts pro Woche, bevorzugte Tage, `model_preset_id` |
| `user`, `membership` | Personen und ihre Rolle | E-Mail, Rolle |
| `connection` | Verbindung zu Instagram, Drive oder einem Modellanbieter | Art, verschlüsseltes Geheimnis, Ablaufdatum, Status, letzte Prüfung |
| `brand_profile` | Tonfall und Regeln der Marke | Beispieltexte, harte Regeln, verbotene Aussagen, feste Begriffe, Version |
| `media_asset` | Ein Bild | Speicherschlüssel, SHA-256, Maße, Quelle, Status |
| `asset_tag` | Merkmal eines Bildes | Merkmal, Wert, Sicherheit, Herkunft (Modell oder Mensch), Schema-Version |
| `post` | Geplanter oder veröffentlichter Post | Zustand, Format, Termin, `ig_media_id`, `idempotency_key`, Begründung, Erkundungspost ja/nein, Herkunft (geplant oder importiert) |
| `post_asset` | Bilder eines Posts | Reihenfolge |
| `caption_version` | Textstand eines Posts | Autor (Schreiber, Überarbeitung, Mensch), Text, Hashtags, Alt-Text |
| `judge_review` | Urteil des Judge | Punkte je Kriterium, Kritik, Modell |
| `rule_check` | Ergebnis einer harten Regel | Regel, bestanden, Detail |
| `metric_snapshot` | Kennzahlen zu einem Zeitpunkt | Alter in Tagen, `reach`, `saved`, `shares`, `likes`, `comments`, `views`, `profile_visits`, `profile_activity`, `follows` |
| `post_score` | Normierte Wirkung eines Posts | Score, Vergleichsfenster |
| `feature_posterior` | Lernstand je Merkmalswert | Mittelwert, Varianz, wirksame Anzahl |
| `model_preset` | Voreinstellung der KI | Modell je Rolle |
| `usage_log`, `audit_log` | Kosten und Nachvollziehbarkeit | Rolle, Modell, Kosten; Akteur, Aktion |

Ein Post durchläuft diese Zustände:

```text
proposed -> drafted -> judged -> awaiting_approval -> approved -> scheduled -> publishing -> published -> measured

awaiting_approval -> rejected
awaiting_approval -> expired      (Termin verstrichen ohne Freigabe)
approved          -> expired      (Termin verstrichen, bevor der Post eingeplant werden konnte)
publishing        -> failed       (höchstens drei Versuche, danach Meldung an den Nutzer)
failed            -> scheduled    (nur nach Prüfung, dass der Post nicht doch erschienen ist)
```

Jeder Zustandswechsel steht im `audit_log`. Der Wechsel nach `scheduled` setzt eine Freigabe durch einen Menschen voraus.

## 6. Module

Zehn Module decken den Kreis von der Einrichtung bis zur Auswertung ab.

| Modul | Aufgabe | Feste Regel |
|---|---|---|
| Einrichtung | Führt durch die sechs Schritte. | Jeder Schritt ist einzeln speicherbar und später änderbar. |
| Medienbibliothek | Nimmt Bilder an, wandelt sie in JPEG, erkennt Dubletten und taggt automatisch. | Tags sind sichtbar und korrigierbar. Eine Korrektur des Nutzers geht vor. |
| Import | Holt bisherige Posts und Kennzahlen und taggt sie. | Einmal vollständig bei der Verbindung, danach täglich. |
| Planung | Schlägt je Woche Posts mit Bild, Format und Termin vor. | Jeder Vorschlag trägt eine Begründung. Kein Bild erscheint zweimal in 60 Tagen. |
| Texte | Der Schreiber erstellt Text, Hashtags und Alt-Text. Der Judge bewertet nach festem Raster. | Höchstens eine Überarbeitungsrunde. Der Judge stammt aus einer anderen Modellfamilie. |
| Regelprüfung | Prüft harte Regeln der Marke. | Harte Regeln prüft Code, nicht das Sprachmodell. |
| Freigabe | Zeigt Vorschau, Kritik und Regelverstöße. | Änderungen des Nutzers werden als eigene Textversion gespeichert. |
| Veröffentlichung | Postet zum Termin. | Nie doppelt: Vor jedem neuen Versuch prüft die App, ob der Post schon erschienen ist. |
| Messung | Holt Kennzahlen nach 1, 3 und 7 Tagen. | Ein fehlender Wert bleibt leer und wird nicht zu 0. |
| Auswertung und Verwaltung | Zeigt „Was funktioniert“, Verbindungen und Kosten. | Datenexport und Löschung des Arbeitsbereichs sind ohne Hilfe möglich. |

Das Raster des Judge umfasst Markenton, sachliche Richtigkeit, Verständlichkeit des Einstiegs und Aufforderung zum Handeln. Ob ein Text Reichweite bringt, bewertet er nicht.

Beispiele für harte Regeln im ersten Arbeitsbereich: Farbnamen nur aus der festen Palette, Materialangabe PLA oder Biokunststoff, Umweltaussagen nur in den freigegebenen Formulierungen, Bestellfristen mit Datum.

## 7. Lernlogik

Das System lernt je Arbeitsbereich, welche Merkmale eines Posts die normierte Wirkung erhöhen, und richtet seine Vorschläge danach aus.

- **Zielgröße:** Der Score eines Posts entsteht am Tag 7 aus fünf Raten je Reichweite: Saves, Shares, Profilbesuche, Kommentare und Likes. Jede Rate wird logarithmiert und als Abweichung vom Median der letzten 30 gemessenen Posts ausgedrückt, in Einheiten der mittleren absoluten Abweichung. Der Score ist die gewichtete Summe.
- **Startgewichte:** Saves 0,3, Shares 0,3, Profilbesuche 0,2, Kommentare 0,1, Likes 0,1. Die Werte sind eine Annahme und je Arbeitsbereich einstellbar.
- **Merkmale im Startschema:** Format (Einzelbild, Karussell), Motiv (Produkt freigestellt, Produkt im Raum, in Benutzung, Herstellung, Detail, Person, Set), Einstieg des Textes (Frage, Nutzen, Geschichte, Anlass), Zeitfenster (morgens, mittags, abends), Wochentagstyp (Werktag, Wochenende). Das Schema ist versioniert und erweiterbar.
- **Modell:** ein additives bayessches lineares Modell auf dem Score. Jeder Merkmalswert hat einen Effekt mit Mittelwert und Varianz. Ältere Posts verlieren Gewicht mit einer Halbwertszeit von 90 Tagen.
- **Auswahl:** Thompson Sampling. Das System zieht Effekte aus dem Lernstand, bewertet alle zulässigen Kombinationen aus verfügbaren Bildern, Formaten und freien Terminen und wählt die besten.
- **Erkundung:** Mindestens jeder fünfte Vorschlag nutzt den am seltensten beobachteten Merkmalswert und ist als Erkundungspost markiert.
- **Kaltstart:** Der Lernstand startet aus der importierten Historie. Unter 20 gemessenen Posts rotiert das System gleichmäßig und zeigt den Hinweis „Lernphase“.
- **Schutzregeln:** nicht dreimal in Folge dieselbe Motivkategorie, Wiederverwendungssperre je Bild, feste Obergrenze für Posts pro Woche.
- **Erklärung:** Die Auswertung zeigt je Merkmalswert die Richtung und die Sicherheit in Worten: deutlich besser, eher besser, unklar, eher schlechter.

Für importierte Posts gelten drei Sonderregeln:

- **Eigene Normierung:** Alte Posts haben nur Gesamtwerte über ihre ganze Laufzeit, neue werden am Tag 7 gemessen. Importierte Posts werden deshalb nur untereinander normiert, gegen den Median der 30 zeitlich benachbarten importierten Posts.
- **Halbes Gewicht:** Importierte Posts gehen mit halbem Gewicht in das Modell ein, zusätzlich zur Halbwertszeit von 90 Tagen. Der Wert ist ein Startwert und einstellbar.
- **Junge Posts:** Ein Post, der beim Import jünger als 7 Tage ist, läuft in die normale Messung und zählt wie ein neuer Post.

Reels der Historie werden importiert und angezeigt. Im ersten Stand bleiben sie aus dem Lernen heraus.

Die Lernlogik liegt in einem reinen Python-Modul ohne Datenbankzugriff. Eine Simulation erzeugt künstliche Posts mit bekannten Effekten. Das Modul muss diese Effekte nach 200 Posts in der richtigen Rangfolge wiederfinden.

Offen ist, ob Instagram für Karussells Kennzahlen auf Post-Ebene liefert. Die Dokumentation schließt Kennzahlen für einzelne Bilder eines Karussells aus. Meilenstein 2 prüft das an einem echten Karussell. Fehlen die Werte, bleiben Karussells aus dem Lernen heraus.

## 8. Meilensteine

Der Bau läuft in acht Meilensteinen. Nach Meilenstein 2 steht ein Haltepunkt, an dem über die Fortsetzung entschieden wird.

1. **Meilenstein 0, Gerüst:** Repository, Docker Compose, Anmeldung, Arbeitsbereiche, Attrappen für alle Außendienste, automatische Tests.
   - Abnahme: `docker compose up` startet die App mit Demo-Daten. Alle Tests sind grün.
2. **Meilenstein 1, Medienbibliothek:** Upload, Umwandlung in JPEG, Dublettenerkennung, automatisches Tagging, Korrektur der Tags.
   - Abnahme: 20 Testbilder liegen getaggt in der Bibliothek. Ein korrigierter Tag bleibt nach erneutem Tagging erhalten.
3. **Meilenstein 2, Instagram lesen:** Verbindung, Import der Historie, Kennzahlen, Score, Seite „Machbarkeit“.
   - Abnahme: Ein echtes Konto ist verbunden. Die Seite zeigt die Streuung des Scores zwischen und innerhalb der Motivkategorien.
   - **Haltepunkt:** Unterscheiden sich die Kategorien nicht, wird das Tag-Schema geändert oder das Projekt beendet.
4. **Meilenstein 3, Texte und Freigabe:** Markenprofil, Schreiber, Judge, Regelprüfung, Freigabeseite, Benachrichtigung per E-Mail.
   - Abnahme: Ein Entwurf lässt sich am Handy freigeben, ändern und verwerfen. Jede Änderung ist als Version gespeichert.
5. **Meilenstein 4, Veröffentlichen:** Terminplanung, Probelauf, echtes Posten, Wiederholung nach Fehlern.
   - Abnahme: Ein echter Post erscheint zum Termin genau einmal. Im Probelauf erscheint nichts.
6. **Meilenstein 5, Lernen:** Messung, Lernmodul, Planung, Auswertung.
   - Abnahme: Die Simulation besteht. Der Wochenplan zeigt zu jedem Vorschlag eine Begründung.
7. **Meilenstein 6, Einrichtung für Nicht-ITler:** Assistent, Eingabe der Zugangsschlüssel mit bebilderter Anleitung, Voreinstellungen der KI, Verbindungsseite, Auswahl aus Google Drive.
   - Abnahme: Eine Testperson ohne IT-Kenntnisse richtet einen Arbeitsbereich ohne Hilfe ein.
8. **Meilenstein 7, Betriebsreife:** Backups, Kostengrenzen, Datenexport und Löschung, Unterlagen für Metas App-Prüfung.
   - Abnahme: Die Wiederherstellung aus einem Backup ist geprobt. Der Prüfantrag ist vorbereitet.

## 9. Arbeitsregeln für den Coding-Agenten

Der Agent baut Meilenstein für Meilenstein und hält an, sobald eine der vier Entscheidungen dieses Plans berührt ist.

- **Reihenfolge:** immer nur ein Meilenstein. Er endet mit grünen Tests und einer kurzen Notiz in `docs/`.
- **Attrappen zuerst:** Mit `FAKE_MODE=1` läuft die ganze App ohne Zugangsdaten und mit Demo-Daten.
- **Kein echtes Posten in Tests:** `DRY_RUN` ist in der Entwicklung standardmäßig an.
- **Geheimnisse:** nichts im Repository und nichts in Logs. Die Datei `.env.example` bleibt aktuell.
- **Dokumentation gegenlesen:** Die API-Angaben dieses Plans haben den Stand 27.11.2026. Vor der Umsetzung prüft der Agent sie in der offiziellen Dokumentation.
- **Rückfragen:** vor einem Wechsel des Stacks, vor kostenpflichtigen Diensten und bei einem Widerspruch zwischen Plan und Dokumentation.
- **Sprache:** Code und Bezeichner auf Englisch. Die Oberfläche ist deutsch, alle Texte liegen in einem Textkatalog.
- **Zeit:** Speicherung in UTC, Anzeige in der Zeitzone des Arbeitsbereichs.
- **Schema:** jede Änderung als Alembic-Migration, dazu ein Seed-Skript für Demo-Daten.
- **Tests:** Unit-Tests für Lernmodul, Regelprüfung und Zustandswechsel. Ein End-to-End-Test deckt den Weg vom Upload bis zum Post im Probelauf ab.
- **Entscheidungen festhalten:** kurze Entscheidungsnotizen in `docs/adr/`.
- **Mobil:** Jede Seite ist bei 375 Pixel Breite bedienbar.

Diese Seiten liest der Agent vor der Umsetzung der jeweiligen Anbindung:

- Meta: Content Publishing
- Meta: Media Insights
- Meta: App Review
- Meta: Instagram API with Unified Login
- Google: Drive-Scopes
- OpenRouter: Entwicklerseite

Die Adressen stehen in [`docs/plan/README.md`](plan/README.md#offizielle-dokumentation).

## 10. Risiken und spätere Ausbaustufen

Das größte Risiko für die Nutzung durch andere liegt bei Metas App-Prüfung, das größte fachliche Risiko bei der dünnen Datenlage.

| Risiko | Gegenmaßnahme |
|---|---|
| Metas Prüfung verzögert den Zugang für fremde Konten. | Antrag nach Meilenstein 4 vorbereiten. Bis dahin läuft das eigene Konto. |
| Engagement und Verkäufe laufen auseinander. | Monatlicher Abgleich mit Shop-Besuchen und Rabattcode. Die Gewichte der Zielgröße bleiben einstellbar. |
| Wenige Posts, langsames Lernen. | Kaltstart aus der Historie, Hinweis „Lernphase“, nur deutliche Effekte ausweisen. |
| Die Saison verzerrt die Kennzahlen. | Vergleich mit dem laufenden Median statt mit festen Werten. |
| Der Instagram-Token läuft ab. | Täglicher Erneuerungsjob, E-Mail zum Neuverbinden. |
| Die Modellkosten steigen. | Monatsgrenze je Arbeitsbereich, die der Nutzer selbst setzt. |
| Der Feed wird eintönig. | Erkundungsanteil und Schutzregeln der Planung. |
| Der Betrieb für Dritte berührt Datenschutz, Auftragsverarbeitung und Plattformbedingungen. | Vor der Öffnung fachlich prüfen lassen. |

Diese Ausbaustufen sind vorgesehen, aber nicht Teil des ersten Stands:

- Reels als weiteres Format.
- Gruppenmodell: Shops teilen je Merkmal nur Anzahl, Summe und Quadratsumme der Scores. Ein hierarchisches Modell schätzt daraus gemeinsame Effekte und Abweichungen je Shop.
- Jev für die Regelprüfung mit Konfidenzwerten. Die Bildeingabe ist dort noch experimentell.
- Shop-Daten aus Shopify oder Etsy als äußerer Kontrollkreis.
- Überwachter Ordner über einen Dropbox-App-Ordner oder über Google Drive nach Googles Prüfung.
- Weitere Plattformen, zum Beispiel Pinterest.
