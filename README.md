# content-decay-tracker

Findet Seiten, die zwischen zwei Zeiträumen an organischem Traffic verloren haben –
automatisiert statt manuell durch die Search Console geklickt.

Gebaut von [cyberscale](https://www.cyberscale.io) als drittes Tool im "GSC-Toolkit"
neben [cannibalization-checker](https://github.com/cyberscaleio/cannibalization-checker)
und [price-trends](https://github.com/cyberscaleio/price-trends).

## Was es macht

Du gibst zwei Google-Search-Console-Exports aus unterschiedlichen Zeiträumen (z.B.
Q2 vs. Q3) an — das Tool vergleicht pro Seite Klicks, Impressionen, CTR und Position
und ordnet jede Seite mit Rückgang nach **absolutem Klick-Verlust** ein (nicht nach
Prozent — eine Seite, die von 10.000 auf 8.000 Klicks fällt, ist relevanter als eine,
die von 20 auf 5 fällt, auch wenn Letztere prozentual schlimmer aussieht).

Zusätzlich wird pro Seite eine grobe **Root-Cause-Einordnung** anhand der verfügbaren
Signale vorgenommen:

| Muster | Vermuteter Grund |
|---|---|
| Position deutlich schlechter + Impressionen runter | **Ranking-Verlust** |
| Position stabil, Impressionen stabil, CTR runter | **Sichtbarkeit ohne Rankingverlust** (SERP-Feature-/AI-Overview-Verdacht) |
| Position stabil, Impressionen runter | **Nachfrage-Rückgang** (Suchvolumen vermutlich gesunken) |
| Sonst | **Unklar / mehrere Faktoren** |

## Bekannte Einschränkung: "plötzlich" vs. "schleichend"

Mit nur zwei Zeitraum-Snapshots lässt sich **nicht** zuverlässig unterscheiden, ob
ein Rückgang plötzlich (z.B. Google-Update an einem bestimmten Tag) oder schleichend
über Wochen passiert ist — dafür bräuchte es eine tägliche Zeitreihe pro Seite, die
die Search-Console-UI für viele Seiten gleichzeitig nicht sinnvoll exportierbar macht.
Die Root-Cause-Einordnung sagt daher, **was** sich verändert hat (Position, Sichtbarkeit,
Nachfrage), nicht **wann**. Wer das für einzelne Verdachtsseiten genauer wissen will:
Seite in der GSC per "Seite"-Filter isolieren und den Zeitverlauf manuell im
Performance-Chart prüfen.

## Installation

```bash
pip install -r requirements.txt
```

## Nutzung

```bash
python content_decay_tracker.py period_a.csv period_b.csv
```

`period_a.csv` = älterer Zeitraum, `period_b.csv` = neuerer Zeitraum. Export-Format:
GSC-Standardansicht "Seiten" (Spalten: page/Seite, clicks/Klicks, impressions/
Impressionen, ctr, position/Position — Deutsch und Englisch werden beide erkannt).

Optionale Parameter:

```bash
python content_decay_tracker.py period_a.csv period_b.csv \
  --min-clicks 20 \
  --top 20 \
  --out full_report.csv
```

- `--min-clicks`: Mindest-Klicks in Periode A, damit eine Seite überhaupt bewertet
  wird (Default: 10) — vermeidet Rauschen bei sehr kleinen Seiten
- `--top`: Anzahl Seiten in der Konsolen-Ausgabe (Default: 30)
- `--out`: kompletten Report (alle Seiten, nicht nur Top-N) zusätzlich als CSV speichern

Mit den mitgelieferten Beispieldaten testen:

```bash
python content_decay_tracker.py period_a.example.csv period_b.example.csv
```

## Status

Frühe Version, gegen synthetische Beispieldaten getestet (siehe `*.example.csv`),
noch nicht an einem echten Projekt über mehrere Monate validiert.

## Geplant

- Klassifikations-Schwellenwerte (aktuell fest im Code: ±3 Positionen, ±15%
  Impressionen, ±20% CTR) als CLI-Parameter konfigurierbar machen
- Direkter Search-Console-API-Import statt manueller CSV-Exporte
- Optionaler dritter Modus mit täglicher Zeitreihe für echte
  "plötzlich vs. schleichend"-Erkennung

## Lizenz

MIT — siehe [LICENSE](./LICENSE).
