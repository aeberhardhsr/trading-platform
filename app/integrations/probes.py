"""Read-only checks executed by the worker holding the provider key."""

import os
import time
from datetime import timedelta
from urllib.parse import urlsplit, urlunsplit

import httpx

from app.auth.service import require_fresh
from app.core.db import Problem, allrows, job, now, one, require
from app.integrations.broker import Binance
from app.integrations.connections import PROVIDERS, read_connection, summary
from app.integrations.ollama import endpoint as ollama_endpoint
from app.modules.research.research import safe_url


def queue_check(c, central, a, user, data):
    require(user["role"] == "owner", "Eigentümer erforderlich", 403)
    require_fresh(user)
    name = data.get("name")
    require(isinstance(name, str) and 0 < len(name) <= 55, "Ungültige Verbindung")
    provider = "feed" if name.startswith("feed-") else name
    require(provider in PROVIDERS and name != "feed", "Unbekannte Verbindung")
    saved = summary(central).get(name)
    require(
        saved and saved["configured"] and saved["version"] == data.get("version"),
        "Zugang zuerst speichern oder Ansicht aktualisieren",
        409,
    )
    task = "check-" + PROVIDERS[provider][0]
    require(
        not one(
            c,
            """select 1 from jobs where aid=:a and task=:t and body->>'name'=:n
        and created>now()-interval '10 seconds'""",
            a=a["id"],
            t=task,
            n=name,
        ),
        "Bitte vor dem nächsten Test kurz warten",
        429,
    )
    return {"id": job(c, a, task, dict(name=name, version=saved["version"]))}


def public_request(client, url, hosts, token=None):
    host, ip = safe_url(url, hosts)
    parsed = urlsplit(url)
    address = urlunsplit(("https", f"[{ip}]" if ":" in ip else ip, parsed.path, parsed.query, ""))
    headers = {"Host": host}
    if token:
        headers["Authorization"] = "Bearer " + token
    with client.stream(
        "GET" if token else "HEAD",
        address,
        headers=headers,
        extensions={"sni_hostname": host},
        follow_redirects=False,
    ) as response:
        if token or response.status_code >= 500:
            response.raise_for_status()


def check_endpoint(client, provider, values, *, hosts=(), urls=()):
    if provider in ("testnet", "live"):
        info = Binance(provider.upper(), values["api"], values["private"], client).call("GET", "account")
        if info.get("accountType") == "SPOT" and info.get("uid") is not None:
            return "Spot-Konto gelesen. Handelsrechte wurden nicht geprüft."
    elif provider == "openai":
        result = (
            client.get(
                "https://api.openai.com/v1/models", headers={"Authorization": "Bearer " + values["token"]}
            )
            .raise_for_status()
            .json()
        )
        if isinstance(result.get("data"), list):
            return "API-Schlüssel akzeptiert. Modellliste abgerufen."
    elif provider == "ollama":
        url, options = ollama_endpoint(values, "tags")
        result = client.get(url, **options).raise_for_status().json()
        if isinstance(result.get("models"), list):
            return f"Ollama erreichbar. {len(result['models'])} lokale Modelle."
    elif provider == "telegram":
        token = values["token"]
        if all(c.isalnum() or c in "_-:" for c in token):
            result = (
                client.get(
                    f"https://api.telegram.org/bot{token}/getChat", params={"chat_id": values["channel"]}
                )
                .raise_for_status()
                .json()
            )
            if result.get("ok") and result.get("result", {}).get("id") is not None:
                return "Bot und Chat erreichbar. Keine Nachricht versendet."
    elif provider == "hosts":
        names = values["hosts"].splitlines()
        started = time.monotonic()
        for host in names:
            if time.monotonic() - started > 15:
                raise TimeoutError()
            public_request(client, "https://" + host + "/", names)
        return f"{len(names)} Hosts über HTTPS erreichbar."
    elif provider == "feed":
        host = values["host"]
        for url in urls:
            if urlsplit(url).hostname == host and host in hosts:
                public_request(client, url, [host], values["token"])
                return "Hinterlegte Feed-Adresse mit Zugang erreichbar."
        raise ValueError("Keine passende Quelle")
    return None


def run_check(c, a, j):
    # Never log URLs, credentials, provider payloads or exception text.
    def error(message):
        return dict(ok=False, message=message)

    if os.getenv("ISOLATED") != "0":
        return error("Isolierter Testbetrieb. Externe Verbindungen sind gesperrt.")
    if j["attempts"] != 1 or now() - j["created"] > timedelta(seconds=45):
        return error("Prüfauftrag abgelaufen. Bitte erneut testen.")
    name = j["body"]["name"]
    provider = "feed" if name.startswith("feed-") else name
    if PROVIDERS[provider][0] != os.environ["DB_ROLE"]:
        return error("Unzuständiger Dienst.")
    try:
        values = read_connection(name, version=j["body"]["version"])
        if not values:
            return error("Zugang nicht gespeichert.")
        hosts: list[str] = []
        urls: list[str] = []
        if provider == "feed":
            allowed = read_connection("hosts")
            hosts = allowed["hosts"].splitlines() if allowed else []
            urls = [
                r["url"]
                for r in allrows(
                    c,
                    """select body->>'url' as url from docs
             where aid=:a and kind='sources' and state!='ARCHIVED' and body->>'auth'=:alias
             and body->>'cost' is not null and (body->>'cost')::numeric=0 order by created desc""",
                    a=a["id"],
                    alias=name[5:],
                )
            ]
        with httpx.Client(timeout=5, trust_env=False, follow_redirects=False) as client:
            message = check_endpoint(client, provider, values, hosts=hosts, urls=urls)
        if message:
            return dict(ok=True, message=message)
        return error("Unerwartete Antwort. Dienst und Zugang prüfen.")
    except (TimeoutError, httpx.TimeoutException):
        return error("Zeitlimit erreicht. Netzwerk und Dienst prüfen.")
    except httpx.HTTPStatusError as exc:
        return error(f"HTTP {exc.response.status_code}. Zugang und Berechtigungen prüfen.")
    except Problem as exc:
        return error(
            str(exc) if provider == "ollama" else "Prüfung fehlgeschlagen. Zugang und Freigaben prüfen."
        )
    except httpx.RequestError:
        return error("Keine Verbindung. Netzwerk, Ziel und TLS prüfen.")
    except ValueError:
        if provider == "feed":
            return error("Eine kostenfreie Quelle mit dieser Kennung und freigegebenem Host einrichten.")
        return error("Antwort konnte nicht gelesen werden.")
    except Exception:
        return error("Prüfung fehlgeschlagen. Gespeicherte Werte und Freigaben prüfen.")
