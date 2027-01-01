import os

from alembic import op

revision = "001"
down_revision = None


def upgrade():
    mode = os.environ["TARGET_DB"]
    assert mode in ("TESTNET", "LIVE")
    op.execute(f"""
 create extension if not exists timescaledb;
 create table accounts(id text primary key,mode text not null check(mode='{mode}'), current_run bool default true,enabled bool default false,version int default 1, state text default 'STARTING',reason text default 'Erststart',since timestamptz default now(), hard bool default false,policy jsonb not null default '{{
   "cap":"0","reserve":"0","percent":"0","buffer":"0","asset":"0","cluster":"0",
   "fee":"0.001","deviation":"0.01","max_age": 60,"filter_age": 86400,"spread":"0.01",
   "drift": 2,"loss":"0","drawdown":"0","protection":"STOP_LOSS_LIMIT","public": false
 }}',sync timestamptz, sender bigint default 0);
 create unique index current_account on accounts(current_run) where current_run;
 insert into accounts(id,mode,state,reason) values('{mode.lower()}-01','{mode}','PAUSED','Zugang und Kontolimiten einrichten');
 create table control(singleton boolean primary key check(singleton),mode text not null default 'TESTNET' check(mode in ('TESTNET','LIVE')),generation bigint default 1);
 insert into control(singleton) values(true);
 create table users(name text primary key,role text not null,password text not null,mfa text not null,recovery text,enabled boolean default true,last_step bigint default 0,timezone text not null default 'UTC');
 create table sessions(token text primary key,name text references users,csrf text,mfa_at timestamptz default now(),expires timestamptz default now()+interval '8 hours');
 create table failures(ip text,created timestamptz default now());
 create table commands(scope text primary key,hash text,response jsonb);
 create table events(seq bigserial primary key,id text unique,aid text references accounts,mode text,version int,kind text,actor text,ref text,trace text,body jsonb,checksum text,created timestamptz default clock_timestamp());
 create index event_search on events(aid,kind,seq desc);
 create index event_ref on events(aid,ref);
 create table jobs(id text primary key,aid text references accounts,task text,body jsonb,result jsonb,status text default 'PENDING',created timestamptz default now(),lease timestamptz default now(),attempts int default 0,token text);
 create index queue on jobs(task,status,lease);
 create table docs(aid text references accounts,kind text,id text,body jsonb,state text,version int default 1,created timestamptz default clock_timestamp(),primary key(aid,kind,id));
 create unique index bot_name on docs(aid,(lower(body->>'name'))) where kind='bots';
 create table ticks(symbol text,frame text,stamp timestamptz,revision int,seen timestamptz default clock_timestamp(),body jsonb,primary key(symbol,frame,stamp,revision));
 select create_hypertable('ticks','stamp');
 create table markets(symbol text primary key,body jsonb,seen timestamptz,filters_at timestamptz,gap boolean default true);
 create table orders(id text primary key,aid text references accounts,origin text,side text check(side in ('BUY','SELL')),symbol text,qty numeric check(qty>0),price numeric check(price>0),filled numeric default 0 check(filled>=0 and filled<=qty),reserved numeric check(reserved>=0),state text,reason text,plan jsonb,seal text,version int,expires timestamptz,created timestamptz default clock_timestamp(),sent timestamptz,answered timestamptz,closed timestamptz,unique(aid,origin));
 create index active_orders on orders(aid,state);
 create table fills(aid text references accounts,symbol text,trade text,oid text references orders,qty numeric,price numeric,fee numeric,asset text,rate numeric,created timestamptz default clock_timestamp(),primary key(aid,symbol,trade));
 create table ledger(seq bigserial primary key,aid text references accounts,ref text,asset text,owner text,counterparty text,amount numeric,kind text,trace text,created timestamptz default clock_timestamp(),unique(aid,ref,owner,asset,kind));
 create index balances on ledger(aid,owner,asset);
 create table pulses(worker text primary key,seen timestamptz,body jsonb);
 revoke create on schema public from public;
 grant usage on schema public to web,market,news,research,gateway,portfolio,risk,execution,scheduler,watchdog;
 grant usage on all sequences in schema public to web,market,news,research,gateway,portfolio,risk,execution,scheduler,watchdog;
 grant select on accounts,markets,ticks,docs,events,jobs,orders,ledger,fills,pulses to web,market,news,research,gateway,portfolio,risk,execution,scheduler,watchdog;
 grant insert on events,jobs to web,market,news,research,gateway,portfolio,risk,execution,scheduler,watchdog;
 grant insert,update on pulses to web,market,news,research,gateway,portfolio,risk,execution,scheduler,watchdog;
 grant select,insert,update,delete on sessions,failures,users to web;
 grant select,insert,update on control,commands to web;
 grant insert,update on docs to web,news,research,gateway,portfolio,risk,execution,scheduler,watchdog,market;
 grant update on accounts to web,execution;
 grant insert on accounts to web,execution;
 grant update(state,reason,since,hard) on accounts to portfolio,risk,market,watchdog,scheduler;
 grant update(id) on accounts to news,research,gateway;
 grant update on jobs to web,risk,execution,news,research,portfolio,scheduler,gateway;
 grant insert on ticks to market;
 grant insert,update on markets to market;
 grant insert on orders to risk;
 grant update on orders to execution;
 grant update(state,reason,reserved,closed) on orders to web,risk,portfolio,watchdog;
 grant insert on fills to execution;
 grant insert on ledger to execution,risk;
 """)


def downgrade():
    raise RuntimeError("Restore required")
