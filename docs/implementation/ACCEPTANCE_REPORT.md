# Lokaler Prüfbericht vom 1. Januar 2027

**Entscheid – PAPER verfügbar, Gesamtabnahme offen.** Die Einzelkriterien gelten für die jeweils beschriebene isolierte Prüfung. Ein bestandener lokaler Vertrag ist kein Börsen- oder Produktionsnachweis.

## Reproduzierbarer Stand

Git-Ausgangsstand f5674217b56ad37a54fac8ddd6d70f2467c42373, lokale Themencommits. Anwendungskennung aus app.modules.operations.release.build_identity einschliesslich Migrationen und Python-Abhängigkeiten `e672c1bdccfe7834b797034fff14513b07463fad4858531ba31af4be631add60`. Lokales Betriebsimage `sha256:2fb7028d362c86d006e1c22f8ef49827cb157dfaa4af36e4dae6f7986f5e762e`. Alembic bis 010. Die folgenden Browser-, Integrations- und Buildprüfungen wurden für die Änderungen an den Einstellungen neu ausgeführt. Die Messungen zu Last und Wiederherstellung stammen aus früheren Läufen.

Windows mit Docker Desktop, Engine 29.9.3, Compose 5.7.1. Gemeldet wurden 32 logische CPUs und 16’279’334’912 Byte RAM. Linux-Container mit Python 3.12.16, PostgreSQL 16.16, TimescaleDB 2.32.3, FastAPI 0.170.9, SQLAlchemy 2.1.10 und Pydantic 2.14.4. Lokale Hilfsprogramme mit Python 3.14.2 und Playwright 1.66.1. Node 22 im Build-Container. Die Versionen stehen in den Sperrdateien. Einen entfernten CI-Lauf, eine frische Ubuntu-Referenz-VM und separate LLM-Hardware gab es in dieser Abnahme nicht.

## Prüfgrenze des zentralen Proxys

Die Integrationstests prüfen den Origin-Abgleich und das Secure-Cookie mit einer simulierten HTTPS-Adresse. Der Browserlauf prüft lokale Assets, Ersteinrichtung und Navigation über Loopback. Für SEC-006 fehlen der TLS- und Zugangsnachweis am zentralen Proxy. Beim Neustart vor der Ersteinrichtung löste eine veraltete Zeitmarke einen Fehlalarm im leeren PAPER-Konto aus. Nach erfolgreichem Abgleich wurde die Behebung protokolliert. `test_watchdog_cold_start` prüft die erste Prüfperiode und die anschliessende Sperre bei ausbleibender Synchronisation.

## Ergebnisse

Umfang | Ergebnis | Nachweis
---|---|---
160 Einzelanforderungen | 134 als implementiert eingestuft, davon 129 lokal bestanden. 26 teilweise umgesetzt | [Einzelkriterien](TRACEABILITY.md)
24 Szenarien | 23 lokal abgenommen. AT-15 nur Teilprüfung | [Register mit Befehlen](traceability.json)
Automatisierte Python-Suite | 163 bestanden, 0 Fehler, 0 übersprungen, 131,75 s. Eine Starlette-Warnung zur zukünftigen TestClient-Umstellung | [JUnit](junit.xml)
Abdeckung | 86 % der ausführbaren Python-Anweisungen unter app, 493 von 3’459 nicht ausgeführt. Worker-Einstiegspunkt 19 %. Browser und externe Dienste sind hier nicht enthalten | [Coverage](coverage.xml)
Build und Start | Lokaler Asset-Build, Docker-Build, Migration, Neustart mit bestehendem Volume, HTTP 200 auf /login, ready true auf 127.0.0.1:8000 | Betriebsprojekt trading-platform und isolierte Testprojekte
Statische Prüfung | Ruff Format und Check, mypy für 46 App-Module, Schemavergleich bestanden | Befehle unten
Browser | 21 Navigationsziele und fünf Einstellungstabs bei 360 und 1440 Pixeln, zusätzlicher Widescreen-Test bei 2300 Pixeln, Wiederanmeldung, Demo, Modal, Abbruch, Anlage, Streamunterbrechung, Verkaufsvorschau, Not-Aus, Wiederanlauf und gesperrter LIVE-Versuch | [Protokoll](browser/results.json), [Desktop](browser/desk-1440.png), [Mobil](browser/desk-360.png), [Verbindungen](browser/settings-1440.png), [Benutzermenü](browser/account-360.png), [Dialog](browser/modal-1440.png), [Dunkelmodus](browser/bots-dark.png)
Wiederherstellung | Verschlüsseltes Archiv und Restore auf frischem Volume. Alter beim Start 8,234 s, gesperrte Wiederherstellung in 15,039 s. Verschlüsselten Verbindungseintrag mit dem separaten Dienstschlüssel gelesen. Simulierte Nachbuchung, Wiederholung ohne Doppelbuchung, kein neuer Versand | [Messung](restore.json), scripts/restore_probe.py und test_at14
Register | 184 eindeutige Datensätze. 152 BESTANDEN einschliesslich der Szenarien, 22 NICHT_GEPRUEFT, 10 BLOCKIERT | python -m scripts.trace erfolgreich. Der Vollständigkeitscheck scheitert bei den 32 offenen IDs

Die 24 AT-Testfunktionen haben ihre lokalen Assertions bestanden. AT-15 prüft Frist und deaktivierten Sender. Der zusätzliche Test test_alarm_delivery prüft einen ausgefallenen primären Kanal mit simulierter Uhr. Ein wirklich abgeschalteter VM-Host mit unabhängigem Alarmempfänger fehlt. Der gemessene Restore erfasst eine konkrete Kopie. Das Alter der Sicherung belegt keine lückenlose Fünf-Minuten-Garantie.

### Zugang und Rückmeldungen

Der Browserlauf prüft im isolierten Projekt eine gealterte MFA-Bestätigung, Abbruch ohne Datenverlust und die Fortsetzung nach einem gültigen Code. Er bestätigt einen Gerätewechsel mit dem bisherigen und dem neuen Faktor. Der Wiederherstellungscode bleibt im Dialog. Die Prüfung der [Toast-Meldung](browser/toast.png) kontrolliert Titel, Symbol, Sichtbarkeit nach einer Sekunde und die anschliessende Entfernung. Bei einer Fehlermeldung prüft der Browser ausserdem die Breite, den rechten Abstand und das manuelle Schliessen bei 360 und 1440 Pixeln. Das [Aktionsmenü auf dem Desktop](browser/actions-1440.png) und die [mobile Ansicht](browser/actions-360.png) zeigen den Gerätewechsel im eigenen Konto. Bei der Abmeldung in einem zweiten Tab endet der Stream im ersten Tab mit Rückkehr zur Anmeldung. Der API-Test `test_stream_ends_after_logout` prüft den Ereignistyp und HTTP 401 beim erneuten Zugriff.

### Einstellungen und Verbindungen

Im [Ollama-Dialog](browser/ollama.png) hat der Browsertest eine Verbindung mit LAN-Host, HTTPS, eigenem Port, Proxy-Pfad und Testschlüssel gespeichert, erneut geöffnet und entfernt. Die Adresse blieb nach dem Speichern sichtbar, das Schlüsselfeld leer. Automatisierte Tests prüften die DNS-Auflösung und die Anfragen an `/tags` und `/chat` mit simulierten Antworten. Es wurde kein realer Ollama-Server kontaktiert.

Der Browser folgte dem alten Modell-Link, erstellte und bearbeitete ein Profil und prüfte die Suche im Modell-Tab. Bei beiden Fensterbreiten wurde die Mitte des Schliessen-Symbols mit der Mitte des Buttons verglichen. Der Test eines temporären OpenAI-Zugangs durchlief die Webrolle, die Warteschlange und den Gateway-Dienst bis zur angezeigten Netzwerksperre des isolierten Testprojekts. Die sieben Verbindungsarten wurden mit simulierten HTTP-Antworten geprüft. Es gibt keinen Nachweis über die Erreichbarkeit realer Anbieter oder die Gültigkeit privater Zugangsdaten.

### Moduswechsel

Der sichtbare Schalter wurde im Browser mit unkonfiguriertem LIVE-Konto geprüft. test_ui_switch durchläuft dieselbe API mit synthetischer Freigabe und isolierten Datenbanken. Das Testkonto wechselt von PAPER zu LIVE, trotz abgelaufener MFA zurück zu PAPER, nach einer rein virtuellen Einzahlung und erneuerter MFA zurück zu LIVE und wieder zu PAPER. Der Test erwartet fünf aufeinanderfolgende Generationen, keine Übernahme der virtuellen Buchung, keine echte Order und eine unveränderte Konfiguration des ruhenden Kontos. test_build_change prüft veraltete Vorschauen und Softwareänderungen. Es gab keine Verwendung echter Schlüssel und keine Nachrichten an externe Empfänger.

## Webapp und Konfiguration

Der Browserlauf prüft die Seitennavigation mit eingeklappten Bereichen, die User-Pill und die gespeicherte Farbauswahl. Er legt ein lokales Modellprofil an, ändert es über das Zeilenmenü, erstellt eine Risikogruppe mit Phasenfaktor und bearbeitet wiederholbare Forschungsvarianten. Er sucht über Seitengrenzen, setzt Filter zurück und öffnet Details und Verlauf in Dialogen. Testdaten für einen OpenAI-Zugang werden gespeichert und entfernt. Die API-Tests prüfen zusätzlich Rollen, MFA-Ablauf, Konflikte bei Versionswechseln, die Trennung der Worker und die Sperre bei aktivem Börsenkonto. Keine externen Anfragen mit diesen Zugangsdaten. Der QR-Erstzugang wurde im früheren frischen Testprojekt geprüft.

## Start aus dem Git-Export

Ein zusätzlicher Durchlauf mit `docker compose up --build` aus dem Git-Export von `20fcf90` verwendete eine leere Datenbank und ein eigenes, zuvor nicht vorhandenes Image-Tag. Die Testkonfiguration isolierte die ausgehenden Verbindungen und verlegte den Hostport auf 18445. Das Verzeichnis enthielt anfangs keine Schlüssel. Alle elf dauerhaften Dienste liefen, die Ersteinrichtung war sichtbar und der Bereitschaftstest lieferte HTTP 200. Die Prüfung auf Port 8000 erfolgte separat mit dem bestehenden Datenvolume. Während einer manuellen Pause ist der Bereitschaftstest absichtlich negativ.

## Lastmessungen

Die [Kurzprüfung vor dem Umbau der Tabellen](preflight.jsonl) mit 10’000 Journalzeilen, 50 Bots und fünf Sitzungen lief 20 Sekunden. Das 95. Perzentil betrug 59,5 ms im Cockpit, 46,7 ms für das Journal, 1’216 ms für Signale und 9,0 ms für die Pause. Der Lauf ersetzt keine Langzeitabnahme.

Die vier Messungen stammen aus dem Stand vor dem Projektumbau. Heutiger Aufruf mit `python -m scripts.qa benchmark`, ohne Aufwärmzeit. Pro Lauf eine Million historische Journalzeilen für den aktiven Lauf, 20 Märkte, zwei Zeitrahmen, 50 Bots, 25 synthetische Quellen und fünf parallele Sitzungen. Die Zahlen stammen aus [Lauf 1](benchmark.jsonl), [Lauf 2](benchmark2.jsonl), [Lauf 3](benchmark3.jsonl) und [Lauf 4](benchmark4.jsonl). Die JSONL-Dateien enthalten UTC-Start, Verlauf und Dauer. Die Quellstände änderten sich im Verlauf der Entwicklung.

Messwert in ms | Lauf 1 | Lauf 2 | Lauf 3 | Lauf 4
---|---:|---:|---:|---:
Dashboard p95 | 41,92 | 60,15 | 36,32 | 37,79
Journal p95 | 36,42 | 177,66 | 31,41 | 34,33
Signal p95 | 839,13 | **3’459,49** | 1’200,92 | 1’284,52
Pause Maximum | 27,98 | 51,85 | 60,02 | 20,30

Lauf 2 überschritt das Signalziel. Vor Lauf 3 wurden die kontobezogene Journalabfrage, Umsatz- und Warteschlangenindizes sowie die Bot-Selektion geändert. Der Browser-Teststack war während des dritten Laufs gestoppt. Somit ist die Zeitdifferenz nicht eindeutig auf die Änderungen zurückzuführen. Der dritte Lauf dauerte 100,057 s mit je 1’482 Dashboard- und Journalzugriffen, 1’360 Signalwerten und 68 Pausen. Die grösste einzelne Signalzeit betrug 2’011,74 ms.

Lauf 4 enthält zusätzlich die fortlaufende Ermittlung der Gruppenverluste, des offenen Risikos und des Tagesumsatzes. Der Lauf dauerte 100,816 Sekunden mit je 1’480 Dashboard- und Journalzugriffen, 1’360 Signalen und 67 Pausen. Die grösste einzelne Signalzeit betrug 1’763,17 ms.

Diese Vorprüfungen verwenden HTTP-Testclients im Prozess, künstliche Kerzenzeiten und lokale Ausführung der Fachfunktionen. Die Pausenmessung beginnt bei der lokalen Sperroperation. Netzwerkverzögerungen, alle Prozessgrenzen, externe Laufzeiten, verteilte Sender und Fehler unter Dauerlast sind damit nicht belegt. Externe Börsen- und Modelllaufzeiten wurden nicht gemessen. NFR-001 bis -003 und -005 bis -007 bleiben offen. NFR-004 stützt sich auf den 60-Sekunden-Takt und den isolierten Sperrtest bei 120 Sekunden.

## Reproduktion und Fortsetzung

Die [Einrichtung](../../README.md) beschreibt Voraussetzungen. Im Entwicklungsumfeld mit den gesperrten Python-Abhängigkeiten und Playwright ausführen. Das Hilfsprogramm setzt die projektspezifischen Testzugänge und isoliert die Testnetze. Den Restore nach der Python-Suite ausführen. Beide verwenden dasselbe Testprojekt.

```text
npm ci --ignore-scripts
npm run build
docker compose build
docker compose up --build -d --wait
docker compose ps -a
docker compose exec web python -m scripts.audit
ruff format --check app scripts alembic tests
ruff check app scripts alembic tests
mypy app
python -m scripts.contracts
python -m scripts.qa test-integration --tb=short --cov=app --cov-report=term --cov-report=xml:/results/coverage.xml
python -m scripts.qa test-e2e
python -m scripts.qa test-restore
python -m scripts.qa preflight
python -m scripts.qa benchmark
python -m scripts.trace --current
python -m scripts.trace --complete
```

Nur einen vollständigen erfolgreichen JUnit-Lauf für das Register übernehmen. Nach einer Prüfung die Ergebnisse aus test-results mit dem dokumentierten Stand vergleichen, Abnahmeurteile in scripts/register.py einzeln aktualisieren, JUnit nach docs/implementation kopieren und `python -m scripts.register` ausführen. Dieser Generator trifft keine automatische fachliche Entscheidung. Mit --current verlangt die CI zusätzlich, dass jede zugeordnete Testfunktion auch im aktuellen JUnit-Lauf erfolgreich war. Die Prüfung gegen eingefrorene Nachweise ergänzt die in CI neu ausgeführten Tests.

Auf einer isolierten Referenz-VM mit 8 vCPU, 16 GB RAM und SSD die folgenden Langläufe nacheinander starten. Die Befehle sind vorhanden, die beiden vollständigen Läufe wurden hier nicht ausgeführt. Im Soak-Test wird der Datenbankpool wiederholt neu aufgebaut. Für die vollständige Betriebsabnahme zusätzlich echte Streamwechsel und die Warteschlangen im laufenden Dienstverbund beobachten.

```powershell
python -m scripts.qa test-load 2>&1 | Tee-Object -FilePath load.log
python -m scripts.qa test-soak 2>&1 | Tee-Object -FilePath soak.log
```

Der erste Lauf hat 600 s Vorlauf und 3’600 s Messdauer. Der zweite läuft 259’200 s in Echtzeit. Die [offenen Punkte](STATUS.md) enthalten die Grenzen und Voraussetzungen für externe Tests. Es wurden weder ein Kapitalbetrag noch eine Paar-, Schlüssel- oder Pilotfreigabe für den Eigentümer festgelegt.
