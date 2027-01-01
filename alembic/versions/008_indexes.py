"""Avoid scanning historical accounts and unrelated cash flows in the order path."""

from alembic import op

revision = "008"
down_revision = "007"


def upgrade():
    op.execute("create index ledger_account_seq on ledger (aid,seq desc)")
    op.execute(
        "create index ledger_turnover on ledger (aid,owner,created) include (amount) where kind='trade'"
    )
    op.execute(
        "create index docs_bot_market on docs (aid,(body->>'symbol'),(body->>'frame')) where kind='bots'"
    )
    op.execute("create index queue_active on jobs (task,created) where status in ('PENDING','WORKING')")


def downgrade():
    for index in ("queue_active", "docs_bot_market", "ledger_turnover", "ledger_account_seq"):
        op.execute("drop index " + index)
