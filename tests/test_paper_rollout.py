"""Characterise rollout blockers. Only tpfix011sandbox, no Compose startup or service changes."""

import json
import subprocess
import sys
from pathlib import Path

from test_paper_sandbox import PROJECT, A, B, transaction, verify
from test_paper_sandbox import pytestmark as pytestmark
from test_paper_sandbox import sandbox as sandbox

from app.core.db import allrows, claim, finish, job, one, sql

IMAGE = "sha256:8e38a83a77a45f7a4250f356c200cc804bf5b7c8505d2686e4a0e512bb4dedf0"


def test_sandbox_image_and_worktree_route_multiple_modes():
    verify()
    identity = subprocess.check_output(
        [
            "docker",
            "image",
            "inspect",
            PROJECT + ":local",
            "--format",
            '{{.Id}} {{if (index .Config "Volumes")}}volumes{{else}}none{{end}}',
        ],
        text=True,
    ).strip()
    assert identity == IMAGE + " none"
    probe = Path(__file__).with_name("paper_rollout_probe.py").read_text("utf8")
    isolated = [
        "docker",
        "run",
        "--pull=never",
        "--rm",
        "-i",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--label",
        "com.docker.compose.project=" + PROJECT,
        "-e",
        "OFFLINE=true",
        "-e",
        "ISOLATED=1",
        "-e",
        "COMPOSE_PROJECT_NAME=" + PROJECT,
        "--entrypoint",
        "python",
        IMAGE,
        "-B",
        "-",
    ]
    for name, cmd in (("image", isolated), ("workspace", [sys.executable, "-B", "-"])):
        result = subprocess.run(cmd, input=probe, text=True, capture_output=True, timeout=30)
        assert result.returncode == 0, result.stderr
        observed = json.loads(result.stdout)
        print(name, observed["build"], observed["revisions"], observed["paper"])
        modes = ["PAPER", "LIVE", "TESTNET"]
        if name == "image":
            scopes = {"legacy": modes}
            assert observed["stream"] == [["PAPER", 1], ["LIVE", 2]]
        else:
            scopes = {"paper": ["PAPER"], "external": ["LIVE", "TESTNET"]}
            print("PAPER release", observed["release"])
            assert observed["stream"] == [["PAPER", 1], "ended"]
        for scope, selected in scopes.items():
            for role in ("gateway", "news", "scheduler"):
                lane = observed[role + "/" + scope]
                assert lane["workers"] == [[role, m] for m in selected]
                checks = [] if role == "scheduler" else [[role, m, True] for m in selected]
                assert lane["checks"] == checks
            assert observed["gateway/" + scope]["tasks"] == ["model"]
            assert set(observed["news/" + scope]["tasks"]) == {"article", "feed"}
        for mode in modes:
            assert observed[mode] == dict(
                selected=mode, read=["PAPER", mode], ready={"ready": True}, health_calls=["PAPER", mode]
            )


INVENTORY = """
    select aid, task, status,
           count(*) as total,
           count(*) filter (where lease <= clock_timestamp()) as due,
           count(*) filter (where lease is null) as invalid
    from jobs
    where task in ('model','check-gateway','feed','article','check-news')
      and (status is null or status not in ('DONE','FAILED','CANCELED'))
    group by aid, task, status
    order by aid, task, status
"""


def test_competing_consumers_can_take_each_others_contracts(sandbox):
    with transaction(sandbox, commit=True) as c:
        job(c, A, "model", dict(id="p", version=1, task="Bericht", refs=[]), "candidate")
        job(c, A, "model", dict(id="p", version=1, news="n", revision=1), "legacy")
        sql(c, "update jobs set created=created-interval '1 minute' where id='candidate'")
        sql(c, "update accounts set enabled=false")
    with transaction(sandbox, commit=True) as first:
        assert claim(first, ["model"])["id"] == "candidate"
        with transaction(sandbox, commit=True) as other:
            assert claim(other, ["model"])["id"] == "legacy"
    with transaction(sandbox) as observer:
        assert allrows(observer, INVENTORY) == [
            dict(aid="a", task="model", status="WORKING", total=2, due=0, invalid=0)
        ]
        assert one(observer, "select count(*) as n from jobs where status='PENDING'") == {"n": 0}


def test_expired_lease_can_be_locked_then_reclaimed(sandbox):
    with transaction(sandbox, commit=True) as c:
        job(c, A, "model", {}, "one")
        previous = claim(c, ["model"])
        sql(c, "update jobs set lease=now()-interval '1 minute'")
    with transaction(sandbox) as handling:
        assert one(handling, "select id from jobs where id='one' for update")
        with transaction(sandbox) as observer:
            assert claim(observer, ["model"]) is None
            assert allrows(observer, INVENTORY)[0]["due"] == 1
    with transaction(sandbox) as successor:
        current = claim(successor, ["model"])
        assert current["attempts"] == 2 and current["token"] != previous["token"]
        finish(successor, previous, "late")
        assert allrows(successor, INVENTORY)[0]["status"] == "WORKING"
        finish(successor, current, "mock")
        assert not allrows(successor, INVENTORY)


def test_empty_snapshot_misses_producer_retries_probes_and_old_accounts(sandbox):
    with transaction(sandbox, commit=True) as producer:
        sql(producer, "insert into accounts(id,mode,current_run) values ('b','PAPER',false)")
        for task in ("feed", "article", "check-news", "check-gateway"):
            job(producer, B, task, {}, task)
        job(producer, A, "model", {}, "retry")
        finish(producer, claim(producer, ["model"]), "mock failure", error=True)
        sql(producer, "update jobs set lease=null where id='article'")
        with transaction(sandbox) as observer:
            assert not allrows(observer, INVENTORY)
    with transaction(sandbox) as observer:
        assert claim(observer, ["model"]) is None
        rows = allrows(observer, INVENTORY)
        assert rows[0] == dict(aid="a", task="model", status="PENDING", total=1, due=0, invalid=0)
        assert [(r["aid"], r["task"], r["invalid"]) for r in rows[1:]] == [
            ("b", "article", 1),
            ("b", "check-gateway", 0),
            ("b", "check-news", 0),
            ("b", "feed", 0),
        ]


def test_sandbox_paper_011_trigger_and_offline_reverse(monkeypatch):
    # Inspect only public metadata in the sandbox. Intercept both directions before any DDL.
    import runpy
    from types import SimpleNamespace

    from test_paper_sandbox import session

    verify()
    migration = runpy.run_path("alembic/versions/011_model_health.py")
    assert (migration["down_revision"], migration["revision"]) == ("010", "011")
    with session() as c:
        definition = one(
            c,
            """select pg_get_functiondef(tgfoid) as ddl
            from pg_trigger where tgrelid='public.docs'::regclass and tgname='docs_role'
              and tgfoid='public.enforce_doc_role()'::regprocedure and tgenabled in ('O','A')""",
        )["ddl"]
    assert definition.count(migration["NEW"]) == 1
    captured = [definition]
    op = migration["op"]
    fake = SimpleNamespace(exec_driver_sql=lambda query: SimpleNamespace(scalar_one=lambda: captured[-1]))
    monkeypatch.setattr(op, "get_bind", lambda: fake)
    monkeypatch.setattr(op, "execute", captured.append)
    migration["downgrade"]()
    assert captured[-1].count(migration["OLD"]) == 1
    migration["upgrade"]()
    assert captured[-1] == definition


def test_inactive_account_still_gets_scheduled_feed(sandbox, monkeypatch):
    from app.modules.portfolio import report
    from app.workers.scheduler import schedule

    monkeypatch.setattr(report, "close_day", lambda *args: None)
    with transaction(sandbox) as c:
        sql(c, "update accounts set enabled=false")
        sql(
            c,
            """insert into docs(aid,kind,id,state,body)
                  values ('a','sources','synthetic','ACTIVE',jsonb_build_object('interval',60))""",
        )
        schedule(c, one(c, "select * from accounts where current_run"))
        assert [r["task"] for r in allrows(c, INVENTORY)] == ["feed"]


def test_two_pulses_look_like_one_consumer(sandbox):
    from app.workers.tasks import pulse

    with transaction(sandbox) as c:
        c.query("create temp table pulses (like public.pulses including indexes) on commit drop")
        for version in ("old", "new"):
            pulse(c, "gateway", dict(version=version))
        assert allrows(c, "select worker,body from pg_temp.pulses") == [
            {"worker": "gateway", "body": {"version": "new"}}
        ]
