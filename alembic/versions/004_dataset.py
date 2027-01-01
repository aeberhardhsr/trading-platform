from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    op.execute("""
 create function current_account_id() returns text stable language sql as 'select id from accounts where current_run';
 alter table markets add column aid text;
 update markets set aid=current_account_id();
 alter table markets alter column aid set default current_account_id();
 alter table markets drop constraint markets_pkey;
 alter table markets add primary key(aid,symbol);
 alter table ticks add column aid text;
 update ticks set aid=current_account_id();
 alter table ticks alter column aid set default current_account_id();
 alter table ticks drop constraint ticks_pkey;
 alter table ticks add primary key(aid,symbol,frame,stamp,revision);
 create view quotes_current as select * from markets where aid=current_account_id();
 create view candles_current as select * from ticks where aid=current_account_id();
 grant select on quotes_current,candles_current to web,market,news,research,gateway,portfolio,risk,execution,scheduler,watchdog;
 """)


def downgrade():
    raise RuntimeError("Restore required")
