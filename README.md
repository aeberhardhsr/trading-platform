# Alpina · Trading-Plattform

Lokales deutschsprachiges Cockpit für Binance Spot mit Testnet und Livenet, neun Strategievorlagen, Risikogruppen, Quellenarchiv und Labor. **Erststart in TESTNET mit pausiertem Handel.** Die [lokalen Tests](docs/implementation/ACCEPTANCE_REPORT.md) verwenden isolierte Gegenstellen.

## Lokal starten

Dieser Stand setzt ein **leeres PostgreSQL-Volume** voraus. Beim geplanten Neuaufbau mit dem bisherigen Projektnamen entfernt `docker compose down --volumes --remove-orphans` auch alle bisherigen Daten und ausgemusterte Dienste. Die Schlüssel im Bind-Mount bleiben erhalten.

Docker mit Linux-Containern und Compose sowie eine TOTP-App genügen. Beim ersten Build braucht Docker Zugriff auf die Images und die festgelegten Python-Pakete. Im Projektverzeichnis starten.

```powershell
docker compose up --build
```

Für den Hintergrundbetrieb `docker compose up --build -d --wait` verwenden. [Alpina auf Port 8000 öffnen](http://127.0.0.1:8000/). Der Erststart funktioniert mit den Standardwerten ohne lokale Python- oder Node-Installation. Die Dienste `init-secrets` und `migrate` beenden sich nach erfolgreicher Einrichtung mit Status 0.

1. **Eigentümer einrichten** direkt auf dem Rechner öffnen. Benutzername und ein eigenes Passwort mit mindestens 14 Zeichen wählen.
2. **QR-Code anzeigen** wählen und den Code mit der Authenticator-App scannen. Alternativ den Schlüssel unter dem Bild manuell eingeben. Den sechsstelligen Code innerhalb von fünf Minuten bestätigen und den einmal angezeigten Wiederherstellungscode getrennt offline sichern.
3. Unter **Einstellungen → Zeitzone** die persönliche Anzeige wählen, etwa Europe/Zurich. Unter **Verbindungen** die Testnet-Zugangsdaten speichern und prüfen.
4. Unter **Risikogruppen** Kursstream einschalten, Kontolimiten festlegen und eine aktive Gruppe erstellen. Unter **Bots** einen Entwurf erstellen. Nach erfolgreichem Kontenabgleich unter **Einstellungen → Notfall → Wiederanlauf** den Handel bewusst freigeben und den Bot starten.

## Konfiguration und zentraler Proxy

Die Datei [`.env.example`](.env.example) enthält alle Compose-Standardwerte für den Betrieb. Für Änderungen als `.env` kopieren und `docker compose up -d` ausführen. `APP_HOST=127.0.0.1` und `APP_PORT=8000` halten den Dienst lokal. Bei bestehenden Installationen den bisherigen `COMPOSE_PROJECT_NAME` beibehalten. Er bestimmt das Volume und das Schlüsselverzeichnis `.secrets/<Projektname>`. Der Standard für neue Installationen ist `tpdesk27`.

Zuerst den Eigentümer lokal anlegen. Anschliessend für den zentralen Proxy `PUBLIC_ORIGIN` auf die externe HTTPS-Adresse ohne Pfad setzen. Den ursprünglichen Host weiterreichen und für `/api/v1/stream` die Pufferung ausschalten. Bei einem entfernten Proxy die private Bindung und Zugriffsbeschränkung nach dem [Betriebsbuch](docs/operations/RUNBOOK.md) einrichten.

```powershell
docker compose ps -a
docker compose logs --tail 100 web
docker compose exec web python -m scripts.audit
docker compose down
```

`down` erhält das Datenvolume. Ein Neustart behält die Betriebsart bei. Vor einem Upgrade die [Sicherungsanleitung](docs/operations/RUNBOOK.md) beachten.

## Umschalten im laufenden Betrieb

**Einstellungen → Betriebsmodus** wechselt global zwischen Testnet und Livenet. Der Eigentümer bestätigt den Wechsel mit aktueller MFA. Beide Umgebungen nutzen eigene Konten, Datenbanken, Bots und Limiten. Neue Einstiege bleiben bis zum Wiederanlauf pausiert. Offene Börsenaufträge können weiterhin ausgeführt werden. Schutz und Abgleich bleiben aktiv. [Details zur Trennung](docs/architecture/decisions/001-modus.md)

## Bedienung

- Im Vermögensverlauf zeigt die vertikale Linie den nächsten Messpunkt der gewählten Kurve mit Zeit und USDT-Wert. Nach dem Fokussieren der Grafik wechseln die Pfeiltasten zwischen Messpunkten. Pos1 und Ende springen an die Ränder.
- Die persönliche Zeitzone gilt für Anzeigen und Eingaben in beiden Umgebungen. Interne Zeitstempel, Berichtsgrenzen und CSV-Dateien bleiben in UTC.
- Auf dem Cockpit ist **Handel** geöffnet. Auf Unterseiten öffnet sich zusätzlich die aktive Gruppe. Die Titel klappen die Gruppen ein und aus. Der Browser merkt sich die kompakte Symbolansicht der Seitenleiste.
- Über die User-Pill oben rechts lassen sich Hell- und Dunkelmodus, Einstellungen und Abmeldung aufrufen.
- Die Tabellensuche reagiert nach 250 ms. Status, Kategorie, Sortierung und Seitengrösse wirken sofort. Zum Aufheben einer Suche das Suchfeld leeren und den jeweiligen Filter auf «Alle» stellen. Das Drei-Punkte-Menü der jeweiligen Zeile bündelt Details und verfügbare Aktionen.
- Nach dem Speichern erscheint für zwei Sekunden eine Bestätigung. Bei geschützten Aktionen fordert ein Dialog bei Bedarf einen aktuellen MFA-Code an und setzt die Aktion nach der Prüfung fort.
- Bei einem Gerätewechsel unter **Einstellungen → Benutzer & Sicherheit** das Drei-Punkte-Menü der eigenen Zeile öffnen und **MFA erneuern** wählen. Den bisherigen Authenticator erst nach der Bestätigung des neuen Geräts entfernen. [Gerätewechsel](docs/operations/RUNBOOK.md#gerätewechsel)
- **Einstellungen → Verbindungen** verwaltet die Zugänge für Binance Testnet und Live, OpenAI, Ollama, Telegram und Feeds. Nach dem Speichern prüft **Verbindung testen** den Zugang. Dafür ist eine aktuelle Eigentümer-MFA erforderlich. Modellprofile werden ausschliesslich unter **Einstellungen → Modelle** verwaltet. Alte Links auf `/models` führen zu `/settings?tab=models`. [Zugänge, Schlüssel und Sicherung](docs/operations/RUNBOOK.md#verbindungen)
- Unter **Einstellungen → Modelle** das Profil als Entwurf speichern und im Drei-Punkte-Menü **Test** wählen. Die Zeile zeigt das Ergebnis oder den Fehlergrund. Nach erfolgreichem Test unter **Ändern** den Status auf **ACTIVE** setzen. Änderungen am Profil erfordern einen erfolgreichen Test der geänderten Konfiguration.
- **Dashboard → Bot-Aktivität** zeigt je Bot das letzte Signal mit Ergebnis, die letzte gebuchte Ausführung und aktuelle Hindernisse. Ein Bot mit Status `RUNNING` kann bei einer Kontosperre weiter Signale berechnen. `HOLD` bedeutet, dass das Ziel dem Bestand entspricht.
- **Abgleich → Aktuelle Schutzdeckung** zeigt die Mengen pro Bot und Paar. Nach einem Kauf sperrt `RECOVERING` neue Einstiege, bis die Börse die Deckung bestätigt hat. Eine Reservierung allein genügt dafür nicht. Bei fehlender Bestätigung nach 30 Sekunden, Ablehnung oder ungeklärter Ausführung bleibt eine harte Sperre bis zum dokumentierten Wiederanlauf bestehen.
- Bei einem vollständigen Verkauf eines Regelbots kann die App dessen unberührte Stopps gezielt ersetzen. Bei einem Teilverkauf bleibt der bestehende Schutz erhalten und der Verkauf wird abgelehnt. Details zu Ablauf, Restrisiken und Neustarts stehen im [Betriebshandbuch](docs/operations/RUNBOOK.md).

## Projektaufbau

| Verzeichnis | Inhalt |
|---|---|
| `app/main.py`, `app/core/` | FastAPI, Konfiguration, Datenbank und Domänenmodelle |
| `app/auth/`, `app/web/routers/` | Anmeldung, Sitzungen, Seiten und API |
| `app/modules/` | Handel, Portfolio, Forschung und Betrieb |
| `app/integrations/`, `app/workers/` | Börsenanbindung, Koordination und Hintergrundaufgaben |
| `app/templates/` | `base.html`, gemeinsame `partials/` und Seiten mit eigenen Dialogen unter `<bereich>/` |
| `frontend/`, `app/static/` | Tailwind-Quelle, lokales CSS, JavaScript und Schriften |
| `alembic/`, `scripts/`, `tests/` | Migrationen, Betriebswerkzeuge und Prüfungen |

## Lokale Qualitätssicherung

Die Testbefehle verwenden eigene Datenbanken in `tpqa29`, `tpe2e29` und `tplab29` und setzen die Testdaten zurück. Diese Namen für Tests reservieren. Der Browserlauf verwendet Port 18444. In einer virtuellen Python-Umgebung mit Python 3.12 ausführen.

```powershell
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m scripts.qa test-integration --cov=app --cov-report=term --cov-report=xml:/results/coverage.xml
python -m scripts.qa test-restore
python -m scripts.qa test-e2e
python -m scripts.qa qa-down
python -m scripts.qa preflight
python -m scripts.trace --current
python -m scripts.trace --complete
```

Für einen einzelnen Integrationstest den Testpfad aus der Prüfmatrix an `test-integration` anhängen. JUnit, Coverage und Screenshots liegen unter `test-results/`. Der letzte Befehl meldet offene Abnahmen als Fehler. Referenzlast und Langzeitlauf beschreibt die [Prüfanleitung](docs/implementation/ACCEPTANCE_REPORT.md). CSS nach Template- oder Styleänderungen mit Node 22, `npm ci --ignore-scripts` und `npm run build` neu erzeugen.

## Weitere Unterlagen

- [Betriebsbuch mit Zugang, Konfiguration, Störungen und Restore](docs/operations/RUNBOOK.md)
- [System, Rollen, Datenmodell und Ereignisse](docs/architecture/ARCHITECTURE.md)
- [Strategien und Formeln](docs/architecture/STRATEGIES.md)
- [API und Datenschemata](docs/contracts/) und [ergänzende Prüflisten](docs/implementation/CHECKLISTS.md)
- [Anforderungskatalog](docs/requirements/Trading_Plattform_Requirements.md) und [maschinenlesbares Register](docs/implementation/traceability.json)
