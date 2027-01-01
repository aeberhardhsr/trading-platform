# Modellaufträge in PAPER

Stand zur Prüfung im Arbeitsverzeichnis. Keine Auslieferung, Profilaktivierung oder Migration. Für den bestehenden Gateway-Fehlerpfad wird der in Revision 011 vorgesehene Zugriff auf `model-health` benötigt. Die neuen Pfade verwenden die vorhandenen Dokumente, Rollen und Jobs. Es gibt keine neuen Grants.

## Bedienung und Schnittstelle

Eigentümer können einen Lauf über die Zeilenaktionen in Nachrichten, Forschung und Backtesting anfordern. Performance bietet die Erläuterung des letzten abgeschlossenen Tages an. Über die API lassen sich auch ältere Tagesabschlüsse derselben PAPER-Sitzung auswählen. Modellprofile bleiben in den Einstellungen.

Alle Pfade verwenden `POST /api/v1/{Art}/{ID}/analyse` mit dem vorhandenen Sitzungs-, CSRF-, Konto-, Modus-, Generations- und Idempotenzschutz. Der Body enthält `profile` mit der ID eines aktiven Profils. Nur die Gegenprüfung verlangt zusätzlich `counter` mit der ID einer zweiten Meldung. Eigene Nutztexte, URLs, Preise und Anbietervorgaben sind keine zulässigen Analyseparameter.

| Aufgabe | Art und zulässiger Inhalt | Ergebnis zusätzlich zu sources |
|---|---|---|
| Klassifikation | news, Text und Kategorie | summary, direction, confidence |
| Übersetzung | news, Text und Zielsprache Deutsch | translation, target |
| Entitäten | news, Text mit Extraktionsauftrag | entities, eindeutige im Text vorkommende Namen |
| Gegenprüfung | news, zwei unterschiedliche Texte aus zwei verschiedenen Quellen | verdict, rationale |
| Hypothesen | hypotheses, aktive Annahme mit Vergleich, Datenbasis, Erfolgs- und Abbruchkriterien | hypothesis, falsification |
| Testauswertung | backtests, abgeschlossener Lauf mit Variante, Basislinie, Rückgang, Rückschau und Status des Prüfzeitraums | findings, limitations |
| Bericht | reports, abgeschlossener Vortag oder früher mit Nettowert, Kosten, wirtschaftlichem Ergebnis und Zahl der Ablehnungen | summary, caveats |

Artikel und Quelle müssen aktiv sein. Die Publikation darf weder in der Zukunft liegen noch 24 Stunden oder älter sein. Für lokale Verarbeitung brauchen beide mindestens LOCAL, für OpenAI beide CLOUD und das Aufgabenprofil eine ausdrückliche Cloudfreigabe. Die Gegenprüfung kontrolliert beide Belege. Verschiedene Quellen-IDs beweisen keine redaktionelle Unabhängigkeit.

Bei PAPER-News enthalten die Referenzen zusätzlich Fingerabdrücke von Artikel und Quelle. Ein älterer Job ohne diese Angaben muss neu angefordert werden. Der Gateway sperrt für den Versand das Profil, alle Artikel und alle zugehörigen Quellen in stabiler Reihenfolge mit `FOR SHARE`. Er liest die Dokumente nach dem Sperrerwerb erneut und prüft Versionen, Inhalt, Status, Text, Publikationszeit und Rechte. Die Sperren bleiben bis zur Rückkehr des Modellaufrufs bestehen. Dasselbe Verfahren gilt für lokale Modellaufrufe. Synthetische Profiltests sperren das Profil.

- Gewinnt der Widerruf die Zeilensperre, sieht der wartende Versand die Änderung und bricht ab. Das gilt auch bei einer Entfernung des Textes ohne Versionswechsel. Gewinnt der Versand, wartet die Änderung bis zum Ende des bereits zugelassenen Aufrufs. Die Datenbank kann einen schon ausgelösten HTTP-Aufruf nicht zurückholen.
- Der bestehende Webpfad ändert Quellenstatus oder Lizenz. Der News-Worker verarbeitet Artikelrückzüge und serialisiert Lieferungen derselben Artikel-ID. Bei unverändertem Text aktualisiert eine Rechteverschärfung nur den Artikel und erzeugt keine neue Ereignisbewertung. Unter derselben ID gibt es keine automatische Wiederherstellung entzogener Rechte oder zurückgezogener Artikel. Dies kann auch eine spätere legitime Korrektur blockieren.
- Die Sperren betreffen die gespeicherten Artikel- und Quelldokumente. Ein Widerruf beim externen Herausgeber muss zuerst in der App ankommen. Eine fachliche Änderung der Ereignisbewertung ist kein Widerruf der Quellenlizenz. Die Webrolle erhält keine zusätzlichen Artikelrechte.

Interne Projektionen bleiben standardmässig lokal. Für OpenAI gilt zusätzlich das unten beschriebene Freigabeverfahren. Bei Ollama werden offensichtliche Cloud-Modellnamen abgewiesen. Betreiber müssen den lokalen Dienst und seine Weiterleitungsregeln kennen. Die App kann das Verhalten eines fremden Proxys oder Modellalias nicht nachweisen. Freitext wird auf typische Secret-Muster geprüft. Das ersetzt keine Prüfung der Quellen und Prompts.

Der Auftrag speichert Profil-, Dokument- und gegebenenfalls Quellenversionen. Vor der Reservierung und nach dem Warten auf die Budgetsperre liest der Worker die Daten erneut. Veraltete Aufträge ohne passende Referenzen scheitern. Es gibt keinen automatischen Anbieterwechsel. Profiltests verwenden synthetische Eingaben. Für neue PAPER-Aktivierungen zählt nur ein erfolgreicher Profiltest mit dem neuen Vertrag `paper-v1`.

Ergebnisse stehen unter `GET /api/v1/model-runs` und in den Jobdetails. Die Belegliste muss genau den übermittelten Referenzen in derselben Reihenfolge entsprechen. Die fachliche Richtigkeit der Aussagen bleibt zu prüfen. Das Änderungsereignis des Modelllaufs enthält weder das Ergebnis noch den Prompt. Der Gateway schreibt keinen Auftrag für Handel, Freigabe oder Risiko und ändert weder Quellobjekte noch den rechnerischen Tagesabschluss.

## OpenAI-Freigaben für interne PAPER-Projektionen

Nur Eigentümer können unter Forschung, Backtesting und Performance **OpenAI-Freigabe prüfen** öffnen. **Versandinhalt anzeigen** zeigt Systemanweisung und Nutzdaten für das gewählte aktive OpenAI-Profil. Die Freigabe erfordert eine aktuelle MFA, die ausdrückliche Einstufung als CLOUD, die Bestätigung eigener Übermittlungsrechte an allen zugrunde liegenden Daten und eine interne Belegkennung. Keine Schlüssel oder Dokumentinhalte als Belegkennung eintragen. Der eigentliche Lauf wird separat mit dem gewählten Profil angefordert.

Eine Entscheidung gilt höchstens **24 Stunden** ab Bestätigung. Sie kann während dieser Zeit für dieselbe Projektion mehrfach verwendet werden. Eine erneute Bestätigung erzeugt eine neue Version. Unter **Einstellungen → Modelle** werden noch nicht widerrufene Entscheidungen der aktuellen PAPER-Sitzung auch nach Ablauf angezeigt. Der Widerruf funktioniert auch bei inzwischen pausiertem Profil oder geändertem Eingangsdokument. Er verlangt die aktuelle Freigabeversion und frische MFA.

| Schnittstelle unter `/api/v1` | Wirkung |
|---|---|
| `GET /paper-cloud/{kind}/{id}?profile={profil-id}` | Vorschau mit Versionsstand, effektivem Status, Fingerabdruck, Systemanweisung und projizierten Nutzdaten. Keine Speicherung der Vorschau in der Befehlshistorie. |
| `POST /paper-cloud/grant` | Bestätigt `kind`, `key`, `profile`, `task`, `provider=OpenAI`, `fingerprint` und `version` aus der Vorschau sowie `data_class=CLOUD`, `source_rights=OWNED` und `rights_ref`. Erstanlage mit Version 0. |
| `GET /paper-cloud` | Listet nicht widerrufene Entscheidungen, einschliesslich abgelaufener oder veralteter Einträge. |
| `POST /paper-cloud/revoke` | Widerruft genau die angegebene Freigabe-ID `id` und `version`. |

Die Webrolle schreibt über den vorhandenen Dokumentmechanismus ausschliesslich Freigaben im Namensbereich `releases/paper-cloud-…` mit dem Vertrag `paper-cloud-v1`. Es entsteht keine Handelsgenehmigung. Autor, Zeitpunkt, Belegkennung, Versionsstände und Fingerabdruck sind über `releases.changed` nachvollziehbar. Der Fingerabdruck bindet Konto, Art, ID und Version, Inhalt des Eingangsdokuments, tatsächlich projizierte Daten, Aufgabe, Anbieter, Profil mit Versionsstand, Prompt und Antwortschema. Jobs und Modellläufe referenzieren die exakte Entscheidungs-ID, Version und den Fingerabdruck. Eine erneute Freigabe lässt alte Jobs gesperrt.

### Prüfgrenzen

- Die App hat kein unabhängiges Lizenzregister für interne Projektionen. Die beiden ausdrücklichen Erklärungen und der Rechtebeleg sind die dokumentierte Entscheidung des Eigentümers. Die Software kann die inhaltliche Richtigkeit des Belegs, fremde Texte in Freitextfeldern und ausserhalb der App widerrufene Rechte nicht selbst feststellen. Bei unklarer Herkunft lokal bleiben. Bei externem Rechteentzug die Entscheidung in der App widerrufen.
- Widersprechende Datenklassen oder Lizenzangaben, erkennbare externe Quellenverweise und unbekannte Dokumentfelder werden gesperrt. Bei Backtests werden nur Ergebnisse ohne Ereignisse und ohne retrospektive Varianten unterstützt. Die gespeicherten Ereignisse liefern keine vollständige Kette bis zu den ursprünglichen Artikelrechten. Auch bei rein rechnerischen Auswertungen muss die Erlaubnis zur Weitergabe der abgeleiteten Kennzahlen vorliegen. Es werden keine Kerzen, Botkonfigurationen, Kontopositionen oder Rohereignisse in die Projektion aufgenommen.
- Gleichzeitige Entscheidungen werden pro Schlüssel serialisiert. Nach der Budgetreservierung prüft der Gateway die Referenzen erneut. Vor dem HTTP-Aufruf sperrt eine eigene Lesetransaktion Freigabe, Profil und Eingabedokument mit `FOR SHARE`, prüft die aktive PAPER-Sitzung und liest den vollständigen Stand nochmals. Die Sperren gelten bis zur Rückkehr des Aufrufs. Ein vorher bestätigter Widerruf verhindert den Versand. Ein bereits zugelassener Aufruf kann den Abschluss eines Widerrufs verzögern. Bereits übermittelte Daten lassen sich nicht zurückholen.
- Die Budgetreservierung bleibt bei nachträglicher Sperre vorsichtshalber bestehen. Freigaben ändern weder das Kostenlimit noch Handels-, Risiko- oder Kontoeinstellungen. Synthetische Profiltests enthalten keine Projektion echter Datensätze. Für Nachrichten gilt die oben beschriebene Sperr- und Rechteprüfung.

## Lokale Kostenprüfung

Die Grenze von **15 USD je UTC-Kalendermonat** gilt für Modellgenerierungen der PAPER-App einschliesslich Profiltests und Wiederholungen. Sie ist eine lokale Zulassungsrechnung auf Basis hinterlegter Preise. Sie kontrolliert weder externe OpenAI-Abrechnungen noch Preisänderungen, andere Anwendungen, TESTNET oder LIVE. Der lesende Verbindungstest ist keine Textgenerierung.

- Alle PAPER-Konten, auch frühere Sitzungen, Profile, Aufgaben und Anbieter teilen die Grenze. Engere Tages- und Monatslimits für Anbieter und Aufgaben bleiben zusätzlich wirksam.
- Der Entwurf erlaubt für OpenAI nur `gpt-6-luna` mit mindestens `0.0000005` USD je Token. Das ist eine lokale Vorgabe ohne externe Preisprüfung. Die Reservierung beträgt `(4 × Kontext + 8192 + Ausgabelimit) × Preis`. Ollama verwendet `(Kontext + Ausgabelimit) × Preis`, ohne Preis gilt der lokale Lauf als kostenfrei.
- PostgreSQL serialisiert die Reservierungen mit der Transaktionssperre 740501. Nach dem Sperrerwerb werden Datenbankzeit und Kosten unter READ COMMITTED neu gelesen. Die Reservierung wird in einer eigenen Transaktion vor dem Netzwerkaufruf bestätigt.
- Unmittelbar vor jedem Modell-POST prüft die App die separat bestätigte Reservierung erneut. Konto, Schlüssel, Zustand, Version, Inhalt, Betrag und Zeitstempel müssen stimmen. Ein belegter oder veränderter Kostendatensatz sperrt den Versand. Der Versand darf nur am UTC-Tag der Reservierung beginnen. Nach Mitternacht wird ein wartender Versuch abgewiesen. Das schützt auch die engeren Tageslimits.
- Offene Reservierungen zählen unabhängig vom Erstellungsdatum in **jedem** folgenden Tages- und Monatsfenster. Das gilt auch nach Abstürzen, unklaren Timeouts, Widerrufen nach der Reservierung und abgebrochenen Versandversuchen. Es gibt keine automatische Freigabe zum Monatsbeginn. Mehrere unklare Fälle können kostenpflichtige Aufrufe dauerhaft blockieren. Ein neuer Versuch benötigt eine eigene Reservierung.
- Bei erfolgreicher Antwort bleibt `created` erhalten. Erst nach Erwerb der Budget- und Zeilensperre wird die PostgreSQL-Zeit als `settled_at` gespeichert. Pro Fenster zählt der grössere Wert aus Schätzung und Verbrauch genau einmal je betroffener Reservierung. Ein über Mitternacht laufender Aufruf bindet dadurch auch im neuen Fenster Budget. Ein im Dezember reservierter und im Januar abgeschlossener Versuch zählt beispielsweise in beiden Monaten. Im Februar zählt er nicht mehr. Der ursprüngliche Schätzwert wird nie reduziert.
- Historische direkte DONE-Einträge der Version 1 gelten mit ihrer Erstellung als abgeschlossen. Bei älteren aktualisierten DONE-Einträgen ohne Abschlussfeld wird das passende versionierte Abschlussereignis herangezogen. Fehlt auch dieses, bleibt der Betrag vorsorglich gebunden. Ungültige Zeiten oder Kostendaten sperren die Zulassung.
- Massgeblich sind die Datenbankzeit der letzten Versandprüfung und die Verarbeitung der Antwort unter Sperre. Ein Datumssprung zwischen Prüfung und tatsächlichem Netzversand ist technisch möglich. Die fortlaufende Anrechnung offener Reservierungen schützt in diesem Fall das nächste Fenster. Die Anwendung kennt weder den exakten Verarbeitungszeitpunkt beim Anbieter noch den Zeitpunkt einer externen Rechnungsstellung.
- Es wird keine rückwirkende Korrektur früherer Buchungen durchgeführt. Ein bereits extern gebuchter Betrag oder eine nachträglich abweichende Preisangabe lassen sich durch die App nicht begrenzen.

## Reproduzierbare Offline-Prüfung

Vorausgesetzt werden die vorhandene virtuelle Umgebung mit Playwright und installiertem Chromium sowie der bereits laufende, intern vernetzte PostgreSQL-Container von `tpfix011sandbox` mit PAPER auf Revision 011. Aus dem Projektstamm in PowerShell ausführen.

```powershell
$env:COMPOSE_PROJECT_NAME = 'tpfix011sandbox'
$env:OFFLINE = 'true'
$env:ISOLATED = '1'
$env:PAPER_SANDBOX_TESTS = '1'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
.venv\Scripts\python -m pytest -q tests/test_paper_models.py tests/test_paper_sandbox.py tests/test_paper_boundaries.py tests/test_hardening.py::test_schema_errors tests/test_probes.py::test_custom_ollama_probe_and_chat
```

Die Tests verwenden simulierte Modellantworten. Die Datenbanktests prüfen Projekt, internes Netzwerk, Datenbank und Revision. Sie verwenden lokale psql-Sitzungen über den Unix-Socket ohne Passwortdatei. Parallele Transaktionen laufen auf eigens für den Test erzeugten Tabellen. Eine zurückgerollte Transaktion prüft die vorhandenen Gateway-Trigger im Sandbox-Schema. Die allgemeine Fixture `db` leert Tabellen mehrerer Modi und wird hier ausdrücklich ausgelassen. Ein isolierter Chromium-Test öffnet bei 360 Pixel Breite die Dialoge mit lokal gerenderten Templates und vollständig simulierten API-Antworten. Er prüft den Profilwechsel sowie die übermittelten Freigabe- und Widerrufsdaten. Die Konkurrenztests prüfen gleichzeitige Freigaben, Änderungen während der Budgetsperre, Widerrufe vor der letzten Zeilensperre und einen bereits laufenden Mock-Aufruf. Wirksame Testfreigaben existieren nur im Arbeitsspeicher oder in den eigens angelegten Testtabellen. Der Rollentest im öffentlichen Sandbox-Schema verwendet ausschliesslich einen unwirksamen Widerrufseintrag. Die Grenztests simulieren die UTC-Zeit ausschliesslich für synthetische Kosten in den Testtabellen. Sie prüfen unter anderem konkurrierende Reservierungen, den Abschluss nach einer Wartezeit über den Jahreswechsel, Timeout-Kosten über mehrere Monate sowie konkurrierende Rückzüge und Rechteänderungen beider Nachrichten. Die System- und Datenbankuhr bleiben unverändert. Ein externer Anbietertest und eine Prüfung des gesamten Deployment-Stacks sind nicht enthalten.
