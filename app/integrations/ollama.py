"""Ollama endpoints for the local gateway. Probes and chat use the same target."""

import ipaddress
import re
import socket

from app.core.db import Problem, require

DOCKER_HOSTS = ("ollama", "host.docker.internal")
PRIVATE_NETWORKS = tuple(
    ipaddress.ip_network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")
)


def private_address(ip):
    require(
        any(ip in network for network in PRIVATE_NETWORKS),
        "Ollama benötigt eine private Netzwerkadresse. Für den Docker-Host host.docker.internal verwenden.",
    )
    return ip.compressed


def settings(data):
    """Return only fields that can be displayed in the settings form."""
    scheme = data.get("scheme", "http")
    require(scheme in ("http", "https"), "HTTP oder HTTPS wählen")
    host = data.get("host")
    require(isinstance(host, str) and 0 < len(host.strip()) <= 253, "Ollama-Host angeben")
    host = host.strip().lower()
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        require(
            host not in ("localhost", "db", "web", "gateway")
            and not host.endswith((".localhost", ".invalid", ".test"))
            and re.search("[a-z]", host)
            and all(
                re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in host.split(".")
            ),
            "Hostname ohne Protokoll, Port oder Pfad angeben. Für den Docker-Host host.docker.internal verwenden.",
        )
    else:
        require("%" not in host, "IPv6-Adresse ohne Zonenkennung angeben")
        host = private_address(ip)
    port = str(data.get("port", 11434))
    require(re.fullmatch("[0-9]{1,5}", port) and 1 <= int(port) <= 65535, "Port zwischen 1 und 65535 angeben")
    path = data.get("api_path", "/api")
    require(
        isinstance(path, str)
        and len(path) <= 256
        and path.startswith("/")
        and all(
            re.fullmatch(r"[a-zA-Z0-9_.~-]+", part) and part not in (".", "..")
            for part in path.rstrip("/").split("/")[1:]
        ),
        "Ungültiger API-Pfad. Beispiel /ollama/api",
    )
    return dict(scheme=scheme, host=host, port=int(port), api_path=path.rstrip("/") or "/")


def endpoint(values, action):
    target = settings(values)
    host = target["host"]
    port = target["port"]
    scheme = target["scheme"]
    address = host
    if host not in DOCKER_HOSTS:
        # Pin the selected address to prevent a second, different DNS response on connect.
        try:
            ipaddress.ip_address(host)
        except ValueError:
            try:
                answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            except OSError:
                raise Problem("Ollama-Host im Gateway nicht auflösbar. DNS und Hostname prüfen.") from None
            addresses = [private_address(ipaddress.ip_address(answer[4][0])) for answer in answers]
            require(addresses, "Keine private Adresse für den Ollama-Host gefunden")
            address = addresses[0]
    authority = f"[{host}]" if ":" in host else host
    if port != (443 if scheme == "https" else 80):
        authority += f":{port}"
    headers = {"Host": authority}
    if values.get("token"):
        headers["Authorization"] = "Bearer " + values["token"]
    if ":" in address:
        address = f"[{address}]"
    url = f"{scheme}://{address}:{port}{target['api_path'].rstrip('/')}/{action}"
    return url, dict(headers=headers, extensions={"sni_hostname": host}, follow_redirects=False)
