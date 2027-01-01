import os
import subprocess

from app.core.config import ROLES
from app.core.db import MODES, engine, secret, sql


def migrate():
    with engine("postgres").connect().execution_options(isolation_level="AUTOCOMMIT") as c:
        sql(c, "select pg_advisory_lock(4159)")
        for role in ROLES:
            if not sql(c, "select 1 from pg_roles where rolname=:r", r=role).scalar():
                key = secret(role)
                assert key.isalnum()
                sql(c, f"create role {role} login password '{key}'")
        for mode in MODES:
            db = mode.lower()
            if not sql(c, "select 1 from pg_database where datname=:d", d=db).scalar():
                sql(c, "create database " + db)
            sql(c, f"revoke all on database {db} from public")
            sql(c, f"grant connect on database {db} to " + ",".join(ROLES))
            subprocess.run(["alembic", "upgrade", "head"], env={**os.environ, "TARGET_DB": mode}, check=True)


if __name__ == "__main__":
    migrate()
