# Anforderungen und Umsetzung: Übersicht für mehrere Wertpapiere

**Datum:** 2026-12-17
**Dateiname:** `2026-12-17-pr-6-multi-paper-overview.md` (Schema `YYYY-MM-DD-pr-<nummer>-<thema>.md`)
**Status:** umgesetzt und validiert

## Ziel

Neben der bestehenden Detailsicht für ein einzelnes Papier soll eine zweite Sicht
eine Liste von WKNs oder ISINs entgegennehmen und die empfohlenen Trailing Stops
aller Papiere kompakt in einer Tabelle zeigen. Außerdem wird das Standard-Leitmodell
auf GBM-Monte-Carlo umgestellt.

## Entscheidungen

- Die Navigation ist eine klassische Menüzeile (`st.navigation(position="top")`).
  Die Einzelanalyse bleibt Default; weitere Sichten lassen sich durch einen
  `st.Page`-Eintrag ergänzen.
- Die Übersicht simuliert pro Papier nur das **Leitmodell**, nicht alle Modelle.
  Damit bleiben Laufzeit und Speicherbedarf bei mehreren Papieren begrenzt.
- Standard-Leitmodell ist `GBM-Monte-Carlo` (bisher Markov-Kette).
- Als Eingabe dienen ein CSV-/TXT-Upload **und** ein Paste-Feld. Beide Quellen
  werden zusammengeführt.
- Aus Performancegründen werden höchstens 25 Kennungen ausgewertet.
- Es gibt keine neuen Abhängigkeiten; die vorhandene Streamlit-Version unterstützt
  Menüzeile, Seiten und `st.switch_page` mit Query-Parametern.

## Anforderungen

### Navigation und Einzelanalyse

- Menüzeile oben mit **Einzelanalyse** und **Übersicht**.
- Die Einzelanalyse behält die Abschnitte I–IV unverändert.
- Kommt man aus der Übersicht, ist die Kennung in der Einzelanalyse vorbelegt.
- Das Leitmodell ist standardmäßig GBM-Monte-Carlo.

### Übersicht

- Upload und Paste-Feld akzeptieren gemischte WKN-/ISIN-Listen, getrennt durch
  Zeilenumbruch, Semikolon, Komma oder Tab.
- Ein optionaler Header (`Kennung`, `WKN`, `ISIN`, `identifier`, `id`) wird
  übersprungen; bei Header wird die erste Spalte jeder Zeile als Kennung gelesen.
- Duplikate werden entfernt, ungültige Kennungen mit Grund gemeldet. Fehlgeschlagene
  Kursabrufe erzeugen eine Statuszeile statt eines Abbruchs für die gesamte Liste.
- Gemeinsame Einstellungen in der Sidebar; `Kursdiagramm (Jahre)` gilt nur für die
  Detailsicht und wird hier nicht angezeigt.
- Berechnung erst nach Klick auf **Übersicht berechnen**, mit Fortschrittsanzeige.
- Tabelle mit Kennung, Name, Ticker, Kurs, Datum, Abstand, Stop-Kurs,
  Auslösewahrscheinlichkeit, Halbwertszeit und Status; CSV-Download der Rohwerte.
- Button **Details** öffnet die Einzelanalyse mit `?id=<Kennung>`.

## Umsetzung

- `app.py` ist nur noch Einstiegspunkt mit `st.navigation`.
- `views/detail.py`, `views/overview.py` und `views/common.py` enthalten die
  Seiten und geteilten Helfer; `views/common.py` hält Caches, Einstellungen,
  Laden der Papiere und Modellberechnung.
- `trailstop/identifiers.py` parst Kennungslisten ohne Streamlit-Abhängigkeit.
- `trailstop/report.py` erhält `DEFAULT_LEAD_MODEL` und `lead_summary`.
- `run_simulations` kann jetzt eine Teilmenge der Modelle simulieren und hält einen
  größeren Cache für mehrere Papiere.
- README, Anwenderhandbuch und Methodik sind angepasst.

## Validierung

- `uv run --locked --extra dev pytest -q tests`: 32 Tests bestanden.
- `uv run ruff check .`: keine Befunde.
- Streamlit-AppTests prüfen Berichtsabschnitte, Modelltabs, Standard-Leitmodell
  und die Übersichtstabelle mit gemockten Kursdaten.
