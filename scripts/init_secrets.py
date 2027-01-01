"""Initialise per-role bind mounts before PostgreSQL starts. Never rotate existing keys."""

import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet

from app.core.config import ROLES


def provision(root: Path, uid: int):
    os.umask(0o077)

    def private(path, value):
        if not path.exists():
            with path.open("xb") as f:
                f.write(value)
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError(f"Ungültige Schlüsseldatei {path.name}")
        path.chmod(0o600)
        os.chown(path, uid, -1)
        return path.read_bytes()

    if any(p.is_symlink() for p in root.rglob("*")):
        raise RuntimeError("Keine Verweise im Schlüsselverzeichnis")
    for folder in [root, *(root / name for name in [*ROLES, "postgres"])]:
        folder.mkdir(exist_ok=True)
        folder.chmod(0o700)
        os.chown(folder, uid, -1)
    for role in [*ROLES, "postgres"]:
        admin = root / "postgres" / role
        target = root / role / role
        value = private(target, admin.read_bytes() if admin.exists() else secrets.token_hex(24).encode())
        if private(admin, value) != value:
            raise RuntimeError(f"Abweichende Zugangsdaten für {role}")
    private(root / "web" / "fernet", Fernet.generate_key())
    for role in ("execution", "gateway", "watchdog", "news"):
        role_path = root / role / "connections"
        web_path = root / "web" / ("connections-" + role)
        key = private(role_path, web_path.read_bytes() if web_path.exists() else Fernet.generate_key())
        if private(web_path, key) != key:
            raise RuntimeError(f"Abweichender Verbindungsschlüssel für {role}")
    # PostgreSQL sees only its own password. The parent outside this mount is private.
    pgdir = root / "pginit"
    pgdir.mkdir(exist_ok=True)
    pgdir.chmod(0o755)
    dest = pgdir / "password"
    password = (root / "postgres" / "postgres").read_bytes()
    if not dest.exists() or dest.read_bytes() != password:
        dest.write_bytes(password)
    dest.chmod(0o444)


if __name__ == "__main__":
    provision(Path("/keys"), int(os.environ["RUN_AS"]))
