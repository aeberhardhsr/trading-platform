from alembic import op

revision = "006"
down_revision = "005"


def upgrade():
    op.execute("grant update(state,reason,reserved,closed) on orders to market")


def downgrade():
    op.execute("revoke update(state,reason,reserved,closed) on orders from market")
