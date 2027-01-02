# Betriebsbuch · Alpina

> Die geänderte Ausgangsmigration setzt ein leeres Volume voraus. Den Neuaufbau mit dem bisherigen Compose-Projektnamen gemäss [README](../../README.md) durchführen.

## Vor dem Start

Auf einem privaten Rechner mit Docker und Compose `docker compose up --build -d --wait` ausführen. Der Initialisierungsdienst legt fehlende Rollenkennwörter und den MFA-Schlüssel in `.secrets/<Projektname>/` an. Die Migration startet nach der Datenbank und vor Webapp und Workern. `docker compose ps -a` zeigt beide Einmaldienste mit Status 0. Die Datenbank und die Worker haben keine veröffentlichten Ports.

Die Einstellungen aus `.env.example` sind optional und werden aus der Datei `.env` im Projektverzeichnis gelesen. `COMPOSE_PROJECT_NAME` bestimmt die Zuordnung von Volume, Image und Schlüsseln. Bei bestehenden Installationen zuerst mit `docker compose ls` den verwendeten Projektnamen prüfen. Falls die `.env` einen anderen Namen nennt, den bisherigen Namen explizit angeben, zum Beispiel `docker compose -p tpdesk27 up --build -d --wait`. Eine Namensänderung allein übernimmt weder Datenbankvolume noch Schlüssel und kann zu einem Portkonflikt führen. Vor dem Umzug Volume und Schlüssel zusammen sichern. Unter Linux `RUN_AS` bei Bedarf auf die numerische UID des zuständigen unprivilegierten Kontos setzen. `PUBLIC_FEEDS=0` schaltet den öffentlichen Kursstream ab. `OFFLINE=true` trennt die ausgehenden Worker-Netze. Die Betriebsart wird in der Webapp gespeichert.

### DNS der externen Dienste

`market`, `execution`, `news`, `gateway` und `watchdog` verwenden für externe Namen standardmässig Cloudflare (`1.1.1.1`) und Google (`8.8.8.8`). Docker löst interne Dienstnamen wie `db` weiter selbst auf. Im Gateway verweist `host.docker.internal` direkt auf den Docker-Host. Für private Ollama-Hostnamen oder Netze mit eigenen DNS-Vorgaben in `.env` unter `WORKER_DNS_PRIMARY` und `WORKER_DNS_SECONDARY` zwei geeignete DNS-Server eintragen. Beide müssen die benötigten Namen auflösen können.

Bei `ConnectError` die Auflösung im betroffenen Container prüfen. Für das Testnet genügt `docker compose exec -T execution python -c "import socket; print(socket.gethostbyname('testnet.binance.vision'))"`. Den Test auch mit `market` wiederholen. Keine festen Börsen-IP-Adressen hinterlegen.

Nach einer DNS-Änderung im Wartungsfenster bei gesperrten Einstiegen `docker compose config --quiet` und `docker compose up -d --no-deps --no-build --wait market execution news gateway watchdog` ausführen. Die Container werden neu erstellt. Anschliessend aktuelle Kurse, Kontenabgleich und Schutzaufträge prüfen. Eine bestehende Handelssperre bleibt bis zum kontrollierten Wiederanlauf erhalten.

## Zugang und vorgeschalteter Proxy

1. Bei der ersten Einrichtung die Standardbindung `APP_HOST=127.0.0.1` verwenden. Direkt [lokal](http://127.0.0.1:8000/) öffnen, auf einem entfernten Rechner bei Bedarf über eine lokale SSH-Portweiterleitung. Bis zur Einrichtung nur vertrauenswürdigen lokalen Benutzern Zugang geben. Die App sperrt das Setup bei nicht lokaler Bindung, fremdem Host oder Weiterleitungsheadern.
2. Benutzername und eigenes Passwort mit mindestens 14 Zeichen eingeben. **QR-Code anzeigen** anklicken und mit der TOTP-App scannen. Das Bild wird im Webdienst erzeugt. Der verschlüsselte Nachweis ist fünf Minuten an den Namen gebunden. Bei einer Namensänderung neu scannen. Den aktuellen sechsstelligen Code bestätigen.
3. Den einmalig angezeigten Wiederherstellungscode getrennt offline aufbewahren. Das Setup ist danach geschlossen. Weitere Benutzer unter **Einstellungen → Benutzer & Sicherheit** anlegen. Bei einer MFA-Aufforderung einen neuen 30-Sekunden-Code verwenden.
4. Bei Verlust eines Faktors den Wiederherstellungscode über den lokalen Endpunkt POST /api/v1/auth/recover mit X-Requested-With desk und JSON-Feldern name, recovery und neuem password verwenden. Das Ergebnis enthält den neuen TOTP-Schlüssel. Den Schlüssel ausschliesslich auf dem eigenen Rechner anzeigen. Alle bisherigen Sitzungen werden ungültig. Ein verbrauchter Code funktioniert kein zweites Mal. Bei Verlust beider Nachweise den Zugang sperren, verschlüsseltes Backup und die getrennt gesicherte MFA-Schlüsseldatei heranziehen. Keine Datenbankänderung zur Umgehung des Logins.

Nach der Einrichtung den zentralen Proxy auf `http://127.0.0.1:8000` richten, wenn er auf demselben Host läuft. In `.env` beispielsweise `PUBLIC_ORIGIN=https://handel.example.org` setzen und `docker compose up -d` ausführen. Der Proxy übernimmt TLS und privaten Zugang, übergibt den ursprünglichen HTTP-Host und setzt Weiterleitungsheader selbst. Für einen separaten Proxy die Webapp erst nach dem Erstzugang an eine private Interface-Adresse binden, den Zugriff per Firewall auf den Proxy begrenzen und den Übertragungsweg schützen. Für den Eventstream `/api/v1/stream` Pufferung deaktivieren und lange Verbindungen erlauben.

Nach der Umschaltung HTTPS-Zertifikat, Anmeldung mit Secure-Cookie, Statusänderungen per Stream und Zugriffsgrenze prüfen. `/api/v1/health/live` prüft den Webdienst. `/api/v1/health/ready` liefert bei einer Handelssperre oder veraltetem Abgleich HTTP 503. Im Proxy für die Erreichbarkeit des Cockpits den ersten Endpunkt verwenden, damit die Bedienung bei einer Sperre möglich bleibt.

### Gerätewechsel

Für einen geplanten Wechsel unter **Einstellungen → Benutzer & Sicherheit** (für andere Rollen **Sicherheit**) im Drei-Punkte-Menü der eigenen Zeile **MFA erneuern** wählen. Passwort und einen noch nicht verwendeten Code des alten Geräts eingeben. Den neuen QR-Code scannen und innerhalb von fünf Minuten einen Code vom neuen Gerät bestätigen. Abbruch oder eine ungültige Eingabe lassen den bisherigen Faktor bestehen. Beim erfolgreichen Wechsel werden die anderen Sitzungen beendet und der bisherige Wiederherstellungscode ersetzt. Den neuen Code vor dem Schliessen des Dialogs sichern. Bei fehlendem Altgerät gilt die Wiederherstellung aus Schritt 4.

### Bestätigung geschützter Aktionen

Eine Sitzung läuft höchstens acht Stunden. Wenn der letzte Nachweis älter als fünf Minuten ist, zeigt die Webapp vor einer geschützten Aktion einen eigenen Dialog an. Der aktuelle Code bestätigt genau den unterbrochenen Auftrag. Nach Abbruch bleiben die Eingaben im ursprünglichen Dialog erhalten. Ein neuer QR-Code ist dafür nicht erforderlich.

## Betriebsarten und Notfall

* Unter **Einstellungen → Betriebsmodus** wechselt der Eigentümer mit frischer MFA global zwischen Testnet und Livenet. Der Wechsel pausiert Einstiege und entwertet unversendete Kaufaufträge. Bereits gesendete Aufträge können weiterhin ausgeführt werden. Schutz und Abgleich laufen weiter. Alte Schreibzugriffe ergeben HTTP 409.
* **Not-Aus** sperrt Einstiege. Anschliessend in Aufträge jeden Eintrag prüfen. Über **Offene Einstiege stornieren** gezielt Kauforders stornieren. CANCEL_PENDING ist keine Bestätigung. UNKNOWN hält die Reservierung. Keine identische Ersatzorder anlegen. Schutzverkäufe nicht pauschal stornieren.
* **Bestand abbauen** ist ein eigener Eigentümerentscheid. Je Position maximale Verkaufsmenge und Mindestpreis eingeben. Leere Zeilen bleiben unverändert. **Auswirkungen prüfen** zeigt Menge, Rest und Gebühren am Limit. OFFEN bedeutet, dass kein Auftrag dafür erzeugt werden kann. Das Konto zur Bestätigung eingeben. Die Vorschau gilt zwei Minuten und nur einmal. Die Bestätigung stellt die prüfbaren Verkäufe in die Risikowarteschlange. Unter Aufträge die tatsächlichen Fills und Restmengen prüfen. Durch Schutzorders gebundene Mengen sind nicht gleichzeitig verkäuflich.
* Bei Börsenausfall, Streamlücke oder Differenz neue Einstiege sperren. Börsenkonto über den unabhängigen offiziellen Zugang öffnen. Offene Orders, Schutzdeckung, Trades, Gebühren und externe Bewegungen mit Client-ID und UTC-Zeit vergleichen. Kontenabgleich auslösen. Erst nach vollständiger Klärung, frischer Synchronisation und MFA die Behebung unter Wiederanlauf dokumentieren. Eine Alarmquittierung hat keine Freigabewirkung.
* **Zahlungsstrom belegen** unter Abgleich ist ausschliesslich für eine einzelne ungeklärte externe USDT-Bewegung vorgesehen. Nach Prüfung der Belege den Differenzbetrag mit Vorzeichen, Kontokürzel, eindeutige Belegnummer und Ursache angeben. Der Ausführungsdienst prüft den aktuellen Saldo, offene Aufträge und den Beleg erneut, bucht gegen das externe Gegenkonto und wiederholt den Abgleich. Die Sperre bleibt bestehen. Bei anderen Assets oder unbekannten Trades keine pauschale Korrektur vornehmen.
* Bei Verdacht auf kompromittierte Schlüssel den Handel sofort stoppen, Schlüssel direkt bei der Börse sperren, IP-Beschränkung und Berechtigungen prüfen, Zugriffshistorie sichern und vollständig abgleichen. Alten Schlüssel beim Anbieter sperren und Ersatz dort erzeugen. Unter **Einstellungen → Verbindungen** den Zugang erst nach Deaktivierung, Abgleich und Klärung aller offenen Aufträge und Positionen ändern. Die neue Verbindung testen. Ohne bestätigte Prüfung und Abgleich nicht aktivieren.

## Konfiguration

### Verbindungen

Unter **Einstellungen → Verbindungen** kann der Eigentümer Zugänge einrichten, ersetzen oder entfernen. Für Änderungen und Tests darf die letzte MFA-Prüfung höchstens fünf Minuten zurückliegen. Bei Bedarf erscheint der Bestätigungsdialog automatisch. Beim Ändern alle Werte neu eingeben. Die Oberfläche zeigt den Speicherstatus, keine bereits hinterlegten Geheimnisse. Ein gespeicherter Zugang ist noch kein erfolgreicher Verbindungstest.

| Dienst | Eingaben und Verwendung |
|---|---|
| Binance Testnet und Binance Livenet | Eigene Schlüssel je Umgebung. Änderungen sind nur bei inaktivem, pausiertem oder gesperrtem Ziel ohne offene Aufträge oder gebuchte Asset-Bestände möglich. Nach einer Änderung sind ein neuer Abgleich und Wiederanlauf erforderlich. |
| Ollama | Hostname oder private IP-Adresse, Protokoll, Port und API-Pfad. Für einen authentifizierten HTTPS-Proxy kann ein Bearer-Token hinterlegt werden. [Beispiele für Ollama](#ollama-einrichten) |
| OpenAI | API-Schlüssel. In **Einstellungen → Modelle** das Profil mit Aufgabe, Modell, Cloud-Freigabe und Kostenlimits anlegen, testen und erst nach erfolgreichem Test aktivieren. |
| Telegram | Bot-Token und Chat-ID für den Alarmdienst. |
| Nachrichtenquellen | Freigegebene öffentliche DNS-Namen, ein Host pro Zeile. |
| Feed-Zugang | Eindeutige Kennung, Host und Bearer-Token. Die Kennung im Quellenformular verwenden. Der Dienst übermittelt den Token nur an den hinterlegten Host. |

**Verbindung testen** prüft den gespeicherten Stand. Das Ergebnis steht direkt beim jeweiligen Zugang. Bei Telegram sendet der Bot eine Testnachricht an die gespeicherte Chat-ID. Dafür benötigt er Senderechte. Bei Binance liest der Dienst das Spot-Konto, bei OpenAI und Ollama die Modellliste. Der Test löst weder eine Order noch eine Modellanfrage zur Textgenerierung aus. Er gibt keine Handelsrechte frei und ersetzt keinen fachlichen Profiltest.

Für Nachrichtenquellen prüft der Dienst die HTTPS-Erreichbarkeit der freigegebenen Hosts. Ein Feed benötigt zusätzlich eine kostenfreie, nicht archivierte Quelle im aktuellen Konto mit passender Kennung und passendem Zielhost. Der Dienst ruft die hinterlegte URL mit dem gespeicherten Token ab. Zwischen zwei Tests desselben Zugangs mindestens zehn Sekunden warten. In der isolierten Testsuite bleiben externe Abrufe gesperrt.

Die Verbindungen gelten installationsweit. Modellprofile bleiben dem ausgewählten Konto zugeordnet. Bei der Übernahme bestehender Installationen lesen die Worker bisherige Dienstdateien nur so lange, bis für den jeweiligen Zugang ein Webeintrag vorliegt. Nach dem Entfernen eines Webeintrags greift der Dienst nicht wieder auf alte Zugangsdaten zurück. Veraltete Schlüssel beim Anbieter widerrufen.

### Ollama einrichten

**Einstellungen → Verbindungen → Ollama → Einrichten** öffnen. Der Host wird aus Sicht des Gateway-Containers angegeben. Der Dialog zeigt die vollständige Testadresse vor dem Speichern an.

| Standort | Host | Protokoll | Port | API-Pfad |
|---|---|---|---|---|
| Auf dem Docker-Host mit Docker Desktop | `host.docker.internal` | HTTP | 11434 | `/api` |
| Im gemeinsamen Docker-Netz | `ollama` | HTTP | 11434 | `/api` |
| Auf einem anderen Rechner im LAN, Beispiel | `192.168.1.50` | HTTP | 11434 | `/api` |
| Hinter einem internen Proxy, Beispiel | `modelle.lan` | HTTPS | 443 | `/ollama/api` |

Nur den Host eintragen, ohne Protokoll, Port oder Pfad. `localhost` bezeichnet im Container den Gateway-Dienst selbst. Der Ollama-Server muss vom Gateway erreichbar sein. Für eigene DNS-Namen müssen alle aufgelösten Adressen im privaten Netz liegen. Die App folgt keinen Weiterleitungen. Die TLS-Prüfung bleibt bei HTTPS aktiv.

Für die direkte Verbindung bleibt der Schlüssel leer. Bei einem geschützten HTTPS-Proxy nur den Token ohne das Präfix `Bearer` eingeben. Beim Bearbeiten behält ein leeres Feld den gespeicherten Schlüssel für dasselbe Ziel. Ändert sich das Ziel, den Schlüssel erneut eingeben oder **Gespeicherten Schlüssel entfernen** markieren.

Nach dem Speichern **Verbindung testen** wählen. Die App ergänzt für die Modellliste `/tags` und für Profiltests und Modellabfragen `/chat`. Das Modell und sein Zeitlimit werden weiterhin in **Einstellungen → Modelle** ausgewählt. Bestehende Einträge mit nur einem Host verwenden weiter HTTP, Port 11434 und den Pfad `/api`.

### Sicherung der Schlüssel

Der Initialisierungsdienst erzeugt die internen Schlüssel im Projektverzeichnis unter `.secrets/<Projektname>/`. Den MFA-Schlüssel `web/fernet` und die vier Dienstschlüssel `web/connections-<Dienst>` jeweils separat vom Datenbankarchiv sichern. Die Kopien in den jeweiligen Dienstverzeichnissen tragen den Namen `connections`. Bei einer Rücksicherung müssen die Kopien übereinstimmen. Die Datenbank enthält die verschlüsselten Verbindungswerte in der Datenbank testnet. Ohne die passenden Schlüssel die Zugänge in der Webapp neu einrichten.

### Handelsstart

Jede Umgebung separat einrichten. Mit dem Speichern eines Binance-Zugangs beginnt der Ausführungsdienst die Prüfung von Kontokennung, Spot-Rechten und bei Livenet zusätzlich der Schlüsselrechte und IP-Beschränkung. Der erste erfolgreiche Zugriff übernimmt freies USDT als Anfangssaldo. Im Testnet werden vorbestehende andere Testguthaben separat abgeglichen. Im Livenet führen nicht zugeordnete Bestände zu einer Kontodifferenz.

Unter **Risikogruppen** zuerst den Kursstream und die Kontolimiten einrichten. Ein positiver Wert für Handelskapital, Assetlimit, Clusterlimit, Verlustgrenze und maximalen Rückgang ist erforderlich. Neue Einstiege müssen unter **Einstellungen → Notfall → Wiederanlauf** ausdrücklich zugelassen werden. Zuvor alle offenen Aufträge, Sperren und Differenzen prüfen.

### Schutzaufträge und Neustarts

* Nach einem Kauf oder einer unvollständigen Ausführung eines koordinierten Verkaufs sind neue Einstiege vorübergehend gesperrt. Unter **Abgleich** zählen auch reservierte Mengen als gebunden. Für die Rückkehr aus `RECOVERING` müssen Deckung und Auftragsstatus bestätigt sein und die Kontoprüfungen bestehen. Bleibt die Bestätigung 30 Sekunden lang aus, setzen Ausführungsdienst oder Watchdog beim nächsten Prüflauf eine harte Sperre. Bei einer unerwarteten Schutzlücke greift die Sperre sofort.
* Für einen vollständigen Ausstieg eines laufenden Regelbots prüft die App das gespeicherte Verkaufsziel, die Botversion und alle zugehörigen Stopps. Der Verkauf wartet in `WAITING_STOP` ohne eigene Bestandsreservierung. Vor dem Storno wechselt er zu `RELEASING`. Die App fordert pro Stopp ein [Binance-Storno mit ONLY_NEW](https://developers.binance.com/en/docs/catalog/core-trading-spot-trading/api/rest-api/trade) an und verlangt die Bestätigung für genau diesen Auftrag ohne Ausführung. Bei unklarem Storno gibt es keinen automatischen zweiten Versuch und keinen Verkaufsauftrag. Bestand und Aufträge an der Börse prüfen und neu abgleichen.
* Zwischen dem Storno und einem Verkauf oder der erneuten Absicherung besteht kurzzeitig kein Schutz für die freigegebene Menge. Nach der letzten Bestätigung prüft die App Menge, Preisgrenze und Ablauf erneut. Für diesen Ausstieg verwendet sie bei GTC die Gültigkeit IOC, damit keine Restmenge im Orderbuch liegen bleibt. FOK bleibt FOK. Für Restbestände wird ein neuer Schutzauftrag berechnet. Bei einer zu kleinen Restmenge kann die Börsenmindestgrösse einen neuen Stopp verhindern. Die Sperre dann erst nach Klärung der Position aufheben.
* Nach einem Neustart darf nur ein zuvor freigegebenes, aktives Testnet-Konto nach erfolgreicher Zugangsprüfung, frischem Abgleich und Prüfung von Deckung und Limiten automatisch weiterlaufen. Ein unterbrochener Schutzaufbau, harte Sperren und manuelle Pausen benötigen eine bewusste Freigabe. Für das Livenet bleibt der manuelle Wiederanlauf erforderlich.

## Überwachung

Betrieb zeigt Lebenszeichen, Jobfehler, Datenbankgrösse, Abgleich, Kursalter und Reservierungen. Bei fehlendem Abgleich ab 120 Sekunden blockiert die Risikoprüfung. Ein externer Rechner kann `python -m scripts.heartbeat https://privater-host/api/v1/health/live pfad-zur-ca.pem` ausführen. ALARM_WEBHOOK muss dort auf einen freigegebenen Alarmempfänger verweisen. Über SECONDARY_WEBHOOK lässt sich ein zweiter Kanal bei Transportfehlern einrichten. Den Empfänger und die Zustellung vor Freigabe unabhängig testen. Die lokale Testausführung sendet keine externen Nachrichten. Die Einstiegsreserve und HTTP-Wartezeiten des Börsenadapters gelten für den gewählten Ausführungsprozess je Börsenhost. Andere Rechner und öffentliche Marktdatenadapter mit derselben Ausgangs-IP sind in diesem Zähler nicht enthalten. Kritische Ereignisse im Cockpit quittieren, Ursache separat beheben.

## Sicherung, Wiederherstellung, Upgrade

1. Vor einer Wartung Eintritte stoppen, Bestände und Schlüsselzustand erfassen. `docker compose exec web python -m scripts.audit` für Prüfsummen ausführen und Ergebnisse separat gegen Veränderungen sichern. `python -m scripts.archive backup D:/Alpina-Sicherung` im eingerichteten Python-Umfeld mit cryptography auf ein getrenntes Ziel ausführen. Die AES-GCM-Datei enthält zwei pg_dump-Archive sowie Code, Migrationen und Konfiguration ohne Secrets. Den Schlüssel `.secrets/tpdesk27/backup.key` und Web-Fernetschlüssel in einem getrennten Tresor verwahren. Ohne diese Schlüssel ist eine vollständige Rückkehr unmöglich.
2. Für das Fünf-Minuten-Ziel zusätzlich kontinuierliche WAL-Archivierung auf unabhängiger Infrastruktur vorsehen. Manuelle logische Sicherungen allein belegen dieses Ziel nicht. Aufbewahrung nach Finanz-, Betriebs- und Quellenrechten festlegen. POST /api/v1/retention mit days liefert die Vorschau für Rohtexte. Erst der zweite Aufruf mit days und confirm gleich dem Vorschauhash führt die Löschung aus. Aktive Belege und Journal bleiben geschützt.
3. `python -m scripts.archive restore D:/Alpina-Sicherung/DATEI.backup` mit wiederhergestelltem backup.key erstellt ein separates zufällig benanntes Projekt nur für die isolierte Datenwiederherstellung. Es startet keinen Sender. TimescaleDB wird vor und nach pg_restore in den vorgesehenen Restore-Modus versetzt. Sitzungen werden entwertet, alte Jobs isoliert, begonnene Übertragungen als UNKNOWN markiert und sämtliche Konten gesperrt. Die bestehende Installation wird nicht überschrieben. Vor einer Übernahme Rollen, Secret-Zuordnung, Datenbankzugriff, Prüfsummen, Abgleich und finanzielle Differenzen auf der Zielmaschine klären. Für die isolierte Probe `python -m scripts.qa test-restore` verwenden. Nur deren eigens erzeugtes Wegwerfvolume wird nach erfolgreicher Prüfung entfernt.
4. Für ein Upgrade zunächst Backup und Rücksicherung prüfen, dann `docker compose down`, gewünschten freigegebenen Quellstand bereitstellen, `docker compose up --build -d --wait`. Status und Sperren kontrollieren. Bei Fehlern den alten Stand mit dem dazu passenden Backup auf einer frischen Instanz herstellen. Kein automatisches destruktives Downgrade. Keine zwei unabhängigen Sender gegen dasselbe Konto betreiben.
5. Bei Komplettausfall muss der unabhängige Empfänger alarmieren. Den Zugang zur Börse, Fremdorders und Schutzdeckung direkt prüfen. Erst nach Wiederherstellung und dokumentierter Behebung mit frischem Abgleich und MFA bewusst fortsetzen.

## Protokollquellen und Grenzen

Abgeglichen wurden die [Binance-REST-Grundlagen](https://developers.binance.com/en/docs/products/spot/rest-api), [Filter](https://developers.binance.com/en/docs/products/spot/filters), [User Data Stream](https://developers.binance.com/en/docs/products/spot/user-data-stream), [Marktstreams](https://developers.binance.com/en/docs/products/spot/web-socket-streams), [Einzahlungshistorie](https://developers.binance.com/docs/wallet/capital/deposite-history) und [Schlüsselrechte](https://developers.binance.com/docs/wallet/account/api-key-permission). Zur Ausgabevalidierung dienen [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) und [Ollama Structured Outputs](https://docs.ollama.com/capabilities/structured-outputs). Vor einem Betrieb sind die konkreten Anbieterrechte und die [OpenAI-Nutzungsregeln](https://openai.com/policies/usage-policies/) erneut zu prüfen. Alle externen Vertragsprüfungen in der Entwicklung verwendeten lokale Gegenstellen. Ein separat genehmigter Testnet-Lesetest ist mit `python -m scripts.testnet_probe --approved-testnet-keys PFAD --symbol PAAR` möglich. Das Verzeichnis darf nur ausdrücklich für diesen Test bereitgestellte Testnet-Dateien enthalten. Der Lesetest weist keine Schutzorder oder Stornoausführung nach.
