# PAPER separat in Betrieb nehmen

**Im Arbeitsbaum getrennt, Inbetriebnahme noch gesperrt.** Das vorhandene Sandbox-Image kennt die neuen Sperren nicht. Beim ersten Wechsel müssen alle alten gemeinsamen Instanzen vollständig beendet sein. Der Umbau trennt Aufgaben und Web-Routing innerhalb eines Compose-Projekts. Rechte und Infrastruktur bleiben geteilt.

## Implementierter Stand

- [Compose](../../docker-compose.yml) behält die Namen `gateway`, `news` und `scheduler` für TESTNET und LIVE. Die neuen Gegenstücke heissen `gateway-paper`, `news-paper` und `scheduler-paper`. [Explizite Startpunkte](../../app/partitioned.py) prüfen Rolle und Bereich. Alte Images ohne diese Startpunkte können die neuen Dienste nicht starten. Bereits laufende Altprozesse werden dadurch nicht beendet.
- Die [Worker](../../app/workers/runner.py) verwenden pro Datenbank und Aufgabe eine eigene PostgreSQL-Sitzung ausserhalb des Verbindungspools. Die Schlüssel 2–6 im Bereich 740521 sind für Gateway, Gateway-Prüfungen, NEWS, NEWS-Prüfungen und Scheduler reserviert. Die externe Abfrage des zentralen Verbindungsverzeichnisses bleibt auf die Anbieter der jeweiligen Rolle begrenzt.
- Nur `web` veröffentlicht Port 8000. `web-paper` lauscht auf 127.0.0.1:8001 im Netzwerk-Namensraum von `web` und erhält nur die bestehende Web-DB-Schlüsseldatei. Bei Ersatz des Frontcontainers muss der interne Dienst wieder mit dessen Namensraum verbunden werden. Das [Routing](../../app/web/partition.py) prüft Sitzung und zentrale Auswahl. Das Backend prüft zusätzlich Generation, Konto und bei Schreibvorgängen die Version der Oberfläche. Widerrufe bleiben mit alter Oberfläche möglich. Bei Ausfall gibt es keinen lokalen Ersatzschreibweg.
- `PAPER_IMAGE` bezeichnet die vier PAPER-Dienste. Für die Abnahme ist eine unveränderliche Image-Referenz nötig. `PAPER_RELEASE` ist standardmässig leer. Damit sind PAPER-Modelljobs, NEWS, die zugehörigen Verbindungstests, Feed-Planung und neue Cloudfreigaben gesperrt. Die übrigen Scheduler-Aufgaben und Handelsprozesse laufen unabhängig davon. Bei unterschiedlichen Builds sperrt der zentrale Webdienst auch seine eigenen PAPER-Erzeuger wie Demo-Artikel und Verbindungstests.
- Der erwartete Wert ist das Ergebnis von [release_key()](../../app/core/partition.py) im geprüften Zielimage. Die Kennung bindet Python-Build-ID, Templates und statische Dateien. Sie ersetzt keine Image-Prüfung. Keine Kennung aus dem Arbeitsbaum als Betriebsfreigabe übernehmen. Es wurden keine Einstellungen gesetzt.
- Zuerst die getrennten Worker mit geschlossener Annahme prüfen. Beim späteren Start mit passender Kennung prüft der interne Webdienst Triggerklausel, fünf höchstens 30 Sekunden alte Pulse samt Sperren und Backend-PIDs, eine exklusive Übergabesperre (Schlüssel 1), Queue und ungeklärte PAPER-Kosten aller Konten. Danach hält er Schlüssel 0 mit versionsgebundenem Sitzungsnamen. Ohne diese Sitzung akzeptieren die beteiligten Dienste keine neuen PAPER-Jobs. Zugelassene Transaktionen halten die Übergabesperre gemeinsam. Vor dem Modell-POST werden Besitz, Zulassung und Budget erneut geprüft.
- Zum Schliessen muss die bisherige Freigabesitzung vollständig beendet sein. Den internen Webdienst anschliessend mit leerer Kennung betreiben, damit Widerrufe verfügbar bleiben. Ein zweiter Webdienst mit leerer Kennung entzieht keine bestehende Freigabe. Ein Neustart mit offenen Jobs oder ungeklärten Kosten sperrt die Freigabe bis zur Klärung. Die explizit genehmigte Ausnahme für 13 Altversuche ist unten beschrieben.
- [scripts/paper_status.py](../../scripts/paper_status.py) liest im internen Webdienst Triggerzustand, Workerbesitz, Kennung, Zulassung, Auswahl, Synchronisation und Auftrags- und Kostenanzahl in einer schreibgeschützten Transaktion. Exitcode 1 meldet fehlende Bereitschaft. Die Zähler zusätzlich vor und nach dem Drain auswerten. Die tatsächliche Alembic-Revision separat belegen.

Dieses Dokument ist ein Prüf- und Rückfallplan. Alle betrieblichen Schritte unten erfordern eine eigene Freigabe. Es wurde kein Dienst umgestellt. Der Zustand einer realen Installation ist unbekannt.

### Übernahme der 13 genehmigten Altversuche

Nur für die geprüften 13 fehlgeschlagenen OpenAI-Klassifikationsversuche darf der interne Webdienst mit einem separat geprüften `PAPER_CARRYOVER` starten. Ohne diesen Wert bleibt der Start mit offenen Kosten gesperrt. Die Prüfung bindet Konto, Auftrags- und Reservierungskennungen, Zeiten, Version, Inhalt, Status und Versuchszahl. Alle 13 Aufträge müssen dem Zustand FAILED zugeordnet sein, jeder Betrag muss exakt 0,003072 USD betragen. Ein anderer Bestand, zusätzliche offene Kosten oder eine nicht leere Queue verhindern die Freigabe. Die Kennung niemals automatisch aus dem jeweils aktuellen Bestand übernehmen.

Die Reservierungen bleiben unverändert RESERVED. Alle 0,039936 USD bleiben täglich und monatlich voll angerechnet. Es erfolgt weder eine Wiederholung noch eine Umbuchung, und die externe Abrechnung ist weiterhin unbekannt. Der Status zeigt die offenen Beträge weiterhin als ungeklärt.

## Was die Offline-Prüfung belegt

| Gegenstand | Befund in `tpfix011sandbox` |
| --- | --- |
| Vorhandenes App-Image | `sha256:8e38a83a77a45f7a4250f356c200cc804bf5b7c8505d2686e4a0e512bb4dedf0`, Migrationen bis 010, keine Module `paper_budget`, `paper_cloud`, `paper_models` |
| Build-ID des Images | `e672c1bdccfe7834b797034fff14513b07463fad4858531ba31af4be631add60` |
| Arbeitsbaum vor der Trennung | Basis `4e4b1e9a84297805c1912fb017ce01229da1e2ba`, Build-ID `6de14839b50ce33dd246f9b663f96db1c9cb3c818461a2b5acd68afcd17cfd72`, einschliesslich 011 und der drei Module. Kein geprüftes Kandidaten-Image |
| Bereits vorhandene Sandbox-DB `paper` | Revision 011 und aktiver Trigger `docs_role`. Die Textersetzung 011 → 010 → 011 ergibt in einem Mock wieder dieselbe Funktionsdefinition. Keine DDL auf der Funktion, keine Migration oder Wiederherstellung erprobt |
| Altes Image mit simulierten Threads und Verbindungen | Gateway, NEWS und Scheduler starten jeweils für alle drei Modi. Beide Prüfschleifen von Gateway und NEWS durchlaufen ebenfalls alle Modi. Bei gleichem GET auf NEWS mit `X-Mode: PAPER` folgen Datenzugriff und Readiness der zentralen Auswahl. Ein offener Ereignisstream wechselt im Test von PAPER zu LIVE |
| Getrennte PostgreSQL-Sitzungen mit synthetischen Jobs | Zwei parallele Claims nehmen je einen Job unterschiedlicher Vertragsform an, auch bei deaktiviertem Konto. Zwei `WORKING` ergeben null `PENDING`. Ein gesperrter abgelaufener Job wird übersprungen und nach Freigabe mit neuem Token übernommen. Der alte Token kann ihn dann nicht abschliessen |
| Weitere Gegenbeispiele | Ein offener Insert fehlt im leeren Snapshot. Nach Commit erscheinen auch verzögerte Retries und Prüfjobs alter Konten. Der Scheduler erzeugt trotz `enabled=false` einen Feed-Job. Zwei Gateway-Pulse überschreiben einander |

Die Gegenbeispiele verwenden die Basisoperationen ohne die neuen Sperren. Die Gegenprobe im Arbeitsbaum bestätigt getrennte Startlisten, exklusiven Sitzungsbesitz, gesperrte Übergabe bei offenen Transaktionen, Versionsbindung und Ende des Streams. HTTP-Anfragen laufen im Speicher. Die positiven Rollentests der Freigabesitzung ersetzen die erwarteten Benutzernamen durch den lokalen Sandbox-Benutzer. Es gab keine Verbindung zu TESTNET oder LIVE. Diese Namen sind im Test ausschliesslich Zeichenketten für simulierte Ziele.

## Einmalige Trennung und Auswirkungen

Ziel ist ein Compose-Projekt mit einem öffentlichen Web-Einstieg am bestehenden lokalen Port 8000 hinter dem zentralen Proxy. Die Zuordnung ist implementiert. Die Abnahme der tatsächlichen Betriebsimages steht aus.

| Komponente | Erforderlicher Eingriff beim ersten Umbau | Auswirkung auf TESTNET und LIVE |
| --- | --- | --- |
| Gateway | Gemeinsamen Prozess vollständig ablösen. `gateway` bedient nur TESTNET und LIVE mit bisheriger Fachlogik, `gateway-paper` nur PAPER. Das gilt für `model` und `check-gateway` | **Beide** verlieren beim Übergang vorübergehend Modellverarbeitung und OpenAI-/Ollama-Prüfungen. Auch die Annahme dieser Aufträge muss gesperrt sein |
| NEWS | Entsprechend `news` und `news-paper` für `feed`, `article`, `check-news`. Nur der neue PAPER-Schreiber garantiert den vorgesehenen Umgang mit Widerrufen und verspäteten Duplikaten | **Beide** haben eine Unterbrechung bei Feeds, Artikelverarbeitung und Quellenprüfungen. Aktualität und Rückstau vor Wiederaufnahme prüfen |
| Scheduler | Bisherigen gemeinsamen Scheduler für die Ersttrennung anhalten und durch getrennte, eingeschränkte Instanzen ersetzen. PAPER-Feed-Erzeugung bei der Übergabe gesperrt lassen | **Beide** haben vorübergehend verzögerte Feed- und Replay-Planung, Ereignisabläufe, Benachrichtigungen und Tagesabschlüsse. Versäumte Fristen und doppelte Ausführung prüfen |
| Web und Proxy | Gemeinsame Routing- und Zugriffskontrolle einführen, bisherige Direktzugänge schliessen und offene Streams beenden | **Beide** sind von Routingänderung, Wartungsfenster, gesperrten Schreibpfaden, zeitweise gesperrtem Moduswechsel und Neuverbindungen betroffen. Bedienung einschliesslich Notfallzugriff vorab absichern |
| Übrige Dienste | Kein Austausch von Execution, Risk, Watchdog, Market, Portfolio oder Research in diesem Plan. Bestehende Report- und Backtestdaten nur lesend projizieren | Kein geplanter Neustart. Abhängigkeiten von Web, Meldungen, Zeitsteuerung, gemeinsamen Ressourcen und Build-Prüfungen bleiben. Bei nötiger Änderung oder gefährdeter Überwachung abbrechen |
| Datenbank | Nur eine separat geprüfte PAPER-Migration käme infrage. Ein Cluster und gemeinsamer Speicher bleiben | Keine Migration, Einstellungen, Rollen- oder Datenänderungen in TESTNET/LIVE vorgesehen. Ressourcen- und Sperrwirkungen auf gemeinsame Infrastruktur lassen sich so nicht ausschliessen |

Keine Schätzung in Sekunden ist durch die Tests gedeckt. Ohne genehmigtes Wartungsfenster, unabhängigen Notfallzugriff, belegte Betriebsfähigkeit bei veralteten Eingaben und festgelegte Abbruchfrist entfällt der Umbau. Insbesondere bei offenen externen Aufträgen oder unklarem Abgleich keine Umschaltung. Ein erzwungenes Pausieren, ein Pilotwechsel oder eine Änderung an Handels- und Risikosteuerung wäre ein zusätzlicher Eingriff und gehört nicht zu diesem Plan.

### Voraussetzungen für spätere reine PAPER-Wechsel

1. In [runner.py](../../app/workers/runner.py) eine verbindliche Modusliste pro Dienst vor jedem Verbindungsaufbau prüfen. Fehlende, leere, unbekannte und überlappende Zuweisungen sperren den Start. Hauptschleife, `connection_checks`, Puls, Wiederverbindung und Scheduler müssen dieselbe Liste benutzen. `OFFLINE` und `ISOLATED` wählen keinen Modus aus.
2. Pro Datenbank, Rolle und Arbeitsbereich (Aufträge oder Prüfungen) genau einen Besitzer zulassen. Beispielsweise eine exklusive PostgreSQL-Sitzungssperre an die arbeitende Verbindung binden, Generation vor Claim und Versand prüfen, bei Verbindungsverlust sperren. Ein bereits zugelassener HTTP-Aufruf kann die Sitzung überleben. Daher vor Übernahme zusätzlich Prozessende, inaktive Versandsitzungen und geklärte Versuche nachweisen. Alte Runner kennen diese Sperren nicht. Vor dem ersten Wechsel alle alten Instanzen einschliesslich automatischem Wiederanlauf und manuellen Startpfaden ausschliessen. Ein gemischter Parallelbetrieb ist unzulässig.
3. Die vorhandenen Rollen sind je Dienst geteilt. Eine Modusliste ist keine Datenbank-Zugriffsschranke. [read_connection](../../app/integrations/connections.py) nutzt auch für externe Worker die zentrale PAPER-Datenbank. Authentifizierung, `control` und Verbindungseinstellungen liegen ebenfalls dort. Für harte Isolation wäre ein separat geprüfter Zugriffsschutz mit abgegrenztem zentralem Dienst und überprüfbaren Datenbank- und Netzgrenzen nötig. Mit unveränderten gemeinsamen Rechten ist diese Isolation nicht belegt. Keine zusätzlichen Rechte einführen. Wenn selbst zentrale Lesezugriffe oder gemeinsame Ausfallrisiken ausgeschlossen sein müssen, hier stoppen.

## Ablauf nach separater Freigabe und Umsetzung der Voraussetzungen

### 1. Versionen und Rückfallziel festlegen

- Für jede Rolle und jeden Modus Image-ID bzw. Digest, Startbefehl, Modusliste, Build-ID, Migrationsstand, Job- und Ergebnisformat, Frontend-Hashes und Rückfallartefakt festhalten. Sowohl Vorwärts- als auch Rückfallversion in einem synthetischen Test mit genau diesen Images prüfen. Der gemeinsame Tag `:local` ist veränderlich. Kein Nachladen, Nachbauen oder Einblenden einzelner Quelldateien während des Wechsels.
- [build_identity()](../../app/modules/operations/release.py) erfasst Python-Dateien unter `app`, Migrationen und `requirements.txt`. Templates, JS und CSS brauchen eine eigene Bindung. Schon eine neue Migrationsdatei kann Pilotprüfungen und die Zuordnung von Experimenten zu einem Build beeinflussen. Externe Pilotfreigaben weder übernehmen noch neu ausstellen. Bei Versionsabweichung den Wechsel abbrechen. Externe Prozesse einschliesslich des Webpfads müssen die bisher geprüfte Identität behalten oder separat neu abgenommen werden.
- Legacy-NEWS-Jobs haben `news/revision`, neue PAPER-Analysen `id/version/task/refs` mit versionsgebundenen Eingaben. Profiltests sind gesondert zu berücksichtigen, auch alte Tests ohne Version. Ergebnisse mit `contract=paper-v1`, Freigaben mit `paper-cloud-v1`, Kosten und Modellzustände müssen für alle betroffenen Leser und den Rückfall bewertet sein. Keine automatische Umschreibung oder erneute Ausführung alter Aufträge.
- Bereits vor der ersten Trennung eine sichere Rückfallversion mit geschlossener PAPER-Annahme und gesperrtem Modellversand bereitstellen. Das vorhandene Sandbox-Image ist dafür nicht qualifiziert.

### 2. Webzugriff trennen

Ein zentraler Modusdienst bleibt für Anmeldung, Sitzung, MFA, Moduswechsel, Pilotverwaltung und gemeinsame Einstellungen zuständig. Ein neues internes PAPER-Webmodul darf nur ausdrücklich freigegebene Ansichten und APIs bedienen. Der Proxy darf keine Auswahl aufgrund von Header, Cookie, Query-Parameter oder Pfad allein treffen.

- Serverseitig die authentifizierte Sitzung und den aktuellen `control`-Datensatz prüfen. Vor Datenzugriff und Schreiben Modus, Generation, Konto, Berechtigung und freigegebene Release-Generation erneut unter konsistenter Sperre prüfen. Die Schreibprüfungen aus [api.write](../../app/web/routers/api.py) einschliesslich Idempotenz, Herkunftsprüfung der App und erforderlicher MFA beibehalten. Bei Wechsel, unbekannter Zuordnung oder Ausfall ablehnen, keine Weiterleitung an einen Ersatz-Worker.
- Nur bei bestätigtem PAPER die Modellansicht unter `/settings?tab=models`, die Analyseansichten für NEWS, Forschung, Backtests und Performance sowie die zugehörigen Modell-, Quellen-, Freigabe-, Analyse-, Job- und Ergebnisoperationen konsistent zur selben Version führen. Alte alternative Schreibwege sperren. Kontrollierte Widerrufe müssen erreichbar bleiben. Wenn das nicht geht, bleibt der Versand gesperrt.
- Kein pauschales Routing von `/settings`. [pages.py](../../app/web/routers/pages.py) liest im Modus-Tab auch TESTNET und LIVE. Verbindungsverwaltung und `settings/connections/test` sind gemeinsam. Prüfaufträge müssen nach Servermodus und Anbieter beschränkt werden. Externe Konten, Pilot-, Trading-, Risiko- und Modusaktionen im PAPER-Modul ablehnen. Ein globaler Wechsel über [switch](../../app/modules/operations/release.py) kann das bisherige Konto pausieren und deaktivieren. Er ist kein Rollout-Schalter. Bei aktivem externen Modus keine erzwungene Umschaltung.
- `/api/v1/stream` bei Versions-, Konto- oder Moduswechsel beenden und erst nach neuer Prüfung verbinden. Alte Tabs und gecachte Formulare abweisen, versionierte statische Dateien verwenden und geschützte Antworten nicht zwischen Modi zwischenspeichern. Direkter Zugriff auf die internen Backends muss ausgeschlossen sein.

### 3. Annahme schliessen und Queue leeren

Für die Ersttrennung gilt die Sperre für die betroffenen Wege in **allen drei Modi**. Bei späteren Updates darf sie erst nach belegter Trennung auf PAPER beschränkt werden.

1. Neue Claims und neue ausgehende Aufrufe sperren. Produzenten anhalten oder ihre Annahme transaktional sperren. Dazu gehören sämtliche Analyse- und Testendpunkte, Quellen- und Profiländerungen, Freigaben, Demo-Artikel, Verbindungstests, Scheduler-Feeds, Retries sowie manuelle Einlieferung. Kontowechsel und Reset ausschliessen. Widerrufe separat zulassen. Keine Altaufträge durch Modellaufrufe abarbeiten.
2. Bereits begonnene Transaktionen und Versuche anhand der Job-ID, Versuchszahl, Sitzung und Kostenreferenz klären. Die erste Transaktion bestätigt den Claim mit 60 Sekunden Lease. Die zweite hält die Jobzeile während der Verarbeitung gesperrt. Zusätzlich existieren unabhängige Reservierungs- und Versandtransaktionen. Die Fehlerroutine kann nach `30 × attempts` Sekunden erneut einplanen, beim vierten Fehler folgt `FAILED`. Weder ein Schlafintervall noch ein Prozesssignal beweist Abschluss.
3. Den folgenden Bestand pro betroffener Datenbank über **alle** Konten in frischen Transaktionen erfassen. Das ist die in [test_paper_rollout.py](../../tests/test_paper_rollout.py) geprüfte Abfrage. Sie liest keine Auftragsinhalte.

```sql
SELECT aid, task, status,
       count(*) AS total,
       count(*) FILTER (WHERE lease <= clock_timestamp()) AS due,
       count(*) FILTER (WHERE lease IS NULL) AS invalid
FROM jobs
WHERE task IN ('model','check-gateway','feed','article','check-news')
  AND (status IS NULL OR status NOT IN ('DONE','FAILED','CANCELED'))
GROUP BY aid, task, status
ORDER BY aid, task, status
```

4. Jeder Treffer blockiert die Übergabe. Bei neuen oder unbekannten Aufgaben die Zuordnung zuerst klären. Falls Research mitgewechselt werden müsste, den Umfang um `replay` erweitern und neu freigeben. Jeder verbleibende Auftrag braucht eine ausdrücklich erlaubte, protokollierte Behandlung. Die vorhandene Abbruchfunktion deckt nur `model`, `feed` und `replay` im betreffenden Konto ab. Für nicht sicher abschliessbare Fälle fehlt ein allgemeiner Quarantäneweg. Dann gesperrt bleiben. Keine Löschungen, erzwungenen Statuswechsel, Token-Manipulationen oder Wiederholungen.
5. Auch bei terminalen Jobs PAPER-Kosten separat über alle Konten prüfen. Unklare Timeouts und offene `RESERVED` bleiben vollständig gebunden, auch über UTC-Monatswechsel hinweg. Sie dürfen durch einen Rückfall oder eine Wiederholung nicht verschwinden. Bei ungeklärtem Versand ausserhalb der ausdrücklich genehmigten Altversuche keine Freigabe. Die [15-USD-Grenze](../implementation/PAPER_MODELS.md) ist eine lokale Zulassungsprüfung für PAPER-Modellaufrufe. Sie garantiert keine Anbieterrechnung und erfasst weder andere Modi noch externe Preisänderungen.
6. Alte Besitzer einschliesslich Prüfschleifen und ausstehender Transaktionen vollständig ausschliessen. Bestand bei weiterhin geschlossener Annahme nochmals prüfen. Erforderlich sind zwei leere Bestände beidseits der Übergabe, keine ausstehenden Schreiber, keine laufenden Versuche und belegte exklusive Zuständigkeit. Gegen Altversionen und Aufträge ausserhalb der kooperierenden Prozesse wirkt die Sperre nicht.

### 4. Migration getrennt entscheiden

**Kein allgemeiner Compose-Start.** [docker-compose.yml](../../docker-compose.yml) verknüpft App-Dienste mit Migration, Datenbank und Secret-Initialisierung. Ohne Override durchläuft [bootstrap.py](../../scripts/bootstrap.py) alle Modi. [docker-compose.override.yml](../../docker-compose.override.yml) und [compose-paper-guard.yml](../../compose-paper-guard.yml) begrenzen zwar die Modusliste, der Bootstrap prüft dennoch Clusterrollen, kann Rollen und Datenbanken anlegen und führt `REVOKE` und `GRANT CONNECT` aus. Der Mount von 011 im Migrationscontainer aktualisiert keine Anwendung.

- [011](../../alembic/versions/011_model_health.py) erweitert die erlaubten Dokumentarten des Gateway-Triggers um `model-health`. Das ändert die effektive Schreibbefugnis, auch ohne SQL-`GRANT`. Bei unveränderlichen Rechten ist ein Ziel auf 010 blockiert. 011 darf nicht stillschweigend vorausgesetzt werden.
- Falls 011 bereits genehmigt und vorhanden ist, Datenbankname, Revision, Funktionsdefinition und aktiven Trigger verifizieren und die Migration überspringen. Bei abweichendem Stand abbrechen. 011 selbst prüft den Modus nicht.
- Nur nach gesonderter Genehmigung für ein Ziel auf 010 wäre ein eigener, auf genau 010 → 011 begrenzter Alembic-Weg ohne Bootstrap denkbar. Vorher konsistente Sicherung und Wiederherstellbarkeit prüfen. [env.py](../../alembic/env.py) nimmt `TARGET_DB` als Eingabe. Zusätzlich müsste **auf derselben Verbindung** vor DDL die erwartete Instanz, `current_database()='paper'`, das Schema, der exakte Vorgänger und die einmalige alte Triggerklausel bestätigt werden. Migration exklusiv, transaktional und mit begrenzter Sperrwartezeit ausführen. Bei Abweichung zurückrollen. Anschliessend Revision und exakt erwarteten Funktionsunterschied prüfen. Kein `head`, kein Stamp, keine Rollenverwaltung. Ein derart abgesicherter Migrationsweg wurde hier nicht ausgeführt.

### 5. Übergabe und Betriebsprüfungen

Nach abgeschlossener Ersttrennung zuerst die weiterhin gesperrten Konsumenten der Zielgeneration prüfen, danach das interne Webmodul. Erst nach bestandenen Prüfungen die zugehörigen Routen umlegen und zuletzt die Erzeuger einzeln wieder zulassen. Im ersten Wartungsfenster die externen Nachfolger separat abnehmen und deren Unterbrechung erst nach geprüfter Zuständigkeit und Aufarbeitung beenden. Bei späteren PAPER-Wechseln bleiben diese Nachfolger und die zentrale Webschicht unverändert.

| Prüfung | Bedingung für die Freigabe |
| --- | --- |
| Topologie | Erwartete Prozesse, Digests, exakte Moduslisten, Datenbankziele und Netzwerkgrenzen. Pro Arbeitsbereich genau ein Besitzer. Zweitstart, Verbindungsverlust und automatischer Neustart dürfen keinen konkurrierenden Versand ermöglichen |
| Web | `/api/v1/health/live` meldet nur Prozessleben. `/api/v1/health/ready` prüft das aktuell ausgewählte Konto auf aktiviert, READY und Abgleich jünger als 120 Sekunden. Zusätzlich internen PAPER-Status mit Konto, Generation, Build und Revision verlangen. Fremde Modi, veraltete Tabs, falsche Header und Direktzugriffe müssen scheitern |
| Worker | Instanzbezogene Fortschritts- und Besitznachweise über mindestens zwei Pulsintervalle (regulär je 10 Sekunden), separat auch für die Prüfschleifen. Keine unerklärten Leases, Fehleranstiege oder Rückstände. `pulses.worker` allein maskiert konkurrierende Prozesse |
| Fachliche Abnahme vorab offline | Exakte Zielartefakte mit synthetischen Eingaben und simuliertem Versand prüfen. Ungültige Projektion, Widerruf beider NEWS-Quellen, Budgetgrenze, UTC-Wechsel und Timeout müssen sicher behandelt werden. Kein Ergebnis darf Order-, Risiko- oder Pilotaktionen erzeugen. Im Betrieb keine Modell- oder Verbindungstests als Health-Check, keine automatische Profilaktivierung oder Freigabe |
| Externe Modi | Vorher-/Nachher-Nachweis für unveränderte Datenbankrevisionen, Pilot- und Build-Zuordnung sowie Verfügbarkeit von Überwachung und Notfallbedienung. Abweichungen oder fehlender Nachweis sperren den Wechsel |

### 6. Rückfall und Abbruch

1. Bei fehlendem Nachweis, doppeltem Besitzer, falschem Ziel, ungeklärtem Versand oder überschrittener Wartungsfrist zuerst Annahme und Versand sperren. Keine automatische Wiederholung. Routing in einen sicheren Wartungszustand setzen, Streams trennen und den Drain aus Abschnitt 3 wiederholen.
2. Vor der ersten Übergabe nur zum belegten Ausgangszustand zurückkehren, wenn keine unverträglichen Änderungen oder Jobs entstanden sind. Nach der Trennung ausschliesslich die betroffenen PAPER-Komponenten auf die geprüfte, ebenfalls getrennte Rückfallversion zurücknehmen. Keinen alten gemeinsamen Gateway oder NEWS-Worker neben den Nachfolgern starten. Eine Rückkehr zur gemeinsamen Topologie würde **TESTNET und LIVE erneut unterbrechen** und braucht ein neues Wartungsfenster.
3. Daten, Widerrufe, Eingabeversionen, Jobhistorie, Idempotenzschlüssel und Kosten erhalten. 011 bei geprüfter Kompatibilität belassen. Ein Downgrade entfernt die Möglichkeit, `model-health` zu schreiben, und kann die Fehlerbehandlung unterbrechen. Nur nach eigenem Test und Freigabe erwägen. Kein Zurückspielen des gemeinsamen Volumes oder eines älteren PAPER-Gesamtstands, der zentrale Sitzungs-, Modus- und Verbindungsdaten überschreiben würde.
4. Rückfallartefakte und Routing gemeinsam verifizieren, Abschnitt 5 wiederholen. Ohne kompatible Rückfallversion bleibt PAPER gesperrt. Bereits übermittelte Daten und mögliche Kosten sind nicht rückholbar. Der reversible Teil beschränkt sich auf die getestete Dienst- und Routingzuordnung.

## Prüfung wiederholen

Nur mit bestehender virtueller Umgebung, obigem lokalen Image und der bereits laufenden internen Sandbox-DB auf 011. Im Projektstamm in einer eigenen PowerShell-Sitzung ausführen.

```powershell
$env:COMPOSE_PROJECT_NAME = 'tpfix011sandbox'
$env:OFFLINE = 'true'
$env:ISOLATED = '1'
$env:PAPER_SANDBOX_TESTS = '1'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
.venv\Scripts\python -B -m pytest -qs tests/test_paper_rollout.py tests/test_paper_partition.py
```

Die [Probe](../../tests/paper_rollout_probe.py) läuft im Arbeitsbaum und per Standardeingabe im gepinnten Image ohne Netzwerk, Mounts, Pull oder normalen Diensteinstieg. Threads, Datenbankziele und Webantworten werden simuliert. Die SQL-Tests nutzen die [Sandbox-Fixture](../../tests/test_paper_sandbox.py), lokale PostgreSQL-Sockets und eigene temporäre bzw. eigens angelegte Testtabellen. Der Trigger wird nur als Metadatum gelesen. Keine allgemeine `db`-Fixture verwenden.

**Offen bleiben** Kandidaten- und Rückfallimage, Ausschluss der Altinstanzen, Prüfung des tatsächlichen Netzwerkpfads und der DB-Rollen, echte Migration und Wiederherstellung sowie ein vollständiger Ausfall- und Wiederanlauftest. Der Zugriffsschutz ist kooperativ. Bestehende Rollen, Verbindungsdaten, Web-Netzwerk und Datenbankcluster sind weiterhin gemeinsam.
