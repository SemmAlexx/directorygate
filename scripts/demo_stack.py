"""Own and stop a local Keycloak child and a loopback application server."""

import argparse
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import uvicorn

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from prepare_demo import prepare  # noqa: E402
from directorygate.app import create_app  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, default=8798)
args = parser.parse_args()


def terminate(signum, frame):
    raise KeyboardInterrupt()


signal.signal(signal.SIGTERM, terminate)
for port in (args.port, 8898):
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            raise SystemExit(
                f"Port {port} is already in use; existing services are not modified."
            )
config = prepare(ROOT, args.port)
java = next((ROOT / ".artifacts" / "java").glob("*/Contents/Home"), None)
if java is None:
    java = Path(os.environ["JAVA_HOME"]) if "JAVA_HOME" in os.environ else None
if java is None:
    raise SystemExit(
        "Provide OpenJDK 25 or use the documented local tooling bootstrap."
    )
env = os.environ.copy()
env["JAVA_HOME"] = str(java)
env["JAVA_OPTS_APPEND"] = "-Xms128m -Xmx512m"
log = (ROOT / ".artifacts" / "keycloak.log").open("a")
child = subprocess.Popen(
    [
        str(ROOT / ".artifacts/keycloak/keycloak-26.8.2/bin/kc.sh"),
        "start-dev",
        "--http-host=127.0.0.1",
        "--http-port=8898",
        "--hostname=http://127.0.0.1:8898",
        "--import-realm",
    ],
    env=env,
    stdout=log,
    stderr=subprocess.STDOUT,
    start_new_session=True,
)


def stop():
    if child.poll() is None:
        os.killpg(child.pid, signal.SIGTERM)
        try:
            child.wait(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
    log.close()


try:
    deadline = time.monotonic() + 120
    while True:
        if child.poll() is not None:
            raise RuntimeError(
                "Local Keycloak exited; inspect .artifacts/keycloak.log."
            )
        try:
            if (
                httpx.get(
                    config["tenants"]["northstar"]["issuer"]
                    + "/.well-known/openid-configuration",
                    timeout=2,
                ).status_code
                == 200
            ):
                break
        except httpx.HTTPError:
            pass
        if time.monotonic() > deadline:
            raise RuntimeError("Local Keycloak did not become ready.")
        time.sleep(0.5)
    uvicorn.run(
        create_app(config, ROOT / ".artifacts/runtime/app"),
        host="127.0.0.1",
        port=args.port,
        access_log=False,
    )
finally:
    stop()
