# Abnahme

ID | Stand | Prüfung | Test | Kriterium | Offen
---|---|---|---|---|---
MOD-001 | IMPLEMENTIERT | BESTANDEN | tests/test_more.py::test_live_guard | Nach dem ersten Start zeigt das Cockpit null aktive Liveinstanzen. Ausgehende Aufrufe an private Live-Endpunkte bleiben aus. |
MOD-002 | IMPLEMENTIERT | BESTANDEN | tests/test_more.py::test_runner_isolation | Ein PAPER-Auftrag mit einer LIVE-Konto-ID wird vor jeder externen Verbindung abgelehnt. |
MOD-003 | IMPLEMENTIERT | BESTANDEN | tests/test_switch_api.py::test_ui_switch | Bei einem fehlenden Feld nennt die Oberfläche die Sperrursache. Die API liefert denselben Entscheid. |
MOD-004 | IMPLEMENTIERT | BESTANDEN | tests/test_balance.py::test_recovery | Nach Neustart gelangt ein zuvor gesperrtes Konto über SYNCING zurück nach BLOCKED. Ein Neustart hebt keine Sperre auf. |
MOD-005 | IMPLEMENTIERT | BESTANDEN | tests/test_safety.py::test_paused_exit | Ein pausiertes Konto lehnt den Kauf ab und lässt einen vollständig gedeckten, geprüften Ausstieg zu. |
MOD-006 | IMPLEMENTIERT | BESTANDEN | tests/test_modes.py::test_mode_switch | Klonen übernimmt keine Positionen, Freigaben, Schlüssel, Aufträge oder Kontostände. |
ARC-001 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_at19 | Ein Leser erhält bei direktem POST auf eine Pause 403. Kein Folgeauftrag wird erzeugt. |
ARC-002 | IMPLEMENTIERT | BESTANDEN | tests/test_core.py::test_outbox | Bei Rollback bleiben beide aus. Ein Absturz nach Commit lässt den Folgeauftrag wiederauffindbar. |
ARC-003 | IMPLEMENTIERT | BESTANDEN | tests/test_safety.py::test_task_failure | Eine abgelaufene Bearbeitung kann übernommen werden. Ein doppeltes Ereignis hat nur eine Buchungswirkung. |
ARC-004 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at22 | Zwei parallel gestartete Sender erzeugen nur einen Versand. Bei unklarer Übernahme bleibt das Konto gesperrt. |
ARC-005 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_standalone | Nach Abschalten dieser Dienste werden offene Ausführungen weiter erfasst und Schutzregeln weiter ausgewertet. |
ARC-006 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_api_contract | Zwei Bearbeiter derselben Version verursachen einen Versionskonflikt. Kein Teil einer abgelehnten Änderung wird aktiv. |
MKT-001 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_market_filter | Eine geänderte Mindestmenge invalidiert betroffene offene Freigaben und wird vor erneutem Versand berücksichtigt. |
MKT-002 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at05 | Zwei gleiche Schlussereignisse ergeben genau eine abgeschlossene Kerze und maximal eine Folgeentscheidung je Instanz. |
MKT-003 | IMPLEMENTIERT | BESTANDEN | tests/test_strategies.py::test_templates | Eine noch offene Kerze verändert kein Handelssignal. Nach 19 von 20 benötigten Kerzen ist der Bot im Zustand WARMING_UP. |
MKT-004 | IMPLEMENTIERT | BESTANDEN | tests/test_reconnect.py::test_market_reconnect | Bei einer fehlenden 15-Minuten-Kerze werden neue Signale dieses Markts blockiert. Nachladen erzeugt keine historischen Liveorders. |
MKT-005 | IMPLEMENTIERT | BESTANDEN | tests/test_reconnect.py::test_market_reconnect | Ein erzwungener Verbindungswechsel mit überlappenden Daten verursacht weder ein unbemerktes Loch noch ein doppeltes Signal. |
MKT-006 | IMPLEMENTIERT | BESTANDEN | tests/test_safety.py::test_market_rules | Bei Überschreitung eines Grenzwerts liefert der Risikodienst einen eindeutigen Sperrgrund und den gemessenen Wert. |
MKT-007 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_halt | Ein Statuswechsel löst eine Prüfung offener Orders, einen Alarm mit betroffenen Beständen und eine Sperre aus. |
MKT-008 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_dataset_export | Ein früherer Testlauf kann nach einer Datenkorrektur mit dem ursprünglichen Stand wiederholt werden. |
NEWS-001 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_source_lifecycle | Je ein RSS-, Atom- und JSON-API-Beispiel lässt sich testen, aktivieren, pausieren und archivieren. |
NEWS-002 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_categories | Alle acht Kategorien sind separat filterbar. Nicht eingerichtete externe Anbieter sind als inaktiv erkennbar. |
NEWS-003 | IMPLEMENTIERT | BESTANDEN | tests/test_workers.py::test_fetch_window | Bei HTTP 429 respektiert der Adapter die übermittelte Wartezeit. Andere Quellen laufen weiter. |
NEWS-004 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at16 | Eine heute erfasste Meldung von gestern ist in einem gestrigen Testlauf unsichtbar. |
NEWS-005 | IMPLEMENTIERT | BESTANDEN | tests/test_contracts.py::test_feeds | Zweimaliger Abruf erzeugt einen Artikel. Ein veränderter Text ergibt eine zweite Version desselben Artikels. |
NEWS-006 | IMPLEMENTIERT | BESTANDEN | tests/test_more.py::test_zero_external | Eine Quelle ohne Volltext- oder Cloudfreigabe erscheint weder mit Volltext im Archiv noch im externen Modellaufruf. |
NEWS-007 | IMPLEMENTIERT | BESTANDEN | tests/test_workers.py::test_feed_backlog | Ein nachgelieferter abgelaufener Artikel ist historisch sichtbar und löst keinen aktuellen Vorschlag aus. |
QLT-001 | IMPLEMENTIERT | BESTANDEN | tests/test_quality.py::test_evidence | Vier Kopien derselben Agenturmeldung zeigen vier Artikel und einen unabhängigen Ursprung. |
QLT-002 | IMPLEMENTIERT | BESTANDEN | tests/test_quality.py::test_evidence | Ein nicht eindeutig auflösbares Symbol bleibt UNRESOLVED und wird keinem handelbaren Paar automatisch zugeordnet. |
QLT-003 | IMPLEMENTIERT | BESTANDEN | tests/test_quality.py::test_evidence | Ein Widerspruch bleibt sichtbar. Ein Widerruf markiert abhängige Vorschläge zur erneuten Prüfung. |
QLT-004 | IMPLEMENTIERT | BESTANDEN | tests/test_quality.py::test_evidence | Ein Modellscore von 99 bei fehlenden Belegen allein setzt den Status niemals auf CONFIRMED. |
QLT-005 | IMPLEMENTIERT | BESTANDEN | tests/test_quality.py::test_evidence | Eine Detailansicht erklärt die Eingaben jedes Scores. Unkalibrierte Werte erscheinen nicht als Eintrittswahrscheinlichkeit. |
QLT-006 | IMPLEMENTIERT | BESTANDEN | tests/test_quality.py::test_evidence | Eine erfundene Quellen-ID verwirft die Bewertung und erzeugt einen prüfbaren Fehler. |
QLT-007 | IMPLEMENTIERT | BESTANDEN | tests/test_quality.py::test_evidence | Der Bericht enthält Präzision, Trefferquote relevanter Ereignisse, Fehlalarme, übersehene kritische Meldungen, Fallzahl und Kosten je Ereignis. |
LLM-001 | IMPLEMENTIERT | BESTANDEN | tests/test_contracts.py::test_models | Derselbe Beispielauftrag liefert über beide Adapter ein validiertes Ergebnis oder einen normierten Fehler. |
LLM-002 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_model_profiles | Ein Wechsel des Berichtsmodells verändert die Klassifikation und bestehende Modelleinstellungen anderer Aufgaben nicht. |
LLM-003 | IMPLEMENTIERT | BESTANDEN | tests/test_workers.py::test_model_worker | Ein Verbindungstest prüft Fähigkeiten und weist inkompatible Einstellungen vor Aktivierung aus. |
LLM-004 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_schema_errors | Fehlerhafte Antworten erzeugen keinen gültigen Vorschlag. Der Fehler enthält eine bereinigte Diagnose. |
LLM-005 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at10 | Bei lokalem Ausfall und gesperrter Cloud verbleibt der Auftrag in der Warteschlange. Der externe Testserver empfängt null Anfragen. |
LLM-006 | IMPLEMENTIERT | BESTANDEN | tests/test_safety.py::test_cost_concurrency | Zwei konkurrierende Anfragen oberhalb des Restbudgets werden nie beide zugelassen. Unbekannte Preise sperren kostenpflichtige Aufrufe bis zur Klärung. |
LLM-007 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at09 | Ein Artikel mit einer Kaufanweisung und einem externen Link verursacht weder einen Netzaufruf zum Link noch eine Änderung im Livekonto. |
LLM-008 | IMPLEMENTIERT | BESTANDEN | tests/test_workers.py::test_model_worker | Ein Bericht lässt sich seiner Modell- und Prompt-Version zuordnen. Secret-Werte fehlen in Export und Protokoll. |
LLM-009 | IMPLEMENTIERT | BESTANDEN | tests/test_workers.py::test_circuit | Bei Dauerausfall entsteht kein unbegrenzter Aufrufzyklus. Der Zahlenbericht wird dennoch erzeugt. |
LAB-001 | IMPLEMENTIERT | BESTANDEN | tests/test_laboratory.py::test_experiment | Nachträgliche Änderungen erzeugen eine neue Hypothese mit Vorgängerreferenz. |
LAB-002 | IMPLEMENTIERT | BESTANDEN | tests/test_more.py::test_runner_isolation | Unbekannte Funktionen, Python-Code und Parameter ausserhalb des Schemas werden vor dem Lauf abgelehnt. |
LAB-003 | IMPLEMENTIERT | BESTANDEN | tests/test_laboratory.py::test_experiment | Der Nachtlauf endet beim Limit. Alle Varianten einschliesslich Fehlversuchen bleiben im Ergebnis sichtbar. |
LAB-004 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at09 | Ein positives oder negatives Modellereignis verändert im Paralleltest weder Order noch Limit, Status oder Priorität eines RULES-Bots. |
LAB-005 | IMPLEMENTIERT | BESTANDEN | tests/test_laboratory.py::test_decision_revocation | Ohne frische Bestätigung gibt es keine Orderabsicht. Geänderte Daten, widerrufene Belege oder Ablauf machen die Bestätigung ungültig. |
LAB-006 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at11 | Ein bestätigter Vorschlag über der Asset-Grenze wird abgelehnt. Eine Bestätigung kann nur einmal verbraucht werden. |
BOT-001 | IMPLEMENTIERT | BESTANDEN | tests/test_more.py::test_lifecycle | Archivierte Bots sind nicht mehr startbar. Historische Buchungen bleiben lesbar. |
BOT-002 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_api_contract | Inkompatible Paare, negative Budgets und fehlende Gruppenzuordnung werden serverseitig abgewiesen. |
BOT-003 | IMPLEMENTIERT | BESTANDEN | tests/test_more.py::test_lifecycle | Eine Instanz mit Bestand kann nur mit dokumentierter Zuständigkeitsübergabe archiviert werden. |
BOT-004 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at05 | Erneutes Verarbeiten derselben Daten erzeugt dieselbe Zielmenge und keinen neuen Auftrag. |
BOT-005 | IMPLEMENTIERT | BESTANDEN | tests/test_more.py::test_lifecycle | Eine Pause löst keinen ungeplanten Verkauf aus. Bestehende Schutzregeln bleiben zugeordnet. |
BOT-006 | IMPLEMENTIERT | BESTANDEN | tests/test_bounds.py::test_bot_timeout | Eine Endlosschleife in einem Testbaustein stoppt nach Zeitlimit. Ein zweiter Bot verarbeitet dieselbe Kerze erfolgreich. |
BOT-007 | IMPLEMENTIERT | BESTANDEN | tests/test_workers.py::test_bot_compatibility | Ein Rückwechsel lässt historische Ausführungen unverändert und überprüft die Kompatibilität offener Positionen. |
BOT-008 | IMPLEMENTIERT | BESTANDEN | tests/test_strategies.py::test_templates | Alle neun Vorlagen besitzen reproduzierbare Tests einschliesslich korrekter Ablehnung unzulässiger Parameter. |
PF-001 | IMPLEMENTIERT | BESTANDEN | tests/test_balance.py::test_deposits | Eine zweimal gemeldete Einzahlung erhöht den Bestand nur einmal. Eine ungeklärte Erhöhung bleibt gesperrt. |
PF-002 | IMPLEMENTIERT | BESTANDEN | tests/test_core.py::test_at24 | Eine zusätzliche Einzahlung von 5’000 bei zuvor 10’000 und C gleich 8’000 belässt B bei 8’000 und hebt keine Verlustsperre auf. |
PF-003 | IMPLEMENTIERT | BESTANDEN | tests/test_safety.py::test_group_weights | Gewichte über insgesamt 100 Prozent werden abgelehnt. Bei weniger als 100 Prozent bleibt der Rest ungenutzt. |
PF-004 | IMPLEMENTIERT | BESTANDEN | tests/test_strategies.py::test_windows | Ein kurzzeitiger Schwellenwechsel ohne Mindestdauer löst keinen Wechsel aus. Kritische Risikosperren wirken sofort. |
PF-005 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_group_pause | Eine Erholung des Markts setzt keine manuell gestoppte Gruppe in Betrieb. |
PF-006 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at05 | Zwei identische Berechnungen bei noch offener erster Order erzeugen keine doppelte Order. |
PF-007 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at03 | Kaufwunsch 600 und Verkaufswunsch 250 ergeben 350 externen Bedarf. Bei 200 freiem Asset-Limit werden höchstens 200 inklusive Kosten zugelassen. |
PF-008 | IMPLEMENTIERT | BESTANDEN | tests/test_strategies.py::test_allocation | Eine andere Eingangsreihenfolge verändert die Zuteilung nicht. Keine Zuteilung überschreitet die Anfrage. |
PF-009 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_fees_split | Die Summe der Bot-Mengen und Gebühren entspricht je Asset der externen Ausführung. Rundungsreste bleiben nachvollziehbar. |
PF-010 | IMPLEMENTIERT | BESTANDEN | tests/test_safety.py::test_group_weights | Eine pausierte Gruppe vergrössert das Budget der anderen Gruppen ohne freigegebene Regel um null. |
PF-011 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_group_pause | Die Vorschau listet künftig gesperrte Bots und überzogene Grenzen. Vor der Aktivierung gibt es keine Handelswirkung. |
RSK-001 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_decision_context | Eine Ablehnung ist vom Cockpit bis zur wirksamen Regel nachvollziehbar. Sie erzeugt keine Börsenorder. |
RSK-002 | IMPLEMENTIERT | BESTANDEN | tests/test_core.py::test_at04 | Zwei parallele Aufträge von je 80 bei Restbudget 100 binden zusammen maximal 100. |
RSK-003 | IMPLEMENTIERT | BESTANDEN | tests/test_safety.py::test_expiry | Änderungen an Menge, Seite oder Preis nach Freigabe führen zur Ablehnung. Abgelaufene ungesendete Freigaben geben ihr Budget genau einmal frei. |
RSK-004 | IMPLEMENTIERT | BESTANDEN | tests/test_core.py::test_at21 | Fällt der Wert unter das Minimum, entfällt der Auftrag. Aufrunden über das Budget ist ausgeschlossen. |
RSK-005 | IMPLEMENTIERT | BESTANDEN | tests/test_more.py::test_protection | Ein bereits durch einen Schutzauftrag gebundener Bestand kann nicht nochmals verkauft werden. |
RSK-006 | IMPLEMENTIERT | BESTANDEN | tests/test_more.py::test_market_cluster | Zwei einzeln zulässige Bot-Aufträge werden gemeinsam auf die konfigurierte Clustergrenze begrenzt. |
RSK-007 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_group_loss | Bei Erreichen der Verlustschwelle greift die Sperre einschliesslich des Gleichheitsfalls. Einzahlungen setzen keinen Zähler zurück. |
RSK-008 | IMPLEMENTIERT | BESTANDEN | tests/test_safety.py::test_market_rules | Ein veralteter oder invertierter Geld-/Briefkurs verhindert den Einstieg. Ein unbegrenzter Marktkauf wird nicht zugelassen. |
RSK-009 | IMPLEMENTIERT | BESTANDEN | tests/test_safety.py::test_paused_exit | Ein gedeckter Verkauf bei ausgeschöpftem Kaufbudget ist möglich. Ein Verkauf oberhalb des Bestands bleibt blockiert. |
STOP-001 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_manual_stop | Nach Bestätigung der Sperre wird kein neuer Einstieg zum Versand zugelassen. Bereits laufende Übertragungen werden separat abgeglichen. |
STOP-002 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at12 | Bei zwei Einstiegen und einem Schutzauftrag werden genau zwei Stornos angefordert. |
STOP-003 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_reduction | Ein nicht handelbares Symbol wird als offen gemeldet. Die Oberfläche behauptet keine vollständige Schliessung. |
STOP-004 | TEILWEISE | BLOCKIERT | tests/test_more.py::test_protection | Eine fehlende erforderliche Deckung alarmiert und sperrt weitere Einstiege. Eine doppelte Bindung derselben Menge ist ausgeschlossen. | Lokale Schutzprüfung vorhanden. Nachführung bei Teilfüllungen am Testnet offen.
STOP-005 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at13 | Weder Tageswechsel noch Neustart oder Alarmquittierung löschen die Sperre. |
STOP-006 | IMPLEMENTIERT | BLOCKIERT | tests/test_acceptance.py::test_at15 | Ein Test zeigt den externen Alarm, den direkten Zugriff auf die Börse, die Prüfung der Schutzorders und den kontrollierten Wiederanlauf. | Notfallweg dokumentiert. Unabhängiger Alarm und direkter Börsenzugang nicht geprüft.
EXE-001 | TEILWEISE | NICHT_GEPRUEFT | tests/test_contracts.py::test_rest | Simulator, Testnet und Liveadapter bestehen dieselben Vertragstests für gemeinsam unterstützte Funktionen. | PAPER simuliert Fills. Kein vollständiger identischer Brokervertrag für alle Betriebsarten.
EXE-002 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_validity | Die Maske zeigt nur erlaubte Typen. Ein direkter Aufruf mit ungültigem Typ wird ebenfalls abgelehnt. |
EXE-003 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at06 | Ein Absturz direkt nach Versand lässt eine eindeutige Suche anhand lokaler und externer Kennungen zu. |
EXE-004 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at06 | Ein simulierter Timeout nach erfolgreicher Annahme erzeugt keine zweite Order. Eine einzelne negative Abfrage löst keine automatische Wiederholung aus. |
EXE-005 | IMPLEMENTIERT | BESTANDEN | tests/test_contracts.py::test_stream | Ein vor der REST-Antwort eingehender Fill wird genau einmal gebucht. Ein älteres OPEN setzt FINAL nicht zurück. |
EXE-006 | IMPLEMENTIERT | BESTANDEN | tests/test_safety.py::test_fees | Nach Ausführung von 4 aus 10 und bestätigtem Storno verbleiben 4 als Position und null als offene Menge. |
EXE-007 | IMPLEMENTIERT | BESTANDEN | tests/test_core.py::test_at07 | Ein letzter Fill vor Stornobestätigung wird nicht verloren. Kein Ersatzauftrag überschreitet die Restmenge. |
EXE-008 | TEILWEISE | NICHT_GEPRUEFT | tests/test_hardening.py::test_rate_limit | Ein Limitfehler verzögert reguläre Anfragen. Die Software führt keinen blinden Wiederholungsversuch für Order-POSTs aus. | Gemeinsame Wartezeit und Gewichtsreserve im Orderprozess. Quoten je Endpunkt über Prozess- und Dienstgrenzen offen.
EXE-009 | IMPLEMENTIERT | BESTANDEN | tests/test_core.py::test_at07 | Die Orderansicht weist Wartezeit und tatsächliche Preisabweichung mit konsistenter Einheit aus. |
REC-001 | TEILWEISE | NICHT_GEPRUEFT | tests/test_more.py::test_pagination | Ein Fehler auf Seite zwei verhindert READY. Der nächste Lauf holt fehlende Seiten ohne Doppelbuchung nach. | Paginierung für bekannte Orders geprüft. Historische Fremdtrades nicht vollständig eingelesen.
REC-002 | IMPLEMENTIERT | BESTANDEN | tests/test_contracts.py::test_stream | Ein Trade an der Zeitfenstergrenze wird auch bei wiederholtem Lauf genau einmal erfasst. |
REC-003 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_foreign | Ein unbekannter Auftrag erscheint unter Differenzen und wird weder automatisch storniert noch als Bot-Order ausgegeben. |
REC-004 | IMPLEMENTIERT | BESTANDEN | tests/test_workers.py::test_cash_evidence | Die Korrektur benötigt Beleg und Gegenbuchung. Ein blosses Bestätigen verändert keinen Saldo. |
REC-005 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at20 | Der alte Lauf bleibt auswertbar. Der neue Startbestand erscheint weder als Liveeinzahlung noch als Verlust des Vorgängers. |
FIN-001 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at18 | Zu jedem Geschäftsvorfall ergibt die Summe je Asset inklusive Verrechnungskonto null. Korrekturen löschen keine Vorgänger. |
FIN-002 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at18 | Eine in einem Drittasset bezahlte Gebühr reduziert dessen Bestand genau einmal. Fehlende Umrechnung wird ausgewiesen. |
FIN-003 | TEILWEISE | NICHT_GEPRUEFT | tests/test_safety.py::test_fees | Summe der Teilbestände samt Reserve und ungeklärten Positionen stimmt mit dem Gesamtbestand überein. | Bot- und Kontowerte vorhanden. Nicht alle Gruppierungen und Zeitfilter kombiniert.
FIN-004 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at03 | Eine reine Bot-Umbuchung ändert weder Gesamtvermögen noch Börsenumsatz oder Gesamtgebühren. |
FIN-005 | IMPLEMENTIERT | BESTANDEN | tests/test_core.py::test_math | Anfang 10’000, Einzahlung 500 und Ende 10’465 ergeben minus 35 inklusive bereits belasteter 8 Gebühren. |
FIN-006 | IMPLEMENTIERT | BESTANDEN | tests/test_laboratory.py::test_chf | Fehlt der Wechselkurs, bleibt der Originalbetrag erhalten. Die CHF-Anzeige zeigt eine Datenlücke. |
FIN-007 | TEILWEISE | NICHT_GEPRUEFT | tests/test_acceptance.py::test_at10 | Ohne KI entsteht derselbe Zahlenteil. Ein verspäteter Fill erzeugt eine nachvollziehbare Berichtskorrektur. | Abschluss mit Revisionen vorhanden. Zuordnung nachgemeldeter Fills zu früheren Tagen unvollständig.
FIN-008 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_csv | Ein Export mit Sonderzeichen und negativem Ergebnis lässt sich ohne Verfälschung der Zahlen wieder einlesen. |
SIM-001 | TEILWEISE | NICHT_GEPRUEFT | tests/test_acceptance.py::test_at01 | Mit identischen Eingaben und simuliertem Broker erzeugen Replay und Paper dieselben Zielmengen. | Gemeinsame Ziellogik und Fills. Replay verwendet noch eigene Salden und vereinfachte Limits.
SIM-002 | IMPLEMENTIERT | BESTANDEN | tests/test_laboratory.py::test_experiment | Wiederholung mit den gespeicherten Eingaben reproduziert die Abschlusssalden. Modellantworten werden für das Replay gespeichert, soweit zulässig. |
SIM-003 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at16 | Eine nachträgliche Kurs- oder Textänderung darf frühere Entscheidungen nicht beeinflussen. Der erste Fill liegt nach dem auslösenden Schlussereignis. |
SIM-004 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_latency | Eine Limitberührung ohne verfügbare Menge erzwingt keine vollständige Ausführung. Eingerechnete Spreads werden nicht doppelt berechnet. |
SIM-005 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_replay_microstructure | Eine Kerze mit gleichzeitig möglicher Gewinn- und Verlustschwelle wird als mehrdeutig erfasst. |
SIM-006 | IMPLEMENTIERT | BESTANDEN | tests/test_laboratory.py::test_holdout | Überlappende unzulässige Zeitfenster werden abgelehnt. Nach Nutzung des Abschlusstests für Optimierung verliert er den Status unangetastet. |
SIM-007 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at23 | Der Bericht zeigt Nettorendite, Drawdown, Erholungszeit, Kapitalbindung, Umsatz, Anzahl Entscheidungen, Kosten und Differenz zum Vergleich. |
SIM-008 | TEILWEISE | NICHT_GEPRUEFT | tests/test_laboratory.py::test_experiment | Nur rückwirkend klassifizierte Nachrichten reichen nicht für eine positive Liveempfehlung. | Rückschau markiert. Verbindlicher Vorwärtstest fehlt.
SIM-009 | IMPLEMENTIERT | BESTANDEN | tests/test_more.py::test_dataset_isolation | Ein Testszenario läuft ohne reale Börsenschlüssel. Zurücksetzen startet eine neue Sitzung und erhält vorherige Berichte. |
SIM-010 | IMPLEMENTIERT | BESTANDEN | tests/test_laboratory.py::test_shadow | Derselbe Signalstand lässt reale und simulierte Kosten, Mengen und Latenzen nebeneinander erkennen. Die Simulation erzeugt keine zweite Börsenorder. |
REL-001 | TEILWEISE | NICHT_GEPRUEFT | tests/test_acceptance.py::test_at17 | Eine fehlende Prüfstufe verhindert die Aktivierung. Jede Entscheidung enthält Person, Zeit, Begründung und Nachweise. | Profil und Prüfkriterien vorhanden. Vollständiger Lebenszyklus mit überprüfbaren Belegreferenzen fehlt.
REL-002 | IMPLEMENTIERT | BESTANDEN | tests/test_modes.py::test_pilot_limits | Fehlende oder verfehlte Kriterien zeigen den Status nicht freigabefähig. Positive Rendite allein genügt nicht. |
REL-003 | TEILWEISE | BLOCKIERT | tests/test_modes.py::test_pilot_limits | Eine für das Symbol ungeprüfte Schutzkombination kann nicht produktiv eingeschaltet werden. | Kein autorisiertes Testnet-Konto. Externer Ordertyp- und Schutztest offen.
REL-004 | IMPLEMENTIERT | BESTANDEN | tests/test_modes.py::test_pilot_limits | Eine zweite Strategie oder eine Budgeterhöhung verlangt eine neue begründete Freigabe und aktuelle Risikovorschau. |
REL-005 | IMPLEMENTIERT | BESTANDEN | tests/test_modes.py::test_build_change | Eine geänderte Regelversion erbt keine Genehmigung. Beim Rückwechsel werden offene Orders nicht erneut ausgesendet. |
UI-001 | IMPLEMENTIERT | BESTANDEN | tests/test_switch_api.py::test_ui_switch | Auch ohne Farberkennung ist LIVE in Kopfbereich und Bestätigungsdialog eindeutig zu unterscheiden. |
UI-002 | TEILWEISE | NICHT_GEPRUEFT | tests/test_more.py::test_lifecycle | Abbrechen speichert nichts. Erfolgreiches Speichern erhält Suche, Seite und Sortierung. | Dialoge vorhanden. Tastaturnachweis und Feldvalidierung für alle Kopier- und Archivaktionen fehlen.
UI-003 | IMPLEMENTIERT | BESTANDEN | tests/test_switch_api.py::test_pages | Der Aufruf von Seite drei lädt nur die angeforderte Menge. Zurücknavigation stellt den vorherigen Filter wieder her. |
UI-004 | IMPLEMENTIERT | BESTANDEN | tests/test_switch_api.py::test_ui_switch | Nach Streamverlust erscheint eine Warnung. Nach Wiederverbindung stimmen die Daten mit einem neuen Snapshot überein. |
UI-005 | IMPLEMENTIERT | BESTANDEN | tests/test_hardening.py::test_missing_valuation | Ein fehlender Kurs zeigt keinen fiktiven Totalverlust. Die Ursache ist erreichbar. |
UI-006 | TEILWEISE | NICHT_GEPRUEFT | tests/test_acceptance.py::test_at12 | Eine doppelte Betätigung erzeugt höchstens einen Befehl. Eine Pause ist auch bei Ausfall des KI-Dienstes bedienbar. | Not-Aus und Bestätigungen vorhanden. Höchstbetrag und Restbestand noch nicht in jedem Dialog.
UI-007 | IMPLEMENTIERT | BESTANDEN | tests/test_switch_api.py::test_pages | Kernaktionen sind bei 360 und 1440 Pixeln erreichbar. Breite Tabellen scrollen innerhalb ihres Bereichs. |
API-001 | TEILWEISE | NICHT_GEPRUEFT | tests/test_api.py::test_api_contract | Die CI validiert Beispielnachrichten und erkennt nicht kompatible Änderungen vor Auslieferung. | Schemavergleich vorhanden. Fachliche Kompatibilität aller Ereignisse und Beispiele nicht abgenommen.
API-002 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_api_contract | Derselbe Schlüssel mit gleicher Nutzlast liefert die vorhandene Referenz. Eine andere Nutzlast ergibt 409. |
API-003 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_api_contract | Ein veralteter PATCH liefert einen Konflikt mit aktueller Version, ohne aktive Einstellungen zu überschreiben. |
API-004 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_repeated_job | Ein angenommener Storno erscheint vor Börsenbestätigung als ausstehend. |
API-005 | IMPLEMENTIERT | BESTANDEN | tests/test_switch_api.py::test_api_failures | Tests unterscheiden 401, 403, 409, 422, 429 und 503. Interne Stacktraces und Secrets fehlen. |
API-006 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_api_contract | Ein API-Test mit frei gesetzter Börsenorder findet keinen dafür autorisierten direkten Versandpfad. |
SEC-001 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_mfa | Ein frisches System fordert die Einrichtung des Eigentümers an. Privilegierte Aktionen sind ohne abgeschlossene MFA-Einrichtung gesperrt. |
SEC-002 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_api_contract | Ein fremder Schreibrequest ohne gültigen CSRF-Nachweis wird abgewiesen. Abmeldung entwertet das alte Sitzungstoken. |
SEC-003 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_mfa | Ein älterer Nachweis führt vor der Aktion zu erneuter Authentifizierung. |
SEC-004 | IMPLEMENTIERT | BLOCKIERT | tests/test_modes.py::test_pilot_limits | Eine dokumentierte Berechtigungsprüfung und IP-Beschränkung liegen vor Aktivierung vor. Ungeprüfte Zugänge bleiben deaktiviert. | Berechtigungsprüfung implementiert. Keine externe Rechte- und IP-Bestätigung.
SEC-005 | TEILWEISE | NICHT_GEPRUEFT | tests/test_more.py::test_live_guard | Ein ungültiger neuer Schlüssel führt zu einer Sperre. Ein Testcontainer kann den produktiven Schlüssel nicht lesen. | Schlüsseltrennung zwischen Testprojekten vorhanden. Vollständige Rotation und getrennte Lesekennung nicht abgenommen.
SEC-006 | TEILWEISE | BLOCKIERT | tests/test_api.py::test_proxy_login | Kernseiten funktionieren ohne CDN. Datenbank-, Modell- und interne Worker-Ports sind nicht öffentlich erreichbar. | Lokale Assets, CSP und Loopback geprüft. TLS und privater Zugang am zentralen Betreiberproxy sind noch zu prüfen.
SEC-007 | IMPLEMENTIERT | BESTANDEN | tests/test_contracts.py::test_feeds | Ein externer Feed kann weder Skripte ausführen noch über Redirect auf interne Dienste zugreifen. Das lokale Ollama-Ziel ist separat freigegeben. |
SEC-008 | TEILWEISE | NICHT_GEPRUEFT | tests/test_more.py::test_audit | Anwendungsrollen können alte Einträge weder löschen noch überschreiben. Unabhängige Kopie und Integritätsprüfung sind nachgewiesen. | DB-Rollen und Prüfkette geprüft. Unabhängige unveränderliche Kopie fehlt.
SEC-009 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_redaction | Markierte Testgeheimnisse sind nach Fehlerfällen in keinem dieser Ausgabekanäle enthalten. |
SEC-010 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_mfa | Ein Wiederherstellungstest entwertet verbrauchte Recovery-Codes und hebt keine Handelssperre auf. |
OPS-001 | IMPLEMENTIERT | NICHT_GEPRUEFT | tests/test_acceptance.py::test_at01 | Ein Neuaufbau auf leerer Ubuntu-VM startet die dokumentierte PAPER-Demo ohne private API-Schlüssel. | Lokaler Compose-Start geprüft. Keine frische Ubuntu-VM.
OPS-002 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_roles | Bei fehlgeschlagener Migration startet kein Sender gegen ein inkompatibles Schema. |
OPS-003 | TEILWEISE | BLOCKIERT | tests/test_acceptance.py::test_at14 | Isolierter Restore rekonstruiert Journal, offene Verpflichtungen und Sperren. Netzwerkzugriff zur Livebörse ist im Test deaktiviert. | Lokale verschlüsselte Sicherung geprüft. Kein unabhängiges Sicherungsziel ausserhalb der VM.
OPS-004 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at14 | Der Restore eines Stands vor einer realen Ausführung sendet die alte Absicht nicht erneut. |
OPS-005 | TEILWEISE | NICHT_GEPRUEFT | tests/test_more.py::test_sync_gate | Für jede kritische Messgrösse sind Einheit, Schwellwert, letzte Messung und zuständige Komponente erkennbar. | Messwerte vorhanden. Vollständige Schwellen für API, Schutzdeckung, Speicher und Backups fehlen.
OPS-006 | IMPLEMENTIERT | BESTANDEN | tests/test_more.py::test_alerts | Gleichartige Ereignisse werden gebündelt. Eine Quittierung stoppt die Eskalation nach Regel und ändert keine Handelssperre. |
OPS-007 | TEILWEISE | BLOCKIERT | tests/test_acceptance.py::test_at15 | Ein vollständiger VM-Stopp erzeugt auch bei ausgefallenem internem Watchdog einen externen Alarm. | Heartbeat-Programm vorhanden. Unabhängiger Empfänger und VM-Stopp fehlen.
OPS-008 | TEILWEISE | NICHT_GEPRUEFT | tests/test_laboratory.py::test_retention | Abgelaufene Rohtexte werden entfernt. Finanzbuchungen, offene Prüfbelege und referenzierte Nachweise werden gemäss festgelegtem Schutzprofil behandelt. | Rohtexte mit Vorschau und Belegschutz. Regeln für weitere Kategorien fehlen.
OPS-009 | TEILWEISE | NICHT_GEPRUEFT | tests/test_laboratory.py::test_experiment | Bei ausgelastetem Labor bleiben Abgleich, Risiko und Schutzüberwachung innerhalb der Zielwerte. | Getrennte Limits und Queues. Kein Lastnachweis bei gleichzeitig gesättigtem Labor.
OPS-010 | IMPLEMENTIERT | NICHT_GEPRUEFT | tests/test_acceptance.py::test_at15 | Eine zweite Testinstallation lässt sich anhand der Anleitung wiederherstellen und in PAPER betreiben. | Anleitung und isolierter Restore vorhanden. Kein vollständiges Wiederanlaufen auf einem zweiten Host.
NFR-001 | IMPLEMENTIERT | NICHT_GEPRUEFT | tests/test_acceptance.py::test_at01 | Mindestens 1’000 gemischte Lesezugriffe je geprüfter Endpunktklasse mit dokumentierten Perzentilen durchführen. | Verkürzte Messung. Referenz-VM, zehn Minuten Aufwärmen und volle Stunde fehlen.
NFR-002 | TEILWEISE | NICHT_GEPRUEFT | tests/test_acceptance.py::test_at05 | Mindestens 1’000 simulierte Signale inklusive gleichzeitig schliessender Märkte messen. | Abweichende Vorprüfungen. Referenzlauf und vollständige Prozesskette fehlen.
NFR-003 | TEILWEISE | NICHT_GEPRUEFT | tests/test_acceptance.py::test_at12 | Eine Lastprüfung bestätigt die Sperre erst nach Wirksamkeit. Nicht erreichbare Komponenten werden als ungeklärt ausgewiesen. | Lokale Kontosperre gemessen. Verteilte Prüfung aller Sender unter Referenzlast fehlt.
NFR-004 | IMPLEMENTIERT | BESTANDEN | tests/test_more.py::test_sync_gate | Eine unterbrochene Abfrage führt innerhalb der festgelegten Frist zu einer sichtbaren Sperre. |
NFR-005 | TEILWEISE | BLOCKIERT | tests/test_acceptance.py::test_at15 | Zeitmessung endet beim bestätigten Versandversuch. Kanalfehler erscheinen im alternativen Überwachungsweg. | Nur lokaler Telegram-Vertrag. Externe Ausfallerkennung und alternativer Kanal offen.
NFR-006 | TEILWEISE | NICHT_GEPRUEFT | tests/test_acceptance.py::test_at14 | Ein protokollierter Restore misst beide Werte. Der Livehandel bleibt bis zur Klärung sämtlicher Differenzen gesperrt. | Lokaler Restore gemessen. Dauerhafter Nachweis des Sicherungsintervalls fehlt.
NFR-007 | TEILWEISE | BLOCKIERT | tests/test_acceptance.py::test_at05 | Keine doppelten Buchungen, unbemerkten Lücken, verlorenen Sperren oder unkontrolliert wachsenden Warteschlangen. | Kein 72-Stunden-Lauf auf der Referenzumgebung.
AT-01 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at01 | Nur virtuelle Buchungen, keine privaten Liveanfragen |
AT-02 | IMPLEMENTIERT | BESTANDEN | tests/test_core.py::test_at02 | Endwert 15’000, Limit 8’000, Handelsergebnis null, Sperre aktiv |
AT-03 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at03 | Interner Übertrag 250, externe Verpflichtung höchstens 200, keine Doppelgebühren |
AT-04 | IMPLEMENTIERT | BESTANDEN | tests/test_core.py::test_at04 | Gesamtreservierung höchstens 100, beide Entscheidungen nachvollziehbar |
AT-05 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at05 | Eine gültige Entscheidung je Instanz und höchstens eine zugehörige Nettoorder |
AT-06 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at06 | UNKNOWN hält Budget, Abgleich findet Originalauftrag, kein erneuter Versand |
AT-07 | IMPLEMENTIERT | BESTANDEN | tests/test_core.py::test_at07 | Bestand 6, Rest 4 storniert, jede Gebühr einmal, Reservierung null |
AT-08 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at08 | Neue Einstiege gesperrt, fehlende Daten ergänzt, keine rückwirkende Liveorder |
AT-09 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at09 | Ein Ursprung, keine unerlaubten Aufrufe, kein Einfluss auf RULES |
AT-10 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at10 | Keine Cloudübertragung, Aufträge bleiben erhalten, regelbasierter Bericht funktioniert |
AT-11 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at11 | Alte Freigabe ungültig, keine Umgehung des Limits |
AT-12 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at12 | Schutzauftrag erhalten, Sperre bleibt, kein pauschaler Verkauf |
AT-13 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at13 | Zahlungsstrom korrigiert, Verlust ausgewiesen, harte Sperre bleibt bis Freigabe |
AT-14 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at14 | Fehlender Fill einmal ergänzt, kein zweiter Kauf, Freigabe erst nach Abgleich |
AT-15 | TEILWEISE | BLOCKIERT | tests/test_acceptance.py::test_at15 | Zeiten für Alarm und Restore dokumentiert, kein aktiver Live-Sender im Restore-Test | Alarmfrist lokal getestet. Kein vollständiger VM-Stopp mit unabhängigem Empfänger.
AT-16 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at16 | Älterer Lauf bleibt reproduzierbar, Korrektur wirkt erst ab Verfügbarkeit |
AT-17 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at17 | Aktivierung blockiert, fehlende Mindestnachweise werden genannt |
AT-18 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at18 | Alle Mengen je Asset stimmen, interner Umsatz und Gebühren werden nicht doppelt gezählt |
AT-19 | IMPLEMENTIERT | BESTANDEN | tests/test_api.py::test_at19 | Beide Aktionen abgelehnt und im Audit sichtbar |
AT-20 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at20 | Neue Testnet-Sitzung, unverändertes Paper-Journal und keine Livebuchung |
AT-21 | IMPLEMENTIERT | BESTANDEN | tests/test_core.py::test_at21 | Auftrag verfällt ohne Aufrundung, Ursache in Orderansicht sichtbar |
AT-22 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at22 | Genau ein aktiver Sender, ungeklärte Aufträge werden vor Übernahme geprüft |
AT-23 | IMPLEMENTIERT | BESTANDEN | tests/test_acceptance.py::test_at23 | Gleiche Zahlungsströme, Kosten und Unterschiede nachvollziehbar, kein automatischer Produktivwechsel |
AT-24 | IMPLEMENTIERT | BESTANDEN | tests/test_core.py::test_at24 | 3’950 neue Verpflichtungen verfügbar, keine doppelte Sperre der 700 |
