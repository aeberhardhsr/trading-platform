# Umsetzungsstand

Die Installation startet im Testnet. Der Wechsel ins Livenet und der Handelsstart sind getrennte Eigentümeraktionen. Die [Prüfmatrix](TRACEABILITY.md) und der [Prüfbericht](ACCEPTANCE_REPORT.md) dokumentieren die lokalen Nachweise und die Grenzen der Tests.

## Offene Abnahmen

Bereich | IDs | Nächster prüfbarer Schritt
---|---|---
Handel und Sicherheit | STOP-004, STOP-006, EXE-001, EXE-008 | Übergreifenden Brokervertrag und Schutzdeckung nach jedem Teilfill mit der Gegenstelle abgleichen. Test für IP-weite Reserve ergänzen.
Abgleich und Abschlüsse | REC-001, FIN-003, FIN-007 | Fremdtrade auf Folgeseite und verspäteten Fill über UTC-Tagesgrenze nachstellen. Gegenbuchung mit Beleg und neue Berichtsversion je Strategie prüfen.
Quellen und Strategie | SIM-001, SIM-008 | Paritätsprüfung gegen das vollständige Testnet-Journal und verbindlichen Vorwärtstest ergänzen.
Börsenanbindung | REL-003 | Ausschliesslich mit ausdrücklich freigegebenem Testnet-Konto die Leseprobe im Betriebsbuch und anschliessend symbolbezogene Order- und Stornotests vorsehen.
Bedienung und API | UI-002, UI-006, API-001 | Feldbezogene Validierung, Tastatur- und Restbestandsprüfung für jeden Dialog sowie Vertragskompatibilität erweitern.
Zugänge und Audit | SEC-004, SEC-005, SEC-006, SEC-008 | TLS und privaten Zugang am zentralen Proxy prüfen, Rechte und IP extern bestätigen, Rotation mit ungültigem Ersatz testen und Prüfsummen unabhängig sichern.
Betrieb | OPS-001, OPS-003, OPS-005, OPS-007, OPS-008, OPS-009, OPS-010 | Zweite Ubuntu-Installation, unabhängige Sicherung, Alarmempfänger und erweiterte Messwerte mit ausgelastetem Labor prüfen. Weitere Aufbewahrungskategorien durchspielen.
Last und Störung | NFR-001, NFR-002, NFR-003, NFR-005, NFR-006, NFR-007, AT-15 | Auf der Referenzumgebung die beiden Langläufe im Prüfbericht ausführen. Separaten Empfänger beobachten und nur eine dafür vorgesehene Test-VM vollständig stoppen. Alarm- und Restore-Zeiten messen.

## Weiterarbeit

Zuerst die im [Register](TRACEABILITY.md) beschriebenen lokalen Handels- und Abgleichlücken schliessen. Für den Einstieg `python -m scripts.qa test-integration tests/test_hardening.py tests/test_safety.py tests/test_more.py` ausführen und fehlende Gegenfälle hinzufügen. Für die externe Betriebsprüfung stehen Backup, Restore, Heartbeat und eine ausdrücklich freizuschaltende Testnet-Leseprobe im [Betriebsbuch](../operations/RUNBOOK.md). Die lokal durchgeführten Ersatzprüfungen bleiben als solche gekennzeichnet. Keine echten Schlüssel im Testprojekt ablegen.
