# Anwenderhandbuch

Die App schätzt, wie groß der Abstand eines nachlaufenden Stops sein müsste, damit
er innerhalb eines gewählten Zeitraums mit hoher Wahrscheinlichkeit nicht auslöst.
Die Ergebnisse sind statistische Szenarien, keine Anlageberatung.

## Starten

Voraussetzung ist Python 3.12 oder neuer sowie [uv](https://docs.astral.sh/uv/).
Im Projektordner Abhängigkeiten installieren und die App starten:

```powershell
uv sync --locked
uv run --locked streamlit run app.py
```

Die lokale App ist unter http://localhost:8501 erreichbar. Für ISIN-/Ticker-Suche
und Yahoo-Kursabruf wird eine Internetverbindung benötigt; API-Schlüssel sind nicht
erforderlich. Eine lokale CSV-Datei kann auch ohne Kursabruf verwendet werden.

Die Menüzeile oben enthält zwei Sichten: **Einzelanalyse** ausführlich für ein
Papier und **Übersicht** für eine Liste mehrerer Papiere. Weitere Sichten können
später ergänzt werden.

## Wertpapier und Kursdaten auswählen

In der **Einzelanalyse** gibt es in der Seitenleiste drei Wege, Kursdaten zu laden:

- **ISIN oder WKN:** eingeben und bei mehreren Treffern den Börsenplatz auswählen.
  Falls ein Listing keine ausreichenden Daten liefert, versucht die App weitere Treffer.
- **Ticker manuell:** ein Yahoo-Finance-Symbol eingeben, wenn die automatische
  Zuordnung nicht passt (zum Beispiel `EUNM.DE`).
- **CSV-Datei:** hochladen, um eigene Kursdaten statt der Kennungssuche zu verwenden.

Es werden mindestens 120 Handelstage benötigt. CSV-Dateien brauchen eine Datums-
und eine Schlusskursspalte. Eröffnung, Hoch und Tief werden dringend empfohlen:
fehlen sie, beruhen die simulierten Stop-Auslösungen weitgehend auf Schlusskursen
und können das Risiko unterschätzen. Bei CSV-Dateien lässt sich die Währung in der
Seitenleiste einstellen.

## Einstellungen verstehen

| Einstellung | Bedeutung |
|---|---|
| Sicherheitsniveau | Zielwahrscheinlichkeit, dass der Stop im Überwachungszeitraum nicht auslöst (80–99,5 %, Standard 95 %). |
| Überwachungszeitraum | Horizont der Empfehlung in Börsentagen (1–60, Standard 10). |
| Historie für Modelle | Vergangene Kursdaten für die Modelle (1–10 Jahre, Standard 3). |
| Kursdiagramm | Chart und Drawdowns für 1, 2 oder 3 Jahre; unabhängig von der Modellhistorie. |
| Vola-Basis | Volatilität des letzten Jahres oder der Modellhistorie für Formeln und GBM. |
| Leitmodell | Modell, dessen Empfehlung und Wahrscheinlichkeiten in der TLDR hervorgehoben werden (Standard: GBM-Monte-Carlo). |
| Markttrend | Ohne Trend entfernt die historische Durchschnittsrendite; historischer Trend behält sie bei. |

Unter **Simulationseinstellungen** können Pfadanzahl, Simulationslänge,
Markov-Zustände, mittlere Bootstrap-Blocklänge und Zufalls-Seed angepasst werden.
Die Standardwerte sind 10.000 Pfade, 504 Tage, 5 Zustände, 5 Tage Blocklänge und
Seed 42. Änderungen an simulationsrelevanten Einstellungen können die Neuberechnung
einige Sekunden dauern lassen.

## Übersicht mehrerer Papiere

In der Sicht **Übersicht** kannst du eine CSV-/TXT-Datei hochladen oder Kennungen
direkt in das Textfeld einfügen. Pro Zeile steht eine WKN oder ISIN; ein optionaler
Header wie `Kennung;Name` wird ignoriert, und die erste Spalte wird als Kennung
verwendet. Gemischte Listen sind erlaubt. Leerzeichen und Groß-/Kleinschreibung
spielen keine Rolle. Duplikate werden entfernt; ungültige Kennungen und Zeilen
ohne ausreichende Kursdaten werden gemeldet, statt die ganze Berechnung abzubrechen.
Aus Performancegründen werden höchstens 25 Kennungen ausgewertet.

Die Einstellungen in der Sidebar gelten für alle Papiere. Nach dem Klick auf
**Übersicht berechnen** wird je Papier nur das Leitmodell simuliert – standardmäßig
GBM-Monte-Carlo. Die Tabelle zeigt Name, Ticker, aktuellen Kurs, Datum, empfohlenen
Trailing-Abstand, ersten Stop-Kurs, Auslösewahrscheinlichkeit im gewählten Horizont
und die Halbwertszeit. Über den CSV-Download lassen sich die Rohwerte weiterverarbeiten;
der Button **Details** öffnet die vollständige Einzelanalyse des jeweiligen Papiers.
Für die Übersicht werden keine Drawdown-Diagramme und kein Modellvergleich berechnet.

## Bericht lesen

1. **Marktdaten und Drawdowns:** aktueller Kurs und Kennzahlen sowie ein
   Schlusskursdiagramm. Die Tabelle zeigt dieselben bis zu fünf größten
   Drawdown-Episoden wie die Markierungen; die Dauer zählt Handelstage vom Hoch
   bis zum Tief. Stopbezogene Realitätschecks verwenden zusätzlich Tageshochs und
   -tiefs.
2. **TLDR:** Empfehlung des Leitmodells und Übersicht der Stop-Abstände und
   zugehörigen ersten Stop-Kurse je Modell. In der zweiten Tabelle stehen ganze
   Prozentabstände mit Auslösewahrscheinlichkeiten des Leitmodells für 10, 21, 63
   und 126 Handelstage (ungefähr 10 Tage sowie 1, 3 und 6 Börsenmonate). Der
   Download speichert diese Tabelle als CSV.
3. **Modellergebnisse:** Das gemeinsame Diagramm vergleicht die
   Auslösewahrscheinlichkeiten. Die Tabs erläutern die Modelle: Markov-Kette und
   Block-Bootstrap verwenden historische Renditen, die GBM nimmt konstante
   Volatilität an, und die Lévy-Formel dient als analytische Referenz für einen
   driftlosen, kontinuierlichen Kursverlauf.
4. **Gegenrechnungen und Realitätschecks:** Auslösekurven und Halbwertszeit zeigen,
   wann die berechnete Auslösewahrscheinlichkeit 50 % erreicht. Der Abgleich mit
   dem realen Ein-Jahres-Max-Drawdown setzt die Modellergebnisse in den Kontext
   der jüngsten historischen Bewegung.

Der **Trailing-Abstand** ist der prozentuale Abstand unter dem jeweils erreichten
Hoch. Der angezeigte erste Stop-Kurs wird aus dem aktuellen Kurs und diesem Abstand
berechnet; er ist keine Zusage über den späteren Ausführungskurs.

## CSV-Format

Erkannt werden komma- oder semikolon-getrennte Dateien mit Spaltennamen wie
`Date`/`Datum`, `Open`/`Eröffnung`, `High`/`Hoch`, `Low`/`Tief` und
`Close`/`Schluss`/`Schlusskurs`/`Kurs`/`Adj Close` (Groß-/Kleinschreibung egal).
Dezimal-Kommas und Datumswerte wie `31.12.2025` werden unterstützt.

```csv
Datum;Eröffnung;Hoch;Tief;Schlusskurs
02.01.2026;51,20;51,60;50,90;51,45
05.01.2026;51,45;51,80;51,10;51,70
```

## Grenzen und Hilfe

Die Daten stammen standardmäßig von Yahoo Finance; Zuordnungen verwenden auch
OpenFIGI. Kostenlose Daten können lückenhaft oder verzögert sein, und der letzte
Handelstag kann noch unvollständig sein. Die Tagesreihenfolge von Hoch und Tief ist
unbekannt; die Simulation nimmt dafür eine 50/50-Reihenfolge an. Nicht beobachtete
Marktphasen, Slippage und Ausführungslücken sind nicht zuverlässig abgebildet.

Mehr zu Datenbereinigung, Modellannahmen und Berechnungen steht in der
[Methodik](METHODIK.md).
