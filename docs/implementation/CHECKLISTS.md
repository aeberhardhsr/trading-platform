# Ergänzende Prüflisten

Die Tabellen trennen verfügbare Funktionsproben von einer vollständigen Abnahme. [Prüfmatrix](TRACEABILITY.md), [JUnit](junit.xml) und [Browserprotokoll](browser/results.json) enthalten den maschinellen Bezug. Tests immer über `python -m scripts.qa` im isolierten Projekt ausführen.

## Neun Strategien

`python -m scripts.qa test-integration tests/test_strategies.py` prüft für jede Zeile in test_templates ein positives Ziel, ungültige Parameter und die Aufwärmphase einschliesslich offener Kerze. Die [Formelübersicht](../architecture/STRATEGIES.md) beschreibt die Zielgrössen.

Vorlage | Schlüssel | Zusätzliche Gegenprobe
---|---|---
Trendfolge | trend | Fallende und konstante Reihe
Rückkehr zum Mittel | mean | Nullstreuung, Zeitablauf
Momentum | momentum | Zu kurzer Rückblick, fallende Folge
Ausbruch | breakout | Gleichstand und neues Hoch
Raster | grid | Oberhalb des Bandes und untere Grenze
Sparplan | dca | Takt und Ablauf
Ereignisfilter | event | Negatives oder abgelaufenes Ereignis
Volatilität | vol | Nullstreuung und Obergrenze
Rebalancing | balance | Innerhalb des Bandes und Rückführung

## Oberfläche

`python -m scripts.qa test-e2e` prüft bei 360 und 1440 Pixeln jede der folgenden Routen auf einen Haupttitel, Überbreite, Browserfehler und unerwartete Antworten. Die Spalte rechts nennt die weiterführende Prüfung. Für fachliche Einzelheiten gelten die offenen Punkte im Register.

Route | Gegenstand
---|---
/dashboard | Vermögensverlauf mit Messpunkten, Alarm, Not-Aus und Kopfzeile
/portfolio | Bestand, Kosten und Reservierung über test_at18
/bots | Erstellen, Abbrechen, Escape und gespeicherter Name. Rückkehr mit test_bot_compatibility
/master | Nettoziele über test_at03 und test_at05
/risk-groups | Phasenfaktoren anlegen und bearbeiten. Vorschau und Pause über test_group_pause
/strategies | Vorlagen und Versionsvergleich über test_bot_compatibility
/sources | Acht Kategorien, separater Abrufstatus, Wartezeit und Rückstau mit test_feed_backlog
/news | Zwei Testmeldungen
/intelligence | Bestätigung und Widerruf über test_evidence
/research | Varianten in Modalformularen, eingefrorene Hypothese mit Vorgänger
/backtesting | Variantengrenze über test_experiment und Abschlussfenster über test_holdout
/approvals | Widerruf über test_decision_revocation
/orders | Teilfüllung, Verkaufsvorschau und neu geladener Snapshot bei Streamverlust
/ledger | Seitenwechsel, Filter, Export
/reconciliation | Fremdorder und Saldodifferenz über test_foreign, Belegprüfung über test_cash_evidence
/performance | Tagesabschluss, CHF-Lücke, Zeichenvorzeichen
/settings?tab=models | Weiterleitung von /models, Modelltest und Aktivierung über test_model_worker
/alerts | Quittierung bei bestehender harter Sperre
/audit | Seitengrösse, Seitenwechsel, Live-Suche, Suchfeld leeren und Änderungsnachweis über test_audit
/operations | Lokale Live-Suche, Suchfeld leeren und Messwerte über test_pages
/settings?tab=security | QR-Gerätewechsel mit bisherigem und neuem Faktor, Sitzungswechsel und eigener Menüaktion über test_change_authenticator, test_security_own_row und Browserlauf
/settings?tab=connections | Rollen der Prüfaufträge, simulierte Antworten aller sieben Verbindungsarten und redigierte Fehler über test_probes.py und test_connection_check
/settings?tab=timezone | Speicherung und Zeitumrechnung im Sommer und Winter
/settings | Tabs, Zugänge, MFA-Sperre, Modellprofile, Moduswechsel, gesperrter Wiederanlauf, zusätzlich isolierter Wechsel mit Rückkehr über test_ui_switch

## Schnittstellen

- [x] Generierte [OpenAPI-Datei](../contracts/openapi.json) und JSON-Schemata gegen den Quellstand prüfen mit `python -m scripts.contracts`. Für beabsichtigte Änderungen zusätzlich `--write` verwenden und den Unterschied prüfen.
- [x] Sitzungsablauf bei laufendem Stream über test_stream_ends_after_logout, Abbruch und erneute Bestätigung im Browser sowie Rollenfehler über test_step_up.
- [x] Schreibschutz, Versionskonflikte, CSRF, Rollen, Sitzung, Idempotenz und asynchrone Antwort mit `python -m scripts.qa test-integration tests/test_api.py tests/test_switch_api.py`.
- [x] Lokale REST-, WebSocket-, Feed-, Modell- und Telegram-Verträge mit `python -m scripts.qa test-integration tests/test_contracts.py tests/test_reconnect.py tests/test_workers.py`.
- [ ] Extern freigegebenes Testnet einschliesslich symbolbezogener Schutz- und Stornovorgänge. Die Leseprobe im Betriebsbuch ist nur der erste Schritt.
- [ ] Alle internen Ereignisse gegen die externe Vertragsform prüfen, einschliesslich automatischem Kompatibilitätsvergleich zur Vorgängerversion.

## Rechnungen

Prüfung | Beleg
---|---
Betragsgrenzen und externe Sperre genau einmal, Ergebnis 3’950 | test_at24
Liquiditätszufluss ohne Gewinn und ohne Grenzerhöhung | test_at02
Interner Ausgleich 600 minus 250, externe Grenze 200 | test_at03
Parallele Anfragen von je 80 mit gemeinsamem Limit 100 | test_at04
Proportionale Zuteilung und stabile Rundung | test_allocation, test_fees_split
Teilausführung und Storno 4 plus 2 aus 10 | test_at07
Tagesverlust, Höchststand, Nenner null und Zeitfenster | test_at13, test_windows
Kapitalfluss 10’465 minus 10’000 minus 500 ergibt −35 | test_math
Drittasset, Bruttomengen und Gebühren | test_at18
Kurslücke und fehlender CHF-Kurs | test_missing_valuation, test_chf
Verlust je Gruppe und Einzahlung bei Sperre | test_group_loss
Gültigkeit, Liquidität, Latenz und Slippage | test_validity, test_replay_microstructure und test_latency
Verkaufsvorschau, Änderung, Ablauf der MFA und doppelte Bestätigung | test_reduction
Bereinigung markierter Daten | test_redaction

## Betrieb

- [x] Erstzugang, Testnet, Rollen und Ports in [README](../../README.md).
- [x] Datenmodell, Dienstgrenzen und Ereignisse in [Architektur](../architecture/ARCHITECTURE.md).
- [x] Backup, gesperrter Restore, Notfall, Schlüssel, Upgrade und Rückkehr im [Betriebsbuch](../operations/RUNBOOK.md).
- [x] Lokale Messungen und Reproduktion im [Testbericht](ACCEPTANCE_REPORT.md).
- [ ] Offsite-Sicherung, zweiter Host, separater Alarmempfänger und realer VM-Ausfall.
- [ ] Referenzlast und 72 Stunden Dauerbetrieb.
- [ ] Entscheid zum Echtbetrieb nach dokumentierter Prüfung aller offenen Sicherheits- und Freigabepunkte.
