import collections
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

P = pathlib.Path
root = P("docs/implementation")
spec = P("docs/requirements/Trading_Plattform_Requirements.md").read_text("utf8")
rows = [line.split("|") for line in spec.splitlines() if re.match(r"^\| [A-Z]+-\d+ \|", line)]
expected = {r[1].strip(): r[3].strip() for r in rows}
assert len(rows) == len(expected) == 184
assert list(collections.Counter(x.split("-")[0] for x in expected).values()) == [
    6,
    6,
    8,
    7,
    7,
    9,
    6,
    8,
    11,
    9,
    6,
    9,
    5,
    8,
    10,
    5,
    7,
    6,
    10,
    10,
    7,
    24,
]
f = root / "traceability.json"


def save(data):
    f.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", "utf8")
    (root / "TRACEABILITY.md").write_text(
        "# Abnahme\n\nID | Stand | Prüfung | Test | Kriterium | Offen\n---|---|---|---|---|---\n"
        + "".join(
            " | ".join(str(d[x]) for x in ("id", "status", "result", "test", "criterion", "pending")).rstrip()
            + "\n"
            for d in data
        ),
        "utf8",
    )


if __name__ == "__main__":
    if "--init" in sys.argv and not f.exists():
        save(
            [
                dict(
                    id=i,
                    criterion=c,
                    status="OFFEN",
                    result="NICHT_GEPRUEFT",
                    test="",
                    paths=[],
                    pending="Implementierung",
                    command="",
                    environment="",
                    evidence="",
                )
                for i, c in expected.items()
            ]
        )
    else:
        data = json.loads(f.read_text("utf8"))
        assert len(data) == 184 and {d["id"]: d["criterion"] for d in data} == expected
        failures = []
        current = ET.parse("test-results/junit.xml") if "--current" in sys.argv else None
        for d in data:
            assert d["status"] in ("OFFEN", "TEILWEISE", "IMPLEMENTIERT")
            assert d["result"] in ("BESTANDEN", "BLOCKIERT", "NICHT_GEPRUEFT", "FEHLGESCHLAGEN")
            for record in d.get("additional", []):
                path = P(record["file"])
                assert path.is_file() and record["command"], d["id"]
                if path.name == "results.json":
                    browser = json.loads(path.read_text("utf8"))
                    assert (
                        browser["widths"] == [360, 1440]
                        and len(set(browser["pages"])) == 20
                        and "/settings" in browser["pages"]
                        and "/models" not in browser["pages"]
                        and set(browser["settings_tabs"])
                        == {"mode", "timezone", "models", "security", "connections", "emergency"}
                        and browser["chart_cursor"]
                        and browser["isolated_connection_check"]
                        and browser["modal_close_centered"]
                        and browser["crud_toasts"]
                        and browser["mfa_step_up"]
                        and browser["device_change"]
                        and browser["session_expiry_stream"]
                        and not browser["errors"]
                    )
                if path.name == "restore.json":
                    assert json.loads(path.read_text("utf8"))["locked"]
            assert d["paths"] and all(P(x.split(":")[0]).is_file() for x in d["paths"]), d["id"]
            for path in d["paths"]:
                file, _, func = path.partition(":")
                assert not func or "def " + func + "(" in P(file).read_text("utf8"), path
            t, n = d["test"].split("::")
            assert d["command"] and n and "def " + n + "(" in P(t).read_text("utf8"), d["id"]
            if current is not None:
                executed = [
                    case
                    for case in current.iter("testcase")
                    if case.attrib["name"].split("[")[0] == n
                    and case.attrib["classname"].split(".")[-1] == P(t).stem
                ]
                assert executed and all(len(case) == 0 for case in executed), (
                    d["id"],
                    "aktueller Lauf fehlt oder fehlgeschlagen",
                )
            if d["result"] == "BESTANDEN":
                assert (
                    d["environment"]
                    and d["status"] == "IMPLEMENTIERT"
                    and (
                        cases := [
                            x
                            for x in ET.parse(d["evidence"]).iter("testcase")
                            if x.attrib.get("name", "").split("[")[0] == n
                            and x.attrib.get("classname", "").split(".")[-1] == P(t).stem
                        ]
                    )
                    and all(len(x) == 0 for x in cases)
                ), d["id"]
            else:
                assert d["pending"]
                failures.append(d["id"])
        print(collections.Counter(d["result"] for d in data))
        if failures and "--complete" in sys.argv:
            raise SystemExit("Abnahme offen " + ", ".join(failures))
