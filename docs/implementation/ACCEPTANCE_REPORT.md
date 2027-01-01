# Lokaler Prüfbericht

Die Prüfungen verwenden isolierte Docker-Projekte, synthetische Kontodaten und lokale Gegenstellen. Ausstehende externe Tests sind im [Register](TRACEABILITY.md) verzeichnet.

- Die Python-Suite prüft Berechtigungen, Kontotrennung, Umschaltung, Zeitzonen, Abgleich, Schutzaufträge, Buchungen und die Laborfunktionen. [JUnit](junit.xml) und [Coverage](coverage.xml) dokumentieren den Lauf.
- Der [Browserlauf](browser/results.json) prüft die Navigation bei 360 und 1440 Pixeln, die Einstellungen, das Umschalten in beide Richtungen, die persönliche Zeitzone und die Messpunkte im Vermögensverlauf.
- Die [Wiederherstellung](restore.json) prüft ein verschlüsseltes Archiv beider Datenbanken, den Zugriff auf einen Testeintrag und die Sperre des wiederhergestellten Kontos.

Die Befehle für Integration, Browser und Restore stehen in der [README](../../README.md). Für die Referenzlast und den Langzeitlauf sind auf der dafür vorgesehenen isolierten Infrastruktur `python -m scripts.qa test-load` und `python -m scripts.qa test-soak` vorgesehen. Frühere Lastmessungen sind keine Nachweise für den aktuellen Stand.

Die Tests verwenden keine privaten Börsenzugänge. Eine Prüfung mit echtem Testnet-Konto, die unabhängige Notfallalarmierung, Produktionslast und TLS am Betreiberproxy stehen aus.
