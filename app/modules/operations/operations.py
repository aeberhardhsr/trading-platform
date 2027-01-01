from app.core.db import allrows, now, sql


def metrics(c, a):
    rows = []

    def add(name, service, unit, value, threshold):
        rows.append(dict(metric=name, service=service, unit=unit, measured=value, limit=threshold, at=now()))

    for m in allrows(c, "select * from quotes_current"):
        add(
            m["symbol"] + " Kursalter",
            "market",
            "s",
            (now() - m["seen"]).total_seconds(),
            a["policy"].get("max_age"),
        )
        add(m["symbol"] + " Datenlücke", "market", "Anzahl", int(m["gap"]), 0)
    add("Abgleich", "execution", "s", (now() - a["sync"]).total_seconds() if a["sync"] else None, 120)
    add("PostgreSQL", "db", "Byte", sql(c, "select pg_database_size(current_database())").scalar(), None)
    add(
        "Jobfehler",
        "scheduler",
        "Anzahl",
        sql(c, "select count(*) from jobs where status='FAILED' and aid=:a", a=a["id"]).scalar(),
        0,
    )
    add(
        "Reservierungen",
        "risk",
        "USDT",
        sql(
            c, "select coalesce(sum(reserved),0) from orders where aid=:a and side='BUY'", a=a["id"]
        ).scalar(),
        a["policy"].get("cap"),
    )
    add(
        "Versand",
        "execution",
        "ms",
        sql(
            c,
            "select max(extract(epoch from (answered-sent))*1000) from orders where aid=:a and sent>now()-interval '1 hour'",
            a=a["id"],
        ).scalar(),
        None,
    )
    for p in allrows(c, "select * from pulses"):
        add("Heartbeat", p["worker"], "s", (now() - p["seen"]).total_seconds(), 30)
    return rows
