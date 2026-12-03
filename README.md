# trailstop-analyzer

Interaktive Risikoanalyse für Trailing Stops. Nach Eingabe einer ISIN sucht die App das Wertpapier, lädt die Kurshistorie und berechnet, **wie weit unter dem Kurs ein Trailing Stop liegen sollte**, damit er innerhalb eines gewählten Zeitraums *nicht* auslöst (Standard: 95 % Wahrscheinlichkeit über die nächsten 10 Börsentage).

Statt sich nur auf eine Volatilitätsformel zu stützen, **simuliert die App zehntausende Kurspfade** mit drei Modellen (Markov-Kette, historischer Block-Bootstrap, geometrische Brownsche Bewegung) und prüft den Stop auf jedem Pfad, einschließlich Tageshoch und Tagestief. Zur Nachvollziehbarkeit stehen die geschlossenen Formeln direkt neben den Simulationen.

Die Ausgabe folgt vier Abschnitten:

| Abschnitt | Inhalt |
|---|---|
| **I. Ausgangsdaten** | Aktueller Kurs, Jahresvolatilität (1 Jahr und Modellhistorie), reales 52-Wochen-Hoch/-Tief, realer 1-Jahres-Max-Drawdown (Schlusskurse und Hoch→Tief) |
| **II. Herleitung** | Wurzel-T-Skalierung der Volatilität, Reflexionsprinzip (Pfad-Faktor 2), Formel für den nachlaufenden Stop (Lévy), simulierter Stop-Abstand je Modell, empfohlener Abstand und erster Stop-Kurs |
| **III. Gegenrechnungen** | Halbwertszeit (Tage, bis der Stop mit 50 % Wahrscheinlichkeit erreicht ist), Abgleich mit dem realen 1-Jahres-Max-Drawdown, Wahrscheinlichkeit, diesen Drawdown innerhalb eines Jahres erneut zu erreichen |
| **IV. Strategisches Fazit** | Tabelle: berechneter Abstand sowie gerundeter Abstand ±1/±2 Prozentpunkte mit Stop-Kurs, Auslösewahrscheinlichkeit und Halbwertszeit, CSV-Download |

Wie die Zahlen hergeleitet werden, ist in [docs/METHODIK.md](docs/METHODIK.md) beschrieben.

> Statistische Modellrechnung auf Basis historischer Kurse, keine Anlageberatung.

---

## Einrichtung

### Mit uv

Installiere [uv](https://docs.astral.sh/uv/) und Python 3.12 oder neuer. Im Projektordner installierst du die Laufzeitabhängigkeiten mit:

```powershell
uv sync --locked
```

Für Entwicklung und Tests:

```powershell
uv sync --locked --extra dev
```

### Alternativ: Conda

Für diese Option benötigst du [Miniconda/Anaconda](https://docs.conda.io/). Die Umgebung liegt im Projektordner (`.conda/`).

```powershell
conda env create -p .\.conda -f environment.yml
```

Die Conda-Umgebung braucht etwa 1–1,5 GB Speicherplatz.

## App starten

```powershell
uv run --locked streamlit run app.py
```

Die App öffnet sich unter http://localhost:8501.

Für Conda:

```powershell
.\.conda\python.exe -m streamlit run app.py
```

## Tests ausführen

```powershell
uv run --locked --extra dev pytest -q tests
```

Für Conda:

```powershell
.\.conda\python.exe -m pytest -q tests
```

## Entwicklungsaufgaben

Installiere [just](https://just.systems/) sowie die Entwicklungsabhängigkeiten:

```powershell
uv sync --locked --extra dev
```

Die verfügbaren Aufgaben lassen sich mit `just` anzeigen:

```powershell
just
```

```powershell
just build  # Erstellt Wheel und Source-Distribution in dist/
just test   # Führt die pytest-Tests aus
just pdoc   # Erstellt die API-Dokumentation in api-doc/
just lint   # Prüft den Code mit Ruff
```

---

## Bedienung

### 1. Wertpapier wählen (Seitenleiste)

- **ISIN** – z. B. `IE00B4L5YC18`. Format und Prüfziffer werden geprüft.
- **Börsenplatz / Ticker** – alle zur ISIN gefundenen Listings, nach Präferenz sortiert (zuerst Xetra, dann andere deutsche Börsen, Euro-Börsen, Rest). Liefert ein Listing keine verwertbaren Daten, nimmt die App automatisch das nächste und zeigt einen Hinweis.
- **Ticker manuell** – beliebiges Yahoo-Finance-Symbol (z. B. `EUNM.DE`), falls die Suche das falsche Wertpapier findet.
- **CSV hochladen** – eigene Kursdatei statt ISIN (siehe [CSV-Format](#csv-format)).

### 2. Analyseparameter einstellen

| Einstellung | Standard | Bedeutung |
|---|---|---|
| Sicherheitsniveau | 0,95 | Wahrscheinlichkeit, dass der Stop im Zeitraum **nicht** auslöst |
| Überwachungszeitraum | 10 | Zeitraum in Börsentagen |
| Historie für Modelle | 3 Jahre | Kurshistorie für Markov-Kette und Bootstrap sowie für die Vola „Modellhistorie“ |
| Vola-Basis | 1 Jahr | Volatilität für die Formeln und die GBM-Simulation: letztes Jahr oder gesamte Modellhistorie |
| Leitmodell | Markov-Kette | Modell, das den empfohlenen Stop-Abstand bestimmt (jede Simulation und jede Formel wählbar) |
| Markttrend | Ohne Trend | *Ohne Trend*: reiner Zufallspfad (historische Durchschnittsrendite entfernt). *Historischer Trend*: Durchschnittsrendite bleibt erhalten |

**Simulationseinstellungen** (aufklappbar):

| Einstellung | Standard | Bedeutung |
|---|---|---|
| Anzahl Pfade | 10 000 | Simulierte Pfade je Modell |
| Simulationslänge | 504 Tage | Länge jedes Pfads; längere Halbwertszeiten erscheinen als „> 504“ |
| Markov-Zustände | 5 | Anzahl der Renditeklassen (Zustände) der Markov-Kette |
| Mittlere Blocklänge | 5 Tage | Durchschnittliche Blocklänge im Bootstrap |
| Zufalls-Seed | 42 | Fester Startwert, damit Ergebnisse reproduzierbar sind |

Jede Änderung berechnet die Seite neu. Simulationsergebnisse werden zwischengespeichert: Leitmodell oder Sicherheitsniveau zu wechseln geht sofort; Änderungen an Historie, Pfadanzahl oder Modelleinstellungen starten die Simulation neu (einige Sekunden).

### 3. Ergebnisse lesen

- **Obere Kennzahlen:** empfohlener Trailing-Abstand, erster Stop-Kurs, Auslösewahrscheinlichkeit im Zeitraum, Halbwertszeit.
- **Tabelle in Abschnitt II:** Stop-Abstand und zugehöriges σ-Niveau aller Methoden nebeneinander.
- **Diagramm „Wahrscheinlichkeit der Auslösung … je Stop-Abstand“:** zeigt für jeden Abstand auf der x-Achse, wie wahrscheinlich jedes Modell eine Auslösung im Zeitraum hält. Wo eine Kurve die rote Linie schneidet, liegt der optimale Abstand dieses Modells.
- **„Simulierte Beispielpfade und Modelldetails“** (aufklappbar): Beispielpfade mit 5/50/95 %-Quantilen und die Übergangsmatrix der Markov-Kette.
- **Abschnitt III:** Halbwertszeit je Modell mit der Auslösewahrscheinlichkeit über die Zeit; Histogramm der simulierten 1-Jahres-Max-Drawdowns im Vergleich zum realen Wert.
- **Abschnitt IV:** Fazit-Tabelle und **„Vergleich aller Modelle“** mit Wahrscheinlichkeit und Halbwertszeit für jedes Modell. „Fazit als CSV herunterladen“ speichert die Tabelle (Semikolon-getrennt, Dezimalkomma, öffnet direkt in deutschem Excel).

### CSV-Format

Mindestens eine Datumsspalte und ein Schlusskurs; Eröffnung/Hoch/Tief sind optional, aber dringend empfohlen. Ohne sie lassen sich Auslösungen nur auf Schlusskursen simulieren, was das Risiko unterschätzt; die App weist darauf hin.

Erkannte Spaltennamen (Groß-/Kleinschreibung egal): `Date/Datum`, `Open/Eröffnung`, `High/Hoch`, `Low/Tief`, `Close/Schluss/Schlusskurs/Kurs/Adj Close`. Komma oder Semikolon als Trenner, deutsche Zahlen (`1.234,50`) und Datumsangaben (`31.12.2025`) werden automatisch erkannt.

```csv
Datum;Eröffnung;Hoch;Tief;Schlusskurs
02.01.2026;51,20;51,60;50,90;51,45
05.01.2026;51,45;51,80;51,10;51,70
```

---

## Projektstruktur

```
app.py                  Streamlit-App (Oberfläche, Diagramme, Abschnitte I–IV)
environment.yml         Conda-Umgebung
trailstop/
  data.py               ISIN-Prüfung, ISIN → Ticker (Yahoo-Suche, OpenFIGI), Kursdownload, CSV-Import
  stats.py              Volatilität, 52-Wochen-Hoch/-Tief, Max-Drawdown, Tages-Tupel (Schluss, Hoch, Tief)
  analytic.py           Formeln: Wurzel-T, Reflexionsprinzip, Lévy-Formel für nachlaufende Stops, Halbwertszeiten
  models.py             Pfadgeneratoren: Markov-Kette, stationärer Block-Bootstrap, GBM mit Brownscher Brücke
  engine.py             Trailing-Stop-Auswertung auf simulierten Pfaden (laufender Max-Drawdown je Pfad)
  report.py             Gemeinsame Schnittstelle für Simulationen und Formeln, Zahlenformat, Fazit-Tabelle
tests/test_core.py      Unit-Tests (Formeln, Simulation vs. Formel, CSV-Import, Kennzahlen)
docs/METHODIK.md        Ausführliche Beschreibung von Daten, Modellen und Formeln
PLAN.md                 Ursprünglicher Umsetzungsplan
```

## Datenquellen

- **Yahoo Finance** (über [yfinance](https://github.com/ranaroussi/yfinance)) für tägliche OHLC-Kurse, um Ausschüttungen bereinigt.
- **OpenFIGI** und Yahoo-Suche, um eine ISIN den Börsentickern zuzuordnen.

Beide sind kostenlos und brauchen keinen API-Schlüssel, können aber gedrosselt oder lückenhaft sein. Scheitert die Suche, den Ticker manuell eingeben oder eine CSV hochladen.

## Grenzen

- Kostenlose Daten: gelegentliche Lücken oder fehlerhafte Tageshochs/-tiefs; der letzte Tag kann während der Handelszeit unvollständig sein.
- Innerhalb eines Tages ist die Reihenfolge von Hoch und Tief unbekannt; die Simulation nimmt 50/50 an.
- Die Modelle kennen nur die gewählte Historie: Marktphasen, die darin nicht vorkommen (z. B. ein Crash in einem ruhigen 3-Jahres-Fenster), sind nicht abgebildet.
- Slippage und Ausführung unter dem Stop bei Kurslücken sind nicht modelliert; die Analyse betrifft, *ob* der Stop auslöst, nicht zu welchem Kurs ausgeführt wird.
