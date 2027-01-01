"""Keep integration credentials separate from resources, audit and job data."""

from alembic import op

revision = "009"
down_revision = "008"


def upgrade():
    op.execute("""
        create table connection_settings (
            name text primary key,
            worker text not null,
            payload text,
            fingerprint text,
            version integer not null,
            changed timestamptz not null default now()
        );
        alter table connection_settings enable row level security;
        revoke all on connection_settings from public, web, market, news, research, gateway, portfolio, risk, execution, scheduler, watchdog;
        grant select, insert, update on connection_settings to web;
        grant select on connection_settings to execution, gateway, news, watchdog;
        create policy settings_web on connection_settings to web using(true) with check(true);
        create policy settings_worker on connection_settings for select using(worker=current_user);
    """)


def downgrade():
    op.execute("drop table connection_settings")
