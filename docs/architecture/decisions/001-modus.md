# Testnet und Livenet

Eine Installation mit einem Webdienst bedient zwei getrennte Börsenkonten. Ein Worker pro Rolle verarbeitet die beiden Datenbanken in getrennten Threads. Der Ausführungsdienst hält die Sendesperre jeweils pro Datenbank. Historische Backtests bleiben lokale Laboraufträge.

`POST /api/v1/settings/mode` akzeptiert TESTNET oder LIVE. Der Wechsel erfordert Eigentümerrechte und aktuelle MFA. Die Steuerzeile serialisiert Wechsel. Zuerst wird der bisherige Handel deaktiviert und unversendeten Einstiegen die Freigabe entzogen. Anschliessend wird die Generation erhöht. Veraltete Anfragen erhalten HTTP 409.

Neue Konten starten mit Kapitalgrenze null. Der Kontowechsel startet keinen Bot. Erst nach Zugangskontrolle, Abgleich, eingerichteten Limiten und Prüfung der Schutzdeckung kann der Eigentümer über den Wiederanlauf neue Einstiege zulassen. Börsenseitig offene Aufträge bleiben beim Wechsel bestehen.

Die persönliche Zeitzone ist unabhängig vom globalen Modus. `POST /api/v1/settings/timezone` speichert einen IANA-Namen beim angemeldeten Benutzer. Handelslogik und Tagesgrenzen verwenden weiterhin UTC.
