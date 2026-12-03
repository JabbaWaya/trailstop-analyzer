# trailstop-analyzer

Interaktive Risikoanalyse für Trailing Stops. Nach Eingabe einer ISIN sucht die App das Wertpapier, lädt die Kurshistorie und berechnet, **wie weit unter dem Kurs ein Trailing Stop liegen sollte**, damit er innerhalb eines gewählten Zeitraums *nicht* auslöst (Standard: 95 % Wahrscheinlichkeit über die nächsten 10 Börsentage).

Statt sich nur auf eine Volatilitätsformel zu stützen, **simuliert die App zehntausende Kurspfade** mit drei Modellen (Markov-Kette, historischer Block-Bootstrap, geometrische Brownsche Bewegung) und prüft den Stop auf jedem Pfad, einschließlich Tageshoch und Tagestief. Eine analytische Lévy-Referenz ergänzt den Modellvergleich.

Die Ausgabe folgt vier Abschnitten:

| Abschnitt | Inhalt |
|---|---|
| **I. Marktdaten und Drawdowns** | Aktueller Kurs und Kennzahlen; Kursdiagramm für 1–3 Jahre mit den fünf größten Schlusskurs-Drawdowns und einer Tabelle dazu |
| **II. TLDR** | Empfehlung des Leitmodells, Stop-Abstände und -Kurse je Modell sowie ganze Prozentabstände mit Auslösewahrscheinlichkeiten für 10 Tage, 1, 3 und 6 Monate |
| **III. Modellergebnisse** | Gemeinsamer Vergleich der Auslösewahrscheinlichkeit je Stop-Abstand und Modelltabs mit Annahmen und passenden Ergebnissen |
| **IV. Gegenrechnungen und Realitätschecks** | Halbwertszeit, Auslösekurve über die Zeit und Abgleich mit dem realen 1-Jahres-Max-Drawdown |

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
| Kursdiagramm | 1 Jahr | Unabhängig wählbarer Zeitraum von 1, 2 oder 3 Jahren für Kursverlauf und größte Drawdowns |
| Vola-Basis | 1 Jahr | Volatilität für die Formeln und die GBM-Simulation: letztes Jahr oder gesamte Modellhistorie |
| Leitmodell | Markov-Kette | Modell, das den empfohlenen Stop-Abstand bestimmt (drei Simulationen oder Lévy-Referenz) |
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

- **Abschnitt I:** Chart-Auswahl unabhängig von der Modellhistorie; die Drawdown-Tabelle und farbigen Chartabschnitte zeigen dieselben fünf Schlusskurs-Episoden.
- **Abschnitt II:** Empfehlung sowie Modellübersicht. Die Abstandstabelle zeigt ganze Prozentwerte, Stop-Kurse, Wahrscheinlichkeiten des Leitmodells über 10, 21, 63 und 126 Handelstage und dessen Halbwertszeit. Der CSV-Download ist semikolon-getrennt und nutzt das Dezimalkomma.
- **Abschnitt III:** Das gemeinsame Diagramm vergleicht Modelle nach Stop-Abstand. Die Tabs erklären die Annahmen; Simulationen zeigen die Verteilung des maximalen Ein-Jahres-Drawdowns, die Markov-Kette zusätzlich ihre Übergangsmatrix.
- **Abschnitt IV:** Halbwertszeit und Auslösekurve je Modell sowie Abgleich mit dem realen 1-Jahres-Max-Drawdown.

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
  stats.py              Volatilität, 52-Wochen-Hoch/-Tief, Drawdown-Episoden, Tages-Tupel (Schluss, Hoch, Tief)
  analytic.py           Formeln: Wurzel-T, Reflexionsprinzip, Lévy-Formel für nachlaufende Stops, Halbwertszeiten
  models.py             Pfadgeneratoren: Markov-Kette, stationärer Block-Bootstrap, GBM mit Brownscher Brücke
  engine.py             Trailing-Stop-Auswertung auf simulierten Pfaden (laufender Max-Drawdown je Pfad)
  report.py             Gemeinsame Modellschnittstelle, Tabellen für Drawdowns und TLDR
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
