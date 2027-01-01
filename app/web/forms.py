"""Build field descriptions from the same models used by the command handlers."""

from datetime import datetime
from decimal import Decimal
from typing import Literal, get_args, get_origin

from pydantic import AwareDatetime, BaseModel

from app.core.domain import TEMPLATES, Bot, Group, Params
from app.modules.operations.pilot import Pilot
from app.modules.research.lab import Experiment
from app.modules.research.quality import Evaluation
from app.modules.research.research import CATEGORIES, TASKS, Profile, Source
from app.modules.research.review import Proposal


class Strategy(BaseModel):
    name: str
    strategy: str
    rollback: str
    params: Params


MODELS = {
    "bots": Bot,
    "models": Profile,
    "sources": Source,
    "risk-groups": Group,
    "strategies": Strategy,
    "research": Experiment,
    "approvals": Proposal,
    "intelligence": Evaluation,
    "pilot": Pilot,
}

LABELS = {
    "name": "Name",
    "strategy": "Strategie",
    "params": "Strategieparameter",
    "rollback": "Rückkehrplan",
    "revision": "Version",
    "profile": "Profil",
    "time_in_force": "Ordergültigkeit",
    "group": "Risikogruppe",
    "symbol": "Handelspaar",
    "frame": "Zeitrahmen",
    "budget": "Budget (USDT)",
    "priority": "Priorität",
    "stop": "Ausstiegsabstand (Anteil)",
    "fast": "Kurzes Fenster",
    "window": "Langes Fenster",
    "entry": "Einstieg",
    "exit": "Ausstieg",
    "volatility": "Volatilität",
    "duration": "Dauer",
    "volume": "Volumen",
    "spread": "Max. Spread",
    "low": "Untergrenze",
    "high": "Obergrenze",
    "levels": "Stufen",
    "cadence": "Intervall",
    "amount": "Betrag",
    "cost": "Kosten",
    "weight": "Gewicht (0–1)",
    "band": "Bandbreite",
    "minimum": "Minimum",
    "scale": "Skalierung",
    "quality": "Qualität",
    "category": "Kategorie",
    "limit": "Limit (USDT)",
    "factor": "Faktor",
    "positions": "Max. Positionen",
    "asset": "Asset",
    "risk": "Risiko",
    "loss": "Verlustgrenze",
    "drawdown": "Max. Rückgang (Anteil)",
    "turnover": "Umsatzgrenze",
    "cooldown": "Sperrzeit (s)",
    "phase_factors": "Faktoren je Marktphase",
    "symbols": "Handelspaare",
    "strategies": "Strategien",
    "type": "Format",
    "language": "Sprache",
    "official": "Offizielle Quelle",
    "url": "HTTPS-Adresse",
    "auth": "Feed-Kennung",
    "interval": "Abrufintervall (s)",
    "timezone": "Zeitzone",
    "license": "Lizenz",
    "task": "Aufgabe",
    "provider": "Anbieter",
    "model": "Modellname",
    "prompt": "Systemanweisung",
    "context": "Kontextlimit",
    "output": "Ausgabelimit",
    "temperature": "Temperatur",
    "timeout": "Zeitlimit (s)",
    "parallel": "Gleichzeitige Anfragen",
    "fallback": "Ersatzmodell erlauben",
    "cloud": "Cloud-Nutzung erlauben",
    "price": "Preis",
    "daily": "Tagesbudget",
    "monthly": "Monatsbudget",
    "task_daily": "Aufgabe pro Tag",
    "task_monthly": "Aufgabe pro Monat",
    "schema_revision": "Schemaversion",
    "model_revision": "Modellversion",
    "mode": "Zielkonto",
    "account": "Interne Konto-ID",
    "uid": "Binance-UID",
    "bot": "Bot",
    "expires": "Gültig bis",
    "cap": "Handelskapital",
    "reserve": "Reserve",
    "percent": "Reserve (Anteil)",
    "cluster": "Clusterlimit",
    "buffer": "Puffer",
    "fee": "Gebühr (Anteil)",
    "deviation": "Preisabweichung (Anteil)",
    "max_age": "Max. Kursalter (s)",
    "filter_age": "Max. Filteralter (s)",
    "drift": "Zeitabweichung",
    "tolerance": "Abgleichtoleranzen",
    "initial_usdt": "Anfangsbestand (USDT)",
    "fingerprint": "Schlüssel-Fingerprint",
    "rights": "Geprüfte Rechte und IP-Bindung",
    "operations": "Betriebs- und Notfallweg",
    "abort": "Abbruchkriterien",
    "reason": "Begründung",
    "protection": "Schutzauftrag",
    "testnet": "Testnet-Nachweis",
    "history": "Historischer Nachweis",
    "paper": "PAPER-Nachweis",
    "criteria": "Vorabkriterien für LIVE",
    "registered": "Registriert am",
    "started": "Beginn",
    "ended": "Ende",
    "min_days": "Mindestdauer (Tage)",
    "min_decisions": "Mindestanzahl Entscheidungen",
    "decisions": "Entscheidungen",
    "max_loss": "Maximalverlust",
    "observed_loss": "Beobachteter Verlust",
    "stressed_net": "Netto unter Stress",
    "benchmark": "Vergleichswert",
    "phases": "Marktphasen",
    "assumption": "Annahme",
    "success": "Erfolgskriterium",
    "baseline": "Vergleich",
    "dataset": "Datenstand",
    "variants": "Varianten",
    "max_runs": "Max. Durchläufe",
    "capital": "Startkapital",
    "seconds": "Laufzeit (s)",
    "max_cost": "Kostenlimit",
    "scheduled": "Geplant am",
    "predecessor": "Vorgänger-ID",
    "periods": "Zeiträume",
    "final_test": "Abschlusstest",
    "execution": "Ausführung",
    "latency_bars": "Latenz (Kerzen)",
    "slippage": "Slippage (Anteil)",
    "cancel_after": "Abbruch nach Kerzen",
    "side": "Seite",
    "quantity": "Menge",
    "sources": "Beleg-IDs",
    "uncertainty": "Unsicherheit",
    "state": "Status",
    "direction": "Richtung",
    "evidence": "Belege",
    "counter": "Gegenbelege",
    "relevance": "Relevanz",
    "sentiment": "Stimmung",
    "relevant": "Relevant",
    "critical": "Kritisch",
    "version": "Version",
}


SECTIONS = {
    Bot: {
        "name": "Bot und Strategie",
        "time_in_force": "Handel und Risikogruppe",
        "budget": "Kapital und Ausstieg",
    },
    Params: {
        "fast": "Signale und Zeitfenster",
        "low": "Preisbereich und Ausführung",
        "weight": "Gewichtung und Qualität",
    },
    Profile: {
        "name": "Profil und Dienst",
        "prompt": "Anweisung und Version",
        "context": "Antwort und Laufzeit",
        "cloud": "Freigabe und Kosten",
        "schema_revision": "Versionierung",
    },
    Source: {"name": "Quelle und Einordnung", "url": "Abruf und Zugang", "license": "Nutzungsrechte"},
    Group: {
        "name": "Gruppe und Kapital",
        "positions": "Positionen und Risikolimiten",
        "symbols": "Handelsumfang",
    },
    Experiment: {
        "name": "Hypothese und Kriterien",
        "baseline": "Vergleich und Daten",
        "max_runs": "Umfang und Budget",
        "scheduled": "Zeitplanung",
    },
    Proposal: {"bot": "Auftrag", "sources": "Begründung"},
    Evaluation: {"reason": "Bewertung", "evidence": "Belege", "relevance": "Einordnung"},
    Pilot: {
        "mode": "Konto und Handelsumfang",
        "expires": "Laufzeit und Kapital",
        "fee": "Gebühren und Marktqualität",
        "loss": "Verlustrisiko und Abgleich",
        "fingerprint": "Berechtigungen und Betrieb",
    },
}

HINTS = {
    "stop": "Als Dezimalzahl eingeben. 0.05 entspricht 5 %.",
    "auth": "Kennung des Feed-Zugangs aus den Verbindungen.",
    "model": "Exakten Modellnamen des Anbieters verwenden.",
    "symbols": "Ein Handelspaar pro Zeile, zum Beispiel BTCUSDT.",
    "strategies": "Mehrfachauswahl mit Strg oder ⌘.",
    "prompt": "Beschreibe die Aufgabe des Modells und das erwartete Ergebnis.",
}


def describe(key, groups, bots):
    choices = {"strategy": TEMPLATES, "task": TASKS, "category": CATEGORIES}
    if key != "pilot":
        choices.update(
            group={g["id"]: g["body"]["name"] for g in groups}, bot={b["id"]: b["body"]["name"] for b in bots}
        )
    defaults = {
        "symbol": "BTCUSDT",
        "budget": "500",
        "stop": "0.05",
        "baseline": "Halten",
        "capital": "10000",
        "seconds": 30,
        "max_cost": 0,
        "max_runs": 1,
        "relevance": 0,
        "sentiment": 0,
        "group": "pilot",
        "rollback": "v1",
        "symbols": ["BTCUSDT"],
        "strategies": ["trend"],
    }

    def fields(model):
        result = []
        for name, f in model.model_fields.items():
            t = f.annotation
            if type(None) in get_args(t):
                t = get_args(t)[0]
            value = (
                (defaults.get(name, "") if key != "pilot" or name == "group" else "")
                if f.is_required() or f.default_factory
                else f.default
            )
            spec = dict(
                name=name,
                label=LABELS[name],
                section=SECTIONS.get(model, {}).get(name),
                hint=HINTS.get(name),
                required=f.is_required(),
                value=value if value is not None else "",
                type="text",
                options={},
            )
            if isinstance(t, type) and issubclass(t, BaseModel):
                spec.update(type="group", children=fields(t))
            elif get_origin(t) is list:
                spec["type"] = "list"
                if name == "variants":
                    spec.update(type="repeat", children=fields(Params))
                elif name == "periods":
                    spec.update(type="periods")
                elif name == "strategies":
                    spec.update(type="multiple", options=TEMPLATES)
            elif get_origin(t) is dict:
                spec.update(type="mapping")
            elif name in choices or get_origin(t) is Literal:
                options = choices.get(name, get_args(t))
                spec.update(
                    type="select", options=options if isinstance(options, dict) else {k: k for k in options}
                )
            elif t in (AwareDatetime, datetime):
                spec.update(type="datetime-local")
            elif t in (Decimal, float, int):
                spec.update(type="number", step="1" if t is int else "any")
            elif t is bool:
                spec.update(type="checkbox")
            elif name == "url":
                spec.update(type="url")
            elif name in (
                "prompt",
                "reason",
                "assumption",
                "uncertainty",
                "operations",
                "rights",
                "abort",
                "success",
            ):
                spec.update(type="memo")
            if name == "version":
                spec.update(type="hidden")
            if name == "asset" and t is Decimal:
                spec["label"] = "Limit pro Asset"
            if name == "price" and key == "models":
                spec["label"] = "Preis je Token"
            result.append(spec)
        return result

    return fields(MODELS[key])
