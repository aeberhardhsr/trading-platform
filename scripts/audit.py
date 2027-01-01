import hashlib
import json

from app.core.db import MODES, digest, enc, engine, sql


def verify(c):
    count = 0
    h = hashlib.sha256()
    for r in sql(c, "select * from events order by seq").mappings():
        values = dict(
            id=r["id"],
            kind=r["kind"],
            actor=r["actor"],
            aid=r["aid"],
            mode=r["mode"],
            ver=r["version"],
            ref=r["ref"],
            trace=r["trace"],
            body=enc(r["body"]),
        )
        if digest(values) != r["checksum"]:
            raise ValueError(r["seq"])
        h.update((str(r["seq"]) + r["checksum"]).encode())
        count += 1
    return {"count": count, "checksum": h.hexdigest()}


if __name__ == "__main__":
    for mode in MODES:
        with engine(mode).begin() as c:
            print(mode, json.dumps(verify(c)))
