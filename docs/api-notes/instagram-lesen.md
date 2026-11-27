# Instagram lesen – gelesen am 2026-11-27 für M2-01

Stand der offiziellen Dokumentation zu Anmeldung, Historie und Kennzahlen. **Kein Aufruf gegen Meta** –
es gibt noch keine Meta-App und kein verbundenes Konto. Alles hier stammt aus den Seiten unten; was die
Dokumentation offen lässt oder widersprüchlich sagt, steht in Abschnitt 9 („Am echten Konto zu prüfen“).

> **Entschieden am 2026-11-27:** Die Dokumentation widersprach dem Plan beim Anmeldeweg (Abschnitt 8, Punkt 1).
> Das Dashboard der neu angelegten App bietet nur „Unified Login“ und „Facebook Login“ an. Der Auftraggeber hat
> Unified Login gewählt: `docs/adr/0005-instagram-zugang-unified-login.md`. Abschnitt 2 (Instagram Login) bleibt zum Nachlesen stehen.

## Quellen

Meta liefert die Seiten einem einfachen Abruf als Text. Alle Adressen beginnen mit
`https://developers.facebook.com/documentation/instagram-platform/` (die alten Adressen unter `/docs/…` leiten dorthin um).

| Kürzel | Seite |
|---|---|
| OV | `overview` |
| APP | `create-an-instagram-app` |
| BL | `instagram-api-with-instagram-login/business-login` |
| GS | `instagram-api-with-instagram-login/get-started` |
| MIG | `instagram-api-with-instagram-login/migration-guide` |
| UL | `instagram-api-with-unified-login` |
| UL-GS | `instagram-api-with-unified-login/get-started` |
| UL-AUTH | `instagram-api-with-unified-login/authentication` |
| UL-PERM | `instagram-api-with-unified-login/permissions` |
| UL-MIG | `instagram-api-with-unified-login/migration` |
| UL-HELP | `instagram-api-with-unified-login/eligibility-and-troubleshooting` |
| INS | `insights` |
| MINS | `reference/instagram-media/insights` |
| MEDIA | `reference/instagram-media` |
| CHILD | `instagram-graph-api/reference/ig-media/children` |
| UMEDIA | `instagram-graph-api/reference/ig-user/media` |
| USER | `instagram-graph-api/reference/ig-user` |
| OA | `reference/oauth-authorize` |
| AT | `reference/access_token` |
| RT | `reference/refresh_access_token` |
| ERR | `instagram-graph-api/reference/error-codes` |
| REVIEW | `app-review` |
| CL | `changelog` |
| FLB | <https://developers.facebook.com/documentation/facebook-login/facebook-login-for-business> |
| MANUAL | <https://developers.facebook.com/documentation/facebook-login/guides/advanced/manual-flow> |
| RATE | <https://developers.facebook.com/docs/graph-api/overview/rate-limiting> |
| GERR | <https://developers.facebook.com/docs/graph-api/guides/error-handling> |
| PAGE | <https://developers.facebook.com/docs/graph-api/results> |
| VER | <https://developers.facebook.com/docs/graph-api/guides/versioning>, <https://developers.facebook.com/docs/graph-api/changelog/versions> |

Ein Verzeichnis aller Seiten liegt unter `…/instagram-platform/llms.txt`.

## 1. Drei Anmeldewege

Meta kennt inzwischen drei Wege (OV, UL). Der Plan nennt nur den mittleren.

| | Unified Login | Instagram Login (Plan) | Facebook Login |
|---|---|---|---|
| Empfohlen für | **neue Anbindungen** | bestehende Anbindungen | bestehende, an eine Facebook-Seite gebundene |
| Nutzer meldet sich an mit | Instagram oder Facebook | Instagram | Facebook |
| Anmeldeverfahren | Facebook Login for Business | Business Login for Instagram | Facebook Login for Business |
| Token | Business Integration System User Access Token | Instagram User access token | Facebook User oder Page access token |
| Host | `graph.facebook.com` | `graph.instagram.com` | `graph.facebook.com` |
| Konto in der Adresse | Konto-ID, `/me` ist **nicht** das Konto | Konto-ID oder `/me` | Seiten-ID oder `/me` |
| Facebook-Seite nötig | nein | nein | ja |
| Unternehmensportfolio nötig | **ja** | nein | je nach Konfiguration |
| Rechte | `instagram_*` | `instagram_business_*` | `instagram_*` und Seitenrechte |
| Kennungen der App | Meta-App-ID und App-Geheimnis | Instagram-App-ID und Instagram-App-Geheimnis | Meta-App-ID und App-Geheimnis |
| Veröffentlichen, Kennzahlen | ja | ja | ja |

Aussagen zum Verhältnis der Wege:

- „The Instagram API with Unified Login is the recommended setup for new integrations. New Instagram API features are released only for this setup.“ (UL)
- „**New apps.** Newly created apps can't set up the Instagram API with Instagram Login.“ (MIG)
- Bestehende Anbindungen über Instagram Login laufen weiter: „There is no end date yet.“ (MIG), „This documentation does not announce a retirement date“ (UL-MIG).
- Dagegen steht APP, Schritt 6: Beim Hinzufügen des Produkts Instagram werde „API setup with Instagram login“ automatisch angelegt. Im Änderungsprotokoll (CL, jüngster Eintrag 30.07.2026) kommt Unified Login nicht vor. **Die Dokumentation ist hier nicht einheitlich.** Welche Einrichtung eine heute angelegte App tatsächlich anbietet, zeigt nur das App-Dashboard.

## 2. Anmeldeablauf A: Business Login for Instagram (Weg des Plans)

**Schritt 1 – Zustimmung holen** (BL, OA)

- Adresse: `https://www.instagram.com/oauth/authorize` (BL). Die Referenz OA nennt `https://api.instagram.com/oauth/authorize`. BL empfiehlt, die fertige „Embed URL“ aus dem Dashboard zu übernehmen.
- Parameter: `client_id` (Pflicht, Instagram-App-ID), `redirect_uri` (Pflicht, muss einer im Dashboard hinterlegten Adresse **genau** entsprechen; das Dashboard hängt unter Umständen einen Schrägstrich an), `response_type=code` (Pflicht), `scope` (Pflicht, durch Komma getrennt), `state` (freiwillig, kommt unverändert zurück; gedacht als Schutz gegen gefälschte Rückrufe), `force_reauth` und `enable_fb_login` (freiwillig).
- Rechte laut BL und OV: `instagram_business_basic`, `instagram_business_content_publish`, `instagram_business_manage_messages`, `instagram_business_manage_comments`. Die alten Namen ohne `instagram_` sind seit 27.01.2025 abgeschaltet (BL, CL).
- `instagram_business_manage_insights` fehlt in den Listen von BL und OV, wird aber von den Kennzahlen-Seiten verlangt (MINS, INS) und steht in APP Schritt 10 sowie in den Zuordnungstabellen von MIG und UL-PERM. Das Recht gibt es also.
- Rückkehr bei Erfolg: `redirect_uri?code=…#_`. Der Code gilt **eine Stunde** und nur einmal. Das angehängte `#_` gehört nicht zum Code (BL, OA).
- Rückkehr bei Abbruch: `error=access_denied`, `error_reason=user_denied`, `error_description=The+user+denied+your+request` (BL).

**Schritt 2 – Code tauschen** (BL)

- `POST https://api.instagram.com/oauth/access_token`, Formularfelder `client_id`, `client_secret`, `grant_type=authorization_code`, `redirect_uri` (dieselbe wie in Schritt 1), `code`.
- Antwort laut Beispiel: `{"data": [{"access_token": "…", "user_id": "…", "permissions": "recht1,recht2"}]}`. Der Token ist kurzlebig und gilt **eine Stunde** (OV, GS).
- Fehler haben hier eine eigene Form: `{"error_type": "OAuthException", "code": 400, "error_message": "Matching code was not found or was already used"}`.

**Schritt 3 – langlebigen Token holen** (BL, AT)

- `GET https://graph.instagram.com/access_token?grant_type=ig_exchange_token&client_secret=…&access_token=<kurzlebig>`. Nur vom Server aus; der kurzlebige Token muss noch gültig sein.
- Antwort: `access_token`, `token_type` (`bearer`), `expires_in` (Sekunden; Beispiele 5183944 und 5184000). Laufzeit **60 Tage**.

**Erneuern** (BL, RT)

- `GET https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token=<langlebig>`.
- Bedingungen: Der Token ist **mindestens 24 Stunden alt**, **noch nicht abgelaufen**, und das Recht `instagram_business_basic` ist erteilt. Der neue Token gilt 60 Tage ab Erneuerung.
- „Tokens that have not been refreshed in 60 days will expire and can no longer be refreshed.“ Danach bleibt nur die neue Anmeldung.

**Ohne Anmeldeablauf** (OV, GS)

- Für das eigene Konto ist kein Anmeldeablauf nötig: Im Dashboard unter „Instagram > API setup with Instagram business login“ erzeugt „Generate token“ einen langlebigen Token (60 Tage). Die Instagram-App-ID und das Geheimnis braucht man trotzdem.

## 3. Anmeldeablauf B: Unified Login (Metas Weg für neue Apps)

**Voraussetzungen** (UL-GS, UL-HELP, FLB)

- Meta-App mit dem Anwendungsfall „Manage messaging & content on Instagram“. Die App gehört einem **Unternehmensportfolio**; sonst erscheint der Reiter „API setup with Unified login“ nicht.
- HTTPS-Rücksprungadresse. UL-GS nennt außerdem „an HTTPS endpoint that can receive and verify webhook notifications“.
- Ein professionelles Instagram-Konto zum Testen („Test users aren't supported“). Im Entwicklungsmodus wird es als „Instagram Tester“ eingeladen (bis zu 50) und nimmt die Einladung in Instagram im Web an.
- FLB: Das Portfolio der App „needs to be separate from the business portfolio owned by your business client“. Zum Testen braucht der Tester eine Rolle an der App und volle Kontrolle über das Kunden-Portfolio.

**Konfiguration** (UL-GS)

- Im Dashboard entsteht eine Konfiguration mit Kennung `config_id` (kein Geheimnis). Sie legt Rechte und freizugebende Konten fest.
- `instagram_basic` und `instagram_manage_messages` sind **immer enthalten** („which are required“). Dazu wählbar unter anderem `instagram_content_publish`, `instagram_manage_comments`, `instagram_manage_insights`.
- Zuordnung der Rechte (MIG, UL-PERM): `instagram_business_basic` → `instagram_basic`, `…_content_publish` → `instagram_content_publish`, `…_manage_insights` → `instagram_manage_insights`.

**Ablauf** (UL-GS, UL-AUTH, MANUAL)

- Anmeldeadresse: `https://www.facebook.com/dialog/oauth?client_id=<Meta-App-ID>&config_id=<config_id>&redirect_uri=<…>&response_type=code`, freiwillig `display=popup` und `prompt=login` (zeigt immer beide Anmeldearten). `state` wird unverändert zurückgegeben (MANUAL).
- Der Nutzer wählt ein Unternehmensportfolio, dann das Instagram-Konto, und bestätigt.
- Abbruch: `error_reason=user_denied&error=access_denied&error_description=Permissions+error.` (MANUAL).
- Code tauschen: `GET https://graph.facebook.com/v27.0/oauth/access_token?client_id=<Meta-App-ID>&client_secret=<App-Geheimnis>&code=<code>` (UL-GS). MANUAL verlangt zusätzlich `redirect_uri`. Antwort: `access_token`, `token_type`, `expires_in` (MANUAL).
- Kennungen holen: `GET /me?fields=client_business_id` und `GET /me/assigned_instagram_accounts?fields=id,username` (braucht `instagram_basic`). **Ein Kunde kann mehrere Konten freigeben**, ein Token gilt für alle.

**Token** (UL-AUTH, FLB)

- Gehört zum Portfolio des Kunden, nicht zur Person. Ob er abläuft, legt die Konfiguration fest; Voreinstellung laut FLB: „never expire“.
- Verwalten und erneuern über `POST /<CLIENT_BUSINESS_ID>/system_user_access_tokens` (braucht `appsecret_proof` und das Recht `business_management`).
- Der Token wird ungültig, wenn der Kunde die App aus dem Portfolio entfernt oder das Konto in ein anderes Portfolio verschiebt: „stop retrying and ask your client to connect again“.

**Was postloop davon nutzt (M2-02, `adapters/instagram/`):** die Anmeldeadresse mit `client_id`, `config_id`, `redirect_uri`, `response_type=code`, `state` und `prompt=login`; den Code-Tausch mit `redirect_uri` (nach MANUAL Pflicht); `/me/assigned_instagram_accounts?fields=id,username`; das Profilbild über `/<Konto-ID>?fields=profile_picture_url` (Feld laut USER) und einen Abruf der gelieferten Adresse ohne Token. Die tägliche Prüfung fragt die Kontenliste erneut ab. Fehlt `expires_in` oder ist es 0, gilt der Token als nicht ablaufend (Annahme, siehe Abschnitt 9). Nicht genutzt: die Token-Verwaltung und `debug_token`.

**Noch nicht unterstützt** (MIG): Anmeldung über die Instagram-App (im Browser ist das Instagram-Passwort nötig); Umstellen eines privaten Kontos auf ein professionelles während der Anmeldung.

## 4. Konto

- Instagram Login: `GET https://graph.instagram.com/v27.0/me?fields=…` mit den Feldern `id` (auf die App bezogen), `user_id` (Kennung des professionellen Kontos), `username`, `name`, `account_type` (`Business` oder `Media_Creator`), `profile_picture_url`, `followers_count`, `follows_count`, `media_count` (GS).
- Unified Login: Die `id` aus `/me/assigned_instagram_accounts` ist derselbe Wert wie `user_id` oben (MIG). Felder des Kontos laut USER: `username`, `name`, `profile_picture_url`, `has_profile_pic`, `followers_count`, `follows_count`, `media_count`, `biography`, `website`. Ein Feld `account_type` nennt USER nicht.
- Privates Konto: Die Schnittstelle antwortet `(#10) Access is denied because the instagram account type is not business or creator.` (UL-HELP). Private Konten können sich nicht verbinden (MIG).
- Zugriffsstufen (OV, REVIEW): Für eigene oder selbst verwaltete Konten, die im Dashboard eingetragen sind, genügt Standard Access ohne App-Prüfung. Für fremde Konten braucht es Advanced Access mit App-Prüfung und Unternehmensverifizierung.

## 5. Historie

**Liste der Medien** (UMEDIA, GS, PAGE)

- `GET /<Konto-ID>/media`. Ohne `fields` kommen nur Kennungen.
- Grenze: „Returns a maximum of 10K of the most recently created media.“ Stories sind nicht enthalten.
- Blättern: Antwort enthält `paging.cursors.before`/`after` und `paging.next`. `limit` gibt die Seitengröße vor. **Ende ist erreicht, wenn `next` fehlt** – nicht, wenn eine Seite kürzer oder leer ist. Cursor nicht speichern, sie werden ungültig (PAGE).
- Zeitfilter `since`/`until` (Unix-Zeit) werden unterstützt (UMEDIA).
- Recht: `instagram_business_basic` bzw. `instagram_basic` (MEDIA; die Tabelle in UMEDIA nennt nur die Facebook-Variante).

**Felder eines Mediums** (MEDIA)

- `id`, `caption`, `media_type` (`CAROUSEL_ALBUM`, `IMAGE`, `VIDEO`), `media_product_type` (`AD`, `FEED`, `STORY`, `REELS`), `media_url`, `permalink`, `shortcode`, `thumbnail_url` (nur `VIDEO`), `timestamp` (ISO 8601 in UTC, Beispiel `2019-09-26T22:36:43+0000`), `username`, `owner`, `alt_text`, `like_count`, `comments_count`, `is_comment_enabled`, `is_ai_generated`.
- Bei `caption` und `media_product_type` steht in der Feldtabelle der Zusatz „Available for Instagram API with Facebook Login only.“ Ob er das ganze Feld meint, ist unklar (Abschnitt 9).
- Texte enthalten das Zeichen `@` nur unter Bedingungen: „Captions don't include the `@` symbol unless the app user is also able to perform admin-equivalent tasks on the app.“
- `like_count` fehlt, wenn der Inhaber die Zahl der Likes verborgen hat und das Feld über einen anderen Endpunkt oder Felderweiterung abgefragt wird. `comments_count` zählt Antworten mit, aber nicht die Kommentare an einzelnen Karussell-Bildern.
- `saved_count`, `shares_count`, `reposts_count` gibt es nur mit Facebook Login. Für postloop kommen diese Werte aus den Kennzahlen (Abschnitt 6).

**Bild-Adressen**

- Die Dokumentation nennt **keine Gültigkeitsdauer** für `media_url`. OV sagt nur: Die Adresse liefert nichts mehr, „when the content has been deleted or has expired“. Der Plan lädt Bilder sofort herunter; das passt.
- Seit 30.07.2026 fehlt `media_url` bei Videos mit geschützter Musik (CL, MEDIA). Bilder und Karussell-Container sind nicht betroffen, einzelne Videos in einem Karussell können es sein. `media_url` ist also als freiwilliges Feld zu behandeln.

**Karussells** (CHILD, MEDIA)

- `GET /<Medien-ID>/children` liefert die enthaltenen Medien als Liste. Felder wie `permalink` gibt es an den Kindern nicht; `caption` gibt es nur am Karussell selbst.
- Die Dokumentation sagt nicht, ob die Liste in der Reihenfolge des Karussells kommt (Abschnitt 9).

## 6. Kennzahlen

`GET /<Medien-ID>/insights?metric=<Liste>` (MINS). Rechte: `instagram_business_basic` und `instagram_business_manage_insights` bzw. `instagram_basic` und `instagram_manage_insights`. Der Zeitraum ist immer `lifetime` und nicht wählbar.

**Welche Kennzahl es für welchen Typ gibt** (MINS)

| Kennzahl | Beitrag im Feed (`FEED`) | Reel (`REELS`) | Anmerkung |
|---|---|---|---|
| `reach` | ja | ja | „Metric is estimated.“ |
| `saved` | ja | ja | |
| `shares` | ja | ja | |
| `likes` | ja | ja | nur organisch |
| `comments` | ja | ja | nur organisch |
| `views` | ja | ja | „Metric in development.“ |
| `total_interactions` | ja | ja | „Metric in development.“ |
| `reposts` | ja | ja | neu seit 03.12.2025 (CL) |
| `profile_visits` | ja | **nein** | |
| `profile_activity` | ja | **nein** | Aufschlüsselung `action_type` möglich |
| `follows` | ja | **nein** | |

Alle neun Kennzahlen des Plans (`reach`, `saved`, `shares`, `likes`, `comments`, `views`, `profile_visits`, `profile_activity`, `follows`) gibt es für Beiträge im Feed. Die fünf Bausteine des Scores sind damit vorhanden.

**Veraltet** (MINS, CL)

- `impressions`: für Medien ab dem 02.07.2024 abgeschaltet, Anfragen dafür liefern einen Fehler. Ebenso `plays`, `clips_replays_count`, `ig_reels_aggregated_all_plays_count` (CL, 21.01.2025).
- `engagement` und alle `carousel_album_*`-Kennzahlen: abgeschaltet seit 11.12.2023 (CL, 12.09.2023). Das Beispiel in INS verwendet noch `engagement` und `impressions` und ist überholt.

**Fehlende Werte, Verzögerung, Aufbewahrung** (MINS)

- „If insights data you are requesting does not exist or is currently unavailable, the API returns an empty data set instead of `0`.“ Ein fehlender Wert bleibt also leer – das passt zu Regel 6.
- „Data used to calculate metrics can be delayed up to 48 hours.“ Entspricht dem Plan.
- „Metrics data is stored for up to 2 years.“ **Für ältere Beiträge gibt es keine Kennzahlen mehr.**
- `likes`, `comments`, `views` zählen nur organische Reaktionen, nicht die auf Anzeigen mit demselben Beitrag.
- Eine Mindestgröße des Kontos nennt die Dokumentation für Medien-Kennzahlen nicht. (Für Stories gibt es eine, für Konto-Kennzahlen eine Grenze von 100 Followern; beides nutzt postloop nicht.)
- Wird `breakdown` zusammen mit einer Kennzahl angefragt, die keine Aufschlüsselung kennt, scheitert die ganze Anfrage mit „An unknown error has occurred.“ Deshalb `breakdown` gar nicht oder nur in einer eigenen Anfrage für `profile_activity` verwenden.

**Form der Antwort:** `{"data": [{"name": "reach", "period": "lifetime", "values": [{"value": 13}], "title": "…", "description": "…", "id": "<Medien-ID>/insights/reach/lifetime"}]}`.

## 7. Karussells und Kennzahlen (offene Frage aus `SPEC.md` Abschnitt 7)

- Für einzelne Bilder eines Karussells gibt es keine Kennzahlen: „Insights data is not available for any media within an Instagram Media album.“ (MINS)
- Zum Karussell als Ganzem sagt die Dokumentation **nichts Ausdrückliches**. Die Kennzahlen-Tabelle ordnet nach `FEED`, `REELS` und `STORY`, nicht nach `CAROUSEL_ALBUM`. Die früheren eigenen Karussell-Kennzahlen wurden 2023 zugunsten der allgemeinen abgeschaltet (CL), was dafür spricht, dass die allgemeinen Kennzahlen am Karussell funktionieren.
- **Die Frage bleibt offen** und wird wie geplant an einem echten Karussell geprüft (M2-05/M2-06).

## 8. Abweichungen vom Plan

1. **Anmeldeweg (Entscheidung des Auftraggebers).** `SPEC.md` Abschnitt 4 verlangt „Business Login for Instagram“ mit `instagram_business_*`-Rechten. Laut MIG können neu angelegte Apps diesen Weg nicht mehr einrichten; Meta empfiehlt für neue Anbindungen Unified Login. Die Dokumentation ist dabei nicht einheitlich (Abschnitt 1). Unified Login ändert:
   - Host `graph.facebook.com` statt `graph.instagram.com`, Rechte `instagram_basic`/`instagram_content_publish`/`instagram_manage_insights` – und `instagram_manage_messages` ist zwingend dabei, obwohl postloop keine Nachrichten liest.
   - Der Nutzer braucht ein Unternehmensportfolio und wählt es bei der Anmeldung aus. Das ist ein Schritt mehr für Shops ohne IT-Kenntnisse.
   - `/me` ist nicht das Konto. Jeder Aufruf braucht die Konto-ID; `get_account(token)` und `list_media(token, after)` aus `ARCHITEKTUR.md` Abschnitt 5 bekämen einen Parameter dazu. Ein Kunde kann mehrere Konten freigeben; der Plan erlaubt genau eines je Arbeitsbereich.
   - Der Token läuft in der Voreinstellung nicht ab. Der tägliche Lauf `refresh_instagram_tokens` würde zu einer Prüfung, ob der Token noch gilt.
2. **Namen der Umgebungsvariablen.** `META_APP_ID`/`META_APP_SECRET` passen zu Unified Login. Bei Instagram Login sind es die Instagram-App-ID und das Instagram-App-Geheimnis, die im Dashboard an anderer Stelle stehen als die Meta-App-ID (OV, BL).
3. **Kennzahlen nur zwei Jahre.** Importierte Beiträge, die älter als zwei Jahre sind, kommen ohne Kennzahlen und damit ohne Score. Der Import muss damit umgehen; die Seite „Machbarkeit“ sollte sagen, wie viele Beiträge deshalb fehlen.
4. **Texte ohne `@`.** Importierte Texte können Erwähnungen ohne `@` enthalten. Betrifft den Abgleich gegen Doppelposts in M4 (`ARCHITEKTUR.md` Abschnitt 8), der Texte vergleicht.
5. **Obergrenze 10.000 Medien** in der Historie. Für kleine Shops ohne Bedeutung, gehört aber in den Import als bekannte Grenze.
6. **`media_url` kann fehlen** (Videos mit geschützter Musik). Betrifft Reels und Videos in Karussells; der Import darf daran nicht scheitern.
7. **Token-Erneuerung bei Instagram Login** frühestens nach 24 Stunden. Der tägliche Lauf darf einen frisch erstellten Token nicht als Fehler werten.

Keine Abweichung: die Rechte für Kennzahlen, die neun Kennzahlen, die Verzögerung von 48 Stunden, leere statt erfundener Werte, sofortiges Herunterladen der Bilder.

## 9. Am echten Konto zu prüfen

Diese Punkte lässt die Dokumentation offen oder widersprüchlich. Sie gehören in die Übergabe von M2-02, M2-03 und M2-06.

- ~~Welche Einrichtung bietet das Dashboard einer neu angelegten App an?~~ Geklärt am 2026-11-27 durch den Auftraggeber: „Unified Login“ und „Facebook Login“, nicht „Instagram Login“.
- Wie sieht die Antwort des Code-Tauschs bei einem nicht ablaufenden Token aus: fehlt `expires_in`, oder ist es 0?
- Liefert das Karussell als Ganzes Kennzahlen (Abschnitt 7)?
- Kommen `caption` und `media_product_type` auch ohne Facebook Login?
- Kommt die Liste aus `/children` in der Reihenfolge des Karussells?
- Hat die Antwort des Code-Tauschs (Instagram Login) wirklich die Hülle `{"data": [ … ]}`? Dasselbe Beispiel in GS für `/me`. Der Adapter sollte beide Formen annehmen.
- Was antwortet die Schnittstelle, wenn eine Kennzahl für den Medientyp nicht existiert (zum Beispiel `profile_visits` an einem Reel): Fehler für die ganze Anfrage oder nur ein fehlender Eintrag?
- Unified Login mit eigenem Konto: Reicht ein einziges Unternehmensportfolio für App und Konto, obwohl FLB getrennte Portfolios verlangt? Ist der Webhook-Endpunkt Pflicht, wenn man keine Webhooks nutzt?

## 10. Aufrufgrenzen, Fehlercodes, Version

**Aufrufgrenzen** (OV, RATE)

- Alle genutzten Endpunkte fallen unter die „Business Use Case“-Grenze. Je Paar aus App und Konto: `Aufrufe in 24 Stunden = 4800 × Zahl der Impressionen` des Kontos in den letzten 24 Stunden (gleitendes Fenster). Einen Sockelwert nennt die Dokumentation nicht.
- Antworten tragen den Kopf `X-Business-Use-Case-Usage` mit `call_count`, `total_cputime`, `total_time` (jeweils Prozent des Erlaubten), `type` und `estimated_time_to_regain_access` (Minuten).
- Bei Überschreitung: Fehlercode `80002` (Instagram); allgemein auch `4`, `17`, `32`, `613`. Empfehlung: sofort aufhören zu rufen, weitere Aufrufe verlängern die Sperre.
- Bedarf des Imports grob: ein Aufruf je Seite der Medienliste, einer je Karussell für die Kinder, einer bis zwei je Beitrag für Kennzahlen.

**Fehler** (GERR, ERR)

- Form: `{"error": {"message", "type", "code", "error_subcode", "error_user_title", "error_user_msg", "fbtrace_id"}}`, bei Instagram-Fehlern zusätzlich `is_transient`.
- `190` oder Typ `OAuthException` ohne Untercode: Token abgelaufen, widerrufen oder ungültig → neu verbinden. Untercodes `463` (abgelaufen), `467` (ungültig), `458` (Nutzer hat die App nicht oder nicht mehr verbunden).
- `10` und `200`–`299`: Recht fehlt oder wurde entzogen → neu verbinden mit Erklärung.
- `1`, `2`: vorübergehende Störung → später wiederholen. `4`, `17`, `341`, `80002`: Aufrufgrenze → warten. `368`: vorübergehend gesperrt.
- Die Instagram-eigene Fehlerliste (ERR) betrifft fast nur das Veröffentlichen und gehört zu M4-01.

**Version** (MINS, MEDIA, VER)

- Die Referenzseiten nennen `v27.0` als neueste Version. Die Versionstabelle führt erst `v26.0` (29.07.2026); das Erscheinungsdatum von `v27.0` war nicht zu finden.
- Jede Version bleibt mindestens zwei Jahre nutzbar. Aufrufe ohne Version nehmen die im Dashboard eingestellte; Meta empfiehlt, die Version immer anzugeben. postloop schreibt sie in jeden Aufruf.

## 11. Was der Mensch für die Meta-App braucht

Aus APP, UL-GS und MIG; gilt für das eigene Konto ohne App-Prüfung.

- Ein Meta-Entwicklerkonto und eine App vom Typ „Business“ mit dem Produkt Instagram.
- Das eigene Instagram-Konto ist ein professionelles Konto (Business oder Creator) und im Dashboard der App eingetragen bzw. als „Instagram Tester“ eingeladen.
- Für Unified Login zusätzlich: ein Unternehmensportfolio, dem die App gehört, und eine Konfiguration mit `config_id`.
- Für den Anmeldeablauf: eine HTTPS-Rücksprungadresse, im Dashboard hinterlegt. Ohne Anmeldeablauf lässt sich im Dashboard ein Token für das eigene Konto erzeugen (bei Instagram Login 60 Tage gültig).
- App-Kennung und App-Geheimnis kommen in die Umgebung, nie ins Repository.
