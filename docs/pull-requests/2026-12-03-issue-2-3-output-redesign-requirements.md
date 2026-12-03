# Anforderungen und Umsetzungsplan: Redesign der Analyseausgabe

Bezieht sich auf [Issue #2](https://github.com/JabbaWaya/trailstop-analyzer/issues/2)
und [Issue #3](https://github.com/JabbaWaya/trailstop-analyzer/issues/3).

**Status:** Umsetzung und Prüfung abgeschlossen; beim Erstellen des Draft-PRs
steht noch die Umbenennung gemäß PR-Dateinamenskonvention aus.

**Dateiname:** Dieser vorläufige Name verwendet das Datum, an dem die Anforderungen
festgehalten wurden. Beim Erstellen des Draft-PRs wird die Datei auf das PR-Datum und
die PR-Nummer umbenannt, zum Beispiel
`YYYY-MM-DD-pr-<nummer>-issue-2-3-output-redesign.md`.

## Ziel

Die Analyse soll ihre wichtigste Aussage zuerst zeigen, Modellunterschiede
verständlich erklären und die Ergebnisse anschließend mit historischen Daten
gegenprüfen. Die Anforderungen von Issue #2 und #3 werden in einem gemeinsamen
Redesign umgesetzt.

## Entscheidungen

- Die historischen Gegenrechnungen und Realitätschecks bleiben als eigener
  Abschnitt nach den Modellergebnissen erhalten. Die TLDR ersetzt nur das bisherige
  abschließende strategische Fazit.
- Der Zeitraum des Kursdiagramms erhält eine eigene Auswahl von 1 bis 3 Jahren,
  unabhängig von der bestehenden Modellhistorie.
- Die fünf größten Drawdown-Episoden im Kursdiagramm und in der Tabelle werden auf
  Schlusskursbasis ermittelt. Intraday-Hochs und -Tiefs bleiben für die
  stopbezogenen Realitätschecks relevant.
- Der feste Stop nach dem Reflexionsprinzip wird aus der Auswahl und den
  Modellvergleichen entfernt. Die Lévy-Formel bleibt als analytische Referenz für
  einen nachlaufenden Stop erhalten und wird als solche gekennzeichnet.
- Es wird in diesem PR kein weiteres Finanzmodell ergänzt. GARCH(1,1) mit
  Student-t-Innovationen ist ein möglicher späterer Kandidat, falls eine konkrete
  Modelllücke und ein geeigneter Out-of-Sample-Test dafür festgelegt werden.

## Anforderungen an die Ausgabe

### I. Marktdaten und Drawdowns

- Das Kursdiagramm kann unabhängig von der Modellhistorie einen Zeitraum von 1, 2
  oder 3 Jahren anzeigen.
- Die fünf größten Drawdown-Episoden werden im Kursverlauf markiert. Der größte
  Drawdown ist rot; die übrigen sind unterscheidbar, aber visuell zurückhaltender.
- Eine Tabelle listet dieselben Episoden nach Größe sortiert und zeigt mindestens
  Hochdatum, Tiefdatum, Dauer in Handelstagen und Rückgang in Prozent.
- Eine Episode beginnt an einem bisherigen Schlusskurshoch. Ihr Tief ist der
  niedrigste Schlusskurs vor der Erholung auf dieses Hoch; eine noch nicht
  abgeschlossene Episode reicht bis zum letzten vorhandenen Datum. Die Dauer wird
  vom Hoch bis zum Tief in Handelstagen angegeben.
- Diagramm und Tabelle verwenden dieselbe Definition und dieselben Episoden.
  Beschriftungen machen die Schlusskursbasis deutlich.

### II. TLDR

- Die TLDR steht direkt nach den Marktdaten und enthält eine kurze, verständliche
  Zusammenfassung des Leitmodells und seiner Empfehlung.
- Eine Modellübersicht zeigt für jedes geeignete Modell mindestens den berechneten
  Trailing-Abstand, den zugehörigen ersten Stop-Kurs und die Halbwertszeit.
- Eine zweite Tabelle zeigt ganze Prozentabstände in mindestens fünf
  aufeinanderfolgenden Prozentpunkten. Ihre Bandbreite deckt die Empfehlungen aller
  geeigneten Modelle ab.
- Für jeden Prozentabstand werden Stop-Kurs und Auslösewahrscheinlichkeit für
  10, 21, 63 und 126 Handelstage angezeigt. Diese entsprechen in der Darstellung
  10 Tagen, 1, 3 und 6 Monaten. Diese Wahrscheinlichkeiten und die Halbwertszeit
  beziehen sich auf das gewählte Leitmodell.
- Die bisherige Fazit-Tabelle und das Kurzfazit gehen in die TLDR über. Der
  Tabellen-Download bleibt verfügbar und wird, sofern sinnvoll, dort angeboten.

### III. Modellübersicht und Modelltabs

- Ein gemeinsamer Überblick zeigt die Ergebnisse aller geeigneten Modelle,
  einschließlich der Auslösewahrscheinlichkeit je Stop-Abstand.
- Jedes geeignete Modell erhält einen Tab mit einer kurzen Beschreibung, den
  wesentlichen Annahmen und passenden Ergebnissen oder Diagrammen.
- Simulationsmodelle zeigen geeignete simulationsspezifische Ergebnisse, etwa die
  Verteilung des maximalen Drawdowns. Modellparameter oder Diagramme ohne
  zusätzlichen Erklärungswert werden nicht allein zur Vollständigkeit ergänzt.
- Die Modellbeschreibungen erklären Begriffe und Grenzen in verständlicher Sprache.
  Insbesondere muss die Beschreibung der GBM-Brownschen-Brücke genau zum
  implementierten Verfahren passen: Tagesendkurs und Intraday-Extrema sind
  konditioniert bzw. simuliert; die Hoch- und Tiefwerte werden derzeit separat
  gezogen.
- Geeignete Modelle für den Trailing-Stop-Vergleich sind Markov-Kette,
  Block-Bootstrap, GBM-Monte-Carlo und die analytische Lévy-Referenz. Das
  Reflexionsprinzip für einen festen Stop erscheint nicht als Modell, Tab,
  Leitmodelloption oder Ergebniszeile.

### IV. Gegenrechnungen und Realitätschecks

- Die bisherigen Gegenrechnungen bleiben als eigener Abschnitt nach den
  Modelltabs erhalten.
- Dazu gehören mindestens die Halbwertszeit bzw. Auslösekurve über die Zeit und der
  Abgleich mit dem realen 1-Jahres-Max-Drawdown.
- Begriffe, Beobachtungszeitraum und Drawdown-Basis werden an den jeweiligen
  Ergebnissen angegeben.

## Verständlichkeit und Gestaltungsprinzipien

- Leserführung: Empfehlung, Modellvergleich, Modellerklärung, Realitätscheck.
- Fachbegriffe wie „Halbwertszeit“ werden bei der ersten Verwendung in Alltagssprache
  erklärt, zum Beispiel als Zeit bis 50 % der simulierten Pfade den Stop berührt
  haben.
- Wahrscheinlichkeiten nennen immer das Modell und den Zeitraum, auf den sie sich
  beziehen.
- Einheitliche deutsche Begriffe, Datumsformate, Prozentdarstellung und
  Handelstagsangaben verwenden.
- Keine zusätzlichen Modelle, Abstraktionen, Abhängigkeiten oder UI-Frameworks
  ohne nachgewiesenen Bedarf (YAGNI).
- Die Berechnungen und Präsentation bleiben für durchschnittliche Entwickler
  nachvollziehbar; testbare Berechnungshelfer sind klar von Streamlit-Rendering
  getrennt.
- Der Umbau beschränkt sich auf die Berichtsstruktur und direkt benötigte
  Berechnungshelfer. Eine umfassende Neugestaltung der App-Architektur ist nicht
  Teil dieses PRs.

## Umsetzungsplan mit TDD

1. **Baseline erfassen.** Vor Änderungen `uv run --locked --extra dev pytest -q tests`
   ausführen. **Erledigt:** 12 Tests bestanden.
2. **Drawdown-Berechnung test-first ergänzen.** Tests für getrennte Episoden,
   Sortierung, Peak-/Tiefdaten, Dauer, nicht abgeschlossene Episoden und Ergebnislimit
   zuerst schreiben. Danach die Berechnung in `trailstop/stats.py` implementieren.
   **Erledigt:** Der erste Testlauf schlug erwartungsgemäß fehl; danach bestanden
   die gezielten Tests.
3. **TLDR-Berechnungen und Modellmenge test-first ergänzen.** Zuerst Tests für
   enthaltene Modelle, Ausschluss des Reflexionsmodells, Mindestanzahl und
   Bandbreite der ganzzahligen Abstände sowie die vier Wahrscheinlichkeitszeiträume
   schreiben. Dann die nötigen Helfer in `trailstop/report.py` ergänzen.
   **Erledigt:** Tests und Helfer für Modellübersicht, mindestens fünf
   aufeinanderfolgende Abstände über die Modellbandbreite und die vier
   Wahrscheinlichkeiten des Leitmodells. Das feste Stop-Modell ist aus der
   auswählbaren Modellausgabe entfernt.
4. **Abschnitt I umsetzen.** Den 1–3-Jahres-Zeitraum unabhängig von der
   Modellhistorie auswählbar machen und dieselben fünf getesteten Drawdown-Episoden
   im Diagramm sowie in der Tabelle darstellen. **Erledigt:** Auswahl und
   Darstellung sind angebunden; der Kursabruf berücksichtigt den längeren Zeitraum
   aus Modellhistorie und Diagrammauswahl. Ein AppTest mit simulierten Marktdaten
   bestätigt Anzeige, Wechsel auf 3 Jahre und den ausreichenden Kursabruf auch bei
   kürzerer Modellhistorie.
5. **Abschnitt II (TLDR) umsetzen.** Modellübersicht, Abstands-/Stop-Kurstabelle,
   Wahrscheinlichkeiten, Kurzfazit und gegebenenfalls CSV-Download integrieren.
   **Erledigt:** Modellübersicht, mindestens fünf ganze Abstände über die
   Modellbandbreite, Leitmodell-Wahrscheinlichkeiten für alle vier Zeiträume und
   CSV-Download werden angezeigt.
6. **Abschnitt III (Modellergebnisse) umsetzen.** Gemeinsame Übersicht und
   Modelltabs ergänzen. Beschreibungen und Diagramme an den tatsächlichen
   Modellannahmen ausrichten. Den festen Stop aus der sichtbaren Modellauswahl und
   den Vergleichen entfernen; die Lévy-Referenz beibehalten. **Erledigt:**
   Vergleichskurve, vier Modelltabs, Simulationsergebnisse und Markov-Matrix.
7. **Abschnitt IV und Methodik ordnen.** Die bisherigen Reality-Checks erhalten
   und nach den Modelltabs einordnen. Die ausführliche Herleitung aus dem bisherigen
   Abschnitt II in `docs/METHODIK.md` pflegen; in der App nur die für das Verständnis
   notwendige Erklärung belassen. **Erledigt:** Reality-Checks bleiben Abschnitt IV;
   `docs/METHODIK.md` beschreibt die aktuellen Modelle und Ausgabe.
8. **Integration und Qualität prüfen.** Gezielte Streamlit-Tests für gerenderte
   Abschnitte und Modelloptionen ergänzen. Danach die vollständige Testsuite und
   den konfigurierten Linter ausführen. Die App mit repräsentativen Eingaben prüfen
   und neue Warnungen oder Fehler beheben. **Erledigt:** AppTest prüft Abschnitte,
   Modelltabs und den unabhängigen Zeitraumwähler samt ausreichendem Kursabruf bei
   kürzerer Modellhistorie mit simulierten Marktdaten; Testsuite und Ruff sind
   erfolgreich.
9. **Implementierungsdokumentation und PR-Dateiname aktualisieren.** Änderungen
   an Modellannahmen oder Berechnungsdefinitionen in `docs/METHODIK.md` nachführen.
   **Erledigt:** README und Methodik beschreiben die aktuelle Ausgabe. Dieses
   Requirements-Dokument bleibt unter `docs/pull-requests/`; beim Erstellen des
   Draft-PRs wird es auf das PR-Datum und die PR-Nummer umbenannt.

**Validierung:** gezielter Streamlit-AppTest: 1 bestanden; vollständige Testsuite:
22 bestanden; repository-weite Ruff-Prüfung: bestanden. Der Streamlit-AppTest
läuft mit simulierten Marktdaten ohne externe Kursabrufe.

## Nicht Teil dieses PRs

- Hinzufügen eines weiteren Finanzmodells, einschließlich GARCH.
- Änderung der Datenquellen, Eingabeparameter oder bestehenden
  Simulationsmethoden.
- Vollständige Zerlegung oder Neugestaltung der App-Architektur.
- Anlageberatung oder eine Änderung der fachlichen Interpretation der Ergebnisse.
