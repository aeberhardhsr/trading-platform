"""The web process writes encrypted records. Each worker has only its own key."""

import hashlib
import json
import os
import re

from cryptography.fernet import Fernet

from app.auth.service import require_fresh
from app.core.db import account, allrows, engine, one, require, secret, sql
from app.integrations import ollama
from app.modules.trading.book import pending

# ID, service, display label, public form field descriptions
PROVIDERS = {
    "testnet": ("execution", "Binance Testnet", {"api": "API-Schlüssel", "private": "API-Secret"}),
    "live": ("execution", "Binance Live", {"api": "API-Schlüssel", "private": "API-Secret"}),
    "openai": ("gateway", "OpenAI", {"token": "API-Schlüssel"}),
    "ollama": ("gateway", "Ollama", {"token": "API-Schlüssel"}),
    "telegram": ("watchdog", "Telegram", {"token": "Bot-Token", "channel": "Chat-ID"}),
    "hosts": ("news", "Nachrichtenquellen", {"hosts": "Erlaubte Hosts, einer pro Zeile"}),
    "feed": ("news", "Feed-Zugang", {"host": "Zielhost", "token": "Bearer-Token"}),
}


def domain(value):
    require(
        len(value) <= 253 and re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", value),
        "Vollständigen Hostnamen ohne URL angeben",
    )
    return value


def summary(c):
    records = allrows(
        c,
        "select name, payload is not null as configured,version,changed,fingerprint from connection_settings order by name",
    )
    return {r["name"]: r for r in records}


def decrypt_connection(name, payload, key):
    value = json.loads(Fernet(secret(key).encode()).decrypt(payload.encode()))
    require(value.pop("name") == name, "Verbindungszuordnung ungültig")
    return value


def saved_ollama(c):
    row = one(c, "select payload from connection_settings where name='ollama'")
    if row and row["payload"]:
        return decrypt_connection("ollama", row["payload"], "connections-gateway")
    return {}


def ollama_form(c):
    saved = saved_ollama(c)
    return dict(
        **ollama.settings(saved or {"host": "host.docker.internal"}), has_token=bool(saved.get("token"))
    )


def read_connection(name, version=None):
    # The legacy connection directory is central even for external workers.
    # Keep this exception local to the single settings lookup, never a queue.
    from app.core.db import _engine

    role = os.getenv("DB_ROLE")
    if role in ("gateway", "news") and os.getenv("WORKER_SCOPE") == "external":
        provider = "feed" if name.startswith("feed-") else name
        require(provider in PROVIDERS and PROVIDERS[provider][0] == role, "Fremde Verbindung", 403)
        directory = _engine(role, "PAPER")
    else:
        directory = engine()
    with directory.begin() as c:
        row = one(c, "select payload,version from connection_settings where name=:n", n=name)
    if not row:
        return None  # Existing installations can still read their original key files.
    require(version is None or row["version"] == version, "Zugang geändert", 409)
    if not row["payload"]:
        raise FileNotFoundError("Verbindung entfernt")
    return decrypt_connection(name, row["payload"], "connections")


def save_connection(c, user, data):
    require(user["role"] == "owner", "Eigentümer erforderlich", 403)
    require_fresh(user)
    kind = data["provider"]
    require(kind in PROVIDERS, "Unbekannter Dienst")
    worker, _, fields = PROVIDERS[kind]
    name = kind
    if kind == "feed":
        alias = data["alias"].strip()
        require(re.fullmatch("[a-zA-Z0-9_-]{1,50}", alias), "Ungültige Kennung")
        name = "feed-" + alias
    sql(c, "select pg_advisory_xact_lock(843715)")
    existing = summary(c).get(name, {})
    version = existing.get("version", 0)
    require(data.get("version") == version, "Verbindung geändert. Ansicht neu laden", 409)
    removing = data.get("remove") is True
    payload = fingerprint = None
    if removing:
        require(existing.get("configured"), "Keine gespeicherte Verbindung")
    else:
        values = ollama.settings(data) if kind == "ollama" else {}
        for field in fields:
            value = data.get(field, "")
            if kind == "ollama" and field == "token":
                clear = data.get("clear_token") in (True, "on")
                require(not (clear and value), "Schlüssel ersetzen oder entfernen wählen")
                if not value and not clear:
                    old = saved_ollama(c)
                    if old.get("token"):
                        require(
                            ollama.settings(old) == values,
                            "Ziel geändert. API-Schlüssel erneut eingeben oder entfernen.",
                        )
                        value = old["token"]
                if not value:
                    continue
                require(values["scheme"] == "https", "Für einen Ollama-API-Schlüssel HTTPS wählen")
            require(
                isinstance(value, str) and 0 < len(value.strip()) <= 4096, "Verbindungsdaten unvollständig"
            )
            value = value.strip()
            if field == "hosts":
                value = "\n".join(
                    dict.fromkeys(domain(h.strip().lower()) for h in value.splitlines() if h.strip())
                )
            elif field == "host" and kind == "feed":
                value = domain(value.lower())
            else:
                require(
                    value.isascii() and value.isprintable() and " " not in value, "Ungültige Zugangsdaten"
                )
            values[field] = value
        if worker == "execution":
            fingerprint = hashlib.sha256(values["api"].encode()).hexdigest()
        key = secret("connections-" + worker)
        payload = Fernet(key.encode()).encrypt(json.dumps(dict(name=name, **values)).encode()).decode()
    if worker == "execution":
        with engine(kind.upper()).begin() as target:
            a = account(target)
            require(
                not a["enabled"]
                and not pending(target, a)
                and not one(
                    target,
                    "select 1 from ledger where aid=:a and asset<>'USDT' group by asset having sum(amount)<>0",
                    a=a["id"],
                ),
                "Aktives Konto, offene Aufträge oder Bestände verhindern die Änderung",
                409,
            )
            # Retire previous approval before switching credentials. Even if the
            # following write fails, the old account cannot resume automatically.
            if a["policy"]:
                sql(
                    target,
                    "update accounts set policy=policy-'fingerprint',sync=null,version=version+1 where current_run",
                )
    sql(
        c,
        """insert into connection_settings(name,worker,payload,fingerprint,version)
        values(:n,:w,:p,:f,:v) on conflict(name) do update set payload=excluded.payload,
        fingerprint=excluded.fingerprint,version=excluded.version,changed=now()""",
        n=name,
        w=worker,
        p=payload,
        f=fingerprint,
        v=version + 1,
    )
    return dict(provider=name, configured=not removing, version=version + 1)
