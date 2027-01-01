"""Offline host-side backup. Only restore into a fresh, network-isolated DB."""

import argparse
import datetime
import io
import json
import secrets
import subprocess
import time
import zipfile
from pathlib import Path

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def command(project, *args, input=None):
    return subprocess.run(
        ["docker", "compose", "-p", project, *args], input=input, stdout=subprocess.PIPE, check=True
    ).stdout


def pg(project, *args, input=None):
    return command(project, "exec", "-T", "db", *args, input=input)


def query(project, db, sql):
    return (
        pg(project, "psql", "-U", "postgres", "-XAt", "-v", "ON_ERROR_STOP=1", "-d", db, "-c", sql)
        .decode()
        .strip()
    )


def backup(project, directory, keys):
    now = datetime.datetime.now(datetime.timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%S%f")
    key = keys / "backup.key"
    if not key.exists():
        key.write_bytes(AESGCM.generate_key(bit_length=256))
        key.chmod(0o600)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as f:
        f.writestr("created", now.isoformat())
        for path in [
            "docker-compose.yml",
            "Dockerfile",
            "requirements.txt",
            "alembic.ini",
            ".env.example",
            "package.json",
            "package-lock.json",
        ]:
            f.write(path)
        for folder in ("alembic", "app", "frontend", "scripts"):
            for path in Path(folder).rglob("*"):
                if path.is_file() and "__pycache__" not in str(path):
                    f.write(path)
        for db in ("paper", "testnet", "live"):
            f.writestr(db + ".dump", pg(project, "pg_dump", "-U", "postgres", "-Fc", db))
    salt = secrets.token_bytes(12)
    directory.mkdir(parents=True, exist_ok=True)
    dest = directory / (stamp + ".backup")
    dest.write_bytes(salt + AESGCM(key.read_bytes()).encrypt(salt, buf.getvalue(), b"alpina-v1"))
    return dest


def restore(source, key, probe=False):
    start = time.monotonic()
    payload = source.read_bytes()
    data = io.BytesIO(AESGCM(key.read_bytes()).decrypt(payload[:12], payload[12:], b"alpina-v1"))
    project = "tprestore" + secrets.token_hex(5)
    print("Isoliertes Wiederherstellungsprojekt", project, flush=True)
    from app.core.config import ROLES

    command(project, "up", "--build", "-d", "--wait", "db")
    for role in ROLES:
        query(project, "postgres", "create role " + role)
    with zipfile.ZipFile(data) as f:
        created = datetime.datetime.fromisoformat(f.read("created").decode())
        gap = (datetime.datetime.now(datetime.timezone.utc) - created).total_seconds()
        for db in ("paper", "testnet", "live"):
            query(project, "postgres", "create database " + db)
            query(project, db, "create extension if not exists timescaledb")
            query(project, db, "select timescaledb_pre_restore()")
            pg(
                project,
                "pg_restore",
                "-U",
                "postgres",
                "--exit-on-error",
                "-d",
                db,
                input=f.read(db + ".dump"),
            )
            query(project, db, "select timescaledb_post_restore()")
            query(
                project,
                db,
                """begin;
    update accounts set enabled=false,state='RECOVERING',hard=true,sync=null,reason='Restore - Abgleich erforderlich';
    update orders set state='VOID',reserved=0,reason='Restore' where state='RESERVED';
    update orders set state='UNKNOWN' where state in ('SENDING','CANCEL_PENDING');
    update jobs set status='QUARANTINE' where status in ('PENDING','WORKING');
    delete from sessions;
    update control set mode='PAPER',generation=generation+1;
    commit;""",
            )
            assert query(project, db, "select count(*) from accounts where enabled or not hard") == "0"
            assert (
                query(project, db, "select count(*) from orders where state in ('RESERVED','SENDING')") == "0"
            )
            if probe and db == "paper":
                assert (
                    query(project, db, "select state from orders where origin='restore-probe'") == "UNKNOWN"
                )
                assert query(project, db, "select sum(amount) from ledger where ref='restore-probe'") == "100"
    if probe:
        # The decryption key is held separately from the database backup.
        probe_key = key.parent / "gateway" / "connections"
        blob = query(project, "paper", "select payload from connection_settings where name='restore-probe'")
        assert Fernet(probe_key.read_bytes()).decrypt(blob.encode()) == b"isolated-connection-check"
        command(project, "run", "--no-deps", "--rm", "migrate", "python", "-m", "scripts.restore_probe")
    duration = time.monotonic() - start
    print(
        json.dumps(
            dict(
                project=project,
                created=created.isoformat(),
                age_at_restore_s=gap,
                restore_s=duration,
                locked=True,
            )
        )
    )
    if probe:
        assert gap < 300 and duration < 3600
        command(project, "down", "--volumes")


def exercise(project, keys):
    assert project == "tpqa27"
    query(
        project,
        "paper",
        """update accounts set current_run=false where current_run;
 insert into accounts(id,mode) values('paper-restore-probe','PAPER') on conflict(id) do update set current_run=true;
 insert into orders(id,aid,origin,side,symbol,qty,price,reserved,state,filled,plan) select 'restore-probe',id,'restore-probe','BUY','BTCUSDT',1,10,10,'SENDING',0,'{"parts":{"b":"1"},"reference":"10","reserved":"10"}' from accounts where current_run on conflict do nothing;
 insert into ledger(aid,ref,asset,owner,counterparty,amount,kind) select id,'restore-probe','USDT','cash','external',100,'flow' from accounts where current_run on conflict do nothing;""",
    )
    probe = (
        Fernet((keys / "gateway" / "connections").read_bytes()).encrypt(b"isolated-connection-check").decode()
    )
    query(
        project,
        "paper",
        f"""insert into connection_settings(name,worker,payload,version)
        values('restore-probe','gateway','{probe}',1)
        on conflict(name) do update set payload=excluded.payload""",
    )
    path = backup(project, Path(".runtime"), keys)
    restore(path, keys / "backup.key", True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("backup", "restore"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    project = json.loads(subprocess.check_output(["docker", "compose", "config", "--format", "json"]))["name"]
    folder = Path(".secrets") / project
    if args.action == "backup":
        print(backup(project, args.path, folder))
    else:
        restore(args.path, folder / "backup.key")
