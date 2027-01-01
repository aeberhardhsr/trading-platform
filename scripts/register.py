"""Manual acceptance judgement, cross-checked against JUnit and the unmodified specification."""

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from scripts.trace import expected, root, rows, save

modules = {
    "db": "core/db",
    "domain": "core/domain",
    "contracts": "core/contracts",
    "planner": "modules/trading/planner",
    "book": "modules/trading/book",
    "evaluator": "modules/trading/evaluator",
    "protection": "modules/trading/protection",
    "reduction": "modules/trading/reduction",
    "dispute": "modules/trading/dispute",
    "analytics": "modules/portfolio/analytics",
    "report": "modules/portfolio/report",
    "lab": "modules/research/lab",
    "quality": "modules/research/quality",
    "research": "modules/research/research",
    "review": "modules/research/review",
    "operations": "modules/operations/operations",
    "release": "modules/operations/release",
    "pilot": "modules/operations/pilot",
    "demo": "modules/operations/demo",
    "broker": "integrations/broker",
    "market": "integrations/market",
    "auth": "auth/service",
    "actions": "web/actions",
    "worker": "workers/runner",
    "main": "main",
    "pages": "web/routers/pages",
    "api": "web/routers/api",
    "tasks": "workers/tasks",
}
sources = {
    "MOD": "release:switch pilot:stage",
    "ARC": "db:claim actions:permission",
    "MKT": "market:public book:market",
    "NEWS": "research:article tasks:handle",
    "QLT": "research:article quality:evaluate quality:report",
    "LLM": "research:model tasks:handle",
    "LAB": "lab:freeze lab:run_backtest research:replay review:propose actions:action",
    "BOT": "domain:target planner:cycle actions:action",
    "PF": "book:snapshot planner:net domain:allocate",
    "RSK": "book:order_plan book:prepare book:group_metrics",
    "STOP": "book:pause actions:action protection:monitor reduction:reduce_positions",
    "EXE": "broker:execute book:update_order",
    "REC": "broker:reconcile release:new_run dispute:apply_cash_review",
    "FIN": "book:book report:accounting report:close_day analytics:chf",
    "SIM": "research:replay broker:virtual analytics:shadow lab:split_history",
    "REL": "pilot:approve release:checks",
    "UI": "pages:view",
    "API": "api:write api:query",
    "SEC": "auth:auth main:headers",
    "OPS": "worker:run operations:metrics analytics:cleanup",
    "NFR": "worker:run",
}
tests = {
    "MOD": "live_guard runner_isolation ui_switch recovery paused_exit mode_switch",
    "ARC": "at19 outbox task_failure at22 standalone api_contract",
    "MKT": "market_filter at05 templates market_reconnect market_reconnect market_rules halt dataset_export",
    "NEWS": "source_lifecycle categories fetch_window at16 feeds zero_external feed_backlog",
    "QLT": "evidence evidence evidence evidence evidence evidence evidence",
    "LLM": "models model_profiles model_worker schema_errors at10 cost_concurrency at09 model_worker circuit",
    "LAB": "experiment runner_isolation experiment at09 decision_revocation at11",
    "BOT": "lifecycle api_contract lifecycle at05 lifecycle bot_timeout bot_compatibility templates",
    "PF": "deposits at24 group_weights windows group_pause at05 at03 allocation fees_split group_weights group_pause",
    "RSK": "decision_context at04 expiry at21 protection market_cluster group_loss market_rules paused_exit",
    "STOP": "manual_stop at12 reduction protection at13 at15",
    "EXE": "rest validity at06 at06 stream fees at07 rate_limit at07",
    "REC": "pagination stream foreign cash_evidence at20",
    "FIN": "at18 at18 fees at03 math chf at10 csv",
    "SIM": "at01 experiment at16 latency replay_microstructure holdout at23 experiment dataset_isolation shadow",
    "REL": "at17 pilot_limits pilot_limits pilot_limits build_change",
    "UI": "ui_switch lifecycle pages ui_switch missing_valuation at12 pages",
    "API": "api_contract api_contract api_contract repeated_job api_failures api_contract",
    "SEC": "mfa api_contract mfa pilot_limits live_guard proxy_login feeds audit redaction mfa",
    "OPS": "at01 roles at14 at14 sync_gate alerts at15 retention experiment at15",
    "NFR": "at01 at05 at12 sync_gate at15 at14 at05",
}
accepted = {
    "MOD": [1, 2, 3, 4, 5, 6],
    "ARC": [1, 2, 3, 4, 5, 6],
    "MKT": [1, 2, 3, 4, 5, 6, 7, 8],
    "NEWS": [1, 2, 3, 4, 5, 6, 7],
    "QLT": [1, 2, 3, 4, 5, 6, 7],
    "LLM": [1, 2, 3, 4, 5, 6, 7, 8, 9],
    "LAB": [1, 2, 3, 4, 5, 6],
    "BOT": [1, 2, 3, 4, 5, 6, 7, 8],
    "PF": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
    "RSK": [1, 2, 3, 4, 5, 6, 7, 8, 9],
    "STOP": [1, 2, 3, 5],
    "EXE": [2, 3, 4, 5, 6, 7, 9],
    "REC": [2, 3, 4, 5],
    "FIN": [1, 2, 4, 5, 6, 8],
    "SIM": [2, 3, 4, 5, 6, 7, 9, 10],
    "REL": [2, 4, 5],
    "UI": [1, 3, 4, 5, 7],
    "API": [2, 3, 4, 5, 6],
    "SEC": [1, 2, 3, 7, 9, 10],
    "OPS": [2, 4, 6],
    "NFR": [4],
    "AT": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18, 19, 20, 21, 22, 23, 24],
}
specific = {
    "STOP-004": "Lokale Schutzprüfung vorhanden. Nachführung bei Teilfüllungen am Testnet offen.",
    "STOP-006": "Notfallweg dokumentiert. Unabhängiger Alarm und direkter Börsenzugang nicht geprüft.",
    "EXE-001": "PAPER simuliert Fills. Kein vollständiger identischer Brokervertrag für alle Betriebsarten.",
    "EXE-008": "Gemeinsame Wartezeit und Gewichtsreserve im Orderprozess. Quoten je Endpunkt über Prozess- und Dienstgrenzen offen.",
    "REC-001": "Paginierung für bekannte Orders geprüft. Historische Fremdtrades nicht vollständig eingelesen.",
    "FIN-003": "Bot- und Kontowerte vorhanden. Nicht alle Gruppierungen und Zeitfilter kombiniert.",
    "FIN-007": "Abschluss mit Revisionen vorhanden. Zuordnung nachgemeldeter Fills zu früheren Tagen unvollständig.",
    "SIM-001": "Gemeinsame Ziellogik und Fills. Replay verwendet noch eigene Salden und vereinfachte Limits.",
    "SIM-008": "Rückschau markiert. Verbindlicher Vorwärtstest fehlt.",
    "REL-001": "Profil und Prüfkriterien vorhanden. Vollständiger Lebenszyklus mit überprüfbaren Belegreferenzen fehlt.",
    "REL-003": "Kein autorisiertes Testnet-Konto. Externer Ordertyp- und Schutztest offen.",
    "UI-002": "Dialoge vorhanden. Tastaturnachweis und Feldvalidierung für alle Kopier- und Archivaktionen fehlen.",
    "UI-006": "Not-Aus und Bestätigungen vorhanden. Höchstbetrag und Restbestand noch nicht in jedem Dialog.",
    "API-001": "Schemavergleich vorhanden. Fachliche Kompatibilität aller Ereignisse und Beispiele nicht abgenommen.",
    "SEC-004": "Berechtigungsprüfung implementiert. Keine externe Rechte- und IP-Bestätigung.",
    "SEC-005": "Schlüsseltrennung zwischen Testprojekten vorhanden. Vollständige Rotation und getrennte Lesekennung nicht abgenommen.",
    "SEC-006": "Lokale Assets, CSP und Loopback geprüft. TLS und privater Zugang am zentralen Betreiberproxy sind noch zu prüfen.",
    "SEC-008": "DB-Rollen und Prüfkette geprüft. Unabhängige unveränderliche Kopie fehlt.",
    "OPS-001": "Lokaler Compose-Start geprüft. Keine frische Ubuntu-VM.",
    "OPS-003": "Lokale verschlüsselte Sicherung geprüft. Kein unabhängiges Sicherungsziel ausserhalb der VM.",
    "OPS-005": "Messwerte vorhanden. Vollständige Schwellen für API, Schutzdeckung, Speicher und Backups fehlen.",
    "OPS-007": "Heartbeat-Programm vorhanden. Unabhängiger Empfänger und VM-Stopp fehlen.",
    "OPS-008": "Rohtexte mit Vorschau und Belegschutz. Regeln für weitere Kategorien fehlen.",
    "OPS-009": "Getrennte Limits und Queues. Kein Lastnachweis bei gleichzeitig gesättigtem Labor.",
    "OPS-010": "Anleitung und isolierter Restore vorhanden. Kein vollständiges Wiederanlaufen auf einem zweiten Host.",
    "NFR-001": "Verkürzte Messung. Referenz-VM, zehn Minuten Aufwärmen und volle Stunde fehlen.",
    "NFR-002": "Abweichende Vorprüfungen. Referenzlauf und vollständige Prozesskette fehlen.",
    "NFR-003": "Lokale Kontosperre gemessen. Verteilte Prüfung aller Sender unter Referenzlast fehlt.",
    "NFR-005": "Nur lokaler Telegram-Vertrag. Externe Ausfallerkennung und alternativer Kanal offen.",
    "NFR-006": "Lokaler Restore gemessen. Dauerhafter Nachweis des Sicherungsintervalls fehlt.",
    "NFR-007": "Kein 72-Stunden-Lauf auf der Referenzumgebung.",
    "AT-15": "Alarmfrist lokal getestet. Kein vollständiger VM-Stopp mit unabhängigem Empfänger.",
}
implemented_unverified = {"STOP-006", "SEC-004", "OPS-001", "OPS-010", "NFR-001"}
extras = {
    "OPS": ["docker-compose.yml", "scripts/archive.py", "scripts/heartbeat.py"],
    "UI": ["app/templates/base.html", "app/static/js/desk.js"],
    "NFR": ["scripts/measure.py"],
    "SEC": ["scripts/audit.py"],
    "API": ["scripts/contracts.py"],
}


def generate():
    evidence = root / "junit.xml"
    suite = ET.parse(evidence)
    cases = {e.attrib["name"].split("[")[0] for e in suite.iter("testcase") if len(e) == 0}
    found = {
        n: t.as_posix()
        for t in Path("tests").glob("test_*.py")
        for n in re.findall(r"def (test_\w+)\(", t.read_text("utf8"))
    }
    records = []
    for code, criterion in expected.items():
        area, num = code.split("-")
        idx = int(num)
        key = "test_" + ("at" + num if area == "AT" else tests[area].split()[idx - 1])
        test = found[key] + "::" + key
        areas = (
            [area]
            if area != "AT"
            else list(
                dict.fromkeys(
                    re.findall(r"([A-Z]+)-[0-9]+", next(r[4] for r in rows if r[1].strip() == code))
                )
            )
        )
        related = " ".join(sources[g] for g in areas)
        paths = [
            "app/" + modules[s.split(":")[0]] + ".py:" + s.split(":")[1] for s in related.split()
        ] + extras.get(area, [])
        if area == "AT":
            paths.extend(x for g in areas for x in extras.get(g, []) if x not in paths)
        if area == "UI" or code == "SEC-006":
            paths.extend(["tests/browser.py", "app/core/config.py"])
        supplements = []
        if area == "UI" or code == "SEC-006":
            supplements.append(
                dict(command="python -m scripts.qa test-e2e", file="docs/implementation/browser/results.json")
            )
        if code in ("AT-14", "OPS-004", "NFR-006", "OPS-003"):
            supplements.append(
                dict(command="python -m scripts.qa test-restore", file="docs/implementation/restore.json")
            )
        if code in ("NFR-001", "NFR-002", "NFR-003"):
            supplements.append(
                dict(command="python -m scripts.qa benchmark", file="docs/implementation/benchmark4.jsonl")
            )
        ok = idx in accepted[area]
        assert key in cases, key
        gap = "" if ok else specific[code]
        records.append(
            dict(
                id=code,
                criterion=criterion,
                paths=paths,
                test=test,
                command="python -m scripts.qa test-integration " + test,
                status="IMPLEMENTIERT" if ok or code in implemented_unverified else "TEILWEISE",
                result="BESTANDEN"
                if ok
                else "BLOCKIERT"
                if code
                in (
                    "AT-15",
                    "NFR-007",
                    "REL-003",
                    "OPS-007",
                    "SEC-004",
                    "SEC-006",
                    "STOP-006",
                    "STOP-004",
                    "OPS-003",
                    "NFR-005",
                )
                else "NICHT_GEPRUEFT",
                evidence=evidence.as_posix(),
                additional=supplements,
                environment="Docker Desktop · PostgreSQL 16.16 · TimescaleDB 2.32.3 · isoliert",
                pending=gap,
            )
        )
    save(records)


if __name__ == "__main__":
    generate()
