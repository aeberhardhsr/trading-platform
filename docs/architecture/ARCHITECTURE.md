# Aufbau und Grenzen

Ein Projekt startet eine Datenbankinstanz und zehn Python-Dienste sowie kurzlebige Dienste zur Schlüsselbereitstellung und Migration. Nur die Webapp veröffentlicht den Port 8000 auf Loopback. TLS und der private Zugang liegen beim zentralen Proxy. Die Datenbanken paper, testnet und live haben eigene Konten, Kursstände und Journale. Die Steuerzeile in paper enthält Modus und Generation. Sitzungen und Anmeldedaten bleiben dort. Die Webapp wechselt die aktive Datenbank serverseitig. Schreibzugriffe prüfen die Generation unter einer Lesesperre der Steuerzeile. Ein Moduswechsel sperrt zuerst das bisherige Konto und entwertet offene Einstiegsfreigaben. Anschliessend wechselt die Steuerzeile. Die Aktivierung prüft das Ziel nochmals. Zwischen den Commits können beide Seiten inaktiv bleiben. Für diesen Fall Abgleich und bewussten Wiederanlauf verwenden. Eine alte Sitzung mit harter Sperre bleibt gesperrt.

## Struktur der Anwendung

Die Gliederung orientiert sich an [sap-cpq](https://github.com/Wild-Kupfer-AG/sap-cpq). `app/main.py` registriert statische Dateien, Middleware und Router. `app/web/routers/pages.py` liefert die Seitenmodelle, `api.py` die JSON- und Stream-Endpunkte. `app/web/actions.py` überprüft die Berechtigung für Schreibbefehle. Fachcode liegt unter `app/modules`, externe Adapter unter `app/integrations`. Die Worker trennen Prozesssteuerung, Zeitplanung und Ausführung.

Nach dem Vorbild von [itops-platform](https://github.com/Wild-Kupfer-AG/itops-platform) erweitern die Fachseiten unter `app/templates/<bereich>/index.html` die Datei `base.html`. Das Layout enthält Blöcke für Titel, Styles, Aktionen, Inhalt und Skripte. Sidebar, Topbar, Bestätigungen, Listensteuerung und Pagination liegen unter `partials`. Seitenspezifische Dialoge und Aktionen bleiben beim jeweiligen Bereich. Das eigenständige Zugangstemplate und der Dialog für weitere Benutzer teilen die MFA-Komponente. Die Ersteinrichtung bindet das zufällige TOTP-Geheimnis für fünf Minuten an den Namen, im Benutzerdialog zusätzlich an die Sitzung.

Die Sidebar verwendet native `details`-Elemente und dieselben Klassen für Abschnittstitel, Links und Symbolansicht wie die Vorlage. Die User-Pill zeigt Initialen, Benutzername und Rolle. Die lokalen SVG-Symbole stammen aus Heroicons 2.2.0 ([MIT-Lizenz](../../app/static/vendor/heroicons-LICENSE)). Die Modellverwaltung ist ein Tab in `settings/index.html`. Der bisherige Einstieg `/models` liefert eine permanente Weiterleitung mit den vorhandenen Listenparametern. Die Ressource `/api/v1/models` bleibt unverändert.

### Sitzungen, MFA und Ereignisstream

Für einen fehlenden aktuellen Nachweis meldet die API HTTP 403 mit `MFA_REQUIRED`. Andere Berechtigungsfehler lösen keinen MFA-Dialog aus. Der Browser zeigt den Dialog über dem laufenden Formular. `POST /api/v1/auth/reauth` ersetzt Sitzungscookie und CSRF-Wert unter Beibehaltung der ursprünglichen Ablaufzeit. Danach wird der Stream neu verbunden und die Anfrage einmal mit demselben Idempotenzschlüssel wiederholt. Beim Abbruch entfällt die Wiederholung.

Für den Gerätewechsel prüft `POST /api/v1/auth/device-factor` das Passwort und einen unbenutzten Code des vorhandenen Geräts. Der QR-Nachweis ist an die Sitzung und den bisherigen Faktor gebunden. Erst `POST /api/v1/auth/change-device` mit einem gültigen Code des neuen Geräts ersetzt Faktor und Wiederherstellungscode, beendet andere Sitzungen und protokolliert den Wechsel ohne Geheimnisse.

Die Prüfung einer ungültigen Sitzung beim Öffnen von `/api/v1/stream` ergibt HTTP 401. Bei einem bereits laufenden Stream sendet der Server stattdessen das Ereignis `session-ended` und beendet den Generator. Damit entfällt der Versuch, nach Beginn einer Streaming-Antwort einen zweiten HTTP-Status zu senden.

### Formulare und Listen

Das Makro in `app/templates/partials/modal.html` stellt den einzigen Dialograhmen für Datenpflege, Detailansichten und Bestätigungen. `app/web/forms.py` bildet die Eingabemodelle auf Felder ab. `partials/fields.html` rendert verschachtelte Gruppen, wiederholbare Varianten und Zeiträume. Die serverseitigen Modelle prüfen jede Änderung. Die Not-Aus-Taste bleibt sofort wirksam.

`notifications.js` zeigt Rückmeldungen über die Popover-API an. Nach zwei Sekunden beginnt die Ausblendung. Für einen Seitenwechsel speichert die Anwendung nur einen festen Bestätigungstext im Sitzungsspeicher des Tabs. Feldfehler und Wiederherstellungscodes bleiben direkt im jeweiligen Formular oder Dialog.

`partials/list_controls.html` und `partials/pagination.html` werden für die serverseitig gefilterten Tabellen und die vollständigen lokalen Messwert- und Kostenlisten verwendet. `X-List-Only` fordert das Tabellenfragment mit denselben Sitzungs- und Rollenprüfungen an. Konto und Generation werden vor dem Austausch verglichen.

### Verbindungsdaten

`POST /api/v1/settings/connections` erfordert Eigentümerrolle, aktuelle MFA, Sitzung, CSRF, Kontokontext und Idempotenzschlüssel. Die Werte werden mit separaten Fernet-Schlüsseln pro Worker verschlüsselt. Die Tabelle `connection_settings` verwendet PostgreSQL Row Level Security. Das Webformular erhält Status, Version, Zeitpunkt und gegebenenfalls den Binance-Fingerprint. Für Ollama erhält der Eigentümer zusätzlich Host, Protokoll, Port, API-Pfad und die Information, ob ein Schlüssel vorhanden ist. Der Schlüssel selbst wird nie ins Formular übernommen. Die API antwortet mit Kennung, Speicherstatus und Version. Der Audit-Eintrag enthält diese Metadaten. Verbindungen werden unabhängig von den Handelskonten in PAPER verwaltet. Die Freigabeprüfung für Börsenzugänge und der bestehende PAPER/LIVE-Schalter gelten weiterhin.

`app/integrations/ollama.py` erzeugt das gemeinsame Ziel für Verbindungstest und Chat. Die bisherigen Docker-Namen bleiben explizit zugelassen. Für eigene Ziele erlaubt der Gateway-Dienst private IPv4-Netze und IPv6-ULA. Er prüft die DNS-Antworten, verwendet eine geprüfte IP direkt für die Verbindung und behält den ursprünglichen Namen für HTTP-Host und TLS bei.

`POST /api/v1/settings/connections/test` prüft die gleichen Zugangsvoraussetzungen und erzeugt einen asynchronen Auftrag mit Kennung und gespeicherter Version. Die Datenbankfunktion `queue_guard` ordnet jede Prüfart genau einem Dienst zu. Bei der Ausführung liest der Dienst die aktuelle Version, verwirft veraltete Aufträge und führt die Abfrage getrennt von seiner regulären Verarbeitung aus. `GET /api/v1/jobs/{id}` liefert den Auftragsstatus und nach Abschluss ein Ergebnis mit `ok` und `message`. Antworten der Anbieter, URLs und Anmeldedaten werden nicht als Prüfergebnis gespeichert.

## Datenfluss

```mermaid
flowchart LR
  Stream --> market --> ticks
  ticks --> portfolio --> targets --> risk --> orders
  orders --> execution --> fills --> ledger --> account_balances
  news --> events --> gateway --> review
  review --> Owner --> risk
  research --> backtests
  scheduler --> jobs
  watchdog --> alerts
  web --> control
```

Der Broker besitzt keine von aussen aufrufbare Orderroute. Der Abgleich und die Schutzüberwachung laufen unabhängig von Webserver und Forschung. Pro Datenbank hält genau ein Sender einen PostgreSQL Advisory Lock auf einer dedizierten Verbindung. Seine Generation steht im Konto. Ein abgerissener Netzwerkaufruf erzeugt UNKNOWN. Ein Sender darf nur RESERVED übernehmen. Vor dem Aufruf schreibt der Sender SENDING, Prüfergebnis und Versuch. Ein einzelnes negatives Suchergebnis reicht nie für einen erneuten Versand.

## Datenmodell

| Tabelle oder Sicht | Bedeutung und Schlüssel |
|---|---|
| accounts, control | Ein aktueller Lauf je Datenbank, globale Umschaltgeneration, Version, Sperre, Richtlinie und Abgleich |
| users, sessions, failures | Lokale Identität, Argon2id, verschlüsselter TOTP-Faktor, gehashte Sitzung, CSRF und Fehlversuche |
| docs | Fachobjekt mit Konto, Typ, ID, Status, JSONB und Versionszähler. Änderungsverlauf in events |
| pilot_drafts | Konto- und akteurgebundene Vorschau mit Inhaltsprüfsumme |
| ticks, markets | Timescale-Hypertabelle je Sitzung, Markt, Intervall, Öffnungszeit und Revision. quotes_current und candles_current begrenzen die Auswahl |
| orders, fills | Eindeutiger Ursprung je Konto und Client-ID, Freigabe mit Ablauf, Preis und Menge. Ausführung je Konto, Symbol und Trade-ID |
| ledger, postings, account_balances | Unveränderliche Menge und Gegenkonto. Die Sicht erzeugt beide Seiten. Der Trigger materialisiert Salden im selben Commit |
| events, jobs, commands | Audit mit Prüfsumme und Korrelation, transaktionale Warteschlange mit Token und Lease, Wiederholungsschutz |
| pulses | Letzte Lebenszeichen der Worker |

Die Migrationen unter migrations/versions sind die verbindliche DDL. SQLAlchemy Core nutzt parametrisierte SQL-Anweisungen. Geldbeträge verwenden NUMERIC oder Dezimalstrings in JSON. Zeitpunkte sind TIMESTAMPTZ. UTF-8 ist die Dateikodierung.

## Rechte

| Akteur | Darf |
|---|---|
| Leser | Bereinigte Ansichten und Export lesen |
| Operator | Zusätzlich PAPER-Bots und Labor bedienen, quittieren, Einstiege sperren und stornieren |
| Eigentümer | Zusätzlich mit aktueller MFA Grenzen, Einzelbestätigungen, Wiederanlauf, Rollen und Piloten verwalten. Wechsel zurück in PAPER ohne erneute MFA |
| Web | Sitzungen, Konfiguration, Steuerung und Aufträge an die Warteschlange. Virtuelle Buchungen nur in paper |
| Portfolio und Risiko | Signale und Ziele bzw. Reservierungen und interne Überträge |
| Execution | Externer Adapter, Ausführungen, Bestandsabgleich und Deckungsprüfung |
| News, Research, Gateway | Quellen, Forschungsdaten bzw. Modellläufe und Kosten. Kein Recht zum Einfügen von Orders |
| Scheduler, Watchdog | Berichte, Aufgaben, Sperren und Alarme |
| Migration | Administrativer Datenbankzugang ausschliesslich zur Einrichtung und isolierten Prüfung |

Die Dienstrollen sind pro Prozess getrennt und für die drei Datenbanken desselben Clusters gültig. Netzwerkgrenzen gelten pro Compose-Dienst. Ausgehende Zielbeschränkungen liegen teilweise im Anwendungscode. Für den produktiven Betrieb fehlt der unabhängige Nachweis durch Egress-Firewall, Proxy und Secret-Rotation.

## HTTP und Ereignisse

[OpenAPI](../contracts/openapi.json), [Pilot](../contracts/Pilot.json), [Bot](../contracts/Bot.json), [Gruppe](../contracts/Group.json) und [Ereignis](../contracts/Event.json) werden mit `python -m scripts.contracts --write` erzeugt. Ohne Schalter läuft der Vergleich. Die Schreibkörper des Routers sind teilweise dynamische Wörterbücher. Details werden in den jeweiligen Pydantic-Modellen und in app/web/actions.py validiert. Listen nutzen q, page, size, sort, from und to, soweit zeitbezogen. Die Oberfläche sendet Session-Cookie, X-CSRF, X-Mode, X-Generation, X-Account und Idempotency-Key. Der Sitzungsaufbau verwendet X-Requested-With mit Wert desk.

| Ereignis oder Aufgabe | Erzeuger | Verbraucher | Nutzdaten und Wiederholung |
|---|---|---|---|
| market.candle.closed / cycle | market | portfolio | Markt, Zeitrahmen, Kerzenbeginn und Revision. Nur erster bestätigter Schluss erzeugt einen Auftrag |
| news.changed / events.changed | news oder Analyst | Labor | Version, Herkunft, Belege, Gültigkeit. Keine Volltextkopie im Audit |
| signal.created / targets.changed | portfolio | risk | Regel, Bot, Ziel, Frist, Grund und Eingabestand. Stabiler Hash je Entscheidung |
| risk / protect | portfolio, bestätigender Eigentümer oder execution | risk | Zielmengen mit Kontoversion oder Schutzbedarf. Neue Prüfung unter Kontosperre |
| risk.decision.recorded | risk | execution | Ablehnung oder versiegelte Reservierung mit Order-ID |
| order.attempt / order.status.changed | execution | Abgleich | Versuch, Sendergeneration und kumulierte Ausführung. Keine erneute Übertragung aus UNKNOWN |
| fill.booked / ledger.* | execution oder risk | Konto, Bericht | Mengen, Gebühren, Kurs und Referenz. Eindeutige externe Trade-ID |
| reconciliation.failed / account.state | execution oder Betrieb | watchdog und Web | Abweichungen, Sperrgrund und Zeitpunkt. Eine Quittierung löscht keine Handelssperre |
| feed, article, model, replay | Web oder Scheduler | zuständiger Worker | Profil- oder Datenreferenz, Status, Fehler und Endergebnis |
| sync, cancel, notify | Bedienung oder Alarmdienst | execution oder watchdog | Konto und Auftragsreferenz. Unklare Stornos werden abgeglichen |

Die Job-Lease beträgt 60 Sekunden. Nach vier gescheiterten Versuchen endet ein Job in FAILED. Die JSON-Ereignisdefinition ist ein Schnittstellenvertrag. Das interne Journal führt gleichwertige Felder in SQL und verwendet teilweise andere Ereignisnamen. Eine vollständige bidirektionale Vertragsprüfung aller Ereignisarten steht aus.
