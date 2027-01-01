"""Allow only the designated credential holder to run each connection check."""

from alembic import op

revision = "010"
down_revision = "009"

# Preserve 002's rules for unrelated tasks, including web cancellation.
GUARD = """
 create or replace function queue_guard() returns trigger language plpgsql as $$
 begin
 if current_user='postgres' then return new;end if;
 if tg_op='INSERT' then
 if new.task='notify' or
 current_user='web' and new.task in ('model','replay','sync','cancel','feed','risk','article'{checks}) or
 current_user='market' and new.task='cycle' or current_user='portfolio' and new.task='risk' or
 current_user in ('execution','risk') and new.task='protect' or current_user='scheduler' and new.task in ('feed','replay','model') then return new;
 end if;
 elsif new.task=old.task and new.body=old.body and new.aid=old.aid and new.id=old.id and (
 current_user='web' and new.status='CANCELED' or current_user='risk' and new.task in ('risk','protect') or
 current_user='portfolio' and new.task='cycle' or current_user='gateway' and new.task='model' or
 current_user='execution' and new.task in ('sync','cancel') or current_user='watchdog' and new.task='notify' or
 {worker}current_user='research' and new.task='replay' or current_user='news' and new.task in ('article','feed')) then return new;
 end if;
 raise exception 'queue access denied' using errcode='42501';end $$;
"""


def upgrade():
    op.execute(
        GUARD.format(
            checks=",'check-execution','check-news','check-gateway','check-watchdog'",
            worker="(current_user in ('execution','news','gateway','watchdog') and new.task='check-'||current_user) or ",
        )
    )


def downgrade():
    op.execute(GUARD.format(checks="", worker=""))
