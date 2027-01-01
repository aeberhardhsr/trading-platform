# Umsetzungsstand am 1. Januar 2027

Die Ausgangsversion enthielt ausschliesslich eine README. Für alle 21 Fachbereiche fehlten Code, Migrationen und Tests. Der Auftrag und der vollständige Anhang wurden übernommen. Die direkte Betreiberanweisung zur [Umschaltung](../architecture/decisions/001-modus.md) hat Vorrang. Für PAPER und LIVE besteht genau eine Betriebsinstallation. Separate Projekte sind ausschliesslich für automatisierte Tests und isolierte Rücksicherungen vorgesehen.

**134 von 160 Anforderungen als implementiert eingestuft, davon 129 lokal bestanden.** 26 sind teilweise umgesetzt. 23 von 24 Szenarien wurden lokal abgenommen. Der [Prüfbericht](ACCEPTANCE_REPORT.md) trennt Funktionsprüfungen, Teilnachweise und externe Voraussetzungen. Jede noch offene ID hat einen eigenen Eintrag mit Grund und ausführbarem Testbefehl in [traceability.json](traceability.json). Der aktuelle Stand ist für einen Echtgeldpiloten nicht freigegeben.

## Lieferstufen und Wiederaufnahme

Die Priorität lag zuerst auf der sicheren Kontogrenze, danach auf der Order- und Buchungslogik und zuletzt auf der Betriebsprüfung. Die Tabelle nennt pro Stufe den zuletzt gemeinsam geprüften Stand. Die Nachweise sind keine sechs getrennten historischen Abnahmeläufe.

Stufe | Erreicht und geprüft | Noch zu erledigen
---|---|---
A | Lokaler Erststart, Rollen, MFA, persistente Datenbanken, Outbox, Web und Marktdaten. Lokale Bindung auf Port 8000. TLS beim zentralen Proxy ausstehend. Korrigierte fehlende Leseberechtigung der Marktrolle mit Migration 007 und test_halt geprüft | Frischer Ubuntu-Host, durchgängige unabhängige Auditkopie, Rotation und vollständige Betriebsmetriken
B | Neun Zielregeln, Hauptbot, Gewichtung, Reservierung und virtuelles Journal. AT-01 bis AT-07 lokal bestanden | Vollständiger gemeinsamer Brokervertrag und Nachweis sämtlicher Schutzkombinationen
C | REST, WebSockets, Filterwechsel, Abgleich und Senderwechsel unter lokalen Gegenstellen. AT-08, AT-12 und AT-20 bis AT-22 lokal bestanden | Vollständige Fremdtrade-Historie, Korrekturpfad, gemeinsame IP-Limits und externer Schutzordertest
D | Quellen, Beurteilungen, Modellprofile, Kostenreservierung, Hypothesen und Varianten. AT-09 bis AT-11, AT-16, AT-17 und AT-23 lokal bestanden | Volle Replay-Parität und verbindliche Vorwärtstests
E | 21 Navigationsziele und thematische Einstellungen, Sicherheitsaktionen, Export, Wiederherstellung, Lastgenerator und CI. AT-13, AT-14, AT-18, AT-19 und AT-24 lokal bestanden. Die Signalvorprüfung fiel einmal über 2 s aus und nach Änderung der Datenbankindizes unter 2 s | AT-15 mit unabhängiger Infrastruktur. Offene UI-, API-, Finanz- und Betriebsfälle sowie Referenzlast und Langzeitlauf
F | Genau ein Konto, Paar, Bot, Kapitalgrenze, Ablauf, Versionsbindung und Freigabeprüfung in Isolation. Ungültige Vorschau, zweites Paar und fehlende Kriterien gesperrt | Belegkette, echte technische Testnet-Prüfung und ausdrückliche Eigentümerentscheidung

Letzte erfolgreiche Gesamtsuite mit `python -m scripts.qa test-integration --tb=short --cov=app --cov-report=term --cov-report=xml:/results/coverage.xml`. Zusätzlich bestanden `python -m scripts.qa test-e2e`, `python -m scripts.qa test-restore`, `docker compose exec web python -m scripts.audit` und `python -m scripts.trace`. Der Abschlusscheck `python -m scripts.trace --complete` meldet offene Abnahmen. Die Strukturgültigkeit der Matrix und die Vollständigkeit des Produkts werden getrennt bewertet.

## Offene Abnahmen

Die nachstehenden Gruppen führen alle 31 offenen Einzelanforderungen und das offene Szenario auf. Die fünf bereits implementierten Punkte mit noch ausstehender Prüfung sind STOP-006, SEC-004, OPS-001, OPS-010 und NFR-001. Alle weiteren aufgeführten Einzelanforderungen sind teilweise umgesetzt.

Bereich | IDs | Nächster prüfbarer Schritt
---|---|---
Handel und Sicherheit | STOP-004, STOP-006, EXE-001, EXE-008 | Übergreifenden Brokervertrag und Schutzdeckung nach jedem Teilfill mit der Gegenstelle abgleichen. Test für IP-weite Reserve ergänzen.
Abgleich und Abschlüsse | REC-001, FIN-003, FIN-007 | Fremdtrade auf Folgeseite und verspäteten Fill über UTC-Tagesgrenze nachstellen. Gegenbuchung mit Beleg und neue Berichtsversion je Strategie prüfen.
Quellen und Strategie | SIM-001, SIM-008 | Paritätsprüfung gegen das vollständige PAPER-Journal und verbindlichen Vorwärtstest ergänzen.
Pilot | REL-001, REL-003 | Belegreferenzen gegen tatsächliche Läufe prüfen. Ausschliesslich mit ausdrücklich freigegebenem Testnet-Konto die Leseprobe im Betriebsbuch und anschliessend symbolbezogene Order- und Stornotests vorsehen.
Bedienung und API | UI-002, UI-006, API-001 | Feldbezogene Validierung, Tastatur- und Restbestandsprüfung für jeden Dialog sowie Vertragskompatibilität erweitern.
Zugänge und Audit | SEC-004, SEC-005, SEC-006, SEC-008 | TLS und privaten Zugang am zentralen Proxy prüfen, Rechte und IP extern bestätigen, Rotation mit ungültigem Ersatz testen und Prüfsummen unabhängig sichern.
Betrieb | OPS-001, OPS-003, OPS-005, OPS-007, OPS-008, OPS-009, OPS-010 | Zweite Ubuntu-Installation, unabhängige Sicherung, Alarmempfänger und erweiterte Messwerte mit ausgelastetem Labor prüfen. Weitere Aufbewahrungskategorien durchspielen.
Last und Störung | NFR-001, NFR-002, NFR-003, NFR-005, NFR-006, NFR-007, AT-15 | Auf der Referenzumgebung die beiden Langläufe im Prüfbericht ausführen. Separaten Empfänger beobachten und nur eine dafür vorgesehene Test-VM vollständig stoppen. Alarm- und Restore-Zeiten messen.

## Weiterarbeit

Zuerst die im [Register](TRACEABILITY.md) beschriebenen lokalen Handels- und Abgleichlücken schliessen. Für den Einstieg `python -m scripts.qa test-integration tests/test_hardening.py tests/test_safety.py tests/test_more.py` ausführen und fehlende Gegenfälle hinzufügen. Für die externe Betriebsprüfung stehen Backup, Restore, Heartbeat und eine ausdrücklich freizuschaltende Testnet-Leseprobe im [Betriebsbuch](../operations/RUNBOOK.md). Die lokal durchgeführten Ersatzprüfungen bleiben als solche gekennzeichnet. Keine echten Schlüssel im Testprojekt ablegen.

Der Eigentümer muss vor jeder Pilotentscheidung die Anbieterrechte, Konto- und Schlüsselbindung, das Paar, die Strategieversion, alle absoluten Grenzen und Kosten, Qualitätskriterien, Abbruchregeln, Ablauf und Notfallwege festlegen. Ein Formularverweis allein beweist keine bestandene Prüfung. Alle unvollständigen sicherheitsrelevanten Punkte sind vor einer Freigabe zu klären.
