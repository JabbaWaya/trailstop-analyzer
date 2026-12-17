# trailstop-analyzer

Interaktive Risikoanalyse für Trailing Stops. Die Menüzeile bietet zwei Sichten: Die **Einzelanalyse** sucht zu einer ISIN oder WKN das Wertpapier, lädt die Kurshistorie und berechnet, **wie weit unter dem Kurs ein Trailing Stop liegen sollte**, damit er innerhalb eines gewählten Zeitraums *nicht* auslöst (Standard: 95 % Wahrscheinlichkeit über die nächsten 10 Börsentage). Die **Übersicht** nimmt eine Liste mehrerer WKNs/ISINs entgegen und zeigt die empfohlenen Stops aller Papiere in einer Tabelle. Leitmodell ist standardmäßig GBM-Monte-Carlo.

Statt sich nur auf eine Volatilitätsformel zu stützen, **simuliert die App zehntausende Kurspfade** mit drei Modellen (Markov-Kette, historischer Block-Bootstrap, geometrische Brownsche Bewegung) und prüft den Stop auf jedem Pfad, einschließlich Tageshoch und Tagestief. Eine analytische Lévy-Referenz ergänzt den Modellvergleich.

Die ausführliche Einzelanalyse folgt vier Abschnitten:

| Abschnitt | Inhalt |
|---|---|
| **I. Marktdaten und Drawdowns** | Aktueller Kurs und Kennzahlen; Kursdiagramm für 1–3 Jahre mit den fünf größten Schlusskurs-Drawdowns und einer Tabelle dazu |
| **II. TLDR** | Empfehlung des Leitmodells, Stop-Abstände und -Kurse je Modell sowie ganze Prozentabstände mit Auslösewahrscheinlichkeiten für 10 Tage, 1, 3 und 6 Monate |
| **III. Modellergebnisse** | Gemeinsamer Vergleich der Auslösewahrscheinlichkeit je Stop-Abstand und Modelltabs mit Annahmen und passenden Ergebnissen |
| **IV. Gegenrechnungen und Realitätschecks** | Halbwertszeit, Auslösekurve über die Zeit und Abgleich mit dem realen 1-Jahres-Max-Drawdown |

Wie die Zahlen hergeleitet werden, ist in [docs/METHODIK.md](docs/METHODIK.md) beschrieben.
Die vollständige Anleitung zur Bedienung und Interpretation steht im
[Anwenderhandbuch](docs/ANWENDERHANDBUCH.md).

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

## Projektstruktur

```
app.py                  Einstiegspunkt mit Menüzeile (Einzelanalyse / Übersicht)
views/
  detail.py             Einzelanalyse mit Abschnitten I–IV
  overview.py           Kennungsliste, Übersichtstabelle, CSV-Export, Sprung in die Detailsicht
  common.py             Geteilte Einstellungen, Caches und Analysehelfer
environment.yml         Conda-Umgebung
trailstop/
  data.py               ISIN-/WKN-Prüfung, Kennung → Ticker (Yahoo-Suche, OpenFIGI), Kursdownload, CSV-Import
  identifiers.py        Einlesen gemischter WKN-/ISIN-Listen (Header, Duplikate, Fehler)
  stats.py              Volatilität, 52-Wochen-Hoch/-Tief, Drawdown-Episoden, Tages-Tupel (Schluss, Hoch, Tief)
  analytic.py           Formeln: Wurzel-T, Reflexionsprinzip, Lévy-Formel für nachlaufende Stops, Halbwertszeiten
  models.py             Pfadgeneratoren: Markov-Kette, stationärer Block-Bootstrap, GBM mit Brownscher Brücke
  engine.py             Trailing-Stop-Auswertung auf simulierten Pfaden (laufender Max-Drawdown je Pfad)
  report.py             Gemeinsame Modellschnittstelle, Tabellen für Drawdowns, TLDR und Leitmodell-Zeilen
tests/test_core.py      Unit-Tests (Formeln, Simulation vs. Formel, CSV-Import, Kennzahlen)
tests/test_identifiers.py Unit-Tests für Kennungslisten
tests/test_app.py       Streamlit-Integrationstests für Einzelanalyse und Übersicht
docs/ANWENDERHANDBUCH.md Kurze Anleitung für Anwender
docs/METHODIK.md        Ausführliche Beschreibung von Daten, Modellen und Formeln
PLAN.md                 Ursprünglicher Umsetzungsplan
```

## Datenquellen

- **Yahoo Finance** (über [yfinance](https://github.com/ranaroussi/yfinance)) für tägliche OHLC-Kurse, um Ausschüttungen bereinigt.
- **OpenFIGI** und Yahoo-Suche, um eine ISIN oder WKN den Börsentickern zuzuordnen.

Beide sind kostenlos und brauchen keinen API-Schlüssel, können aber gedrosselt oder lückenhaft sein. Scheitert die Suche, den Ticker manuell eingeben oder eine CSV hochladen.

## Grenzen

- Kostenlose Daten: gelegentliche Lücken oder fehlerhafte Tageshochs/-tiefs; der letzte Tag kann während der Handelszeit unvollständig sein.
- Innerhalb eines Tages ist die Reihenfolge von Hoch und Tief unbekannt; die Simulation nimmt 50/50 an.
- Die Modelle kennen nur die gewählte Historie: Marktphasen, die darin nicht vorkommen (z. B. ein Crash in einem ruhigen 3-Jahres-Fenster), sind nicht abgebildet.
- Slippage und Ausführung unter dem Stop bei Kurslücken sind nicht modelliert; die Analyse betrifft, *ob* der Stop auslöst, nicht zu welchem Kurs ausgeführt wird.
