"""Run browser journeys on an isolated loopback server. No user database or live APIs."""

import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run():
    for service, script in (
        ("prayagraj", "browser_reference.py"),
        ("fixture", "browser.py"),
    ):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(
                os.environ,
                DATABASE=str(Path(tmp) / "browser.db"),
                SERVICE=service,
                LIVE_AI="false",
                REQUIRE_ACCOUNT="false",
                HOSTED="false",
                SECURE_COOKIE="false",
                APPROVED_PACK_SHA256="",
                ORIGINS="http://127.0.0.1:8000",
                PYTHONUTF8="1",
            )
            server = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "backend.main:app",
                    "--no-access-log",
                    "--log-level",
                    "warning",
                    "--ws-max-size",
                    "131072",
                ],
                env=env,
                cwd=ROOT,
            )
            try:
                for _ in range(150):
                    if server.poll() is not None:
                        raise RuntimeError("Server startup failed")
                    try:
                        with urllib.request.urlopen(
                            "http://127.0.0.1:8000/ready", timeout=1
                        ) as r:
                            if r.status == 200:
                                break
                    except OSError:
                        time.sleep(0.2)
                else:
                    raise TimeoutError("Server not ready")
                subprocess.run(
                    [sys.executable, str(ROOT / "tests" / script)],
                    check=True,
                    cwd=ROOT,
                    env=env,
                    timeout=100,
                )
            finally:
                server.terminate()
                server.wait(timeout=10)


if __name__ == "__main__":
    run()
