"""Run isolated acceptance suites only. Normal operation is managed by Compose."""

import os
import subprocess
import sys
from pathlib import Path


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "test-integration"
    lab = {"preflight", "test-load", "test-soak", "benchmark"}
    browser = {"test-e2e", "qa-down"}
    if cmd not in lab | browser | {"test-integration", "test-restore"}:
        raise SystemExit("Unbekannte Testsuite")
    project = "tplab27" if cmd in lab else "tpe2e28" if cmd in browser else "tpqa27"
    folder = Path(".secrets") / project
    os.environ.update(
        APP_HOST="127.0.0.1",
        APP_PORT="18444",
        PUBLIC_ORIGIN="",
        PUBLIC_FEEDS="0",
        OFFLINE="true",
        ISOLATED="1",
        RUN_AS=str(os.getuid()) if hasattr(os, "getuid") else "10001",
    )

    def dc(*args):
        subprocess.run(["docker", "compose", "-p", project, *args], check=True)

    if cmd == "qa-down":
        dc("down")
    elif cmd == "test-e2e":
        dc("up", "--build", "-d", "--wait")
        subprocess.run([sys.executable, "tests/browser.py"], check=True)
    else:
        dc("up", "--build", "-d", "--wait", "db")
        dc("run", "--no-deps", "--rm", "migrate")
        if cmd == "test-restore":
            from scripts.archive import exercise

            exercise(project, folder)
        elif cmd in ("test-load", "test-soak", "preflight", "benchmark"):
            dc("run", "--no-deps", "--rm", "migrate", "python", "-m", "scripts.measure", cmd)
        else:
            out = Path("test-results").resolve()
            out.mkdir(exist_ok=True)
            dc(
                "run",
                "--no-deps",
                "--rm",
                "-v",
                str(out) + ":/results",
                "migrate",
                "python",
                "-m",
                "pytest",
                "-q",
                "--junitxml=/results/junit.xml",
                "--disable-socket",
                "--allow-hosts=db,127.0.0.1",
                "--allow-unix-socket",
                *sys.argv[2:],
            )


if __name__ == "__main__":
    main()
