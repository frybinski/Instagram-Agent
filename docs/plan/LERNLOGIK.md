# Lernlogik: Rechenvorschrift

Dieses Dokument macht `docs/SPEC.md` Abschnitt 7 so genau, dass zwei Agenten dasselbe bauen.
Alles hier liegt in `postloop/learning/` und ist reines Python: keine Datenbank, kein Netz, keine Uhr.
Die aktuelle Zeit und der Zufallsgenerator (`numpy.random.Generator`) werden übergeben.

Zahlen, die als Konstante auftauchen, stehen gesammelt in `learning/config.py` (`LearningConfig`,
unveränderliche Dataclass mit diesen Standardwerten), nicht verstreut im Code.

## 1. Merkmalsschema (Version 1)

| Merkmal (`feature`) | Werte (`value`) | Deutsch in der Oberfläche |
|---|---|---|
| `format` | `single`, `carousel` | Einzelbild, Karussell |
| `motif` | `product_cutout`, `product_in_room`, `in_use`, `making`, `detail`, `person`, `set` | Produkt freigestellt, Produkt im Raum, in Benutzung, Herstellung, Detail, Person, Set |
| `hook` | `question`, `benefit`, `story`, `occasion` | Frage, Nutzen, Geschichte, Anlass |
| `time_slot` | `morning`, `midday`, `evening` | morgens, mittags, abends |
| `weekday_type` | `weekday`, `weekend` | Werktag, Wochenende |

- Das Schema ist ein Datenobjekt mit Versionsnummer (`learning/schema.py`). Die Reihenfolge der Werte in der
  Tabelle ist die „Schemareihenfolge“ und entscheidet bei Gleichstand.
- `time_slot` aus der Ortszeit des Arbeitsbereichs: `morning` 05:00–10:59, `midday` 11:00–15:59, `evening` 16:00–04:59.
- `weekday_type`: Montag bis Freitag `weekday`, Samstag und Sonntag `weekend` (Ortszeit, Feiertage bleiben unberücksichtigt).
- `motif` eines Posts ist das Motiv des ersten Bildes.
- Reels (`format = reel`) kommen nur bei importierten Posts vor und gehen nicht ins Lernen ein.
- Die Umrechnung von Zeitpunkt und Zeitzone in `time_slot`/`weekday_type` passiert im Service, der die
  Merkmale einfriert (`post_feature`). Das Lernmodul bekommt fertige Merkmalswerte.

## 2. Score

Eingabe je Post: `post_id`, `published_at` (UTC), `cohort` (`day7` oder `lifetime`) und die Kennzahlen
`reach`, `saved`, `shares`, `profile_visits`, `comments`, `likes` – jede darf `None` sein.

- `day7`: von der App gemessene Posts (Messung am Tag 7), auch importierte Posts, die beim Import jünger als 7 Tage waren.
- `lifetime`: importierte ältere Posts mit Gesamtwerten.

Die beiden Gruppen werden **getrennt** normiert.

**Schritt 1 – Log-Rate.** Für Komponente `k` aus (`saved`, `shares`, `profile_visits`, `comments`, `likes`):

```text
l_k = ln( (x_k + 0.5) / (reach + 1) )
```

Die Glättung verhindert `ln(0)`. Ist `reach` leer oder ≤ 0, hat der Post keinen Score. Ist `x_k` leer, fehlt die Komponente.

**Schritt 2 – Vergleichsfenster.**

- `day7`: die bis zu 30 Posts derselben Gruppe, die unmittelbar **vor** dem Post veröffentlicht wurden.
  Sind das weniger als 10, wird mit den zeitlich nächsten späteren Posts auf 10 aufgefüllt.
- `lifetime`: die 30 zeitlich nächstgelegenen Posts derselben Gruppe (früher oder später), ohne den Post selbst.
  Bei gleichem Abstand zuerst der frühere.
- Enthält das Fenster weniger als 10 Posts, hat der Post **keinen** Score (zu wenig Vergleich).

**Schritt 3 – Normierung je Komponente.** Über die Fensterposts mit vorhandenem Wert:

```text
med_k    = Median der l_k
spread_k = Mittelwert von |l_k − med_k|         (mittlere absolute Abweichung vom Median)
z_k      = clip( (l_k − med_k) / max(spread_k, 0.05), −4, 4 )
```

Haben weniger als 5 Fensterposts einen Wert für `k`, gilt die Komponente für diesen Post als fehlend.

**Schritt 4 – Gewichtete Summe.** Gewichte `w`: `saved` 0.3, `shares` 0.3, `profile_visits` 0.2, `comments` 0.1,
`likes` 0.1 (je Arbeitsbereich einstellbar).

```text
score = Summe(w_k · z_k über vorhandene k) / Summe(w_k über vorhandene k)
```

Haben die vorhandenen Komponenten zusammen weniger als die Hälfte des Gesamtgewichts, hat der Post keinen Score.

**Ausgabe:** je Post `score` (oder `None` mit Grund) und das Fenster (Anzahl, frühester und spätester Zeitpunkt).
Die Funktion ist rein und rechnet immer alle Posts eines Arbeitsbereichs neu; das Ergebnis überschreibt `post_score`.

*Annahmen des Planers: Glättung 0.5/1, Untergrenze 0.05, Begrenzung auf ±4, Mindestfenster 10, Auffüllen im Kaltstart.*

## 3. Modell

Additives bayessches lineares Modell auf dem Score. Eingabe: bewertete Posts mit `score`, `published_at`,
`cohort` und Merkmalswerten; außerdem `now`.

**Gewicht eines Posts:**

```text
alter_tage = (now − published_at) in Tagen, mindestens 0
w_i = 0.5 ** (alter_tage / 90) · c_i        mit c_i = 0.5 für lifetime (einstellbar), sonst 1
```

**Designmatrix `X`:** eine Spalte je Merkmalswert (18 Spalten in Schema 1) plus eine Konstante.
Eine Zeile hat je Merkmal eine 1 beim zutreffenden Wert. Fehlt einem Post ein Merkmal, bleiben dessen Spalten 0.

**Prior:** Effekte `~ N(0, 0.25)` (Standardabweichung 0.5), Konstante `~ N(0, 1)`. `P0` ist die diagonale Präzisionsmatrix dazu.

**Schätzung** (mit `W = diag(w)`), Rauschvarianz `s2` als Plug-in in drei Durchläufen, Start `s2 = 0.5`:

```text
L  = Xᵀ W X / s2 + P0
m  = L⁻¹ · (Xᵀ W y / s2)
s2 = (4 · 0.5 + Summe(w_i · (y_i − x_i·m)²)) / (4 + Summe(w_i))
```

Danach `L` und `m` einmal mit dem letzten `s2` berechnen. `S = L⁻¹` ist die Kovarianz.

**Zentrierung je Merkmal.** Damit „besser/schlechter“ sich auf den Durchschnitt des Merkmals bezieht:
Für ein Merkmal mit `k` Werten ist `C = I − (1/k)·1·1ᵀ`. Effekt-Mittelwerte `e = C · m_g`,
Effekt-Kovarianz `C · S_gg · Cᵀ` (`m_g`, `S_gg`: Ausschnitt des Merkmals). Die Varianz eines Merkmalswerts ist das Diagonalelement.

**Wirksame Anzahl:** `n_eff(v) = Summe der w_i` über Posts mit dem Wert `v`.

**Ausgabe (`Posterior`):** Schema-Version, je Merkmalswert `mean`, `variance`, `n_eff`; außerdem `n_scored`
(Anzahl bewerteter Posts, ungewichtet), `s2`. Der Service schreibt daraus `feature_posterior`.
Das Modell wird immer vollständig aus allen bewerteten Posts neu geschätzt, nie fortgeschrieben.

## 4. Worte für die Auswertung

`p = Φ(mean / sqrt(variance))` ist die Wahrscheinlichkeit, dass der Effekt über dem Durchschnitt liegt.

| Bedingung | Wort |
|---|---|
| `n_eff < 3` | unklar |
| `p ≥ 0.95` | deutlich besser |
| `0.80 ≤ p < 0.95` | eher besser |
| `0.20 < p < 0.80` | unklar |
| `0.05 < p ≤ 0.20` | eher schlechter |
| `p ≤ 0.05` | deutlich schlechter |

Das Lernmodul liefert einen Aufzählungswert; der deutsche Text kommt aus dem Textkatalog.
*Annahme A5: „deutlich schlechter“ ergänzt die vier Worte der Spezifikation.*

## 5. Planung

Reine Funktion `plan_week(request, rng) -> PlanResult`.

**Eingabe:**

- Woche (Montag bis Sonntag, Ortszeit), `posts_per_week`, bevorzugte Wochentage, Uhrzeit je Zeitfenster
  (Standard 08:00, 12:30, 18:30)
- verfügbare Einzelbilder (`asset_id`, `motif`, hochgeladen am, zuletzt verwendet am) und Serien (`series_id`, 2 bis 10 `asset_ids`, `motif` des ersten Bildes)
- die Posts der letzten 60 Tage und alle offenen Posts (nicht `rejected`, `expired`) mit Termin, Bildern, Merkmalen, Erkundungskennzeichen
- `Posterior`, `learn_carousels`, Konfiguration

**Zulässigkeit:**

- Ein Bild ist zulässig, wenn es ein Motiv hat und in den 60 Tagen vor dem Termin in keinem Post vorkommt
  (Zustände `rejected`, `expired` zählen nicht) und in keinem offenen Vorschlag steckt. Eine Serie ist zulässig, wenn alle ihre Bilder es sind.
- Freie Termine: zuerst bevorzugte Wochentage ohne Post, dann – falls nötig – die übrigen Tage. Höchstens ein Post je Tag.
- Anzahl neuer Vorschläge: `posts_per_week` minus bereits vorhandene offene oder veröffentlichte Posts dieser Woche, nie darüber.
- Motivfolge: In der zeitlich geordneten Folge aus vorhandenen und neuen Posts stehen nie drei gleiche Motive hintereinander.

**Kandidat:** (Bild oder Serie) × Termin × Einstieg (`hook`). Daraus ergeben sich alle fünf Merkmalswerte.

**Ablauf je Vorschlag** (wiederholt, bis die Anzahl erreicht oder kein Kandidat mehr zulässig ist):

1. **Lernphase** (`n_scored < 20`): Wähle den zulässigen Kandidaten, dessen Merkmalswerte bisher am seltensten
   vorkamen (Summe der Häufigkeiten in den letzten 30 Posts plus den schon gewählten). Gleichstand entscheidet `rng`.
   Begründung `learning_phase`. Weiter bei Schritt 5.
2. **Ziehen:** Für jeden Merkmalswert `theta_v ~ N(mean_v, variance_v)`, unabhängig, neu je Vorschlag.
   Wert eines Kandidaten = Summe seiner fünf `theta`. Ist `learn_carousels` aus, zählt `format` nicht mit.
3. **Erkundung:** Liegen seit dem letzten Erkundungspost (vorhandene und neu gewählte Posts) schon vier
   Posts ohne Erkundung, ist dieser Vorschlag ein Erkundungspost: Bestimme den Merkmalswert mit dem kleinsten
   `n_eff`, den mindestens ein zulässiger Kandidat hat (Gleichstand: Schemareihenfolge), und beschränke die
   Kandidaten auf diesen Wert. `is_exploration = true`, Begründung `exploration(feature, value)`.
4. **Auswahl:** Der zulässige Kandidat mit dem höchsten Wert gewinnt. Verletzt er die Motivfolge, der nächstbeste.
   Kandidaten mit denselben Merkmalswerten unterscheiden sich nur im Bild: Dann gewinnt das nie verwendete,
   sonst das am längsten nicht verwendete, zuletzt das früher hochgeladene Bild.
   Begründung (außer bei Erkundung): bis zu zwei seiner Merkmalswerte mit dem höchsten Effekt-Mittelwert,
   deren Wort nicht „unklar“ ist → `strong_features([...])`; gibt es keine, `no_clear_signal`.
5. **Nachführen:** Bild(er) und Tag entfernen, Folge und Zähler aktualisieren.

**Ausgabe:** Liste der Vorschläge (`asset_ids`, `format`, `scheduled_at`, `hook`, Merkmale, `is_exploration`,
Begründungsdaten) und – wenn weniger Vorschläge möglich waren – ein Grund (`no_assets`, `no_slots`).
Den Satz „Warum dieser Post“ bildet der Service aus den Begründungsdaten und dem Textkatalog.

## 6. Simulation (Abnahme für Meilenstein 5)

`learning/simulation.py` erzeugt künstliche Posts mit bekannten Effekten. Der Score eines Posts ist die
Summe der wahren Effekte seiner Merkmalswerte plus Rauschen `N(0, 0.15²)`.

**Wahre Effekte:**

| Merkmal | Werte und Effekte |
|---|---|
| `format` | `single` −0.2, `carousel` +0.2 |
| `motif` | `product_cutout` −0.6, `detail` −0.4, `set` −0.2, `product_in_room` 0.0, `person` +0.2, `in_use` +0.4, `making` +0.6 |
| `hook` | `occasion` −0.3, `benefit` −0.1, `question` +0.1, `story` +0.3 |
| `time_slot` | `morning` −0.2, `midday` 0.0, `evening` +0.2 |
| `weekday_type` | `weekday` −0.1, `weekend` +0.1 |

**Test A – Rangfolge (harte Abnahme).** 200 Posts, einer je Tag über die 200 Tage vor `now`, Merkmalswerte
gleichverteilt zufällig, alle `day7`. Für jeden der Startwerte 0 bis 19 gilt:

- In jedem Merkmal stimmt die Rangfolge der geschätzten Effekt-Mittelwerte mit der wahren Rangfolge überein.
- Jeder geschätzte Effekt weicht höchstens 0.15 vom wahren (zentrierten) Effekt ab.

**Test B – geschlossener Kreis.** Start ohne Historie. 40 Wochen mit je 5 Posts (200 Posts), alle Wochentage
erlaubt: `plan_week` schlägt aus einem großen künstlichen Bildvorrat (alle Motive, Einzelbilder und Serien)
Posts vor, die Simulation liefert den Score, nach jeder Woche wird neu geschätzt. Für die Startwerte 0 bis 4
gilt: Der mittlere wahre Erwartungswert (Summe der wahren Effekte, ohne Rauschen) der Posts 101 bis 200
beträgt mindestens 0.6. Eine Zufallsauswahl läge bei etwa 0, das erreichbare Maximum unter den Schutzregeln
bei etwa 1.2. Zusätzlich: Die Schutzregeln wurden in keiner Woche verletzt, und nach der Lernphase war
mindestens jeder fünfte Vorschlag ein Erkundungspost.

**Test C – Score aus Rohwerten.** Künstliche Kennzahlen mit bekanntem Zusammenhang; geprüft werden die
Sonderfälle aus Abschnitt 2 (leere Werte, `reach = 0`, zu kleines Fenster, getrennte Gruppen).

Die Parameter der Simulation sind Teil der Abnahme. Besteht ein Test nicht, ist das Modell falsch –
dann wird der Fehler gesucht und nicht das Rauschen gesenkt, der Abstand vergrößert oder ein Startwert gestrichen.

## 7. Machbarkeit (Meilenstein 2)

`learning/feasibility.py`, ebenfalls rein. Eingabe: bewertete Posts mit Merkmalswerten. Ausgabe je Merkmal:

- je Wert: Anzahl, Median, unteres und oberes Quartil des Scores
- Anteil der Streuung zwischen den Werten: `eta² = QS_zwischen / QS_gesamt`
- Permutationstest (2000 Permutationen der Zuordnung, fester Startwert): Anteil der Permutationen mit `eta²` ≥ dem beobachteten
- Urteil als Aufzählungswert: `clear` (p < 0.05 und eta² ≥ 0.10), `weak` (p < 0.20), sonst `none`

Werte mit weniger als 3 Posts werden ausgewiesen, aber aus Test und `eta²` herausgelassen.
