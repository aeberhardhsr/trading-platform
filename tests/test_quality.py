import pytest

from app.core.db import Problem, docs, engine
from app.modules.research.quality import evaluate, report
from app.modules.research.research import article


def test_evidence(db):
    with engine().begin() as c:
        for i in range(4):
            article(c, db, dict(source=str(i), external="n", text="BTC", license="LOCAL"))
        cluster = docs(c, db, "events")[0]
        assert cluster["state"] == "UNCONFIRMED" and cluster["body"]["asset"] == "UNRESOLVED"
        form = dict(
            version=4,
            state="CONFIRMED",
            reason="Klassifikation",
            direction="UNKNOWN",
            asset="BTC",
            evidence=cluster["body"]["evidence"],
            relevant=True,
            critical=True,
            relevance=1,
            sentiment=0,
        )
        for bad in (form, dict(form, evidence=["fake.1"])):
            with pytest.raises(Problem):
                evaluate(c, db, cluster["id"], bad, "Owner")
        ref = article(c, db, dict(source="B", external="n2", text="Originalbeleg", license="LOCAL"))
        form["evidence"].append(ref["id"] + ".1")
        confirmed = evaluate(c, db, cluster["id"], form, "Owner")
        assert confirmed["state"] == "CONFIRMED"
        assert report(c, db)["missed"] == 1 and report(c, db)["missed_critical"] == 1
        assert confirmed["body"]["scoring"]["version"] == "v1"
        withdrawn = evaluate(
            c, db, cluster["id"], dict(form, version=5, state="RETRACTED", reason="Widerruf"), "Owner"
        )
        assert withdrawn["state"] == "RETRACTED" and report(c, db)["n"] == 2
