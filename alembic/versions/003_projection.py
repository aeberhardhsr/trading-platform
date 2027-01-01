from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("""
 create table account_balances(aid text references accounts,asset text,owner text,qty numeric not null,flows numeric not null,primary key(aid,asset,owner));
 create function ledger_projection() returns trigger language plpgsql security definer set search_path=public,pg_temp as $$
 begin
 insert into account_balances
 select aid,asset,owner,sum(amount),sum(case when kind='flow' then amount else 0 end)
 from (
 select aid,asset,owner,amount,kind from changes
 union all select aid,asset,counterparty,-amount,kind from changes where counterparty not in ('exchange','external')
 ) t group by aid,asset,owner order by aid,asset,owner
 on conflict(aid,asset,owner) do update set qty=account_balances.qty+excluded.qty,flows=account_balances.flows+excluded.flows;
 return null;
 end $$;
 create trigger project after insert on ledger referencing new table as changes for each statement execute function ledger_projection();
 insert into account_balances select aid,asset,owner,sum(amount),sum(case when kind='flow' then amount else 0 end) from (
 select aid,asset,owner,amount,kind from ledger
 union all select aid,asset,counterparty,-amount,kind from ledger where counterparty not in ('exchange','external')
 ) t group by aid,asset,owner;
 grant select on account_balances to web,risk,execution,portfolio,research,watchdog,scheduler;
 """)


def downgrade():
    raise RuntimeError("Restore required")
