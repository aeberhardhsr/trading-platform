from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("""
 grant update on jobs to watchdog;
 create index event_time on events(aid,created desc);
 create index ledger_time on ledger(aid,created desc);
 create index events_scope on events(aid,seq desc);
 create table pilot_drafts(id text primary key, digest text, mode text, created timestamptz default now(), body jsonb, actor text);
 grant select,insert on pilot_drafts to web;
 create function enforce_doc_role() returns trigger language plpgsql as $$
 begin
 if current_user='postgres' then return new; end if;
 if tg_op='UPDATE' and (new.kind<>old.kind or new.aid<>old.aid or new.id<>old.id) then raise exception 'immutable identity';end if;
 if new.kind='alerts'
 or current_user='web' and new.kind in ('risk-groups','bots','strategies','sources','hypotheses','models','demo','approvals','events','releases','review','labels')
 or current_user='portfolio' and new.kind in ('targets','bots','phase')
 or current_user='risk' and new.kind in ('performance','protections')
 or current_user='execution' and new.kind in ('performance','reconciliation','protections','shadow')
 or current_user='news' and new.kind in ('news','events','fetch')
 or current_user='gateway' and new.kind in ('costs','model-runs')
 or current_user='research' and new.kind in ('backtests','review')
 or current_user='scheduler' and new.kind in ('reports','events') then return new;
 end if;
 raise exception 'resource access denied' using errcode='42501';end $$;
 create trigger docs_role before insert or update on docs for each row execute function enforce_doc_role();
 create function queue_guard() returns trigger language plpgsql as $$
 begin
 if current_user='postgres' then return new;end if;
 if tg_op='INSERT' then
 if new.task='notify' or
 current_user='web' and new.task in ('model','replay','sync','cancel','feed','risk','article','cycle') or
 current_user='market' and new.task='cycle' or current_user='portfolio' and new.task='risk' or
 current_user='execution' and new.task='protect' or current_user='scheduler' and new.task in ('feed','replay','model') then return new;
 end if;
 elsif new.task=old.task and new.body=old.body and new.aid=old.aid and new.id=old.id and (
 current_user='web' and new.status='CANCELED' or current_user='risk' and new.task in ('risk','protect') or
 current_user='portfolio' and new.task='cycle' or current_user='gateway' and new.task='model' or
 current_user='execution' and new.task in ('sync','cancel') or current_user='watchdog' and new.task='notify' or
 current_user='research' and new.task='replay' or current_user='news' and new.task in ('article','feed')) then return new;
 end if;
 raise exception 'queue access denied' using errcode='42501';end $$;
 create trigger jobs_role before insert or update on jobs for each row execute function queue_guard();
 create view postings as select aid,ref,asset,owner,amount,created from ledger union all select aid,ref,asset,counterparty,-amount,created from ledger;
 grant select on postings to web,execution,risk;
 """)


def downgrade():
    raise RuntimeError("Restore required")
