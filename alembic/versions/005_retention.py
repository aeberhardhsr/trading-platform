from alembic import op

revision = "005"
down_revision = "004"


def upgrade():
    op.execute("""
 create function retention_guard() returns trigger language plpgsql as $$
 begin
 if current_user='web' and new.kind='news' and (tg_op<>'UPDATE' or new.body<>old.body-'text' or new.state<>old.state or new.version<>old.version) then raise exception 'retention only';end if;
 return new; end $$;
 create trigger news_retention before insert or update on docs for each row execute function retention_guard();
 """)
    op.execute("""do $$ declare definition text;begin
 select pg_get_functiondef('enforce_doc_role()'::regprocedure) into definition;
 execute replace(definition,'''releases'',''review'',''labels''','''releases'',''review'',''labels'',''fx'',''news''');
 end $$""")


def downgrade():
    raise RuntimeError("Restore required")
