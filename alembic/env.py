import os

from alembic import context
from app.core.db import engine

with engine(os.environ["TARGET_DB"]).connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
