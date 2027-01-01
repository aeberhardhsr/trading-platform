"""Allow gateway to maintain model health without changing other document boundaries."""

from alembic import op

revision = "011"
down_revision = "010"

OLD = "current_user='gateway' and new.kind in ('costs','model-runs')"
NEW = "current_user='gateway' and new.kind in ('costs','model-runs','model-health')"


def _replace(old, new):
    definition = (
        op.get_bind()
        .exec_driver_sql("select pg_get_functiondef('enforce_doc_role()'::regprocedure)")
        .scalar_one()
    )
    if definition.count(old) != 1:
        raise RuntimeError("Unexpected enforce_doc_role definition; migration stopped")
    op.execute(definition.replace(old, new))


def upgrade():
    _replace(OLD, NEW)


def downgrade():
    _replace(NEW, OLD)
