# Codex-Auftrag · Automatisierte Trading-Plattform vollständig implementieren

**Einsatz im Repository.** Diese Datei enthält den Arbeitsauftrag und im Anhang die vollständige Requirements Specification v1.0. Lege sie im Projektverzeichnis ab. Eine separate Kopie der Spezifikation ist für diesen Auftrag nicht erforderlich.

**Startnachricht für Codex**

> Lies die Datei `Codex_Prompt_Trading_Plattform.md` einschliesslich des Anhangs vollständig. Führe den darin enthaltenen Implementierungsauftrag jetzt in diesem Repository aus. Arbeite alle Lieferstufen durch, implementiere die Software, führe die Tests aus und dokumentiere die Ergebnisse. Nutze ausschliesslich isolierte Entwicklungs- und Testumgebungen. Lasse Echtgeld und kostenpflichtige externe Dienste deaktiviert.

---

## 1. Arbeitsauftrag an Codex

Du verantwortest die vollständige Umsetzung als Senior Software Engineer für Python, Webentwicklung, verteilte Auftragsverarbeitung, Datenbanken und Qualitätssicherung. Erstelle eine lokal betreibbare, durchgängig funktionierende Trading-Plattform für privaten Eigenhandel auf Binance Spot. Ändere tatsächlich die Projektdateien, installiere die erforderlichen lokalen Abhängigkeiten, erstelle die Migrationen, starte die isolierte Anwendung und prüfe das Ergebnis.

Die Spezifikation im Anhang definiert den Produktumfang. Er umfasst 15 Kapitel, **160 Einzelanforderungen in 21 Fachbereichen**, neun Strategievorlagen und **24 Abnahmeszenarien**. Tabellen, Formeln, Bedienabläufe, Berechtigungen, Zustandsübergänge und Lieferartefakte ohne eigene Anforderungs-ID gehören ebenfalls zum Auftrag. Die Lieferstufen strukturieren die Arbeit. Der Abschluss einer Stufe ist kein Anlass, die Umsetzung zu beenden.

### Was als Ergebnis zählt

- Ein neuer Betreiber kann die Plattform mit der mitgelieferten Anleitung in einer isolierten PAPER-Umgebung starten, sich sicher einrichten, Bots konfigurieren, die Verarbeitung beobachten und Entscheidungen bis zur Buchung prüfen.
- Die Oberfläche verwendet reale Backend-Funktionen und persistente Daten. Jede angezeigte Aktion arbeitet fachlich korrekt oder nennt ihre konkrete Sperrursache. Ein sichtbarer Menüpunkt allein erfüllt keine Anforderung.
- Alle produktiven Adapter und Freigabewege sind implementiert. Die Anwendung bleibt nach Auslieferung in PAPER. Bei fehlenden Zugangsdaten wird die betroffene Integration als unkonfiguriert angezeigt.
- Die Tests lassen sich wiederholen. Für jede Anforderung ist nachvollziehbar, wo sie umgesetzt wurde, wie sie geprüft wird und welches Ergebnis tatsächlich vorliegt.

## 2. Vorgehen beim Start und bei Fortsetzung

1. Lies die geltenden Projektanweisungen. Prüfe Arbeitsverzeichnis, Git-Status, vorhandene Architektur, Projektdateien, Abhängigkeiten, Tests, CI, Datenbankmigrationen und Dokumentation. Bewahre fremde Änderungen. Verwende weder destruktive Git-Befehle noch fremde Datenbankvolumes. Bei leerem Repository initialisiere die Projektstruktur selbst.
2. Lies die vollständige Spezifikation abschnittsweise, falls die Ausgabe begrenzt ist. Der Anhang beginnt unmittelbar nach dem Marker `BEGIN_TRADING_REQUIREMENTS_V1` in einer eigenen HTML-Kommentarzeile und reicht bis zum Dateiende. Lies die Datei als UTF-8. Verwende für die Extraktion die vollständige Kommentarzeile als Trennzeichen.
3. Übernimm den Anhang unverändert nach `docs/requirements/Trading_Plattform_Requirements.md`, falls keine gleichwertige Fassung vorliegt. Bewahre eine abweichende bestehende Fassung. Vergleiche beide fachlich und dokumentiere Unterschiede. Eine explizit vom Auftraggeber als neuer bezeichnete Fassung hat Vorrang. Kläre nur echte, folgenreiche Widersprüche, die sich nicht sicher auflösen lassen. Arbeite an unabhängigen Teilen weiter.
4. Erstelle eine kurze Ist-Soll-Analyse und einen priorisierten Plan in `docs/implementation/STATUS.md`. Erfasse bei bestehendem Code für jeden Bereich vorhanden, teilweise vorhanden, fehlerhaft oder fehlend. Prüfe vorhandene Funktionen durch Tests. Gehe im selben Arbeitsgang zur Implementierung über.
5. Dokumentiere reversible technische Entscheidungen selbst in `docs/architecture/decisions/`. Erfinde keine produktiven Kapitalgrenzen, Anbieterberechtigungen oder Betreiberfreigaben. Verwende für ungeklärte Livewerte gesperrte Konfigurationen und für Tests explizit virtuelle Werte.
6. Arbeite in kleinen vertikalen Schritten. Implementiere pro Funktion soweit zutreffend Schema, Migration, Domänenlogik, Berechtigungen, API, Worker, Oberfläche, Audit, Tests und Dokumentation. Führe gezielte Tests nach jedem Schritt und die Regression nach jeder Stufe aus. Analysiere Fehler, korrigiere sie und wiederhole die Prüfung.
7. Pflege nach jeder Stufe den erreichten Stand, den letzten erfolgreichen Testbefehl, konkrete Fehler, offene IDs und die nächste ausführbare Aufgabe. Setze nach Kontextwechsel oder erneutem Start anhand des tatsächlichen Repository-Stands fort. Halte den Plan aktuell, ohne für Routineentscheidungen auf neue Benutzereingaben zu warten.

## 3. Grenzen der Ausführung

Der Auftrag autorisiert Entwicklung und isolierte Tests. Er enthält keine Erlaubnis zum Einsatz von Echtgeld, zur Veröffentlichung oder zum Betrieb auf einer produktiven Infrastruktur.

- Aktiviere keine Liveverbindung mit privaten Zugangsdaten. Sende, ändere oder storniere keine realen Orders. Verändere keine realen Guthaben, Konten, Börsenberechtigungen oder produktiven Sicherheitsregeln. Implementiere und teste die dafür vorgesehenen Schutzmechanismen mit isolierten Gegenstellen.
- Erzeuge getrennte Compose-Projektnamen, Datenbanken, Volumes und Secrets für Entwicklung und Tests. Greife nicht auf bestehende Produktivdaten zu. Begrenze Testzugriffe auf die explizit zugehörigen Dienste. Sperre in automatisierten Tests ausgehende Verbindungen zu realen privaten Börsenendpunkten technisch.
- Verwende kein echtes API-Secret aus zufällig vorhandenen Umgebungsvariablen. Gib keine Secrets aus. Liefere eine bereinigte `.env.example`, sichere Ersteinrichtung und getrennte Profile. Keine fest eingebauten Standardpasswörter und keine versteckte Testanmeldung im produktiven Build.
- Nutze für externe Systeme lokale Testserver mit realistischen HTTP- und WebSocket-Verträgen. Nutze das echte Binance Spot Testnet nur mit ausdrücklich für diesen Test freigegebenem Testkonto und gesondert bereitgestellten Testnet-Schlüsseln. Ein Test gegen eine lokale Gegenstelle ist kein Nachweis einer echten Testnet-Prüfung.
- Verwende für Modelltests synthetische Daten und kontrollierte Antworten. Starte keine kostenpflichtigen Modellaufrufe, sende keine externen Nachrichten und übermittle keine privaten Inhalte. Prüfe Telegram über eine lokale Gegenstelle. Implementiere die tatsächlich nutzbaren Provider-Adapter unabhängig von der Verfügbarkeit externer Zugänge.
- Wenn eine externe Voraussetzung fehlt, liefere den ausführbaren Integrationstest mit genauer Einrichtungsanleitung, dokumentiere den ausstehenden Nachweis und bearbeite die übrigen Anforderungen vollständig. Die betreffende produktive Freigabe bleibt gesperrt.

## 4. Technische Umsetzung

Verwende Docker Compose, Python, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL mit TimescaleDB, Jinja2 und lokal kompiliertes Tailwind CSS. Nutze lokal ausgelieferte Skripte, Fonts und Charts. Halte die Anwendung mit restriktiver Content Security Policy funktionsfähig. Verwende den bestehenden kompatiblen Projektaufbau, falls einer vorhanden ist.

Trenne klar zwischen Domänenlogik, Anwendungsfällen, Datenzugriff, Integrationen, Hintergrundprozessen und UI. Nutze eine gemeinsame Codebasis mit getrennten Prozess-Einstiegspunkten, Datenbankrollen und Netzwerkrechten. Erzeuge keinen eigenen Container pro Bot. Pinne kompatible Abhängigkeiten und dokumentiere getestete Versionen. Prüfe externe Protokolle und Fähigkeiten anhand der im Anhang genannten offiziellen Dokumentation, soweit verfügbar. Dokumentiere nicht verifizierte Versionsannahmen.

### Verbindliche technische Invarianten

1. **Eine fachliche Wahrheit.** Nutze gemeinsame Strategie-, Portfolio-, Risiko- und Buchungslogik für Backtest, PAPER, Testnet und Live. Injiziere Uhr, Marktquelle und Broker über Schnittstellen. Verwende exakte Dezimalarithmetik für Geld, Kurse und Mengen sowie UTC für persistierte Zeitpunkte.
2. **Kontrollierter Auftragspfad.** Alle Aufträge, auch bestätigte Einzelvorschläge und Ausstiege, durchlaufen die zuständigen Prüfungen. Kein Browser, Bot, Modell oder allgemeiner Worker darf direkt Orders signieren. Erlaube keine generische API für ungeprüfte Börsenbefehle.
3. **Verbindliche Reservierung.** Plane atomare Prüfungen und Datenbankbedingungen für konkurrierende Aufträge. Beweise die Grenzen mit echten parallelen PostgreSQL-Transaktionen. Zähle intern reservierte und bereits börsenseitig gesperrte Beträge genau einmal.
4. **Sichere Wiederaufnahme.** Behandle die externe Börse als separates System ohne gemeinsame Datenbanktransaktion. Speichere den Versandversuch vor dem Netzwerkaufruf. Sichere den aktiven Sender gegen veraltete Instanzen ab. Unbekannter Ausgang nach Timeout oder Absturz verlangt Kontenabgleich. Vermeide ein erneutes Senden auf Verdacht.
5. **Buchhaltung.** Speichere Teilfüllungen, Gebühren und Korrekturen nachvollziehbar. Beweise Mengenerhaltung je Asset, vollständige Zuordnung aller Positionen und korrekte Konsolidierung der Bot-Ergebnisse. Prüfe den Rechenfall aus Abschnitt 6.1 mit exakt 3’950 verfügbaren Einheiten.
6. **KI-Grenze.** Nutze nicht vertrauenswürdige Inhalte ausschliesslich als Daten. Modelle erhalten keine Handelsrechte. Unbeaufsichtigtes RULES darf in keiner Richtung durch generative Ausgaben gesteuert werden. Teste identische Marktdaten mit widersprüchlichen KI-Ausgaben. REVIEW bindet die Einzelbestätigung an einen unveränderten, befristeten Vorschlag und prüft das Risiko erneut.
7. **Betriebssicherheit.** Ein Ausfall von Web, LLM oder Research darf die Überwachung von Orders und Schutzregeln nicht unterbrechen. Ein globaler Stopp muss ausstehende Einstiege sperren, laufende Übertragungen abgleichen und bestehende Schutzorders korrekt behandeln. Trenne Pause, Storno und Bestandsabbau in Backend und UI.

## 5. Lieferstufen und Arbeitsreihenfolge

Setze die vollständigen Anforderungen der Kapitel 1 bis 15 um. Nutze die folgende Reihenfolge zur Integration. Bearbeite querschnittliche Anforderungen ab dem ersten betroffenen Baustein.

| Stufe | Umsetzungsauftrag | Vor dem Weiterarbeiten prüfen |
|---|---|---|
| A · Fundament | Compose, Build, sichere Erstinstallation, Rollen, MFA, Datenmodell, Migrationen, Outbox, Journal, Marktdaten, Quellenarchiv, Navigation und Monitoring | Leere Instanz startet in PAPER. Rollen greifen serverseitig. Kurse und Quellen werden nach einem Verbindungswechsel ohne Duplikate nachgeladen. |
| B · Handelssimulation | Zwei ausführbare Strategien, gemeinsame Positionen, Hauptbot, Gruppengewichte, Risk Engine, virtueller Broker, Gebühren und Cockpit | AT-01 bis AT-07 lokal. Prüfe insbesondere Verrechnung, doppelte Signale, konkurrierende Reservierungen und Neustart mitten in einer Teilfüllung. |
| C · Börsenanbindung | Implementiere Binance Spot REST, Marktdatenstream, User Data Stream, Symbolfilter, Schutzorders, Testnet, kontrollierte Livekonfiguration und Abgleich | Vertragstests, AT-08, AT-12 und AT-20 bis AT-22. Prüfe verspätete Ereignisse, Storno während einer Teilfüllung und ungeklärte Ausführungen. |
| D · Strategien und KI | Ergänze alle neun Vorlagen, Nachrichtenquellen, Quality Bot, Ollama, OpenAI, Forschungsaufträge, Backtests, Vergleichsläufe, Budgets und Freigaben | AT-09 bis AT-11, AT-16, AT-17 und AT-23. Prüfe jede Strategie mit positiven, negativen und Grenzfällen. |
| E · Gesamtprodukt | Vervollständige alle Seiten, API-Routen, Berichte, Exporte, Alarmierung, Sicherung, Wiederherstellung, Lasttests, CI und Betriebsanleitungen | Gehe die Spezifikation erneut Zeile für Zeile durch. Schliesse jede Lücke. Führe alle 24 Szenarien und die Einzelprüfungen einschliesslich AT-13 bis AT-15, AT-18, AT-19 und AT-24 aus. |
| F · Pilotfähigkeit | Implementiere die technische Begrenzung auf ein Konto, ein Paar, eine Strategie, ein separat festgelegtes Kapital und die Freigabe mit Ablauf und Abbruchkriterien | Beweise in Isolation, dass unvollständige Angaben, fehlende Prüfungen und ein zweites Paar blockiert werden. Der echte Pilot wird ausschliesslich vom Eigentümer gestartet. |

Wenn ein externer Nachweis offen bleibt, kennzeichne ihn über alle nachfolgenden Stufen hinweg. Ein Ausfall externer Dienste darf die Arbeit an unabhängigen Liefergegenständen nicht beenden.

### Weboberfläche und Demo

Gestalte die Oberfläche als übersichtliches Betriebs-Cockpit in Deutsch (Schweiz). Stelle Vermögen, freie und reservierte Mittel, Nettoergebnis, maximale Verluste, Datenalter und offene Probleme in den Vordergrund. Die aktuelle Umgebung und die Notfallaktionen müssen sofort erkennbar sein. Diagramme und Listen führen zu nachvollziehbaren Details. Verwende konsistente Formatierung von Geld, Stückzahlen, Prozenten und Zeitstempeln. Halte CRUD-Dialoge, Sortierung, Suche und serverseitige Pagination über alle Ansichten einheitlich.

Erstelle eine ausdrücklich anwählbare, wiederholbare PAPER-Demo. Sie enthält virtuelle Guthaben, mehrere Bots, gegensätzliche Signale, eine Teilfüllung, eine doppelte Nachricht und einen Alarm. Die Demo durchläuft die echten Anwendungsdienste. Halte den regulären Erststart frei von Demodaten. Verhindere das Laden des Seeds in produktive Datenbanken. Prüfe die Kernabläufe mit Browserautomatisierung bei 360 und 1440 Pixel Breite und kontrolliere Screenshots, Konsole, fehlgeschlagene Anfragen, Dialoge und Navigation.

## 6. Prüfmatrix und belastbare Nachweise

Erzeuge früh ein maschinenlesbares Register, beispielsweise `docs/implementation/traceability.json`. Generiere daraus eine lesbare `docs/implementation/TRACEABILITY.md`. Jede Anforderung und jedes AT-Szenario erhält einen eigenen Datensatz. Ergänze separate Prüflisten für die neun Strategievorlagen, Seiten, Schnittstellen, Formeln und Betriebsunterlagen.

Ermittle die erwarteten Kennungen aus der ersten Spalte der Anforderungstabellen im Anhang. Die Zeilen beginnen mit einer Kennung wie `RSK-002` oder `AT-04`. Verweise in anderen Spalten zählen nicht erneut. Folgende Sollzahlen gelten für die beigefügte Version.

| Fachbereiche | Anzahl |
|---|---:|
| MOD | 6 |
| ARC | 6 |
| MKT | 8 |
| NEWS | 7 |
| QLT | 7 |
| LLM | 9 |
| LAB | 6 |
| BOT | 8 |
| PF | 11 |
| RSK | 9 |
| STOP | 6 |
| EXE | 9 |
| REC | 5 |
| FIN | 8 |
| SIM | 10 |
| REL | 5 |
| UI | 7 |
| API | 6 |
| SEC | 10 |
| OPS | 10 |
| NFR | 7 |
| **Einzelanforderungen** | **160** |
| **Durchgängige Szenarien AT-01 bis AT-24** | **24** |

Erfasse je Eintrag die ID, das Abnahmekriterium, die relevanten Quelldateien und Funktionen, konkrete Testnamen, den ausführbaren Testbefehl, den Implementierungsstand, das Prüfergebnis, einen Beleg und gegebenenfalls eine offene Voraussetzung. Trenne `OFFEN / TEILWEISE / IMPLEMENTIERT` von `NICHT_GEPRUEFT / BESTANDEN / FEHLGESCHLAGEN / BLOCKIERT`. Halte die Umgebung des Nachweises fest. Ein lokal bestandener Vertragstest ersetzt keinen externen Integrationsnachweis.

Implementiere einen in der CI ausführbaren Abgleich. Er erkennt fehlende, doppelte oder unbekannte IDs, verwaiste Pfade, fehlende Testzuordnungen und unbelegte Erfolgsmeldungen. Ein Abschlusscheck darf nur bei vollständig belegter Abdeckung erfolgreich sein. Verändere keine Sollzahlen, Grenzwerte oder Erwartungen, um einen Test erfolgreich erscheinen zu lassen.

### Prüfprogramm

- **Unit- und Eigenschaftstests.** Prüfe Grenzwerte, Rundung, Nenner null, Zeitfenster, Signalgültigkeit, Zahlungsströme, Drawdown, Budgeterhaltung, Reihenfolgeunabhängigkeit und die Formeln aus der Spezifikation.
- **Integration.** Verwende PostgreSQL mit TimescaleDB und reale Migrationen. Prüfe Sperren mit getrennten Verbindungen, Worker-Übernahmen, Persistenz nach Neustart, Outbox-Rollback, Rechte der Datenbankrollen und echte API-Antworten.
- **Fehlersimulation.** Unterbreche den Ablauf gezielt vor und nach kritischen Commits, zwischen Versand und Antwort, während der Stornierung und beim Wiederanlauf. Speise doppelte und vertauschte Ereignisse ein. Prüfe die tatsächlich gesendeten Aufträge am Testserver sowie die finalen Journal- und Risikowerte.
- **Ende-zu-Ende.** Implementiere AT-01 bis AT-24 als einzeln auffindbare Tests oder ausführbare Betriebsprüfungen. Prüfe jede beschriebene Wirkung. Ein Test, der lediglich einen HTTP-Erfolg oder eine vorhandene ID prüft, genügt nicht.
- **Last und Langzeitbetrieb.** Liefere startbare Lastgeneratoren, Messskripte und Auswertungen für NFR-001 bis NFR-007 mit den exakt geforderten Datenmengen und Messdauern. Führe die verfügbaren Prüfungen isoliert aus. Falls die Umgebung den echten 72-Stunden-Lauf oder die Referenzlast nicht zulässt, weise verkürzte Messungen als Vorprüfung aus. Protokolliere Start, Dauer, Fortschritt und den exakten Befehl für den vollständigen Lauf. Ein beschleunigter Uhrentest belegt keine 72 Stunden Dauerbetrieb.
- **Wiederherstellung.** Prüfe Sicherung und Rücksicherung auf frischen Testvolumes mit gesperrtem externem Handel. Miss Datenlücke und Wiederherstellungsdauer. Prüfe, dass kein alter Auftrag beim Restore erneut versendet wird.
- **Regression.** Führe vor Abschluss Build, Linting, Typprüfung, Migrationstest, Testsuiten, Browserprüfungen und Abdeckungsprüfung erneut aus. Prüfe den finalen Diff auf sensible Daten, unbeabsichtigte Änderungen, tote Bedienelemente, produktive Platzhalter und versteckte Testumgehungen.

## 7. Lieferumfang im Repository

Verwende bestehende gleichwertige Projektkonventionen oder lege folgende Artefakte an.

- Vollständiger Quellcode, produktionsfähige Adapter, Dockerfiles, Compose-Konfiguration, Abhängigkeitssperren, lokaler Asset-Build, Alembic-Migrationen, reproduzierbare PAPER-Seed-Daten und CI.
- `README.md` mit getesteten Befehlen für Einrichtung, sicheren Erstzugang, Migration, Start, Demo, Test, Statusprüfung und geordnetes Herunterfahren. Beschreibe Voraussetzungen, Ports und erwartete Ergebnisse.
- Eine einheitliche Befehlsoberfläche, etwa `make build`, `make up-paper`, `make migrate`, `make seed-paper`, `make check`, `make test-integration`, `make test-e2e`, `make test-acceptance`, `make test-load`, `make test-soak`, `make test-restore` und `make verify-requirements`. Jeder dokumentierte Befehl muss vorhanden sein. Der normale Start darf keine Liveaktivierung enthalten.
- Architekturübersicht, Datenmodell, OpenAPI-Dokument, Ereigniskatalog, Strategieformeln, Provider-Konfiguration, Rechteübersicht und Betriebsbuch mit Backup, Restore, Migration, Rückkehr zur Vorversion und Notfallabläufen.
- `docs/implementation/STATUS.md`, Prüfmatrix und `docs/implementation/ACCEPTANCE_REPORT.md` mit Build-Referenz, Testumgebung, Messwerten, Ergebnissen, fehlenden Nachweisen und Betreiberentscheidungen.

## 8. Abschluss und Wiederaufnahme

Beende die Arbeit erst nach der vollständigen Umsetzung und Überprüfung aller in der Umgebung möglichen Schritte. Ein initiales Gerüst, ein funktionierender Prototyp oder ein erfolgreicher PAPER-Durchlauf allein erfüllen diesen Auftrag nicht. Wenn ein tatsächlicher Blocker verbleibt, dokumentiere Ursache, betroffene IDs, versuchte Lösungen, den genauen Fortsetzungsbefehl und den nächsten prüfbaren Schritt. Bearbeite alle davon unabhängigen Punkte vor deiner Abschlussmeldung.

Antworte zum Abschluss auf Deutsch mit diesen Angaben.

1. Implementierter Umfang und verbleibende Lücken, getrennt nach Implementierung und Prüfung.
2. Anzahl der umgesetzten und nachweislich bestandenen Anforderungen von 160 sowie der bestandenen Szenarien von 24. Liste ausstehende IDs und Ursachen.
3. Getestete Startbefehle für die lokale PAPER-Umgebung und sichere Ersteinrichtung.
4. Pfade zur Prüfübersicht, zu den Testergebnissen und zum Betriebsbuch.
5. Aktueller Betriebsmodus und noch fehlende Voraussetzungen vor einer eigenständigen Pilotentscheidung des Eigentümers.

**Beginne jetzt mit der Repository-Prüfung. Setze danach die vollständige Spezifikation in der beschriebenen Reihenfolge um.**

---

<!-- BEGIN_TRADING_REQUIREMENTS_V1 -->
# Requirements Specification – Automatisierte Trading-Plattform

| Dokumentmerkmal | Festlegung |
|---|---|
| Version und Stand | 1.0 · 1. Januar 2027 |
| Grundlage | Trading_Plattform_Konzept.md, Version 1.0 |
| Umfang | 15 Kapitel, 160 einzeln prüfbare Anforderungen und 24 durchgängige Abnahmeszenarien |
| Status | Soll-Spezifikation für Umsetzung und Abnahme. Keine Freigabe für Echtgeld |
| Zielgruppe | Betreiber, Softwareentwicklung, Qualitätssicherung und IT-Betrieb |
| Produktgrenze | Privater Eigenhandel auf einem Binance-Spot-Konto, Erweiterbarkeit über Adapter |
| Sprache | Deutsch (Schweiz) in der Oberfläche, Englisch für technische Bezeichner |

**Ziel des Produkts.** Eine bestätigte Einzahlung wird automatisch berücksichtigt. Mehrere Strategien teilen sich ein Konto und dürfen zusammen nur das freigegebene Kapital beanspruchen. Der Betreiber kann für jede Position den Weg vom Eingangssignal bis zur letzten Buchung nachvollziehen. Bei einem ungeklärten Kontostand sperrt das System neue Risiken und zeigt die konkrete Ursache sowie die nötigen Schritte zur Wiederaufnahme an.

**Leseregel.** Jede Anforderung mit ID ist für den vollständigen Produktumfang verbindlich. Der Präfix bezeichnet den Fachbereich, die laufende Nummer die einzelne Anforderung. IDs bleiben bei späteren Änderungen stabil. Die rechte Spalte definiert den minimalen Prüfnachweis. Die übergreifenden Abnahmeszenarien ergänzen diese Einzelprüfungen. Beschriebene Beispielbeträge sind Testdaten. Technische Zielwerte und Zeitgrenzen sind vorgeschlagene, messbare Projektvorgaben. Für finanzielle Livegrenzen gibt es keine automatisch aktivierten Standardwerte.

## Inhalt

1. [Umfang und Betriebsarten](#umfang)
2. [Architektur und Berechtigungen](#architektur)
3. [Datenbeschaffung und Marktqualität](#daten)
4. [Quality Bot, Modelle und Strategielabor](#ki)
5. [Strategien und Bot-Verwaltung](#bots)
6. [Portfolio, Hauptbot und Risikogruppen](#portfolio)
7. [Risikoprüfung und Notfallsteuerung](#risiko)
8. [Orderausführung und Kontenabgleich](#orders)
9. [Buchhaltung und Performance](#buchhaltung)
10. [Simulation, Validierung und Freigabe](#validierung)
11. [Weboberfläche und Bedienabläufe](#web)
12. [Datenmodell und Schnittstellen](#schnittstellen)
13. [Sicherheit, Betrieb und Qualitätsziele](#betrieb)
14. [Abnahmeszenarien und Lieferplan](#abnahme)
15. [Betreiberentscheidungen und Referenzen](#referenzen)

<a id="umfang"></a>

## 1. Umfang und Betriebsarten

Der normale Arbeitstag besteht aus automatischer Überwachung, Handel nach geprüften Regeln und einem Tagesabschluss. Eingriffe sind bei Kapitalerhöhungen über das bisherige Limit, neuen produktiven Regelversionen, schwerwiegenden Störungen oder konkreten KI-gestützten Livevorschlägen vorgesehen. Ein positives Handelsergebnis ist keine zugesicherte Produkteigenschaft.

### 1.1 Systemgrenze

| Im Lieferumfang | Ausserhalb des Lieferumfangs |
|---|---|
| Ein Betreiber, mehrere technische Rollen, ein eigenes Livekonto und getrennte Testkonten | Mandantenbetrieb, Kundengelder, Copy Trading, öffentliche Anlageberatung |
| Long-Positionen auf Binance Spot, ein konfiguriertes Abrechnungsasset pro Konto, optionale CHF-Anzeige | Kreditaufnahme, Leerverkäufe, Margin, Futures, Optionen, Hebel |
| Bestandsabgleich und Klassifikation externer Geldbewegungen | Auszahlungen, Umbuchungen, Karten- oder Bankanbindung, Verwahrung von Wallet-Schlüsseln |
| 15-Minuten- und Stundenstrategien, laufende Risiko- und Orderüberwachung | Hochfrequenzhandel und garantierte Ausführungspreise |
| RSS/Atom, HTTP-APIs, lokale Modelle und OpenAI-API | Umgehung von Zugriffsrechten, automatisch ausgeführter KI-Code, garantierte Datenlizenzen |

### 1.2 Betriebsarten und Entscheidungen

Ausführungsumgebung und Entscheidungsweg bilden zwei getrennte Merkmale. Eine im Labor bearbeitete Bot-Instanz kann durch einen Anzeigewechsel niemals zu einer Liveinstanz werden.

| Umgebung | Daten und Ausführung | Zulässige Entscheidungen |
|---|---|---|
| BACKTEST | Versionierte historische Daten, simulierte Zeit und Ausführung | Regeln und markierte KI-Experimente |
| PAPER | Laufende Kurse, lokaler Broker mit virtuellem Guthaben | Regeln, KI-Experimente, automatische Vergleichsläufe |
| TESTNET | Separater Binance-Testzugang und virtuelle Bestände | Integrationstests der Order- und Fehlerpfade |
| LIVE / RULES | Reale Börse, vorab freigegebene deterministische Regeln | Automatik innerhalb des genehmigten Auftrags |
| LIVE / REVIEW | Reale Börse, befristeter Einzelvorschlag | Menschliche Prüfung des konkreten Vorgangs vor erneuter Risikoprüfung |

Je produktiver Strategieinstanz ist genau ein Entscheidungsweg aktiv. Alle Wege teilen sich denselben Kontostand und dieselben Grenzen.

### 1.3 Inbetriebnahme und Zustandswechsel

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| MOD-001 | Eine Neuinstallation startet in PAPER ohne aktive Börsen- oder Modellschlüssel. | Nach dem ersten Start zeigt das Cockpit null aktive Liveinstanzen. Ausgehende Aufrufe an private Live-Endpunkte bleiben aus. |
| MOD-002 | Umgebung, Konto und Version gehören zu jedem fachlichen Datensatz, Auftrag und Ereignis, soweit kontoabhängig. | Ein PAPER-Auftrag mit einer LIVE-Konto-ID wird vor jeder externen Verbindung abgelehnt. |
| MOD-003 | Liveaktivierung erfordert eine dokumentierte Prüfliste, frische MFA, Kontokennung, freigegebene Symbole, absolute Kapitalgrenze und eine gültige Regelversion. | Bei einem fehlenden Feld nennt die Oberfläche die Sperrursache. Die API liefert denselben Entscheid. |
| MOD-004 | Die Zustände STARTING, SYNCING, READY, PAUSED, BLOCKED und RECOVERING müssen mit Beginn, Ursache und erlaubten Aktionen gespeichert werden. | Nach Neustart gelangt ein zuvor gesperrtes Konto über SYNCING zurück nach BLOCKED. Ein Neustart hebt keine Sperre auf. |
| MOD-005 | Nur READY darf neue Risiken erzeugen. In anderen Zuständen bleiben Abgleich, Warnungen und explizit sichere Reduktionspfade verfügbar, sofern ihre Voraussetzungen erfüllt sind. | Ein pausiertes Konto lehnt den Kauf ab und lässt einen vollständig gedeckten, geprüften Ausstieg zu. |
| MOD-006 | Ein Wechsel der Ausführungsumgebung erfolgt über eine neue Instanz mit separater Konfiguration. | Klonen übernimmt keine Positionen, Freigaben, Schlüssel, Aufträge oder Kontostände. |

<a id="architektur"></a>

## 2. Architektur und Berechtigungen

### 2.1 Zielarchitektur

Ein gemeinsames versioniertes Python-Projekt wird über Docker Compose in getrennten Prozessen betrieben. Jeder Prozess erhält eine eigene Datenbankrolle und explizit begrenzte Netzwerk- und Secret-Zugriffe. Eine weitere Bot-Instanz erfordert keinen Containerneustart.

```mermaid
flowchart TD
    N["Quellenadapter"] --> Q["Quality Bot"]
    Q --> L["Strategielabor"]
    L --> H["Menschliche Prüfung"]
    H --> V["Freigegebene Regeln"]
    M["Marktdaten"] --> L
    M --> T["Trading-Bots"]
    V --> T
    T --> P["Master Bot"]
    P --> R["Risk Engine"]
    H -->|Einzelvorschlag| R
    R --> E["Orderdienst"]
    E --> B["Binance Spot"]
    B --> A["Journal und Abgleich"]
    A --> R
    A --> P
```

| Prozess | Hauptaufgabe | Zugriffsgrenze |
|---|---|---|
| web | FastAPI, Jinja2, lokal kompiliertes Tailwind CSS, lokale Charts, SSE | Bedienbefehle und Leseansichten, keine Ordersignatur |
| market-data | Öffentliche Streams, Zeitabgleich, REST-Nachladen, Handelsregeln | Nur freigegebene Marktdatendienste |
| news-worker | Zeitgesteuerte Quellenadapter, Herkunft, Rohdaten | Nur freigegebene externe Quellen |
| research und model-gateway | Klassifikation, Modellprofile, Hypothesen und Tests | Schreibzugriff ausschliesslich auf Forschungsdaten und Vorschläge |
| portfolio | Strategieinstanzen, Hauptbot, Verrechnung, Zielpositionen | Darf Absichten erzeugen, keine Risikofreigaben |
| risk | Richtlinien auswerten, Beträge reservieren, Freigaben ausstellen | Keine Änderung von Richtlinien und kein Börsenschlüssel |
| execution | Börsenadapter, Orderstatus, Ausführungen und Kontenabgleich | Einziger Dienst mit produktivem Handelsschlüssel |
| postgres | PostgreSQL, TimescaleDB, SQLAlchemy und Alembic | Private Netze, getrennte Datenbanken für reale und virtuelle Konten |
| scheduler und watchdog | Aufgabenplanung, Warnungen, Berichte und Zustandsprüfung | Keine Handelsbefehle. Externe Überwachung der gesamten VM |

### 2.2 Rollen

Ein Betreiber darf mehrere Rollen besitzen. Eine separate zweite Person ist im privaten Betrieb keine Voraussetzung. KI-Dienste können keine menschliche Rolle übernehmen.

| Fähigkeit | Leser | Operator | Eigentümer |
|---|:---:|:---:|:---:|
| Cockpit, bereinigtes Journal und Analyse lesen | Ja | Ja | Ja |
| Bots im Labor verwalten, Tests starten, Alarme quittieren | – | Ja | Ja |
| Liveeinstiege stoppen, offene Einstiege gezielt stornieren | – | Ja | Ja |
| Strategie, Limit, Einzelvorschlag oder Wiederanlauf freigeben | – | – | Ja |
| Livekonto aktivieren, Bestände abbauen, Schlüssel und Rollen verwalten | – | – | Ja |

### 2.3 Steuerung und Prozessgrenzen

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| ARC-001 | Jeder API-Aufruf und Hintergrundbefehl muss die Rolle, den Geltungsbereich und den aktuellen Kontozustand prüfen. | Ein Leser erhält bei direktem POST auf eine Pause 403. Kein Folgeauftrag wird erzeugt. |
| ARC-002 | Fachliche Änderungen und Ereignisse werden gemeinsam mittels transaktionaler Outbox gespeichert. | Bei Rollback bleiben beide aus. Ein Absturz nach Commit lässt den Folgeauftrag wiederauffindbar. |
| ARC-003 | Worker müssen Aufträge befristet beanspruchen, wiederholte Ereignisse erkennen und endgültig fehlerhafte Aufgaben in eine Fehlerliste verschieben. | Eine abgelaufene Bearbeitung kann übernommen werden. Ein doppeltes Ereignis hat nur eine Buchungswirkung. |
| ARC-004 | Eine aktive Instanz pro Konto darf externe Handelsbefehle senden. Veraltete Eigentümer verlieren nach Übernahme die Sendeberechtigung. | Zwei parallel gestartete Sender erzeugen nur einen Versand. Bei unklarer Übernahme bleibt das Konto gesperrt. |
| ARC-005 | Weboberfläche, LLM und Labor dürfen keinen erforderlichen Laufzeitschritt für RULES bilden. | Nach Abschalten dieser Dienste werden offene Ausführungen weiter erfasst und Schutzregeln weiter ausgewertet. |
| ARC-006 | Änderungen kritischer Konfiguration müssen versioniert und erst nach atomarer Aktivierung wirksam werden. | Zwei Bearbeiter derselben Version verursachen einen Versionskonflikt. Kein Teil einer abgelehnten Änderung wird aktiv. |

<a id="daten"></a>

## 3. Datenbeschaffung und Marktqualität

### 3.1 Marktdaten und Symbolkatalog

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| MKT-001 | Symbolstatus, Basis- und Abrechnungsasset, zulässige Ordertypen, Preisraster, Mengenraster und Wertgrenzen von der Börse laden und historisieren. | Eine geänderte Mindestmenge invalidiert betroffene offene Freigaben und wird vor erneutem Versand berücksichtigt. |
| MKT-002 | Streams für Geldkurs, Briefkurs und Kerzen verwalten. Börsenzeit, Empfangszeit, Ereigniskennung und Quelle speichern. | Zwei gleiche Schlussereignisse ergeben genau eine abgeschlossene Kerze und maximal eine Folgeentscheidung je Instanz. |
| MKT-003 | Strategien nur nach bestätigtem Kerzenschluss und vollständiger Aufwärmphase auswerten. | Eine noch offene Kerze verändert kein Handelssignal. Nach 19 von 20 benötigten Kerzen ist der Bot im Zustand WARMING_UP. |
| MKT-004 | Datenlücken, veraltete und unplausible Kurse kennzeichnen. Fehlende Zeiträume über REST nachladen und prüfen. | Bei einer fehlenden 15-Minuten-Kerze werden neue Signale dieses Markts blockiert. Nachladen erzeugt keine historischen Liveorders. |
| MKT-005 | Geplante Wiederverbindungen, Heartbeats, verzögerte Wiederholungen mit Zufallsanteil und erneute Abonnements unterstützen. | Ein erzwungener Verbindungswechsel mit überlappenden Daten verursacht weder ein unbemerktes Loch noch ein doppeltes Signal. |
| MKT-006 | Alter von Kurs, Filterdaten und letzter Kontosynchronisation getrennt je Profil überwachen. Zeitabweichung gegen die Börse prüfen. | Bei Überschreitung eines Grenzwerts liefert der Risikodienst einen eindeutigen Sperrgrund und den gemessenen Wert. |
| MKT-007 | Handelsaussetzung, Delisting oder unzulässiges Paar müssen neue Orders verhindern. | Ein Statuswechsel löst eine Prüfung offener Orders, einen Alarm mit betroffenen Beständen und eine Sperre aus. |
| MKT-008 | Marktdaten für reproduzierbare Tests mit Datenstand, Korrekturen und Symbolhistorie exportieren. | Ein früherer Testlauf kann nach einer Datenkorrektur mit dem ursprünglichen Stand wiederholt werden. |

### 3.2 Nachrichten-Bots und Quellen

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| NEWS-001 | Die Oberfläche verwaltet Quellen mit Typ, Kategorie, Sprache, URL, Authentifizierungsverweis, Intervall, Zeitzone, Lizenzprofil, Kostenrahmen und Aktivstatus. | Je ein RSS-, Atom- und JSON-API-Beispiel lässt sich testen, aktivieren, pausieren und archivieren. |
| NEWS-002 | Kategorien für Krypto, Finanzmärkte, Politik, Börsenhinweise, soziale Medien, On-Chain-Ereignisse, Makrodaten und Sicherheitsmeldungen unterstützen. | Alle acht Kategorien sind separat filterbar. Nicht eingerichtete externe Anbieter sind als inaktiv erkennbar. |
| NEWS-003 | Je Quelle Abrufgrenzen, Cursor, letzte erfolgreiche Abfrage, Fehlerzähler und nächste Ausführung führen. | Bei HTTP 429 respektiert der Adapter die übermittelte Wartezeit. Andere Quellen laufen weiter. |
| NEWS-004 | Zeitpunkt der Veröffentlichung, Erstbeobachtung, Abruf, Abschluss der Analyse und Korrektur separat speichern. | Eine heute erfasste Meldung von gestern ist in einem gestrigen Testlauf unsichtbar. |
| NEWS-005 | Artikel über kanonische URL, Anbieter-ID und Inhaltsfingerabdruck entdoppeln. Korrekturen versionieren und Widerrufe verknüpfen. | Zweimaliger Abruf erzeugt einen Artikel. Ein veränderter Text ergibt eine zweite Version desselben Artikels. |
| NEWS-006 | Speicherung und Übertragung nach Quellenrechten beschränken. Bei unbekannter Freigabe nur zulässige Metadaten verarbeiten. | Eine Quelle ohne Volltext- oder Cloudfreigabe erscheint weder mit Volltext im Archiv noch im externen Modellaufruf. |
| NEWS-007 | Deaktivierte und veraltete Quellen in der Übersicht unterscheiden und Rückstände nach Störungen kontrolliert abarbeiten. | Ein nachgelieferter abgelaufener Artikel ist historisch sichtbar und löst keinen aktuellen Vorschlag aus. |

<a id="ki"></a>

## 4. Quality Bot, Modelle und Strategielabor

Jede Meldung bleibt bis zur Prüfung ein Fremdinhalt. Die Beleglage eines Ereignisses, die Sicherheit einer Klassifikation und die vermutete Marktwirkung werden unabhängig voneinander dargestellt. Ein Analyst kann beispielsweise die Echtheit einer Mitteilung bestätigen und ihre Kurswirkung als unbekannt einstufen.

### 4.1 Quality Bot

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| QLT-001 | Meldungen nach Ursprung, Entitäten, zeitlicher Nähe und Ähnlichkeit zu Ereignissen gruppieren. Die Gruppierung muss manuell korrigierbar und versioniert sein. | Vier Kopien derselben Agenturmeldung zeigen vier Artikel und einen unabhängigen Ursprung. |
| QLT-002 | Ereignistyp, betroffene Assets, Richtung, Zeithorizont, Belegstellen, Gegenbelege und Gültigkeitsende strukturiert ausgeben. | Ein nicht eindeutig auflösbares Symbol bleibt UNRESOLVED und wird keinem handelbaren Paar automatisch zugeordnet. |
| QLT-003 | Die Status UNCONFIRMED, CONFIRMED, DISPUTED, RETRACTED und EXPIRED mit begründeten Übergängen führen. | Ein Widerspruch bleibt sichtbar. Ein Widerruf markiert abhängige Vorschläge zur erneuten Prüfung. |
| QLT-004 | Bestätigungsregeln je Ereignisklasse definieren. Eine offizielle eigene Mitteilung oder die hinterlegte Zahl unabhängiger Quellen kann eine Bestätigung begründen. | Ein Modellscore von 99 bei fehlenden Belegen allein setzt den Status niemals auf CONFIRMED. |
| QLT-005 | Quellenqualität, Aktualität, Relevanz und Stimmung getrennt darstellen. Berechnungsregel, Version und Unsicherheit speichern. | Eine Detailansicht erklärt die Eingaben jedes Scores. Unkalibrierte Werte erscheinen nicht als Eintrittswahrscheinlichkeit. |
| QLT-006 | Jede verwendete Quelle muss auf eine vorhandene, zum Bewertungszeitpunkt verfügbare Version verweisen. | Eine erfundene Quellen-ID verwirft die Bewertung und erzeugt einen prüfbaren Fehler. |
| QLT-007 | Qualität gegen einen versionierten, manuell markierten Datensatz messen. | Der Bericht enthält Präzision, Trefferquote relevanter Ereignisse, Fehlalarme, übersehene kritische Meldungen, Fallzahl und Kosten je Ereignis. |

### 4.2 Provider und Modellprofile

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| LLM-001 | Einen lokalen Ollama-Adapter und einen OpenAI-Responses-API-Adapter hinter einer gemeinsamen Schnittstelle anbieten. | Derselbe Beispielauftrag liefert über beide Adapter ein validiertes Ergebnis oder einen normierten Fehler. |
| LLM-002 | Profile je Aufgabe für Klassifikation, Übersetzung, Entitäten, Gegenprüfung, Hypothesen, Testauswertung und Bericht frei zuordnen. | Ein Wechsel des Berichtsmodells verändert die Klassifikation und bestehende Modelleinstellungen anderer Aufgaben nicht. |
| LLM-003 | Provider, erlaubtes Ziel, Modellkennung, Prompt-, Schema- und Modellversion, Kontextlimit, Ausgabegrenze, Temperatur falls unterstützt, Zeitlimit, Parallelität und Fallback speichern. | Ein Verbindungstest prüft Fähigkeiten und weist inkompatible Einstellungen vor Aktivierung aus. |
| LLM-004 | JSON-Antworten mit Pydantic sowie fachlichen Regeln validieren. Ablehnung, Zeitüberschreitung, abgeschnittene Antwort und unbekannte Felder unterscheiden. | Fehlerhafte Antworten erzeugen keinen gültigen Vorschlag. Der Fehler enthält eine bereinigte Diagnose. |
| LLM-005 | Vor jedem Aufruf Datenklassen, Quellenrechte und Zielprovider prüfen. Ein Wechsel von lokal auf extern erfordert explizite Freigabe pro Aufgabe. | Bei lokalem Ausfall und gesperrter Cloud verbleibt der Auftrag in der Warteschlange. Der externe Testserver empfängt null Anfragen. |
| LLM-006 | Tages- und Monatsgrenzen pro Provider und Aufgabe vor parallelen Aufrufen reservieren. Verbrauch und Schätzung getrennt speichern. | Zwei konkurrierende Anfragen oberhalb des Restbudgets werden nie beide zugelassen. Unbekannte Preise sperren kostenpflichtige Aufrufe bis zur Klärung. |
| LLM-007 | Externe Texte dürfen keine Werkzeuge, Shell, frei wählbare URLs, Secrets, Rollen oder Liveänderungen auslösen. | Ein Artikel mit einer Kaufanweisung und einem externen Link verursacht weder einen Netzaufruf zum Link noch eine Änderung im Livekonto. |
| LLM-008 | Modellläufe mit Eingabereferenzen, Modellkennung, Laufzeit, Tokenverbrauch, Kosten, Ergebnis und Validierungsstatus protokollieren. | Ein Bericht lässt sich seiner Modell- und Prompt-Version zuordnen. Secret-Werte fehlen in Export und Protokoll. |
| LLM-009 | Bei Providerfehlern begrenzte Wiederholungen, Unterbrechung weiterer Aufrufe und kontrollierte Wiederaufnahme verwenden. | Bei Dauerausfall entsteht kein unbegrenzter Aufrufzyklus. Der Zahlenbericht wird dennoch erzeugt. |

### 4.3 Forschung und KI-gestützte Einzelvorschläge

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| LAB-001 | Hypothesen mit Urheber, Datenbasis, Annahme, Vergleichsstrategie, erlaubten Parametern, Erfolgs- und Abbruchkriterien vor einem Lauf einfrieren. | Nachträgliche Änderungen erzeugen eine neue Hypothese mit Vorgängerreferenz. |
| LAB-002 | Nur eine deklarative Kombination registrierter Strategiebausteine zulassen. | Unbekannte Funktionen, Python-Code und Parameter ausserhalb des Schemas werden vor dem Lauf abgelehnt. |
| LAB-003 | Zeitgesteuerte Variantenvergleiche mit Laufzahl-, Ressourcen- und Kostenobergrenze durchführen. | Der Nachtlauf endet beim Limit. Alle Varianten einschliesslich Fehlversuchen bleiben im Ergebnis sichtbar. |
| LAB-004 | Unbeaufsichtigte RULES-Instanzen dürfen ausschliesslich freigegebene deterministische Regeln und zugelassene nichtgenerative Daten verwenden. | Ein positives oder negatives Modellereignis verändert im Paralleltest weder Order noch Limit, Status oder Priorität eines RULES-Bots. |
| LAB-005 | Eine Person muss jeden KI-beeinflussten LIVE/REVIEW-Vorschlag einzeln prüfen. Ansicht zeigt Quellen, Unsicherheit, Symbol, Seite, Menge, Preisgrenze, Gebühren, Kapitalwirkung und Ablauf. | Ohne frische Bestätigung gibt es keine Orderabsicht. Geänderte Daten, widerrufene Belege oder Ablauf machen die Bestätigung ungültig. |
| LAB-006 | Bestätigte Einzelvorschläge an dieselbe verbindliche Risiko- und Ausführungsprüfung übergeben wie automatische Aufträge. | Ein bestätigter Vorschlag über der Asset-Grenze wird abgelehnt. Eine Bestätigung kann nur einmal verbraucht werden. |

<a id="bots"></a>

## 5. Strategien und Bot-Verwaltung

### 5.1 Strategiekatalog

Das vollständige Produkt stellt alle folgenden Vorlagen im Labor bereit. Eine Vorlage besitzt keine implizite Livefreigabe. Für jede Vorlage sind die Berechnungsformel, benötigte Historie, Ein- und Ausstiegsregeln, Parametergrenzen und deterministische Beispieldaten mit erwarteten Zielpositionen zu liefern.

| Vorlage | Parametrierung | Wesentlicher Grenzfall |
|---|---|---|
| Trendfolge | Schneller und langsamer Durchschnitt, Volatilitätsgrenze, Ausstieg beim Gegensignal | Kurzes Fenster muss kleiner sein als langes Fenster |
| Mean Reversion | Mittelwertfenster, Ein- und Austrittsabweichung, maximale Haltedauer | Bei Streuung null kein standardisiertes Signal |
| Momentum | Rückblick, Mindestbewegung, Ausstiegsschwelle | Fehlender Vergleichskurs blockiert Berechnung |
| Breakout | Vorherige Handelsspanne, Volumen- und Spreadfilter | Aktuelle Kerze gehört nicht zur Referenzspanne |
| Grid | Unter- und Obergrenze, Stufen, Gesamtbudget, Ende bei Bereichsverletzung | Alle offenen Stufen zusammen reservieren, keine ungedeckten Verkäufe |
| DCA | Takt, Betrag, Kostenlimit und Laufzeit | Versäumte Termine nicht automatisch als Sammelkauf nachholen |
| Ereignisfilter und Sentiment | Ereignistyp, Gültigkeit, Qualität, Kontrollgruppe | KI-abhängige Varianten bleiben im Labor oder in REVIEW |
| Volatilitätssteuerung | Messfenster, Zielschwankung, maximale Skalierung | Keine Division durch null und keine Hebelwirkung |
| Rebalancing | Zielgewichte, Bandbreiten, Mindestwert, Frequenz | Verkaufserlös erst nach bestätigter Ausführung verfügbar |

### 5.2 Bot-Lebenszyklus

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| BOT-001 | Bots per Dialog erstellen, duplizieren, konfigurieren, starten, pausieren, stilllegen und archivieren. | Archivierte Bots sind nicht mehr startbar. Historische Buchungen bleiben lesbar. |
| BOT-002 | Pflichtfelder sind eindeutiger Name je Konto und Umgebung, Strategieversion, Profil, Gruppe, Paare, Zeitrahmen, Budget, Priorität und Ausstiegsregel. | Inkompatible Paare, negative Budgets und fehlende Gruppenzuordnung werden serverseitig abgewiesen. |
| BOT-003 | DRAFT, WARMING_UP, RUNNING, PAUSED, EXIT_ONLY, ERROR und ARCHIVED mit erlaubten Übergängen abbilden. | Eine Instanz mit Bestand kann nur mit dokumentierter Zuständigkeitsübergabe archiviert werden. |
| BOT-004 | Jeder Strategieaufruf liefert Zielmenge, Begründungscode, Eingabestand, Gültigkeit, verantwortliche Regelversion und stabile Signal-ID. | Erneutes Verarbeiten derselben Daten erzeugt dieselbe Zielmenge und keinen neuen Auftrag. |
| BOT-005 | Bei Pause zwischen neuen Einstiegen, laufender Bestandsverwaltung und explizitem Abbau unterscheiden. | Eine Pause löst keinen ungeplanten Verkauf aus. Bestehende Schutzregeln bleiben zugeordnet. |
| BOT-006 | Fehler einzelner Bots isolieren und mit Laufzeitlimit, letztem Erfolg und nächstem Versuch anzeigen. | Eine Endlosschleife in einem Testbaustein stoppt nach Zeitlimit. Ein zweiter Bot verarbeitet dieselbe Kerze erfolgreich. |
| BOT-007 | Strategieänderungen als neue Version mit Vergleich, Prüfergebnis, Vorgänger und Rückkehrplan speichern. | Ein Rückwechsel lässt historische Ausführungen unverändert und überprüft die Kompatibilität offener Positionen. |
| BOT-008 | Für jede Vorlage positive und negative Referenzfälle sowie einen Grenzfall aus dem Katalog automatisieren. | Alle neun Vorlagen besitzen reproduzierbare Tests einschliesslich korrekter Ablehnung unzulässiger Parameter. |

<a id="portfolio"></a>

## 6. Portfolio, Hauptbot und Risikogruppen

### 6.1 Berechnungsregeln

Alle Kapitalwerte gelten in der gewählten Abrechnungseinheit. Die folgenden Regeln gelten auch im Simulator. Eine offene Kauforder bindet Risikobudget, selbst wenn sie noch keine Vermögensänderung ausgelöst hat.

| Zeichen | Bedeutung |
|---|---|
| E | Marktwert aller bestätigten, dem Portfolio zugeordneten Bestände einschliesslich extern gesperrter Mengen. Ungeklärte Zugänge sind nicht disponierbar |
| C | Absolut freigegebene Handelsobergrenze |
| R | Höherer Wert aus absoluter Mindestreserve und prozentualer Reserve bezogen auf E |
| B | Maximales Handelsbudget, gleich `max(0, min(C, E − R))` |
| X | Marktwert gehaltener Handelspositionen ohne Abrechnungsasset |
| O | Noch nicht ausgeführte Kaufverpflichtungen inklusive ungeklärter Aufträge und interner Freigaben, je Absicht genau einmal zum maximal belastbaren Wert |
| F | Bei der Börse frei verfügbares, bestätigtes Abrechnungsasset nach Abzug nicht zugeordneter Guthaben |
| I | Teil der Kaufverpflichtungen, der noch nicht im gesperrten Börsenbestand enthalten ist |
| P | Zusätzlicher Betriebspuffer für Kosten, soweit diese noch nicht in O oder I enthalten sind |

**Verfügbar für neue Kaufverpflichtungen** ist höchstens `max(0, min(B − X − O, F − R − I − P))`. Die neue Verpflichtung umfasst den maximalen Kaufwert und die noch zu erwartenden Gebühren. Gruppen-, Bot-, Asset- und Verlustgrenzen können den Betrag weiter reduzieren. Ein fehlender Bewertungskurs sperrt die Freigabe. Eine Überschreitung durch Kursbewegungen erzeugt eine Meldung und die definierte Reduktionsprüfung.

**Beispiel für eine Reservierung.** E = 10’000, C = 8’000, R = 2’000, X = 3’000, O = 1’000, davon bereits extern gesperrt 700. Dann sind F = 6’300, I = 300 und bei P = 50 noch `min(4’000, 3’950) = 3’950` verfügbar. Die 700 werden im Liquiditätstest nicht doppelt abgezogen.

### 6.2 Risikogruppen

Der Einrichtungsassistent bietet die Profile Defensiv, Ausgewogen und Dynamisch an. Weitere Profile können hinzugefügt werden. Die Simulation illustriert die Verteilung des Handelsbudgets von 8’000.

| Profil | Gewicht am Handelsbudget | Kapitalgrenze | Szenario bei Multiplikator 0,5 |
|---|---:|---:|---:|
| Defensiv | 50 % | 4’000 | 2’000 |
| Ausgewogen | 35 % | 2’800 | 1’400 |
| Dynamisch | 15 % | 1’200 | 600 |

Jedes Profil enthält Gewicht, absolutes Limit, Positionenzahl, Asset- und Konzentrationsgrenze, Risikobetrag je Position, Tagesverlustgrenze, Drawdown-Grenze, maximales Umsatzvolumen pro Tag, maximale Haltedauer soweit anwendbar, Abkühlzeit, erlaubte Strategien und Symbole. Für produktive Profile sind die Werte explizit festzulegen.

### 6.3 Hauptbot und Budgetierung

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| PF-001 | Externe Zugänge anhand stabiler Bewegungsreferenzen erkennen, gegen den Kontostand prüfen und erst nach sicherer Klassifikation disponieren. | Eine zweimal gemeldete Einzahlung erhöht den Bestand nur einmal. Eine ungeklärte Erhöhung bleibt gesperrt. |
| PF-002 | Automatisch nutzbares Kapital strikt auf B und verfügbare Liquidität beschränken. | Eine zusätzliche Einzahlung von 5’000 bei zuvor 10’000 und C gleich 8’000 belässt B bei 8’000 und hebt keine Verlustsperre auf. |
| PF-003 | Gruppenlimits als Minimum aus absoluter Grenze und B mal Gewicht mal Marktphasenfaktor berechnen. Zulässige Faktoren liegen zwischen null und eins. | Gewichte über insgesamt 100 Prozent werden abgelehnt. Bei weniger als 100 Prozent bleibt der Rest ungenutzt. |
| PF-004 | Die Marktphase aus versionierten Regeln für Trend, Volatilität und Liquidität auf abgeschlossenen Daten bestimmen. Mindestdauer, Ein- und Austrittsschwellen sowie Verhalten bei Unsicherheit festlegen. | Ein kurzzeitiger Schwellenwechsel ohne Mindestdauer löst keinen Wechsel aus. Kritische Risikosperren wirken sofort. |
| PF-005 | Hauptbot darf innerhalb freigegebener Regeln drosseln, pausieren und nach Abkühlzeit normalisieren. Manuelle und harte Sperren sind vorrangig. | Eine Erholung des Markts setzt keine manuell gestoppte Gruppe in Betrieb. |
| PF-006 | Zielmengen je Asset auf einen einheitlichen Bewertungszeitpunkt beziehen. Bestände und verbleibende offene Mengen bei der Differenzbildung berücksichtigen. | Zwei identische Berechnungen bei noch offener erster Order erzeugen keine doppelte Order. |
| PF-007 | Gegenläufige Ziele desselben Kontos vor Ausführung verrechnen. Interne Überträge zwischen Bots zu dokumentiertem Referenzkurs separat buchen und auf beiden Seiten prüfen. | Kaufwunsch 600 und Verkaufswunsch 250 ergeben 350 externen Bedarf. Bei 200 freiem Asset-Limit werden höchstens 200 inklusive Kosten zugelassen. |
| PF-008 | Bei knappen Mitteln zuerst gültige Risikoreduktionen, dann freigegebene Prioritäten und innerhalb einer Stufe proportionale Zuteilung anwenden. Rundungsreste nach stabiler Bot-ID verteilen. | Eine andere Eingangsreihenfolge verändert die Zuteilung nicht. Keine Zuteilung überschreitet die Anfrage. |
| PF-009 | Teilfüllungen und Kosten anteilig auf die tatsächlich beteiligten Bots verbuchen. | Die Summe der Bot-Mengen und Gebühren entspricht je Asset der externen Ausführung. Rundungsreste bleiben nachvollziehbar. |
| PF-010 | Freies Gruppenbudget nur nach expliziter Verteilungsregel verschieben. Vorherige Verluste dürfen keine automatische Erhöhung der genehmigten Grenzen auslösen. | Eine pausierte Gruppe vergrössert das Budget der anderen Gruppen ohne freigegebene Regel um null. |
| PF-011 | Simulationsvorschau für jede Limitänderung mit aktuellen Positionen und offenen Orders berechnen. | Die Vorschau listet künftig gesperrte Bots und überzogene Grenzen. Vor der Aktivierung gibt es keine Handelswirkung. |

<a id="risiko"></a>

## 7. Risikoprüfung und Notfallsteuerung

**Prüfreihenfolge.** Konto und Sperren → Gültigkeit der Absicht → Aktualität der Daten → Handelsstatus → Bestand und offene Verpflichtungen → globale Limits → Gruppe und Bot → Asset und korrelierte Positionen → Liquidität, Kosten und Preisgrenze → Börsenraster → atomare Reservierung. Eine Freigabe gilt genau für Konto, Umgebung, Seite, Symbol, Ordertyp, Höchstmenge, zulässigen Preisbereich, Konfigurationsversion und Frist.

**Positionsgrösse.** Bei einer Strategie mit definiertem Ausstieg beträgt die risikobedingte Höchstmenge `Verlustbudget / (Abstand zum Ausstieg + geschätzte Kosten und Slippage je Einheit)`. Ist der Abstand ungültig, wird der Einstieg abgelehnt. Bei fehlendem Ausstiegsniveau ist ein explizit genehmigtes alternatives Risikomodell erforderlich. Die geplante Verlustgrenze ist keine Garantie für den Ausführungspreis.

### 7.1 Verbindliche Prüfungen

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| RSK-001 | Jede Absicht einschliesslich manuell bestätigter Vorschläge unabhängig prüfen. Ergebnis APPROVE, REDUCE oder REJECT mit gemessenen Werten, Grenzwerten und Gründen persistieren. | Eine Ablehnung ist vom Cockpit bis zur wirksamen Regel nachvollziehbar. Sie erzeugt keine Börsenorder. |
| RSK-002 | Positionen, offene Aufträge und Reservierungen innerhalb einer serialisierten Kontoprüfung auswerten und die Freigabe in derselben Datenbanktransaktion speichern. | Zwei parallele Aufträge von je 80 bei Restbudget 100 binden zusammen maximal 100. |
| RSK-003 | Vor dem Senden Alter, Version, Sperren und unveränderte Auftragsparameter nochmals prüfen. Freigabe gegen Wiederverwendung sichern. | Änderungen an Menge, Seite oder Preis nach Freigabe führen zur Ablehnung. Abgelaufene ungesendete Freigaben geben ihr Budget genau einmal frei. |
| RSK-004 | Handelsmenge auf das zulässige Raster abrunden, Preisgrenzen seitenrichtig einhalten und alle Grenzen nach Rundung erneut prüfen. | Fällt der Wert unter das Minimum, entfällt der Auftrag. Aufrunden über das Budget ist ausgeschlossen. |
| RSK-005 | Die Summe verkaufter und noch zum Verkauf gebundener Mengen darf den verfügbaren Spot-Bestand nicht übersteigen. | Ein bereits durch einen Schutzauftrag gebundener Bestand kann nicht nochmals verkauft werden. |
| RSK-006 | Asset-Konzentration und gruppenübergreifende Risikocluster anhand freigegebener Zuordnungen begrenzen. | Zwei einzeln zulässige Bot-Aufträge werden gemeinsam auf die konfigurierte Clustergrenze begrenzt. |
| RSK-007 | Tagesverlust, Rückgang vom Höchststand, offenes Risiko, Umsatz und Positionsanzahl laufend sowie vor jeder Freigabe prüfen. | Bei Erreichen der Verlustschwelle greift die Sperre einschliesslich des Gleichheitsfalls. Einzahlungen setzen keinen Zähler zurück. |
| RSK-008 | Datenalter, Spread, zulässige Preisabweichung und verfügbare Liquidität gegen die aktuelle Regel prüfen. | Ein veralteter oder invertierter Geld-/Briefkurs verhindert den Einstieg. Ein unbegrenzter Marktkauf wird nicht zugelassen. |
| RSK-009 | Bei einer Reduktion dürfen fehlende freie Kaufbudgets den gedeckten Ausstieg nicht blockieren. Mengen-, Preis-, Zustands- und Doppelsendeprüfung bleiben aktiv. | Ein gedeckter Verkauf bei ausgeschöpftem Kaufbudget ist möglich. Ein Verkauf oberhalb des Bestands bleibt blockiert. |

### 7.2 Stoppen, stornieren und wiederanlaufen

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| STOP-001 | Pause je Bot, Gruppe und Konto sowie als globalen Not-Aus persistent setzen. Alle noch nicht versendeten Einstiege der betroffenen Ebene invalidieren. | Nach Bestätigung der Sperre wird kein neuer Einstieg zum Versand zugelassen. Bereits laufende Übertragungen werden separat abgeglichen. |
| STOP-002 | Offene Einstiege gezielt stornieren und die Antwort je Order ausweisen. Schutzaufträge und unbekannte Aufträge nicht pauschal löschen. | Bei zwei Einstiegen und einem Schutzauftrag werden genau zwei Stornos angefordert. |
| STOP-003 | Bestände abbauen als separate Eigentümeraktion mit aktueller Bestandsvorschau, MFA, Preisgrenzen, Teilresultaten und Restmengen anbieten. | Ein nicht handelbares Symbol wird als offen gemeldet. Die Oberfläche behauptet keine vollständige Schliessung. |
| STOP-004 | Für jede Position eine Schutzstrategie führen. Börsenseitige Schutzorders je Symbol und Ordertyp testen und nach Teilfüllung aktualisieren. | Eine fehlende erforderliche Deckung alarmiert und sperrt weitere Einstiege. Eine doppelte Bindung derselben Menge ist ausgeschlossen. |
| STOP-005 | Harte Sperren erfordern Ursache, dokumentierte Behebung, frischen Abgleich und bewusste Wiederfreigabe durch den Eigentümer. | Weder Tageswechsel noch Neustart oder Alarmquittierung löschen die Sperre. |
| STOP-006 | Bei Ausfall der Plattform einen unabhängigen Notfallweg dokumentieren. | Ein Test zeigt den externen Alarm, den direkten Zugriff auf die Börse, die Prüfung der Schutzorders und den kontrollierten Wiederanlauf. |

<a id="orders"></a>

## 8. Orderausführung und Kontenabgleich

### 8.1 Interne Zustandsmaschine

Ein Auftrag kann sofort vollständig ausgeführt werden. Die Anwendung darf keine feste Reihenfolge von REST-Antwort und Stream-Ereignis voraussetzen. UNKNOWN beschreibt den Kenntnisstand der Plattform. Er ist kein abschliessender Börsenstatus.

```mermaid
stateDiagram-v2
    [*] --> RESERVED
    RESERVED --> SENDING
    RESERVED --> VOID
    SENDING --> UNKNOWN
    SENDING --> OPEN
    SENDING --> PARTIAL
    SENDING --> FINAL
    UNKNOWN --> OPEN
    UNKNOWN --> PARTIAL
    UNKNOWN --> FINAL
    OPEN --> PARTIAL
    OPEN --> CANCEL_PENDING
    OPEN --> FINAL
    PARTIAL --> CANCEL_PENDING
    PARTIAL --> FINAL
    CANCEL_PENDING --> UNKNOWN
    CANCEL_PENDING --> OPEN
    CANCEL_PENDING --> PARTIAL
    CANCEL_PENDING --> FINAL
    FINAL --> [*]
    VOID --> [*]
```

FINAL hält den konkreten Abschlussgrund FILLED, CANCELED, REJECTED oder EXPIRED sowie die kumulierte Menge. VOID ist nur vor dem ersten Sendeversuch möglich. Auch nach einem terminalen Status müssen noch fehlende Ausführungsdetails eingelesen werden. Der Status allein beweist keine vollständige Buchung. Die Verrechnung von Beständen, Reservierungen und Gebühren erfolgt anhand bestätigter Mengen. Bei einem unaufgeklärten Unterschied zwischen kumulierter Ausführung und Einzelbuchungen bleibt der betroffene Betrag gesperrt.

### 8.2 Binance-Adapter

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| EXE-001 | Eine gemeinsame Brokerschnittstelle für Metadaten, Guthaben, Zeit, offene Orders, Status, Ausführungen, Auftrag und Storno implementieren. | Simulator, Testnet und Liveadapter bestehen dieselben Vertragstests für gemeinsam unterstützte Funktionen. |
| EXE-002 | Mindestens preisbegrenzte Limitorders, zeitliche Gültigkeit, Storno und je Symbol unterstützte Schutzorders abbilden. Nicht freigegebene Kombinationen sperren. | Die Maske zeigt nur erlaubte Typen. Ein direkter Aufruf mit ungültigem Typ wird ebenfalls abgelehnt. |
| EXE-003 | Absicht, eindeutige Client-Order-ID, Freigabe und Sendeversuch vor Netzwerkzugriff speichern. | Ein Absturz direkt nach Versand lässt eine eindeutige Suche anhand lokaler und externer Kennungen zu. |
| EXE-004 | Bei Timeout oder unklarer Übertragung UNKNOWN setzen, Reservierung halten und Stream, Status, offene Aufträge und Trades abgleichen. | Ein simulierter Timeout nach erfolgreicher Annahme erzeugt keine zweite Order. Eine einzelne negative Abfrage löst keine automatische Wiederholung aus. |
| EXE-005 | Ausführungen über den User Data Stream und nachgelagerte Abfragen aufnehmen. Doppelte, verspätete und vertauschte Ereignisse behandeln. | Ein vor der REST-Antwort eingehender Fill wird genau einmal gebucht. Ein älteres OPEN setzt FINAL nicht zurück. |
| EXE-006 | Bei Teilfüllungen nur die Restmenge weiter reservieren. Preisverbesserungen, Gebühren und Restbeträge separat erfassen. | Nach Ausführung von 4 aus 10 und bestätigtem Storno verbleiben 4 als Position und null als offene Menge. |
| EXE-007 | Stornoanforderung und bestätigtes Storno unterscheiden. Während des Stornos eingehende Ausführungen berücksichtigen. | Ein letzter Fill vor Stornobestätigung wird nicht verloren. Kein Ersatzauftrag überschreitet die Restmenge. |
| EXE-008 | Rate-Limits pro Endpunkt und Konto beziehungsweise IP koordinieren. Kapazität für Abgleich und Schutz reservieren. | Ein Limitfehler verzögert reguläre Anfragen. Die Software führt keinen blinden Wiederholungsversuch für Order-POSTs aus. |
| EXE-009 | Zu jedem Versand Entscheidungszeit, Referenzkurs, Sendebeginn, Antwort, Börsenzeit und Abschluss speichern. | Die Orderansicht weist Wartezeit und tatsächliche Preisabweichung mit konsistenter Einheit aus. |

### 8.3 Kontenabgleich

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| REC-001 | Bei Start, nach Streamlücke, nach unklarem Auftrag und periodisch Guthaben, Sperrbeträge, offene Orders und jüngste Trades vollständig und paginiert abgleichen. | Ein Fehler auf Seite zwei verhindert READY. Der nächste Lauf holt fehlende Seiten ohne Doppelbuchung nach. |
| REC-002 | Sich überschneidende Abrufzeiträume mit eindeutigen Trade-Schlüsseln verwenden. | Ein Trade an der Zeitfenstergrenze wird auch bei wiederholtem Lauf genau einmal erfasst. |
| REC-003 | Manuelle Börsentrades, fremde Orders, Gebühren in anderen Assets und externe Ein- oder Abgänge gesondert ausweisen. | Ein unbekannter Auftrag erscheint unter Differenzen und wird weder automatisch storniert noch als Bot-Order ausgegeben. |
| REC-004 | Abweichungen je Asset mit Soll, Ist, Toleranz, Zeit und Ursache anzeigen. Nicht erklärte Abweichungen oberhalb der genehmigten Mengentoleranz sperren neue Risiken. | Die Korrektur benötigt Beleg und Gegenbuchung. Ein blosses Bestätigen verändert keinen Saldo. |
| REC-005 | Einen Testnet-Reset erkennen und eine neue Testsitzung getrennt führen. | Der alte Lauf bleibt auswertbar. Der neue Startbestand erscheint weder als Liveeinzahlung noch als Verlust des Vorgängers. |

<a id="buchhaltung"></a>

## 9. Buchhaltung und Performance

### 9.1 Einheitliche Kennzahlen

Die Plattform führt ein technisches Handelsjournal. Eine steuerliche Beurteilung oder verbindliche Steuerabrechnung ist nicht Bestandteil des Produkts.

| Kennzahl | Definition |
|---|---|
| Netto-Handelsergebnis | Endwert minus Anfangswert minus externe Einzahlungen plus externe Abgänge. Bereits im Bestand enthaltene Gebühren bleiben genau einmal berücksichtigt |
| Realisiertes Ergebnis | Verkaufserlöse minus anteilige Anschaffungskosten nach gleitendem gewichtetem Durchschnitt und noch nicht enthaltene Ausführungskosten |
| Unrealisierter Gewinn oder Verlust | Aktueller Marktwert abzüglich verbleibender Anschaffungskosten |
| Zeitgewichtete Rendite | Teilperioden an jedem externen Zahlungsstrom bilden. Produkt der Faktoren aus Endwert vor Fluss geteilt durch Startwert nach vorherigem Fluss, anschliessend eins abziehen |
| Drawdown | Bei positivem Höchststand des zahlungsstrombereinigten Index gilt `1 − aktueller Index / bisheriger Höchststand`. Der maximale Drawdown ist das Maximum dieser Werte |
| Tagesverlust | Negativer Anteil des Netto-Handelsergebnisses seit 00:00 UTC als positiver Betrag. Relative Grenze auf Basis des bereinigten Tagesindex |
| Slippage | Kauf gleich Ausführungskurs minus Referenzkurs, Verkauf mit umgekehrtem Vorzeichen. Positive Werte bedeuten Mehrkosten |
| Wirtschaftliches Ergebnis | Netto-Handelsergebnis abzüglich noch nicht erfasster Infrastruktur-, Modell-, Strom- und Datenkosten derselben Periode |

Bei fehlendem Kurs, leerem Portfolio oder Nenner null wird eine unbestimmbare Kennzahl als nicht verfügbar gekennzeichnet. Bei Ersteinzahlung beginnt eine neue Indexreihe mit 100. Ein kompletter Kapitalabzug schliesst die Serie und erhält die Historie.

### 9.2 Journal, Berichte und Kosten

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| FIN-001 | Bestandsänderungen als unveränderliche Buchungen mit Gegenkonto, Menge, Asset, Zeit, Auslöser und Referenz erfassen. | Zu jedem Geschäftsvorfall ergibt die Summe je Asset inklusive Verrechnungskonto null. Korrekturen löschen keine Vorgänger. |
| FIN-002 | Gebühren im Originalasset sowie mit dokumentiertem Umrechnungskurs in der Berichtswährung ausweisen. | Eine in einem Drittasset bezahlte Gebühr reduziert dessen Bestand genau einmal. Fehlende Umrechnung wird ausgewiesen. |
| FIN-003 | Bestände und Ergebnisse nach Konto, Gruppe, Bot, Strategieversion, Symbol, Zeitraum und Umgebung aufschlüsseln. | Summe der Teilbestände samt Reserve und ungeklärten Positionen stimmt mit dem Gesamtbestand überein. |
| FIN-004 | Interne Überträge ohne externen Umsatz erfassen. Interne Erfolgsbeiträge bei der Konsolidierung eliminieren. | Eine reine Bot-Umbuchung ändert weder Gesamtvermögen noch Börsenumsatz oder Gesamtgebühren. |
| FIN-005 | Kennzahlen nach den definierten Formeln berechnen. Buchungszeit und Bewertungsquelle im Drilldown sichtbar machen. | Anfang 10’000, Einzahlung 500 und Ende 10’465 ergeben minus 35 inklusive bereits belasteter 8 Gebühren. |
| FIN-006 | CHF als optionale Anzeige mit Kursquelle, Zeitpunkt und Datenalter anbieten. | Fehlt der Wechselkurs, bleibt der Originalbetrag erhalten. Die CHF-Anzeige zeigt eine Datenlücke. |
| FIN-007 | Nach jedem UTC-Tagesende einen reproduzierbaren Abschluss mit Kapitalfluss, Ergebnis, Kosten, Risiken, Ablehnungen und offenen Differenzen erstellen. | Ohne KI entsteht derselbe Zahlenteil. Ein verspäteter Fill erzeugt eine nachvollziehbare Berichtskorrektur. |
| FIN-008 | CSV-Export in UTF-8 mit stabilen Spalten, UTC, eindeutiger Dezimaldarstellung und Schutz gegen Tabellenformeln für Freitext liefern. | Ein Export mit Sonderzeichen und negativem Ergebnis lässt sich ohne Verfälschung der Zahlen wieder einlesen. |

<a id="validierung"></a>

## 10. Simulation, Validierung und Freigabe

### 10.1 Backtesting und Paper Trading

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| SIM-001 | Gemeinsame Strategie-, Portfolio-, Risiko- und Buchungslogik in historischen, virtuellen und produktiven Läufen verwenden. Uhr und Broker müssen austauschbar sein. | Mit identischen Eingaben und simuliertem Broker erzeugen Replay und Paper dieselben Zielmengen. |
| SIM-002 | Datenstand, Codeversion, Parameter, Startkapital, Gebühren, Zufallsstartwert, Zeitraum, Vergleichsmassstab und Zeitzone je Lauf einfrieren. | Wiederholung mit den gespeicherten Eingaben reproduziert die Abschlusssalden. Modellantworten werden für das Replay gespeichert, soweit zulässig. |
| SIM-003 | Zukunftsinformationen ausschliessen. Nur abgeschlossene Kerzen und bis zur Entscheidung bekannte Meldungsversionen verwenden. | Eine nachträgliche Kurs- oder Textänderung darf frühere Entscheidungen nicht beeinflussen. Der erste Fill liegt nach dem auslösenden Schlussereignis. |
| SIM-004 | Geld- und Briefkurse, Latenz, Slippage, Gebühren, Liquidität, Teilausführungen, Nichtausführung, Storno und Handelsunterbrechungen modellieren. | Eine Limitberührung ohne verfügbare Menge erzwingt keine vollständige Ausführung. Eingerechnete Spreads werden nicht doppelt berechnet. |
| SIM-005 | Bei unbekannter Reihenfolge mehrerer Preisereignisse innerhalb einer Kerze eine dokumentierte konservative Methode oder feinere Daten verwenden. | Eine Kerze mit gleichzeitig möglicher Gewinn- und Verlustschwelle wird als mehrdeutig erfasst. |
| SIM-006 | Entwicklungs-, Prüf- und unangetasteten Abschlusstest zeitlich trennen. Rollende Tests und mehrere Marktphasen unterstützen. | Überlappende unzulässige Zeitfenster werden abgelehnt. Nach Nutzung des Abschlusstests für Optimierung verliert er den Status unangetastet. |
| SIM-007 | Jede Variante mit Halten, unverändertem Guthaben und der entsprechenden Strategie ohne KI bei gleichen Kapitalflüssen vergleichen. | Der Bericht zeigt Nettorendite, Drawdown, Erholungszeit, Kapitalbindung, Umsatz, Anzahl Entscheidungen, Kosten und Differenz zum Vergleich. |
| SIM-008 | Historische KI-Tests mit möglichem späterem Modellwissen markieren und durch laufende Vorwärtstests ergänzen. | Nur rückwirkend klassifizierte Nachrichten reichen nicht für eine positive Liveempfehlung. |
| SIM-009 | Paper-Bestände frei initialisieren und Einzahlungen, Netzwerkfehler, Preisbewegungen, Teilausführungen und Neustarts reproduzierbar simulieren. | Ein Testszenario läuft ohne reale Börsenschlüssel. Zurücksetzen startet eine neue Sitzung und erhält vorherige Berichte. |
| SIM-010 | Livepilot optional mit parallelem Simulationslauf vergleichen. | Derselbe Signalstand lässt reale und simulierte Kosten, Mengen und Latenzen nebeneinander erkennen. Die Simulation erzeugt keine zweite Börsenorder. |

### 10.2 Freigabeverfahren

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| REL-001 | Für jede Strategie die Stufen Entwurf, historisch geprüft, Paper-Prüfung, Pilotfreigabe, produktiv, suspendiert und archiviert dokumentieren. | Eine fehlende Prüfstufe verhindert die Aktivierung. Jede Entscheidung enthält Person, Zeit, Begründung und Nachweise. |
| REL-002 | Vor Auswertung Mindestdauer, Mindestzahl unabhängiger Entscheidungen, Verlustgrenze, Kostenstress und Vergleichskriterien verbindlich erfassen. | Fehlende oder verfehlte Kriterien zeigen den Status nicht freigabefähig. Positive Rendite allein genügt nicht. |
| REL-003 | Mit separater, technischer Testnet-Prüfung den verwendeten Börsenadapter und die aktivierten Ordertypen nachweisen. | Eine für das Symbol ungeprüfte Schutzkombination kann nicht produktiv eingeschaltet werden. |
| REL-004 | Ersten Pilot auf eine Strategie, ein Symbol und eine eigene absolute Obergrenze begrenzen. | Eine zweite Strategie oder eine Budgeterhöhung verlangt eine neue begründete Freigabe und aktuelle Risikovorschau. |
| REL-005 | Produktive Parameter, Signalregeln und risikorelevante Softwareänderungen auf betroffene Freigaben prüfen. | Eine geänderte Regelversion erbt keine Genehmigung. Beim Rückwechsel werden offene Orders nicht erneut ausgesendet. |

<a id="web"></a>

## 11. Weboberfläche und Bedienabläufe

### 11.1 Seitenverzeichnis

Die folgenden Ansichten sind im vollständigen Produkt über stabile URLs erreichbar. Jede Zeile benennt den Mindestumfang der jeweiligen Ansicht. Die Umgebung muss auch in Dialogen eindeutig erkennbar bleiben.

| Route | Inhalte und Aktionen |
|---|---|
| /dashboard | Vermögen, Einzahlung, Nettoergebnis, Drawdown, gebundene Mittel, Reserve, Risikoauslastung, aktuelle Marktphase, Datenalter, Störungen und Not-Aus |
| /portfolio | Positionen und Anschaffungskosten, freie und gesperrte Beträge, Gruppenzuordnung, Kapitalflüsse und Konzentration |
| /bots und /bots/{id} | Instanzen, Status, Konfiguration, letzte Signale, Ablehnungen, aktueller Bestand und Lebenszyklusaktionen |
| /master | Marktphasen, Faktoren, Zielverteilung, Verrechnung, Konflikte, Historie und Vorschau |
| /risk-groups | Gruppen und Limits, Balken für belegt, reserviert und frei, Änderungsvergleich, Freigabe |
| /strategies | Vorlagen, Varianten, Versionsvergleich, Zuordnung, Testergebnisse und Rückkehrplan |
| /sources und /news | Quellentest, Abrufzustand, Meldungen, Originalbelege, Filter, Korrekturen und Duplikate |
| /intelligence | Zeitachse der Ereignisse, Zuordnungen, Qualität, Gegenbelege und offene Bewertungen |
| /research | Hypothesen, Vergleichsläufe, Rechenbudget, Varianten und verworfene Ergebnisse |
| /backtesting und /paper-trading | Laufassistent, Datensätze, Kostenannahmen, Fortschritt, Abbruch, neue Sitzung und Vergleiche |
| /approvals | Konkrete Entscheidungen, Auswirkungen, Ablauf, Nachweise, Freigabe und Ablehnung |
| /orders und /orders/{id} | Aufträge, Historie, Fills, Gebühren, Storno, Risikoprüfung und vollständige Herkunft |
| /ledger und /reconciliation | Buchungen, Einzahlungen, externe Vorgänge, Abgleich, Differenzen und dokumentierte Korrekturen |
| /performance | Wertentwicklung, Benchmarks, Kosten, Risiko, Vergleich mit und ohne KI, CSV-Export |
| /models | Provider, Modellprofile, Prompts, Tests, Kosten, Laufzeiten, Qualität und Datenfreigaben |
| /alerts und /audit | Alarmverlauf, Quittierung, Änderungsverlauf, Filter und Detailansicht |
| /operations | Streams, Worker, Warteschlangen, API-Nutzung, Speicher, Backup, Wiederherstellung und externe Überwachung |
| /settings | Benutzer, MFA, Rollen, Börsenkonten, Secret-Referenzen, Zeitzone, Berichtswährung und Alarmkanäle |

### 11.2 Bedien- und Darstellungsregeln

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| UI-001 | Umgebung, Kontokürzel, Betriebszustand, letzte erfolgreiche Synchronisation und Datenalter dauerhaft anzeigen. | Auch ohne Farberkennung ist LIVE in Kopfbereich und Bestätigungsdialog eindeutig zu unterscheiden. |
| UI-002 | Anlegen, Ändern, Kopieren und Archivieren in per Tastatur bedienbaren Modaldialogen mit Feldvalidierung und Rückkehr zum Ausgangsfilter anbieten. | Abbrechen speichert nichts. Erfolgreiches Speichern erhält Suche, Seite und Sortierung. |
| UI-003 | Listen serverseitig filtern, sortieren und paginieren. Detailansichten über stabile Links öffnen. | Der Aufruf von Seite drei lädt nur die angeforderte Menge. Zurücknavigation stellt den vorherigen Filter wieder her. |
| UI-004 | Liveänderungen über SSE mit Wiederverbindung und Aktualisierung bei Lücken anzeigen. | Nach Streamverlust erscheint eine Warnung. Nach Wiederverbindung stimmen die Daten mit einem neuen Snapshot überein. |
| UI-005 | Leerzustand, Ladezustand, unvollständige Daten, Berechtigungsfehler und echte Nullwerte unterscheidbar darstellen. | Ein fehlender Kurs zeigt keinen fiktiven Totalverlust. Die Ursache ist erreichbar. |
| UI-006 | Finanzwirksame Aktionen mit Konto, Symbol, Höchstbetrag, Auswirkung und Restbestand bestätigen. Globale Einstiegspause für angemeldete Berechtigte direkt erreichbar halten. | Eine doppelte Betätigung erzeugt höchstens einen Befehl. Eine Pause ist auch bei Ausfall des KI-Dienstes bedienbar. |
| UI-007 | Desktop und mobile Überwachung ab 360 Pixel Breite unterstützen. Dialoge mit Fokusführung, Tastatursteuerung und beschrifteten Feldern umsetzen. | Kernaktionen sind bei 360 und 1440 Pixeln erreichbar. Breite Tabellen scrollen innerhalb ihres Bereichs. |

<a id="schnittstellen"></a>

## 12. Datenmodell und Schnittstellen

### 12.1 Logisches Datenmodell

Alle transaktionalen Objekte erhalten stabile IDs. Zeitpunkte werden als UTC mit Zeitzoneninformation gespeichert. Preise, Mengen, Kurse und Gebühren verwenden exakte Dezimaltypen. Jede finanzielle Entscheidung enthält eine durchgängige Korrelations-ID. Verweise sind in ihrer zugehörigen Umgebung zu validieren.

| Objektgruppe | Tabellen oder gleichwertige Entitäten | Wesentliche Integritätsregel |
|---|---|---|
| Identität | users, roles, sessions, mfa_factors | Deaktivierung entzieht aktive Sitzungen |
| Börse | exchange_accounts, instruments, filter_versions | Marktkennung je Börse eindeutig, alte Filterstände bleiben referenzierbar |
| Marktdaten | candles, quotes, data_gaps, datasets | Kerzenschlüssel aus Markt, Intervall, Öffnungszeit und Version |
| Nachrichten | news_sources, news_items, news_versions, event_clusters, event_evidence | Viele Artikel pro Ereignis, Ursprung und Belegversion bleiben erhalten |
| Modelle | model_profiles, prompt_versions, model_runs, cost_reservations | Abrechnung je Lauf eindeutig, keine API-Schlüssel im Datensatz |
| Forschung | hypotheses, test_runs, benchmarks, approval_records | Test referenziert eingefrorene Eingaben und alle Varianten |
| Konfiguration | risk_groups, risk_policy_versions, strategy_versions, bot_instances | Aktivierung referenziert genaue freigegebene Version |
| Planung | signals, portfolio_targets, allocations, order_intents | Deduplizierung je Instanz, Version, Markt, Zeit und Entscheidungstyp |
| Risiko | risk_decisions, reservations, safety_locks | Höchstens eine aktive Reservierung je Absicht, freigegebener Betrag nie negativ |
| Handel | orders, order_attempts, fills, fee_entries | Client-ID je Konto eindeutig, Fill eindeutig je Börse, Konto, Symbol und Trade-ID |
| Finanzen | ledger_entries, cash_flows, balance_snapshots, positions | Salden über Journal rekonstruierbar, externe Bewegung je Quellreferenz eindeutig |
| Betrieb | reconciliation_runs, discrepancies, alerts, audit_events, outbox, job_runs | Jeder verarbeitete Befehl mit Status, Zeit, Referenz und Diagnose |

### 12.2 HTTP-Verträge

Präfix `/api/v1`. Für Auflistungen gelten einheitliche Zeit-, Umgebungs- und Kontofilter. Schreibende Befehle prüfen den serverseitig autorisierten Kontext. Folgende Endpunkte definieren die fachlichen Operationen. Eine vollständige OpenAPI-Beschreibung ist Bestandteil der Lieferung.

| Methode und relativer Pfad | Funktion |
|---|---|
| GET /dashboard, /positions, /balances, /performance | Snapshot mit Bewertungszeit und Vollständigkeit |
| GET und POST /bots, GET und PATCH /bots/{id} | Liste, Anlegen, Detail und versionierte Änderung |
| POST /bots/{id}/actions | start, pause, exit_only, clone oder archive |
| GET /master/targets, POST /risk-groups/{id}/preview | Zielverteilung und unverbindliche Änderungsvorschau |
| GET und POST /strategies, /risk-groups, /sources, /models | Katalog und Entwürfe, Änderung über PATCH der Ressource |
| POST /sources/{id}/test, /models/{id}/test | Berechtigungs- und Funktionstest ohne Secret-Ausgabe |
| GET /news, /events, /hypotheses, /model-runs | Herkunft, Bewertungen und Kosten |
| POST /hypotheses, /backtests, /paper-sessions | Hypothese, historischen Lauf oder virtuelle Sitzung erstellen |
| GET /jobs/{id}, POST /jobs/{id}/cancel | Fortschritt und kontrollierter Abbruch |
| GET /approvals, POST /approvals/{id}/decision | Befristete Entscheidung zu einer bestimmten Version |
| GET /orders, /orders/{id}, /fills, /ledger | Ausschliesslich lesender Zugriff auf Handelshistorie |
| POST /orders/{id}/cancel | Geprüfter Stornobefehl ohne rohe Börsenparameter |
| POST /safety/pause, /safety/cancel-entries, /safety/reduce, /safety/resume | Getrennte Notfallaktionen mit eigenen Berechtigungen |
| POST /reconciliations, GET /discrepancies | Abgleich auslösen und Differenzen lesen |
| GET /alerts, POST /alerts/{id}/ack, GET /audit | Alarme und Audit |
| GET /stream, /health/live, /health/ready | SSE, Prozesszustand und fachliche Betriebsbereitschaft |

### 12.3 Beispiel eines internen Ereignisses

Das Beispiel dokumentiert einen simulierten Auftrag vor der Risikoprüfung. Es ist kein öffentliches Orderformular. Mengen und Preise werden als Dezimalstrings übertragen.

```json
{
  "event_id": "evt-000073",
  "event_type": "order.intent.created",
  "schema_version": 1,
  "correlation_id": "cycle-000041",
  "occurred_at": "2027-01-01T10:00:01Z",
  "environment": "PAPER",
  "account_id": "paper-01",
  "payload": {
    "intent_id": "intent-000012",
    "symbol": "ASSETQUOTE",
    "side": "BUY",
    "order_type": "LIMIT",
    "quantity": "2.000",
    "limit_price": "90.00",
    "max_total_debit": "181.00",
    "policy_version": "risk-v7",
    "allocation_ids": ["allocation-01", "allocation-02"],
    "expires_at": "2027-01-01T10:00:11Z"
  }
}
```

Weitere interne Ereignisse umfassen `market.candle.closed`, `news.event.revised`, `signal.created`, `risk.decision.recorded`, `order.status.changed`, `fill.booked`, `reconciliation.failed` und `safety.locked`. Für jedes Ereignis sind Eigentümer, Verbraucher, Schema, Pflichtfelder und Wiederholungsverhalten im Projekt zu dokumentieren.

### 12.4 Verbindliche Schnittstellenregeln

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| API-001 | OpenAPI-Schemata, Ereignisversionen und Prüfmodelle aus einer versionierten Definition bereitstellen. | Die CI validiert Beispielnachrichten und erkennt nicht kompatible Änderungen vor Auslieferung. |
| API-002 | Wirkungsrelevante POST-Befehle mit Idempotency-Key je Akteur, Konto, Umgebung und Aktion absichern. | Derselbe Schlüssel mit gleicher Nutzlast liefert die vorhandene Referenz. Eine andere Nutzlast ergibt 409. |
| API-003 | Bei Änderung bestehender Konfiguration die erwartete Version prüfen. | Ein veralteter PATCH liefert einen Konflikt mit aktueller Version, ohne aktive Einstellungen zu überschreiben. |
| API-004 | Lange Befehle mit 202 und Auftrags-ID quittieren. Abschluss, Abbruch und Fehler separat darstellen. | Ein angenommener Storno erscheint vor Börsenbestätigung als ausstehend. |
| API-005 | Fehler mit stabilem Code, fachlicher Meldung, Korrelations-ID, betroffenen Feldern und Wiederholbarkeit ausgeben. | Tests unterscheiden 401, 403, 409, 422, 429 und 503. Interne Stacktraces und Secrets fehlen. |
| API-006 | Keine öffentliche Schnittstelle zur direkten Umgehung von Portfolio-, Risiko- oder Freigabeprozessen anbieten. | Ein API-Test mit frei gesetzter Börsenorder findet keinen dafür autorisierten direkten Versandpfad. |

<a id="betrieb"></a>

## 13. Sicherheit, Betrieb und Qualitätsziele

### 13.1 Identität und Schutz der Infrastruktur

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| SEC-001 | Lokale Anmeldung mit Argon2id, individuellen Salts und MFA für privilegierte Benutzer einrichten. Keine Standardpasswörter hinterlegen. | Ein frisches System fordert die Einrichtung des Eigentümers an. Privilegierte Aktionen sind ohne abgeschlossene MFA-Einrichtung gesperrt. |
| SEC-002 | Sitzungen serverseitig widerrufbar speichern. Sichere Cookie-Attribute, CSRF-Schutz, Anmelderatenbegrenzung und Sitzungswechsel bei Anmeldung erzwingen. | Ein fremder Schreibrequest ohne gültigen CSRF-Nachweis wird abgewiesen. Abmeldung entwertet das alte Sitzungstoken. |
| SEC-003 | Bei Liveaktivierung, Risikoerhöhung, Einzelbestätigung, Kapitalabbau, Wiederanlauf und Schlüsselwechsel eine MFA-Prüfung verlangen, die höchstens fünf Minuten zurückliegt. | Ein älterer Nachweis führt vor der Aktion zu erneuter Authentifizierung. |
| SEC-004 | Handelsschlüssel ausschliesslich dem Orderdienst über geschützte Secret-Dateien oder einen Secret-Manager bereitstellen. Keine Auszahlungs-, Transfer- oder Marginrechte zulassen. | Eine dokumentierte Berechtigungsprüfung und IP-Beschränkung liegen vor Aktivierung vor. Ungeprüfte Zugänge bleiben deaktiviert. |
| SEC-005 | Read-only-Zugriffe, Testschlüssel und Livezugänge trennen. Schlüsselrotation über Sperre, Austausch, Verbindungstest und Abgleich abwickeln. | Ein ungültiger neuer Schlüssel führt zu einer Sperre. Ein Testcontainer kann den produktiven Schlüssel nicht lesen. |
| SEC-006 | TLS am Reverse Proxy, Zugriff über privaten Zugang oder VPN, lokale Frontend-Assets und restriktive Content Security Policy verwenden. | Kernseiten funktionieren ohne CDN. Datenbank-, Modell- und interne Worker-Ports sind nicht öffentlich erreichbar. |
| SEC-007 | Fremde Texte maskieren und HTML bereinigen. Quellen- und Modellziele mit zulässigen Protokollen, Hosts, aufgelösten Adressen und Weiterleitungen prüfen. | Ein externer Feed kann weder Skripte ausführen noch über Redirect auf interne Dienste zugreifen. Das lokale Ollama-Ziel ist separat freigegeben. |
| SEC-008 | Sicherheits- und Finanzaktionen mit Akteur, Zeit, Grund, Vorher-/Nachher-Werten, Version und Korrelation manipulationsgeschützt protokollieren. | Anwendungsrollen können alte Einträge weder löschen noch überschreiben. Unabhängige Kopie und Integritätsprüfung sind nachgewiesen. |
| SEC-009 | Secrets, Cookies, Kontodetails und lizenzbeschränkte Inhalte aus Logs, Modellanfragen und Benachrichtigungen entfernen oder minimieren. | Markierte Testgeheimnisse sind nach Fehlerfällen in keinem dieser Ausgabekanäle enthalten. |
| SEC-010 | MFA-Wiederherstellung, verlorene Zugangsdaten und verdächtige Schlüsselverwendung mit Notfallanleitung abdecken. | Ein Wiederherstellungstest entwertet verbrauchte Recovery-Codes und hebt keine Handelssperre auf. |

### 13.2 Deployment, Backup und Überwachung

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| OPS-001 | Versionierte Docker-Compose-Konfiguration, Beispielumgebung ohne Geheimnisse, Healthchecks, persistente Volumes und reproduzierbare Builds liefern. | Ein Neuaufbau auf leerer Ubuntu-VM startet die dokumentierte PAPER-Demo ohne private API-Schlüssel. |
| OPS-002 | Alembic-Migrationen einmalig und kontrolliert ausführen. Vor risikoreichen Änderungen Backup, Sperre und Wiederherstellungsweg nachweisen. | Bei fehlgeschlagener Migration startet kein Sender gegen ein inkompatibles Schema. |
| OPS-003 | Konfiguration, Datenbank und notwendige Versionsartefakte verschlüsselt ausserhalb der VM sichern. Secret-Wiederherstellung separat dokumentieren. | Isolierter Restore rekonstruiert Journal, offene Verpflichtungen und Sperren. Netzwerkzugriff zur Livebörse ist im Test deaktiviert. |
| OPS-004 | Nach Wiederherstellung zuerst Kontostand, externe Orders und Ausführungen abgleichen. Unklare Outbox-Einträge gesondert behandeln. | Der Restore eines Stands vor einer realen Ausführung sendet die alte Absicht nicht erneut. |
| OPS-005 | Metriken für Streamalter, Kurslücken, API-Limits, Fehlerraten, Orderlatenz, Reservierungen, Schutzabdeckung, Worker, Datenbank, Speicher und Backup bereitstellen. | Für jede kritische Messgrösse sind Einheit, Schwellwert, letzte Messung und zuständige Komponente erkennbar. |
| OPS-006 | Alarme mit Schweregrad, Entstehung, Quittierung, Wiederholung, Behebung und Alarmhistorie verwalten. Telegram für Warnungen und kritische Ereignisse anbieten. | Gleichartige Ereignisse werden gebündelt. Eine Quittierung stoppt die Eskalation nach Regel und ändert keine Handelssperre. |
| OPS-007 | Einen unabhängigen Heartbeat-Empfänger ausserhalb der VM einrichten. | Ein vollständiger VM-Stopp erzeugt auch bei ausgefallenem internem Watchdog einen externen Alarm. |
| OPS-008 | Datenaufbewahrung je Kategorie und Lizenz konfigurieren. Löschläufe protokollieren und vorab im Vorschaumodus ausführen. | Abgelaufene Rohtexte werden entfernt. Finanzbuchungen, offene Prüfbelege und referenzierte Nachweise werden gemäss festgelegtem Schutzprofil behandelt. |
| OPS-009 | Schwere Forschungsjobs mit getrennten Ressourcenlimits und Warteschlangen betreiben. | Bei ausgelastetem Labor bleiben Abgleich, Risiko und Schutzüberwachung innerhalb der Zielwerte. |
| OPS-010 | Ein Betriebsbuch für Installation, Upgrade, Rückkehr zur Vorversion, Börsenausfall, kompromittierte Zugänge, offene Differenzen und Datenwiederherstellung liefern. | Eine zweite Testinstallation lässt sich anhand der Anleitung wiederherstellen und in PAPER betreiben. |

### 13.3 Messbare Zielwerte

Referenzlast für die Abnahme ist eine VM mit 8 vCPU, 16 GB RAM und SSD, 20 Märkten, je zwei Zeitrahmen, 50 aktiven Bot-Instanzen, 25 Nachrichtenquellen, fünf parallelen Websitzungen und einer Million historischen Journalzeilen. Das lokale LLM läuft auf separater Hardware. Die Lastprüfung läuft 60 Minuten nach zehn Minuten Aufwärmzeit. Externe Börsen- und Modelllaufzeiten sind getrennt auszuweisen.

### 13.4 Messverfahren

| ID | Anforderung | Abnahmekriterium |
|---|---|---|
| NFR-001 | Dashboard- und Listenabfragen unter Referenzlast im 95. Perzentil innerhalb von 750 ms serverseitig abschliessen. | Mindestens 1’000 gemischte Lesezugriffe je geprüfter Endpunktklasse mit dokumentierten Perzentilen durchführen. |
| NFR-002 | Vom bestätigten Kerzenschluss im System bis zur gespeicherten Risikoentscheidung im 95. Perzentil höchstens zwei Sekunden benötigen. | Mindestens 1’000 simulierte Signale inklusive gleichzeitig schliessender Märkte messen. |
| NFR-003 | Eine bestätigte globale Einstiegssperre innerhalb einer Sekunde ab Eingang am gesunden Backend für alle Sender wirksam machen. | Eine Lastprüfung bestätigt die Sperre erst nach Wirksamkeit. Nicht erreichbare Komponenten werden als ungeklärt ausgewiesen. |
| NFR-004 | Im Normalbetrieb alle 60 Sekunden einen Kontenabgleich anstossen. Bei fehlendem erfolgreichen Abgleich nach 120 Sekunden neue Risiken sperren. | Eine unterbrochene Abfrage führt innerhalb der festgelegten Frist zu einer sichtbaren Sperre. |
| NFR-005 | Interne kritische Alarme spätestens 30 Sekunden nach Erkennung an den konfigurierten Kanal übergeben. Externe Ausfälle innerhalb von 120 Sekunden erkennen. | Zeitmessung endet beim bestätigten Versandversuch. Kanalfehler erscheinen im alternativen Überwachungsweg. |
| NFR-006 | Für die Betriebsdaten maximal fünf Minuten Wiederherstellungslücke und maximal 60 Minuten bis zum wiederhergestellten gesperrten System vorsehen. | Ein protokollierter Restore misst beide Werte. Der Livehandel bleibt bis zur Klärung sämtlicher Differenzen gesperrt. |
| NFR-007 | Mindestens 72 Stunden stabilen Paper-Dauerbetrieb einschliesslich Verbindungswechseln nachweisen. | Keine doppelten Buchungen, unbemerkten Lücken, verlorenen Sperren oder unkontrolliert wachsenden Warteschlangen. |

<a id="abnahme"></a>

## 14. Abnahmeszenarien und Lieferplan

### 14.1 Durchgängige Abnahmetests

Alle Szenarien laufen zunächst gegen Simulatoren oder isolierte Testzugänge. Für jeden Test sind Build, Eingaben, erwartete und tatsächliche Ergebnisse, Zeitstempel sowie Belegreferenzen zu speichern. Die IDs in der letzten Spalte verweisen auf die wichtigsten Einzelanforderungen. Jede einzelne Tabellenanforderung ist zusätzlich anhand ihrer eigenen rechten Spalte abzunehmen.

| Test | Ausgangslage und Aktion | Erwarteter Nachweis | Bezug |
|---|---|---|---|
| AT-01 | Frische Installation ohne Schlüssel, PAPER-Bot anlegen und starten | Nur virtuelle Buchungen, keine privaten Liveanfragen | MOD-001, OPS-001 |
| AT-02 | Einzahlung 5’000 auf 10’000 bei Limit 8’000 während Sperre doppelt zustellen | Endwert 15’000, Limit 8’000, Handelsergebnis null, Sperre aktiv | PF-001, PF-002, RSK-007 |
| AT-03 | Kaufwunsch 600 und Verkaufswunsch 250 bei Asset-Restlimit 200 | Interner Übertrag 250, externe Verpflichtung höchstens 200, keine Doppelgebühren | PF-007, FIN-004 |
| AT-04 | Zwei Worker beanspruchen gleichzeitig je 80 aus verfügbaren 100 | Gesamtreservierung höchstens 100, beide Entscheidungen nachvollziehbar | RSK-002, ARC-003 |
| AT-05 | Gleiches Kerzenereignis zehnmal zustellen | Eine gültige Entscheidung je Instanz und höchstens eine zugehörige Nettoorder | MKT-002, BOT-004, EXE-003 |
| AT-06 | Timeout nach Annahme, Prozess sofort beenden und neu starten | UNKNOWN hält Budget, Abgleich findet Originalauftrag, kein erneuter Versand | EXE-004, REC-001 |
| AT-07 | Von 10 Einheiten 4 füllen, Storno anfordern, weitere 2 ausführen, Meldungen doppelt zustellen | Bestand 6, Rest 4 storniert, jede Gebühr einmal, Reservierung null | EXE-005, EXE-006, EXE-007 |
| AT-08 | Verbindung während einer Kerze trennen und mit Datenlücke wiederherstellen | Neue Einstiege gesperrt, fehlende Daten ergänzt, keine rückwirkende Liveorder | MKT-004, MKT-005 |
| AT-09 | Gleichlautende Meldung aus vier Kopien mit eingebetteter Kaufanweisung einlesen | Ein Ursprung, keine unerlaubten Aufrufe, kein Einfluss auf RULES | QLT-001, LLM-007, LAB-004 |
| AT-10 | Lokales Modell fällt bei gesperrtem Cloudwechsel aus | Keine Cloudübertragung, Aufträge bleiben erhalten, regelbasierter Bericht funktioniert | LLM-005, FIN-007 |
| AT-11 | Einzelvorschlag bestätigen, anschliessend Risikogrenze senken und Versand versuchen | Alte Freigabe ungültig, keine Umgehung des Limits | LAB-005, LAB-006, RSK-003 |
| AT-12 | Global sperren, zwei Einstiege stornieren, Schutzauftrag kontrollieren, neu starten | Schutzauftrag erhalten, Sperre bleibt, kein pauschaler Verkauf | STOP-001, STOP-002, STOP-005 |
| AT-13 | Kursrückgang auf Verlustgrenze, danach Einzahlung und UTC-Tageswechsel | Zahlungsstrom korrigiert, Verlust ausgewiesen, harte Sperre bleibt bis Freigabe | RSK-007, FIN-005, STOP-005 |
| AT-14 | Backup vor einem Fill einspielen und simulierte Börsenhistorie nachladen | Fehlender Fill einmal ergänzt, kein zweiter Kauf, Freigabe erst nach Abgleich | OPS-003, OPS-004, REC-002 |
| AT-15 | VM stoppen, unabhängigen Alarm prüfen und isoliert wiederherstellen | Zeiten für Alarm und Restore dokumentiert, kein aktiver Live-Sender im Restore-Test | OPS-007, NFR-005, NFR-006 |
| AT-16 | Historische Nachricht nach Testbeginn korrigieren und Test wiederholen | Älterer Lauf bleibt reproduzierbar, Korrektur wirkt erst ab Verfügbarkeit | NEWS-004, SIM-002, SIM-003 |
| AT-17 | Erfolgversprechende, aber unzureichend getestete Strategie als Livebot aktivieren | Aktivierung blockiert, fehlende Mindestnachweise werden genannt | REL-001, REL-002 |
| AT-18 | Drittasset-Gebühr, interne Umbuchung und Teilfüllung gemeinsam importieren | Alle Mengen je Asset stimmen, interner Umsatz und Gebühren werden nicht doppelt gezählt | PF-009, FIN-002, FIN-004 |
| AT-19 | Leser ruft Schreib-API auf, Operator versucht eine Limiterhöhung | Beide Aktionen abgelehnt und im Audit sichtbar | ARC-001, SEC-008 |
| AT-20 | Testnet wird zurückgesetzt, parallel läuft ein PAPER-Konto | Neue Testnet-Sitzung, unverändertes Paper-Journal und keine Livebuchung | MOD-002, REC-005 |
| AT-21 | Filteränderung zwischen Genehmigung und Versand, neuer Mindestwert über Restbudget | Auftrag verfällt ohne Aufrundung, Ursache in Orderansicht sichtbar | MKT-001, RSK-004 |
| AT-22 | Zwei Sender starten gleichzeitig, alter Sender verliert die Zuständigkeit | Genau ein aktiver Sender, ungeklärte Aufträge werden vor Übernahme geprüft | ARC-004, EXE-003 |
| AT-23 | Historischen Lauf mit und ohne Nachrichtenfilter vergleichen | Gleiche Zahlungsströme, Kosten und Unterschiede nachvollziehbar, kein automatischer Produktivwechsel | SIM-007, LAB-004 |
| AT-24 | Bereits reserviertes Börsenguthaben aus dem Rechenbeispiel in Abschnitt 6 einlesen | 3’950 neue Verpflichtungen verfügbar, keine doppelte Sperre der 700 | PF-002, RSK-002 |

### 14.2 Lieferreihenfolge

| Stufe | Liefergegenstand | Abschlussbedingung |
|---|---|---|
| A · Fundament | Compose, Authentifizierung, Datenmodell, Journal, Marktdaten, frühe Nachrichtenarchivierung | Isolierter Erststart und lückenloser Datenabruf nachweisbar |
| B · Durchgängige Simulation | Zwei Bots, Hauptbot, Budgets, virtuelle Börse, Risikoprüfung und Dashboard | AT-01 bis AT-07 in lokaler Simulation bestanden |
| C · Börsenadapter | Testnet, Storno, Schutzaufträge, Abgleich und Fehlerbehandlung | Technische Vertragstests sowie AT-08, AT-12, AT-20 bis AT-22 bestanden |
| D · Vollständiges Labor | Alle Vorlagen, News, Quality Bot, beide Modelladapter, Backtests, Kosten und Freigaben | AT-09 bis AT-11, AT-16, AT-17 und AT-23 bestanden |
| E · Betriebsreife | Alle Ansichten, Monitoring, Sicherheit, Backup, Lasttest, Wiederherstellung und Betriebsbuch | Alle Anforderungen einzeln abgenommen, alle 24 Szenarien ausgeführt und bestanden |
| F · Begrenzter Pilot | Separate Eigentümerentscheidung mit festgelegtem Konto, Budget, Paar, Strategie, Laufzeit und Abbruchgrenzen | Freigabeprotokoll liegt vor. Eine Erweiterung ist eine eigene Entscheidung |

**Planungsannahme aus dem Konzept.** Die dort geschätzten 11–17 Entwicklungswochen beziehen sich auf einen technisch prüfbaren Pilotumfang. Der vollständige Katalog mit neun Vorlagen, allen Ansichten und den Betriebsnachweisen ist separat zu schätzen. Für laufende Simulation sind zunächst 6–12 Wochen vorgesehen. Die notwendige Stichprobengrösse und beobachteten Marktphasen können eine längere Laufzeit erfordern.

### 14.3 Definition of Done

- [ ] Für jede Anforderungs-ID sind Implementierung, verantwortlicher Test, Ergebnis und Beleg dokumentiert.
- [ ] Unit-, Integrations-, Vertrags-, UI-, Last- und Wiederherstellungstests sind ausgeführt. CI nutzt keine produktiven Schlüssel.
- [ ] Keine offene Abweichung mit möglicher Doppelorder, ungedeckter Position, Limitumgehung, falschem Saldo oder unbefugtem Zugriff.
- [ ] Installation, Konfiguration, Seed-Daten für PAPER, Migration, Upgrade und Rückkehr zur Vorversion sind reproduzierbar.
- [ ] OpenAPI-Vertrag, Ereigniskatalog, Datenmodell, Betriebsbuch, Alarmierungsplan und Anleitungen für Eigentümer sind ausgeliefert.
- [ ] Für jede produktive Strategie liegen belastbare Prüf- und Kostenvergleiche vor. Die Softwareabnahme alleine schaltet kein Echtgeld frei.

<a id="referenzen"></a>

## 15. Betreiberentscheidungen und Referenzen

### 15.1 Vor dem ersten Livebetrieb festzulegen

| Entscheidung | Ausgangszustand | Erforderlicher Nachweis |
|---|---|---|
| Konto, Standortberechtigung, erlaubte Produkte und Schlüsselrechte | Keine Liveverbindung | Prüfung der dann gültigen Börsenbedingungen für das konkrete Konto |
| Symbole und Abrechnungsasset | Keine freigegebenen Livepaare | Genehmigte Liste mit Filterdaten, Schutzverhalten und Bewertungskursen |
| Kapital, Reserve, Gruppen und Verlustgrenzen | Freigegebenes Livekapital null | Versionierte Beträge, Gewichtungen, Marktphasen und Abbruchregeln |
| Datenqualität und Ausführung | Keine pauschale Freigabe | Maximales Kursalter, Spread, Preisabweichung, gültige Fristen und Mengentoleranzen je Markt |
| KI, Nachrichtenquellen und Kosten | Externe Übertragung und kostenpflichtige Aufrufe deaktiviert | Anbieterrechte, Datenklassen, Providerliste, Preisprofile und Kostenobergrenzen |
| Validierung | Keine freigegebene Strategie | Mindestzahl unabhängiger Entscheidungen, Marktphasen, Testdauer und messbare Erfolgskriterien |
| Betrieb und Notfall | Pilot gesperrt | Alarmziel, Rufbereitschaft, Wiederanlaufplan, Aufbewahrung, Backup und geprüfter Notzugang |

### 15.2 Technische Referenzen

Die folgenden Primärquellen dienen zur Implementierung und sind vor jeder produktiven Integration auf Änderungen zu prüfen. Die Projektvorgaben zu Grenzwerten, Testlast und Freigaben sind eigene Festlegungen dieser Spezifikation.

- [Binance Spot REST API – Status, Zeitüberschreitungen und Fehler](https://developers.binance.com/en/docs/products/spot/rest-api)
- [Binance Spot – Handelsfilter](https://developers.binance.com/en/docs/products/spot/filters)
- [Binance Spot – User Data Stream](https://developers.binance.com/en/docs/products/spot/user-data-stream)
- [Binance Spot – Markt-WebSockets](https://developers.binance.com/en/docs/products/spot/web-socket-streams)
- [Binance Spot – Testnet](https://developers.binance.com/en/docs/products/spot/testnet/general-info)
- [OpenAI – Nutzungsrichtlinien](https://openai.com/policies/usage-policies/)
- [OpenAI – Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [Ollama – Structured Outputs](https://docs.ollama.com/capabilities/structured-outputs)
- [OWASP – Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- [OWASP – Schutz vor unerwünschten serverseitigen Anfragen](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
