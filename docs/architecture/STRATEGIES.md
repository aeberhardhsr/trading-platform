# Strategien und Kennzahlen

Die ausführbare Definition steht in app/core/domain.py. `python -m scripts.qa test-integration tests/test_strategies.py` prüft alle neun Vorlagen. Parameternamen, Grenzen und Standardwerte stehen im [Bot-Schema](../contracts/Bot.json). Jede Instanz bezieht sich auf ein Spot-Paar in USDT und ein [Binance-Spot-Intervall](https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md#klinecandlestick-streams-for-utc).

Zur Auswahl stehen `1s`, `1m`, `3m`, `5m`, `15m` (Standard), `30m`, `1h`, `2h`, `4h`, `6h`, `8h`, `12h`, `1d`, `3d`, `1w` und `1M`. Die Grossschreibung unterscheidet Minute und Kalendermonat. Kerzen beginnen und enden nach UTC. Fenster, Haltedauer und Takt zählen Kerzen. Bei kürzeren Intervallen steigt die Datenlast. Die Gültigkeit eines Signals endet spätestens mit dem nächsten Kerzenschluss. Nachgeladene Kerzen ergänzen den Verlauf und lösen keine nachträglichen Signale aus.

Sei p der letzte bestätigte Schlusskurs, n die Fensterlänge, μ das arithmetische Mittel, σ die Populationsstreuung, H die bisherige Menge und Q das Botbudget geteilt durch p. Bei weniger als n abgeschlossenen Kerzen bleibt H unverändert. Die eigentliche Order hängt ausserdem von offenen Mengen, Reserven, Bot-, Gruppen- und Kontogrenzen ab.

| Vorlage | Zielmenge | Referenz mit Budget 1’000 |
|---|---|---|
| Trendfolge | Q bei schnellem Mittel über μ und σ/μ höchstens volatility, sonst 0 | 80 bis 100 ergibt 10 |
| Mean Reversion | Bei z = (p − μ)/σ unter der negativen Eintrittsschwelle Q. Beim Austritt oder Zeitablauf 0. Bei σ = 0 bleibt H | 100 bis 80 ergibt 12,5 |
| Momentum | Q ab Mindestanstieg gegen p vor n Kerzen. 0 unter der Austrittsschwelle. Benötigt n+1 Kurse | 80 bis 100 ergibt 10 |
| Breakout | Q oberhalb der n vorherigen Hochs mit Volumen- und Spreadfilter. Unter dem vorherigen Tief 0 | 20 Kurse 100, dann 101 bei Volumen 5 ergibt 1’000 / 101 |
| Grid | Q mal abgerundete belegte Stufen geteilt durch Stufenzahl, ausserhalb der Spanne 0 | 80 ergibt 12,5 und 121 ergibt 0 |
| DCA | Im Takt einmal amount/p zusätzlich bis höchstens Q, abhängig von Kosten und Dauer | 100 im ersten Takt ergibt 0,2 |
| Ereignisfilter | Q bei gültigem positivem Beleg der passenden Kategorie und Mindestqualität. Negativ oder unbekannt bei gültigem Ereignis ergibt 0 | Positive Labornachricht bei 100 ergibt 10 |
| Volatilitätssteuerung | Q mal Minimum aus scale und volatility × μ/σ. Bei σ = 0 Ziel 0 | Konstante Serie ergibt 0 |
| Rebalancing | Q × weight bei Bandverletzung, Mindestwert und Takt, sonst H | 100 und 50 % ergibt 5 |

## Versionen und Ausführungsannahmen

Im pausierten Bot über **Version wiederherstellen** eine frühere Versionsnummer und die Begründung angeben. Das Ereignisjournal bewahrt die alten Einstellungen. Die Anwendung prüft die Kompatibilität mit offenen Positionen und blockiert Änderungen bei offenen Aufträgen. Eine Wiederherstellung erzeugt eine neue Konfiguration und startet den Bot nicht. Für Änderungen ist eine aktuelle Eigentümer-MFA erforderlich.

Normale Limitorders unterstützen GTC bis zum Storno, IOC mit sofortigem Verfall des ungefüllten Rests und FOK mit vollständiger Sofortausführung oder Verfall. Schutzorders verwenden ausschliesslich STOP_LOSS_LIMIT mit GTC. Aufträge mit unterschiedlichen Gültigkeiten lassen sich nicht zusammenfassen. Eine Freigabe an der echten Testbörse ist ausstehend.

Für eine Hypothese unter Forschung im Feld `periods` mindestens drei Paare von ISO-Zeitpunkten mit Zeitzone angeben. Die Intervalle schliessen den Start ein und das Ende aus. Das erste Fenster dient der Entwicklung, die mittleren sind rollende, nicht überlappende Prüfungen. Das letzte bleibt zurückgehalten. Für einen abschliessenden Lauf eine einzelne eingefrorene Variante und `final_test` auf true setzen. Bereits früher ausgewertete Überschneidungen für dasselbe Symbol und denselben Zeitrahmen erhalten den Vermerk BEREITS_VERWENDET. Der Vergleich verwendet für jede Periode dasselbe anfängliche Kapital. Ohne Zeitfenster erfolgt keine Kennzeichnung als unangetasteter Test.

Das Feld `execution` legt Latenz in Balken über `latency_bars`, proportionale Preisverschlechterung über `slippage` und die maximalen Ausführungsversuche über `cancel_after` fest. Die Simulation beginnt frühestens nach dem auslösenden Balken, respektiert das Limit und reduziert die Restmenge nach Teilfüllungen. Bei einem geänderten Ziel kann die Restmenge verfallen. Erfasste Stornos und offene Restaufträge stehen im Laufergebnis. Das Modell verwendet Balken und kennt keine tatsächliche Warteschlangenposition am Handelsplatz.

Die virtuelle Beispielkonfiguration ist keine Anlageempfehlung. DCA und Grid bilden aggregierte Ziele. Backtests verwenden den Folgebalken. Bei nicht aufgelöster Reihenfolge wird die Kerze als mehrdeutig gezählt. Alle Varianten speichern Kosteneingaben und eingefrorene Daten. Die Simulation ersetzt keinen Nachweis der Ausführung an der Börse.

## Geld und Risiko

* Reserve R = max(absolut, E × Anteil). B = max(0, min(C, E − R)). Frei = max(0, min(B − X − O, F − R − I − P)). Bei 10’000 Eigenmitteln, 8’000 Limit, 2’000 Reserve, 3’000 Bestand, 1’000 Verpflichtung, 700 extern gesperrt und 50 Puffer ergeben sich 3’950.
* Gruppe = min(Limit, B × Gewicht × Faktor). Ein zusätzlicher Phasenfaktor kann das Ergebnis weiter reduzieren. Ungenutzte Anteile wandern nicht in andere Gruppen.
* Gruppen-Netto entspricht dem aktuellen Positionswert plus den dieser Gruppe zugeordneten USDT-Buchungen. Verluste werden gegen den UTC-Tagesanfang gemessen. Der Gruppen-Drawdown verwendet den Rückgang vom höchsten Nettoergebnis bezogen auf anfängliches Gruppenbudget plus Höchstgewinn. Das offene Risiko umfasst Bestand und reservierte Käufe multipliziert mit Stoppabstand, Gebühr und Abweichungspuffer.
* Höchstmenge = Verlustbudget / (Abstand zum Ausstieg + Kosten und Slippage pro Einheit). Mengen werden immer abgerundet. Limitpreise für Verkäufe werden auf das nächste gültige Raster angehoben.
* Netto = Endwert − Anfangswert − Nettozuflüsse. Zeitgewichteter Index je Teilperiode = vorheriger Index × Wert vor Fluss / Anfangswert nach letztem Fluss. Drawdown = 1 − Index / Höchststand. Der Tagesverlust verwendet die UTC-Tagesgrenze.
* Anschaffungskosten folgen dem gleitenden Durchschnitt. Interne Überträge übernehmen die anteiligen Kosten. Gebühren erscheinen im Originalasset und bei bekanntem Kurs im Berichtsasset. Slippage = Ausführung minus Referenz für Käufe, umgekehrt für Verkäufe. CHF ist eine optionale manuell belegte Anzeige.
